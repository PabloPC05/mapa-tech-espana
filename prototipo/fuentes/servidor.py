"""Servidor de desarrollo y tareas de recopilación, ligados al mismo proceso."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from subprocess import run,Popen
from threading import Thread,Event
import sys,os
import contacto, intake

root=Path(__file__).resolve().parent.parent
os.chdir(root)
data=root.parent/'datos'
data.mkdir(exist_ok=True)
stop=Event()
class Handler(SimpleHTTPRequestHandler):
    def send_head(self):
        path=Path(self.translate_path(self.path)).resolve()
        if (not path.is_relative_to(root) or path.is_relative_to(root/'fuentes')
                or any(part.startswith('.') for part in path.relative_to(root).parts)
                or path.suffix.lower() in {'.py','.pyc','.md','.sqlite3'}):
            return self.send_error(404)
        return super().send_head()

    def list_directory(self,path):
        return self.send_error(404)

    def do_POST(self):
        status=contacto.recibir(self) if self.path=='/api/contacto' else intake.receive(self)
        if status is None:return
        self.send_response(status)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length','0')
        self.end_headers()

    def end_headers(self):
        if self.path.split('?')[0].endswith(('.js','.html','.css','.json')):
            self.send_header('Cache-Control','no-cache')
        super().end_headers()

def loop():
    while not stop.is_set():
        worker=Popen([sys.executable,'-u','fuentes/actualizar.py','--tick'])
        while worker.poll() is None:
            if stop.wait(1):
                worker.terminate()
                worker.wait()
                return
        if worker.returncode:print('Error del rastreador. Reintento en el siguiente ciclo.',flush=True)
        stop.wait(300)

if __name__=='__main__':
    try:server=ThreadingHTTPServer(('127.0.0.1',8753),Handler)
    except OSError:server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    with server:
        url=f'http://127.0.0.1:{server.server_port}/'
        print('OSIX Action · España ·',url,'· Ctrl+C para cerrar',flush=True)
        worker=Thread(target=loop,daemon=True)
        worker.start()
        if '--no-open' not in sys.argv:run(['/usr/bin/open','-a','Safari',url])
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            stop.set()
            worker.join(timeout=5)
