"""Mantenimiento y reconfirmación. Ningún contacto se toma de una web."""
from datetime import date,datetime,timezone,timedelta
from email.message import EmailMessage
from hashlib import sha256
import json,os,secrets,smtplib,ssl,re
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
import estilos


def digest(token):
    return sha256(token.encode()).hexdigest()


def confirm(c,token,when):
    if not isinstance(token,str) or not re.fullmatch('[a-zA-Z0-9_-]{40,60}',token):return False
    result=c.execute("""UPDATE confirmations SET consumed_at=? WHERE token_hash=? AND consumed_at IS NULL
        AND julianday(expires_at)>julianday(?) RETURNING startup_id""",(when,digest(token),when)).fetchone()
    if not result:return False
    c.execute("""UPDATE startups SET last_confirmed_at=?,reconfirm_due_at=datetime(?,'+6 months'),
        http_strikes=0,updated_at=? WHERE id=?""",(when,when,when,result[0]))
    return True


def send(address,name,token):
    base=os.environ['OSIX_PUBLIC_URL'].rstrip('/')
    estilos.host(base)
    port=int(os.getenv('OSIX_SMTP_PORT','465'))
    message=EmailMessage()
    message['From']=os.environ['OSIX_SMTP_FROM']
    message['To']=address
    message['Subject']='¿Sigue activo tu proyecto en OSIX Action?'
    message.set_content(f'Confirma que {name} sigue activo. El enlace caduca en 30 días.\n{base}/confirmar.html#{token}')
    transport=smtplib.SMTP_SSL if port==465 else smtplib.SMTP
    with transport(os.environ['OSIX_SMTP_HOST'],port,timeout=10,**({'context':ssl.create_default_context()} if port==465 else {})) as smtp:
        if port!=465:smtp.starttls(context=ssl.create_default_context())
        if os.getenv('OSIX_SMTP_USER'):smtp.login(os.environ['OSIX_SMTP_USER'],os.environ['OSIX_SMTP_PASSWORD'])
        smtp.send_message(message)


def local_day(stamp,zone='Europe/Madrid'):
    return stamp.astimezone(ZoneInfo(zone)).date().isoformat()


def finished(end,zone,stamp):
    # Un acto en línea carece de zona propia. El catálogo usa la peninsular.
    try:return bool(end and date.fromisoformat(end)<stamp.astimezone(ZoneInfo(zone or 'Europe/Madrid')).date())
    except (ValueError,TypeError,ZoneInfoNotFoundError):return False


def undated_expired(row, today):
    """Una previsión con mes y año explícitos vence al acabar ese mes."""
    import descubrir
    expected = str(json.loads(row['payload']).get('expected') or '')
    match = re.fullmatch(r'(\w+) de (20\d\d)', expected.lower())
    if match and match[1] in descubrir.MONTHS:
        return f'{match[2]}-{descubrir.MONTHS.index(match[1])+1:02}' < today[:7]
    # No convertir un año o una fecha parcial en fecha de celebración.
    since = row['created_at'] if row['state']!='postponed' else row['updated_at']
    try:return date.fromisoformat(since[:10])+timedelta(days=180) < date.fromisoformat(today)
    except ValueError:return False


def maintain(c,stamp,mail=None):
    from operacion import STALE_DAYS
    from student import TABLE
    import comunidades_red
    today=local_day(stamp)
    when=stamp.isoformat()
    errors=[]
    events=c.execute("""SELECT id,end,timezone FROM events WHERE state='confirmed'
                        AND status='active' AND end IS NOT NULL""").fetchall()
    c.executemany("""UPDATE events SET status='archived',status_reason='past',state='past',updated_at=?
        WHERE id=?""",[(when,r['id']) for r in events if finished(r['end'],r['timezone'],stamp)])
    # Sigue en seguimiento activo para que el adaptador pueda recuperar
    # su ID al aparecer la fecha, sin declarar que el acto se haya celebrado.
    for row in c.execute("""SELECT * FROM events WHERE status='active' AND start IS NULL
                           AND state IN ('pending','postponed')""").fetchall():
        if undated_expired(row,today):
            c.execute("UPDATE events SET status_reason='date_unconfirmed' WHERE id=?",(row['id'],))
    for table in TABLE.values():
        c.execute(f"""UPDATE {table} SET status_reason='stale_verification' WHERE status='active'
            AND status_reason IS NULL AND julianday(verified_at)<=julianday(?)""",
            ((stamp-timedelta(days=STALE_DAYS)).isoformat(),))
    c.execute("""UPDATE organizations SET last_activity_at=(
        SELECT max(day) FROM activity WHERE organization_id=organizations.id AND day<=?)
        WHERE EXISTS(SELECT 1 FROM activity WHERE organization_id=organizations.id
                     AND day<=? AND day>coalesce(organizations.last_activity_at,''))""",(today,today))
    comunidades_red.expire(c,today)
    c.execute("""UPDATE organizations SET status_reason=CASE WHEN julianday(verified_at)<=julianday(?)
                    THEN 'stale_verification' END
        WHERE status='active' AND status_reason='activity_unverified'
        AND (last_activity_at IS NOT NULL OR EXISTS(
            SELECT 1 FROM directory_presence WHERE organization_id=organizations.id AND date(seen)>=date(?,'-18 months'))
            OR EXISTS(SELECT 1 FROM events WHERE organization_id=organizations.id AND status='active'
                      AND start IS NOT NULL))""",((stamp-timedelta(days=STALE_DAYS)).isoformat(),today))
    # Sin una fecha de actividad no conocemos el día de la última reunión.
    # Caduca la confianza, no se declara disuelta a toda una promoción.
    c.execute("""UPDATE organizations SET status_reason='activity_unverified',activity_state='unknown'
        WHERE status='active' AND last_activity_at IS NULL AND date(created_at)<date(?,'-18 months')
        AND NOT EXISTS(SELECT 1 FROM cb_registry WHERE organization_id=organizations.id)
        AND NOT EXISTS(SELECT 1 FROM directory_presence WHERE organization_id=organizations.id
                       AND date(seen)>=date(?,'-18 months'))
        AND NOT EXISTS(SELECT 1 FROM events WHERE organization_id=organizations.id AND status='active'
                       AND start IS NOT NULL)""",(today,today))
    c.execute("""UPDATE organizations SET status='archived',activity_state='dormant',status_reason='no_activity'
        WHERE status='active' AND date(last_activity_at)<date(?,'-18 months')
        AND NOT EXISTS(SELECT 1 FROM cb_registry WHERE organization_id=organizations.id)
        AND NOT EXISTS(SELECT 1 FROM directory_presence WHERE organization_id=organizations.id
                       AND date(seen)>=date(?,'-18 months'))
        AND NOT EXISTS(SELECT 1 FROM events WHERE organization_id=organizations.id AND status='active')""",(today,today))
    for row in c.execute("""SELECT s.*,a.email FROM startups s LEFT JOIN startup_contacts a ON a.startup_id=s.id
          WHERE s.status='active'""").fetchall():
        ident=row['id']
        previous=c.execute('SELECT checked_at FROM website_checks WHERE startup_id=?',(ident,)).fetchone()
        if row['website'] and (not previous or local_day(datetime.fromisoformat(previous[0]))!=today):
            try:
                estilos.fetch(row['website'])
                result='ok'
            except ValueError as exc:
                result='down' if re.fullmatch(r'HTTP (404|410|5\d\d)',str(exc)) else 'unknown'
            except Exception:
                result='unknown'
            c.execute('INSERT OR REPLACE INTO website_checks VALUES(?,?,?)',(ident,when,result))
            if result!='unknown':
                c.execute("UPDATE startups SET http_strikes=CASE WHEN ?='ok' THEN 0 ELSE http_strikes+1 END WHERE id=?",(result,ident))
        if not row['reconfirm_due_at'] or row['reconfirm_due_at'][:10]>today:continue
        invitation=c.execute("""SELECT * FROM confirmations WHERE startup_id=? AND consumed_at IS NULL
              AND sent_at IS NOT NULL ORDER BY sent_at DESC LIMIT 1""",(ident,)).fetchone()
        if invitation:
            if invitation['expires_at']<=when:
                c.execute("""UPDATE startups SET status='archived',status_reason='expired_and_down'
                    WHERE id=? AND http_strikes>=3 AND website IS NOT NULL""",(ident,))
            continue
        if row['email'] and mail:
            token=secrets.token_urlsafe(32)
            try:mail(row['email'],row['name'],token)
            except Exception as exc:
                errors.append('SMTP '+type(exc).__name__)
                continue
            c.execute('INSERT INTO confirmations VALUES(?,?,?,?,?,NULL)',
                      (digest(token),ident,row['email'],when,(stamp+timedelta(days=30)).isoformat()))
            c.commit()
    return errors


def retain(c, stamp):
    """Una transacción semanal. No modificar revisiones ni pruebas activas."""
    import operacion
    previous = operacion.get(c, 'retencion').get('fecha')
    if previous and timedelta() <= stamp-datetime.fromisoformat(previous) < timedelta(days=7):
        return
    cutoff = (stamp-timedelta(days=90)).isoformat()
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table, field in [('channel_visits','last_read'), ('gdg_past','end'), ('monitored','last_attempt')]:
        if table in tables:
            c.execute(f'DELETE FROM {table} WHERE julianday({field})<julianday(?)', (cutoff,))

    if 'channel_pending' in tables:
        # Una pista sin turno no caduca. Retirar errores crónicos ya intentados.
        c.execute('''DELETE FROM channel_pending WHERE added<? AND EXISTS (
            SELECT 1 FROM channel_visits WHERE url=channel_pending.url
            AND last_read>=added AND failures>=3) AND NOT EXISTS (
            SELECT 1 FROM events WHERE status='active' AND source_url=channel_pending.url)''',(cutoff,))
    if 'source_state' in tables:
        # La cola puede seguir necesitando la última lectura correcta o la
        # huella de un descarte al cabo de más de dos meses.
        keep = ' UNION '.join('SELECT url FROM '+t for t in
                              ('news_pages','aggregate_pages','organization_channels','monitored') if t in tables)
        c.execute(f'''DELETE FROM source_state WHERE julianday(last_ok)<julianday(?)-60
                      AND url NOT IN ({keep})''',(stamp.isoformat(),))
    # Una respuesta del modelo es una propuesta temporal. Conservar su clave
    # y el error impide volver a pagar por un texto ya visto (SPEC 6.2).
    c.execute("""UPDATE extraction_cache SET result_json='{}'
        WHERE result_json!='{}' AND julianday(created_at)<julianday(?,'-90 days')""",(cutoff,))
    # Las decisiones guardan una instantánea completa. Mantener el rechazo más
    # reciente por identidad evita volver a abrir propuestas iguales cada ciclo.
    c.execute("""DELETE FROM review_queue WHERE EXISTS(
        SELECT 1 FROM decisions WHERE ticket='cola:'||review_queue.id
        AND actor='sistema' AND decision IN ('expired','recovered')
        AND julianday(decided_at)<julianday(?,'-90 days'))""",(cutoff,))
    c.execute("""DELETE FROM decisions WHERE actor='sistema' AND decision IN ('expired','recovered')
        AND ticket LIKE 'cola:%' AND julianday(decided_at)<julianday(?,'-90 days')""",(cutoff,))
    c.execute("""DELETE FROM review_queue WHERE identity_key IS NULL AND EXISTS(
        SELECT 1 FROM decisions WHERE ticket='cola:'||review_queue.id
        AND julianday(decided_at)<julianday(?))""", (cutoff,))
    c.execute("""DELETE FROM submissions WHERE status NOT IN ('queued','quarantine') AND EXISTS(
        SELECT 1 FROM decisions WHERE ticket='alta:'||submissions.id
        AND julianday(decided_at)<julianday(?))""", (cutoff,))

    # history duplica el payload del registro inmutable. Conservar los extremos,
    # también las versiones antiguas que no tienen copia en revisions.
    c.execute("""DELETE FROM history WHERE julianday(changed)<julianday(?)
        AND EXISTS(SELECT 1 FROM events e WHERE e.id=history.id AND e.status='archived'
                   AND e.verified_at IS NOT NULL)
        AND revision>(SELECT min(h.revision) FROM history h WHERE h.id=history.id)
        AND revision<(SELECT max(h.revision) FROM history h WHERE h.id=history.id)
        AND EXISTS(SELECT 1 FROM revisions r WHERE r.event_id=history.id
                   AND r.actor='catalog' AND r.payload=history.payload)""", (cutoff,))

    # Una web puede cambiar su HTML en cada lectura sin cambiar ningún campo.
    # Solo descartar repeticiones del mismo dato de una ficha archivada si en
    # CADA revisión enlazada queda una prueba posterior equivalente.
    c.execute('CREATE INDEX IF NOT EXISTS proof_revisions ON revision_evidence(evidence_id,revision_id)')
    c.execute('CREATE TEMP TABLE IF NOT EXISTS redundant(id INTEGER PRIMARY KEY)')
    c.execute('DELETE FROM redundant')
    for kind, table in [('event','events'), ('organization','organizations'), ('startup','startups')]:
        col = kind+'_id'
        if kind != 'event':c.execute(f'CREATE INDEX IF NOT EXISTS proofs_{kind}_field ON evidence({col},field_path) WHERE {col} IS NOT NULL')
        c.execute(f"""INSERT INTO redundant SELECT e.id FROM evidence e
            JOIN {table} t ON t.id=e.{col}
            WHERE t.status='archived' AND julianday(e.fetched_at)<julianday(?)
            AND EXISTS(SELECT 1 FROM evidence n JOIN documents d ON d.digest=n.document_sha256
                WHERE n.{col}=e.{col} AND n.field_path=e.field_path AND n.id>e.id
                AND n.fetched_at>=e.fetched_at AND n.source_url=e.source_url
                AND n.method=e.method AND n.value_json=e.value_json
                AND n.quote IS e.quote AND n.selector IS e.selector
                AND NOT EXISTS(SELECT revision_id FROM revision_evidence WHERE evidence_id=e.id
                               EXCEPT SELECT revision_id FROM revision_evidence WHERE evidence_id=n.id))""", (cutoff,))
    c.execute('DELETE FROM revision_evidence WHERE evidence_id IN redundant')
    c.execute('DELETE FROM evidence WHERE id IN redundant')
    c.execute("""DELETE FROM documents WHERE NOT EXISTS(
        SELECT 1 FROM evidence WHERE document_sha256=documents.digest)
        AND digest NOT IN (SELECT json_extract(draft_json,'$.sha256') FROM submissions
            WHERE json_valid(draft_json) AND json_extract(draft_json,'$.sha256') IS NOT NULL)
        AND digest NOT IN (SELECT json_extract(snapshot,'$.draft.sha256') FROM decisions
            WHERE decision='approved' AND json_valid(snapshot)
            AND json_extract(snapshot,'$.draft.sha256') IS NOT NULL)""")
    operacion.store(c,'retencion',{'fecha':stamp.isoformat()})
