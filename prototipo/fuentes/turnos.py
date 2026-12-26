"""Planificación común. Los lectores no reciben la conexión de escritura."""
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from datetime import datetime, timedelta
from math import ceil
from time import monotonic
from urllib.parse import urlsplit

HOURS = 4
SECONDS = 600
WORKERS = 16
GOALS = {'agenda': 24, 'noticias': 24, 'canales': 24, 'convocatorias': 24,
         'asociaciones': 7*24, 'portadas': 30*24}
end = ContextVar('fin_de_turno', default=float('inf'))


class Deferred(BaseException):
    """Interrumpir también las descargas anidadas sin contar un error del sitio."""


@contextmanager
def until(deadline):
    token = end.set(min(deadline, end.get()))
    try:
        yield
    finally:
        end.reset(token)


def check(delay=0):
    if monotonic()+delay >= end.get():
        raise Deferred()


def window(via):
    return GOALS[via]-(24 if GOALS[via]>24 else 2*HOURS)


def quota(total, hours, floor=1):
    """Repartir el censo entre los turnos disponibles, con dos de margen."""
    return max(floor, ceil(total/max(1, hours//HOURS-2)))


def alternate(rows, key):
    """Una plaza por campus en cada vuelta. Desempata el orden de entrada."""
    groups = defaultdict(deque)
    for row in rows:
        groups[key(row)].append(row)
    active = deque(groups.values())
    while active:
        group = active.popleft()
        yield group.popleft()
        if group:
            active.append(group)


def campus(row):
    import cobertura
    return (cobertura.institution(row.get('university'), row['url'])
            or row.get('university') or row.get('organization_id') or urlsplit(row['url']).hostname)


def read(rows, reader, timeout=None):
    """Intercalar hosts antes de ocupar hilos. Entregar siempre en orden de selección.

    Los cerrojos HTTP cubren también robots y redirecciones. Limitar los árboles
    HTML en vuelo. El reloj global deja intactas las filas que no han terminado.
    """
    rows = list(rows)
    if not rows:return
    # Para una ejecución aislada (sin ciclo) se conserva el timeout del lector.
    local = monotonic()+timeout if timeout and end.get()==float('inf') else float('inf')
    pool = ThreadPoolExecutor(WORKERS)
    try:
        for i in range(0,len(rows),3*WORKERS):
            check()
            batch = rows[i:i+3*WORKERS]
            tasks = {}
            for n in alternate(range(len(batch)), lambda j:urlsplit(batch[j]['url']).hostname):
                tasks[n] = pool.submit(copy_context().run, reader, batch[n])
            for n,row in enumerate(batch):
                task = tasks[n]
                limit = min(local,end.get())
                if not task.done():
                    wait([task],timeout=max(0,limit-monotonic()) if limit<float('inf') else None)
                check()
                try:
                    value = task.result() if task.done() else TimeoutError()
                except Exception as exc:
                    value = exc
                yield row,value
            if monotonic()>=local:break
    finally:
        pool.shutdown(wait=False,cancel_futures=True)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS source_state(
        via TEXT, url TEXT, last_ok TEXT, productive TEXT, empty INTEGER DEFAULT 0,
        digest TEXT, unchanged INTEGER DEFAULT 0, PRIMARY KEY(via,url))""")


def observe(c, via, url, now, productive, digest=None):
    """Solo éxitos. Tres lecturas vacías tras una productiva señalan una posible regresión."""
    return c.execute("""INSERT INTO source_state(via,url,last_ok,productive,digest) VALUES(?,?,?,?,?)
        ON CONFLICT(via,url) DO UPDATE SET last_ok=excluded.last_ok,
        productive=coalesce(excluded.productive,productive),
        empty=CASE WHEN excluded.productive IS NOT NULL THEN 0
                   WHEN productive IS NOT NULL THEN min(3,empty+1) ELSE 0 END,
        unchanged=CASE WHEN digest=excluded.digest THEN min(10,unchanged+1) ELSE 0 END,
        digest=excluded.digest RETURNING unchanged""",
        (via,url,now,now if productive else None,digest)).fetchone()[0]


def directories(c, sources, now):
    # Las fichas individuales acreditan directamente un colectivo.
    singles,roots = [],[]
    for src in sources:
        if src.get('quote') and src['adapter'] not in ('branch','ritsi'):
            singles.append(src)
        else:roots.append(src)
    due = []
    retries = []
    for src in roots:
        row = c.execute("SELECT last_attempt,failures FROM monitored WHERE url=? AND kind=?",
                        (src['url'],src['adapter'])).fetchone()
        if row:
            attempted,failures = row
            hours = min(24,HOURS*2**min(3,failures-1)) if failures else window('asociaciones')
            if attempted and timedelta()<=now-datetime.fromisoformat(attempted)<timedelta(hours=hours):
                continue
            if failures:
                retries.append((attempted,src))
                continue
        due.append((row[0] if row else '',src))
    due.sort(key=lambda pair:pair[0] or '')
    fresh = [src for attempted,src in due if not attempted]
    ordered = [*alternate(fresh,campus),*alternate((src for attempted,src in due if attempted),campus)]
    retries.sort(key=lambda pair:pair[0])
    limit = quota(len(roots),window('asociaciones'))
    # Un directorio sin leer no espera al reparto semanal. Si el tiempo corta el
    # primer censo, el turno siguiente continúa con los que quedaron pendientes.
    limit = max(limit,len(fresh))
    return singles+ordered[:limit]+[src for _,src in retries]


def digest(page):
    from hashlib import sha256
    content = page[1] if page[2] is None or isinstance(page[1],bytes) else page[2]
    if not isinstance(content,bytes):content = str(content).encode()
    return sha256(page[0].encode()+b'\0'+content).hexdigest()


def discarded(c,via,url,fingerprint):
    return c.execute('SELECT 1 FROM source_state WHERE via=? AND url=? AND digest=?',
                     (via,url,fingerprint)).fetchone() is not None
