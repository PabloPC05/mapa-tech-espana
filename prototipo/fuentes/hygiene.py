"""Mantenimiento y reconfirmación. Ningún contacto se toma de una web."""
from datetime import datetime,timezone,timedelta
from email.message import EmailMessage
from hashlib import sha256
import os,secrets,smtplib,ssl,re
from zoneinfo import ZoneInfo
import estilos


def digest(token):
    return sha256(token.encode()).hexdigest()


def confirm(c,token,when):
    if not isinstance(token,str) or not re.fullmatch('[a-zA-Z0-9_-]{40,60}',token):return False
    return confirm_hash(c,digest(token),when)


def confirm_hash(c,token_hash,when):
    result=c.execute("""UPDATE confirmations SET consumed_at=? WHERE token_hash=? AND consumed_at IS NULL
        AND EXISTS(SELECT 1 FROM startups WHERE id=confirmations.startup_id AND status='active')
        AND julianday(expires_at)>julianday(?) RETURNING startup_id""",(when,token_hash,when)).fetchone()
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


def maintain(c,stamp,mail=None):
    from student import hold
    today=stamp.astimezone(ZoneInfo('Europe/Madrid')).date().isoformat()
    canary=stamp.astimezone(ZoneInfo('Atlantic/Canary')).date().isoformat()
    when=stamp.astimezone(timezone.utc).isoformat()
    local=ZoneInfo('Europe/Madrid')
    midnight=stamp.astimezone(local).replace(hour=0,minute=0,second=0,microsecond=0)
    since=midnight.astimezone(timezone.utc).isoformat()
    c.execute("""UPDATE events SET status='archived',status_reason='past',state='past'
        WHERE (state='past' AND status='active') OR (state='confirmed' AND end<CASE WHEN timezone='Atlantic/Canary' THEN ? ELSE ? END)""",(canary,today))
    for ident,url,estimate in c.execute("""SELECT id,source_url,json_extract(payload,'$.expectedStart')
            FROM events WHERE status='active' AND state='pending' AND start IS NULL
            AND date(json_extract(payload,'$.expectedStart'))<CASE WHEN timezone='Atlantic/Canary'
            THEN ? ELSE ? END""",(canary,today)).fetchall():
        hold(c,'event',url,'expired_estimate',dict(id=ident,expectedStart=estimate))
        c.execute("UPDATE events SET status='pending',status_reason='expired_estimate' WHERE id=?",(ident,))
    for ident,url,start in c.execute("""SELECT id,source_url,start FROM events WHERE status='active'
            AND state='confirmed' AND end IS NULL AND start<CASE WHEN timezone='Atlantic/Canary'
            THEN ? ELSE ? END""",(canary,today)).fetchall():
        hold(c,'event',url,'unknown_duration',dict(id=ident,start=start))
        c.execute("UPDATE events SET status='pending',status_reason='unknown_duration' WHERE id=?",(ident,))
    c.execute("""DELETE FROM activity WHERE event_id IN
        (SELECT id FROM events WHERE status_reason='unknown_duration' AND status='pending')""")
    c.execute("""UPDATE organizations SET activity_state='active',last_activity_at=(
        SELECT max(day) FROM activity WHERE organization_id=organizations.id AND day<=?)
        WHERE status='active' AND EXISTS(SELECT 1 FROM activity WHERE organization_id=organizations.id
                     AND day<=? AND day>coalesce(organizations.last_activity_at,''))""",(today,today))
    c.execute("""UPDATE organizations SET status='archived',activity_state='dormant',status_reason='no_activity'
        WHERE status='active' AND date(last_activity_at)<date(?,'-18 months')
        AND NOT EXISTS(SELECT 1 FROM events WHERE organization_id=organizations.id AND status='active')""",(today,))
    c.execute("""INSERT INTO activity_reviews
        SELECT id,CASE WHEN status='archived' THEN 'archived' WHEN last_activity_at IS NULL THEN 'pending'
                  ELSE 'active' END,last_activity_at FROM organizations WHERE status IN ('active','archived')
        ON CONFLICT(organization_id) DO UPDATE SET status=excluded.status,verified_day=excluded.verified_day
        WHERE activity_reviews.status!=excluded.status OR activity_reviews.verified_day IS NOT excluded.verified_day""")
    # El directorio acredita la existencia del grupo. Su actividad es una verificación independiente.
    for ident,url in c.execute("""SELECT id,source_url FROM organizations WHERE status='active'
            AND last_activity_at IS NULL AND NOT EXISTS (SELECT 1 FROM activity WHERE organization_id=organizations.id)"""):
        hold(c,'organization',url,'activity_unknown',dict(id=ident))
    c.execute("""DELETE FROM review_queue WHERE reason='activity_unknown' AND EXISTS(
          SELECT 1 FROM organizations WHERE id=json_extract(review_queue.draft,'$.id') AND last_activity_at IS NOT NULL)""")
    # Una noticia del programa es válida para el alta, no como confirmación perpetua.
    for ident,url in c.execute("""SELECT s.id,s.source_url FROM startups s JOIN evidence e
         ON e.startup_id=s.id AND e.field_path='datePublished'
         WHERE s.status='active' AND (s.last_confirmed_at IS NULL OR date(s.last_confirmed_at)<date(?,'-24 months'))
         GROUP BY s.id HAVING max(date(json_extract(e.value_json,'$')))<date(?,'-24 months')""",(today,today)).fetchall():
        c.execute("UPDATE startups SET status='archived',status_reason='historical_source' WHERE id=?",(ident,))
        hold(c,'startup',url,'historical_source',dict(id=ident))
    for row in c.execute("""SELECT s.*,a.email FROM startups s LEFT JOIN startup_contacts a ON a.startup_id=s.id
          WHERE s.status='active'""").fetchall():
        ident=row['id']
        if row['website'] and not c.execute('SELECT 1 FROM website_checks WHERE startup_id=? AND julianday(checked_at)>=julianday(?)',(ident,since)).fetchone():
            try:
                estilos.fetch(row['website'])
                result='ok'
            except ValueError as exc:
                result='down' if re.fullmatch(r'HTTP (404|410|5\d\d)',str(exc)) else 'unknown'
            except Exception as exc:
                # Un fallo DNS o de salida local no demuestra que la web del proyecto haya cerrado.
                result='unknown'
                hold(c,'startup',row['source_url'],'unreachable',dict(id=ident,error=type(exc).__name__))
            c.execute('INSERT OR REPLACE INTO website_checks VALUES(?,?,?)',(ident,when,result))
            if result!='unknown':
                c.execute("UPDATE startups SET http_strikes=CASE WHEN ?='ok' THEN 0 ELSE http_strikes+1 END WHERE id=?",(result,ident))
        strikes=c.execute('SELECT http_strikes FROM startups WHERE id=?',(ident,)).fetchone()[0]
        if strikes>=3:hold(c,'startup',row['source_url'],'website_down',dict(id=ident))
        if not row['reconfirm_due_at'] or row['reconfirm_due_at'][:10]>today:continue
        invitation=c.execute("""SELECT * FROM confirmations WHERE startup_id=? AND consumed_at IS NULL
              AND julianday(sent_at)>=julianday(?) ORDER BY julianday(sent_at) DESC LIMIT 1""",(ident,row['reconfirm_due_at'])).fetchone()
        if invitation:
            if datetime.fromisoformat(invitation['expires_at'])<=stamp:
                c.execute("""UPDATE startups SET status='archived',status_reason=CASE WHEN website IS NULL
                    THEN 'expired_no_website' ELSE 'expired_and_down' END
                    WHERE id=? AND (website IS NULL OR (http_strikes>=3 AND EXISTS(
                     SELECT 1 FROM website_checks w WHERE w.startup_id=startups.id AND w.result='down'
                     AND julianday(w.checked_at)>=julianday(?))))""",(ident,since))
                if row['website'] and not c.execute("""SELECT 1 FROM website_checks WHERE startup_id=?
                        AND julianday(checked_at)>=julianday(?) AND result='ok'""",(ident,since)).fetchone():
                    if c.execute("SELECT 1 FROM startups WHERE id=? AND status='active'",(ident,)).fetchone():
                        hold(c,'startup',row['source_url'],'expired_check_pending',dict(id=ident))
                    continue
                # Una invitación caducada con sitio operativo no autoriza una futura baja.
                c.execute("""UPDATE startups SET reconfirm_due_at=datetime(?,'+6 months')
                    WHERE id=? AND status='active'""",(when,ident))
            continue
        if not row['email']:
            hold(c,'startup',row['source_url'],'reconfirmation_no_contact',dict(id=ident))
        elif not mail:hold(c,'startup',row['source_url'],'reconfirmation_delivery_disabled',dict(id=ident))
        if row['email'] and mail:
            if c.execute("SELECT julianday(?)<julianday(?)",(when,row['reconfirm_due_at'])).fetchone()[0]:continue
            token=secrets.token_urlsafe(32)
            try:mail(row['email'],row['name'],token)
            except (OSError,smtplib.SMTPException,ValueError,KeyError) as exc:
                hold(c,'startup',row['source_url'],'reconfirmation_delivery',dict(id=ident,error=type(exc).__name__))
                continue
            c.execute('INSERT INTO confirmations VALUES(?,?,?,?,?,NULL)',
                      (digest(token),ident,row['email'],when,(stamp+timedelta(days=30)).isoformat()))
            c.commit()
