"""Mantenimiento y reconfirmación. Ningún contacto se toma de una web."""
from datetime import date,datetime,timezone,timedelta
from email.message import EmailMessage
from hashlib import sha256
import os,secrets,smtplib,ssl,re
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


def maintain(c,stamp,mail=None):
    from operacion import STALE_DAYS
    from student import TABLE
    today=local_day(stamp)
    when=stamp.isoformat()
    errors=[]
    events=c.execute("""SELECT id,end,timezone FROM events WHERE state='confirmed'
                        AND status='active' AND end IS NOT NULL""").fetchall()
    c.executemany("""UPDATE events SET status='archived',status_reason='past',state='past',updated_at=?
        WHERE id=?""",[(when,r['id']) for r in events if finished(r['end'],r['timezone'],stamp)])
    for table in TABLE.values():
        c.execute(f"""UPDATE {table} SET status_reason='stale_verification' WHERE status='active'
            AND status_reason IS NULL AND julianday(verified_at)<=julianday(?)""",
            ((stamp-timedelta(days=STALE_DAYS)).isoformat(),))
    c.execute("""UPDATE organizations SET last_activity_at=(
        SELECT max(day) FROM activity WHERE organization_id=organizations.id AND day<=?)
        WHERE EXISTS(SELECT 1 FROM activity WHERE organization_id=organizations.id
                     AND day<=? AND day>coalesce(organizations.last_activity_at,''))""",(today,today))
    c.execute("""UPDATE organizations SET status='archived',activity_state='dormant',status_reason='no_activity'
        WHERE status='active' AND date(last_activity_at)<date(?,'-18 months')
        AND NOT EXISTS(SELECT 1 FROM events WHERE organization_id=organizations.id AND status='active')""",(today,))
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
