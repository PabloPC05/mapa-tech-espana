"""Servidor de desarrollo y tareas de recopilación, ligados al mismo proceso."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from subprocess import run,Popen
from threading import Thread,Event
from contextlib import contextmanager
import fcntl,sys,os

root=Path(__file__).resolve().parent.parent
os.chdir(root)
data=root.parent/'datos'
data.mkdir(exist_ok=True)
stop=Event()
class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.split('?')[0].endswith(('.js','.html','.css')):
            self.send_header('Cache-Control','no-cache')
        super().end_headers()

def loop():
    with (data/'agenda.lock').open('a') as lock:
        while not stop.is_set():
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                stop.wait(60)
                continue
            try:
                worker=Popen([sys.executable,'-u','fuentes/actualizar.py','--tick'])
                while worker.poll() is None:
                    if stop.wait(1):
                        worker.terminate()
                        worker.wait()
                        return
                if worker.returncode:print('Error del rastreador. Reintento en el siguiente ciclo.',flush=True)
            finally:fcntl.flock(lock,fcntl.LOCK_UN)
            stop.wait(300)

if __name__=='__main__':
    try:server=ThreadingHTTPServer(('127.0.0.1',8753),Handler)
    except OSError:server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    with server:
        url=f'http://127.0.0.1:{server.server_port}/campus.html'
        print('OSIX Action · España ·',url,'· Ctrl+C para cerrar',flush=True)
        worker=Thread(target=loop,daemon=True)
        worker.start()
        if '--no-open' not in sys.argv:run(['/usr/bin/open','-a','Safari',url])
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            stop.set()
            worker.join(timeout=5)
