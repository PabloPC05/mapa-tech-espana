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


def maintain(c,stamp,mail=None):
    today=stamp.astimezone(ZoneInfo('Europe/Madrid')).date().isoformat()
    canary=stamp.astimezone(ZoneInfo('Atlantic/Canary')).date().isoformat()
    when=stamp.isoformat()
    c.execute("""UPDATE events SET status='archived',status_reason='past',state='past'
        WHERE state='confirmed' AND end<CASE WHEN timezone='Atlantic/Canary' THEN ? ELSE ? END""",(canary,today))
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
        if row['website'] and not c.execute('SELECT 1 FROM website_checks WHERE startup_id=? AND date(checked_at)=?',(ident,today)).fetchone():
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
                c.execute("""UPDATE startups SET status='archived',status_reason=CASE WHEN website IS NULL
                    THEN 'expired_no_website' ELSE 'expired_and_down' END
                    WHERE id=? AND (website IS NULL OR http_strikes>=3)""",(ident,))
            continue
        if row['email'] and mail:
            token=secrets.token_urlsafe(32)
            mail(row['email'],row['name'],token)
            c.execute('INSERT INTO confirmations VALUES(?,?,?,?,?,NULL)',
                      (digest(token),ident,row['email'],when,(stamp+timedelta(days=30)).isoformat()))
            c.commit()
