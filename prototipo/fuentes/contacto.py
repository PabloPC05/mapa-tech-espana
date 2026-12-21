"""Formulario de la portada local. El destinatario se fija en el servidor."""
from email.message import EmailMessage
import json
import os
import re
import smtplib
import ssl
import threading
import time

DESTINO = 'action@osix.tech'
LIMITES = {'nombre': 90, 'correo': 150, 'telefono': 30, 'mensaje': 750}
lock = threading.Lock()
ultimo = {}


def mensaje(datos):
    if not isinstance(datos, dict) or datos.keys() - LIMITES.keys():
        raise ValueError
    campos = {}
    for clave, limite in LIMITES.items():
        valor = datos.get(clave, '')
        if not isinstance(valor, str) or len(valor) > limite or '\0' in valor:
            raise ValueError
        if clave != 'mensaje' and ('\n' in valor or '\r' in valor):
            raise ValueError
        campos[clave] = valor.strip()
    correo, telefono = campos['correo'], campos['telefono']
    if not campos['nombre'] or not campos['mensaje'] or not (correo or telefono):
        raise ValueError
    if correo and not re.fullmatch(r"[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+", correo):
        raise ValueError
    if telefono and (not re.fullmatch(r'\+?[0-9 ().-]+', telefono)
                     or not 7 <= len(re.sub(r'\D', '', telefono)) <= 15):
        raise ValueError
    mail = EmailMessage()
    mail['To'] = DESTINO
    mail['Subject'] = 'Contacto desde OSIX Action'
    if correo:
        mail['Reply-To'] = correo
    mail.set_content(f"Nombre: {campos['nombre']}\nCorreo: {correo or '—'}\nTeléfono: {telefono or '—'}\n\n{campos['mensaje']}")
    return mail


def enviar(mail, client="local"):
    global ultimo
    host = os.getenv('OSIX_SMTP_HOST')
    remitente = os.getenv('OSIX_SMTP_FROM')
    if not host or not remitente:
        return 503
    with lock:
        now = time.monotonic()
        ultimo = {ip: stamp for ip, stamp in (ultimo or {}).items() if now - stamp < 10}
        if client in ultimo:
            return 429
        reservation = ultimo[client] = now
    try:
        mail['From'] = remitente
        port = int(os.getenv('OSIX_SMTP_PORT', '465'))
        usuario = os.getenv('OSIX_SMTP_USER')
        tls = ssl.create_default_context()
        options = dict(timeout=10)
        transport = smtplib.SMTP
        if port == 465:
            transport = smtplib.SMTP_SSL
            options['context'] = tls
        with transport(host, port, **options) as smtp:
            if port != 465:
                smtp.starttls(context=tls)
            if usuario:
                smtp.login(usuario, os.environ['OSIX_SMTP_PASSWORD'])
            smtp.send_message(mail, from_addr=remitente, to_addrs=[DESTINO])
        return 204
    except (OSError, ValueError, KeyError, smtplib.SMTPException):
        with lock:
            if ultimo.get(client) == reservation:
                del ultimo[client]
        return 502


def recibir(handler):
    if handler.path != '/api/contacto':
        return 404
    origin = f'http://127.0.0.1:{handler.server.server_port}'
    allowed = {origin, origin.replace('127.0.0.1', 'localhost')}
    public = os.getenv('OSIX_PUBLIC_URL', '').rstrip('/')
    if re.fullmatch(r'https?://[a-zA-Z0-9.-]+(?::[0-9]+)?', public):
        allowed.add(public)
    if handler.headers.get('Origin') not in allowed:
        return 403
    if handler.headers.get_content_type() != 'application/json':
        return 415
    try:
        size = int(handler.headers.get('Content-Length', '0'))
        if not 0 < size <= 8192:
            return 413
        handler.connection.settimeout(8)
        mail = mensaje(json.loads(handler.rfile.read(size).decode('utf-8')))
    except (ValueError, RecursionError, OSError):
        return 400
    return enviar(mail, handler.client_address[0])
