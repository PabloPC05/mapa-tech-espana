"""Publicación de ficheros locales. El manifiesto se reemplaza en último lugar."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import os, json

ROOT = Path(__file__).resolve().parent.parent

def atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)

def manifest():
    files = {}
    for name in ('agenda.json', 'paletas.json', 'marcas.json', 'organizaciones.json'):
        if name=='organizaciones.json' and not (ROOT/name).exists():continue
        with (ROOT/name).open('rb') as src:
            files[name] = dict(sha256=sha256(src.read()).hexdigest(),
                               mtimeMs=os.fstat(src.fileno()).st_mtime_ns//1000000)
    atomic(ROOT/'manifest.json', json.dumps(dict(files=files)).encode())
