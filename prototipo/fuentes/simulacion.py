"""Ensayo local de un año. Solo datos sintéticos, sin servicios externos."""
from collections import Counter
from contextlib import ExitStack, closing, contextmanager, redirect_stdout
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import os
import socket
import time
import tempfile

import actualizar
import db
import descubrir
import estilos
import hygiene
import release
import seguimiento
import student
import submit
import worker

START = datetime(2027, 1, 1, 6, tzinfo=timezone.utc)
DIRECTORY = 'https://escuela.example/clubes/'
CLUB = 'https://club.example/'
LAB = 'https://lab.example/'
PROGRAM = 'https://escuela.example/incubadora'
SOURCES = {DIRECTORY+'1': 'club', DIRECTORY+'2': 'club', PROGRAM: 'program',
           CLUB: 'website', LAB: 'website'}
TABLES = ('documents', 'revisions', 'evidence', 'history', 'channel_visits',
          'gdg_past', 'decisions', 'submissions', 'review_queue', 'monitored', 'extraction_cache')


def require(ok, *details):
    if not ok:
        raise AssertionError(details)


def config():
    return dict(directories=[
        dict(name=name, adapter='club', kind='Club', url=DIRECTORY+str(i),
             quote=name+' de estudiantes', city='Madrid', links=[link])
        for i, (name, link) in enumerate([('Club Linux', CLUB), ('Lab IA', LAB)], 1)],
        events=[], watch=[], startups=[dict(name='Demo', university='Escuela', program='Impulso',
            adapter='program', url=PROGRAM, quote='fundada por estudiantes',
            stage='proyecto', stageQuote='Proyecto Demo')])


class Web:
    """Reloj, DNS y respuestas de curl. robots, caché, redirecciones y parsers son reales."""
    stamp = START

    def __init__(self):
        self.sent = []
        self.reads = set()
        self.statuses = Counter()

    @property
    def day(self):
        return (self.stamp - START).days

    @property
    def offline(self):
        return 6 <= self.day < 9 or 170 <= self.day < 179

    def time(self):return self.stamp.timestamp()
    monotonic = time

    def sleep(self, seconds):pass

    def resolve(self, domain):
        require(domain.endswith('.example'), domain)
        if self.offline:
            raise socket.gaierror('DNS')
        return '93.184.216.34'

    def calendar(self):
        # Una sesión cada cuatro días. El cambio se comunica al día siguiente.
        for n in range(max(0, (self.day-10)//4), self.day//4+1):
            age = self.day-4*n
            moved = n%3 == 0 and age >= 1
            cancelled = n%4 == 1 and age >= 2
            when = START.date()+timedelta(days=n*4+7+2*moved)
            yield CLUB+'taller/'+str(n), str(when), cancelled, moved

    def response(self, url):
        if url.endswith('/robots.txt'):
            return 200, '', 'User-agent: *\nAllow: /'
        self.reads.add(url)
        if url.endswith('/sitemap.xml'):
            return 404, '', ''
        if url == LAB:
            if 13 <= self.day < 34:
                return 503, '', 'Service unavailable'
            return 200, '', '<h1>Seminarios de IA</h1>'
        if url == PROGRAM:
            if self.day == 3:
                return 429, '', 'Too many requests'
            return 200, '', '<h1>Proyecto Demo</h1>Impulso. Empresa fundada por estudiantes.'
        for src in config()['directories']:
            if url == src['url']:
                if url.endswith('2') and 40 <= self.day < 44:
                    return 200, '', '<main>Sin resultados</main>'
                return 200, '', f'<article>{src["quote"]} <a href="{src["links"][0]}">Web</a></article>'
        if url == CLUB and self.day >= 10:
            return 301, '/agenda/', ''
        if url in (CLUB, CLUB+'agenda/'):
            if self.day in (4, 110):
                return 200, '', '<script type="application/ld+json">{"@graph":[</script>'
            events = []
            for target, day, cancelled, moved in self.calendar():
                state = 'Cancelled' if cancelled else 'Rescheduled' if moved else 'Scheduled'
                events.append({'@type':'Event', 'name':'Taller Linux '+target.split('/')[-1],
                    'url':target, 'startDate':day, 'endDate':day,
                    'eventStatus':'https://schema.org/Event'+state,
                    'organizer':{'@type':'Organization','name':'Club Linux'},
                    'location':{'address':{'addressCountry':'ES','addressLocality':'Madrid'}}})
            # Ni el lugar ni aparecer recomendado por el canal acreditan al organizador.
            events.append(dict(events[-1], name='Taller comercial', organizer={'name':'Empresa'},
                               url=CLUB+'anuncio'))
            body = json.dumps({'@context':'https://schema.org','@graph':events})
            layout = '<h1>Agenda</h1>' if self.day < 10 else '<section><h2>Próximamente</h2></section>'
            return 200, '', layout+'<script type="application/ld+json">'+body+'</script>'
        if url.startswith('https://alta'):
            return 200, '', '<h1>Club de estudiantes '+url.split('/')[-1]+'</h1>'
        raise AssertionError(url)

    def curl(self, args, **kwargs):
        require(args[0] == 'curl', args)
        status, location, html = self.response(args[-1])
        self.statuses[status] += 1
        tag = '"'+sha256(html.encode()).hexdigest()+'"'
        if status == 200 and 'If-None-Match: '+tag in args:
            status, html = 304, ''
        return f'{html}\n{status}\n{location}\n{tag}\nmax-age=30\n'.encode()

    def hook(self, command, **kwargs):
        require(command == ['/aviso-simulado'], command)
        self.sent.append(sorted(json.loads(kwargs['input'])))


@contextmanager
def sandbox(folder, web):
    root = folder/'site'
    root.mkdir(exist_ok=True)
    (root/'index.html').write_text('<a href="agenda/">Agenda</a>')
    sources = folder/'config.json'
    sources.write_text(json.dumps(config()))
    if not (root/'agenda.json').exists():
        for key, name in release.FILES.items():
            (root/name).write_text(json.dumps({'schemaVersion':2, key:[]}))

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return web.stamp.astimezone(tz)

    with ExitStack() as stack:
        def replace(obj, name, value):
            stack.enter_context(patch.object(obj, name, value))
        stack.enter_context(patch.dict(os.environ, {'OSIX_ALERT_HOOK':'/aviso-simulado'}, clear=True))
        replace(tempfile, 'tempdir', str(folder))
        replace(student, 'CONFIG', sources)
        replace(student, 'now', lambda: web.stamp.isoformat())
        replace(worker, 'datetime', Clock)
        replace(seguimiento, 'now', lambda: web.stamp)
        replace(descubrir, 'today', lambda: web.stamp.date())
        replace(seguimiento, 'ROOT', root)
        replace(seguimiento, 'DATA', folder/'datos')
        replace(seguimiento, 'FEED', root/'agenda.json')
        replace(actualizar, 'REPORT', folder/'report.json')
        replace(estilos, 'HTTP_CACHE', folder/'cache')
        for attr in ('policies','cache','etags','last','locks','policy_locks'):
            original = getattr(estilos, attr)
            empty = original.copy()
            empty.clear()
            replace(estilos, attr, empty)
        replace(estilos.socket, 'gethostbyname', web.resolve)
        def no_network(*args, **kwargs):
            raise AssertionError('Conexión externa inesperada')
        replace(socket, 'getaddrinfo', no_network)
        replace(socket.socket, 'connect', no_network)
        replace(estilos.subprocess, 'check_output', web.curl)
        replace(estilos.subprocess, 'run', web.hook)
        replace(estilos, 'time', web)
        store = estilos._store
        def save(path, *args):
            store(path, *args)
            if path.exists():os.utime(path, (web.time(),web.time()))
        replace(estilos, "_store", save)
        yield root


def size(folder):
    return sum(f.stat().st_size for f in folder.rglob('*') if f.is_file() and not f.is_symlink())


def usage(c, folder):
    tables = {t: c.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in TABLES
              if c.execute("SELECT 1 FROM sqlite_master WHERE name=?", (t,)).fetchone()}
    pages = {}
    if c.execute("SELECT sqlite_compileoption_used('ENABLE_DBSTAT_VTAB')").fetchone()[0]:
        pages = {name:round(total/1e6,3) for name,total in c.execute(
            'SELECT name,sum(pgsize) FROM dbstat GROUP BY name') if name in TABLES}
    return dict(filas=tables, MBporTabla=pages, MB={k:round(value/1e6, 3) for k,value in dict(
        sqlite=(folder/'datos/agenda.sqlite3').stat().st_size, copias=size(folder/'datos/backups'),
        cache=size(folder/'cache'), versiones=size(folder/'site/versiones')).items()})


def published(root, mirrors=True):
    manifest = json.loads((root/'manifest.json').read_bytes())
    for name, info in manifest['files'].items():
        body = (root/info['path']).read_bytes()
        require(sha256(body).hexdigest() == info['sha256'], name)
        if mirrors:require(body == (root/name).read_bytes(), name)
        if name in release.FILES.values():
            require(json.loads(body)['revision'] == manifest['revision'], name)
    return json.loads((root/manifest['files']['agenda.json']['path']).read_bytes())


class Checks:
    def __init__(self):
        self.ids = {}
        self.lag = Counter()
        self.missed = Counter()
        self.failures = Counter()
        self.last = {}
        self.alerts = Counter()
        self.since = START
        self.incomplete = self.peak = 0
        self.previous = []

    def cycle(self, web, root, report):
        stamp = web.stamp
        feed = published(root)
        events = {e['url']:e for e in feed['events']}
        require(len(events) == len(feed['events']), stamp, 'URL duplicada')
        known = set(self.ids)
        today = str(stamp.date())
        live = {url:None if cancelled else day for url,day,cancelled,_ in web.calendar()}
        for url, event in events.items():
            require(event['end'] >= today and url in live, stamp, event)
            require(self.ids.setdefault(url,event['id']) == event['id'], stamp, 'cambio de ID')
        require(len(self.ids) == len(set(self.ids.values())), stamp, 'ID reutilizado')
        readable = not web.offline and web.day not in (4,110)
        for url, day in live.items():
            wanted = day if day and day >= today else None
            wrong = events.get(url,{}).get('start') != wanted
            self.lag[url] = self.lag[url]+1 if readable and wrong else 0
            require(self.lag[url] <= 2, stamp, 'discrepancia >24 h', url, wanted)
        if web.day in (10,180):
            require(events, stamp, 'sin recuperación')
        queue = sum(report['colas'].values())
        self.peak = max(queue,self.peak)
        require(queue < 45 and report['publicacion']=='Correcta', stamp, report['colas'])
        require(not report['rastreo']['gruposFallidos'], stamp, report['rastreo'])

        expected = []
        for url,kind in SOURCES.items():
            down = web.offline or (url == LAB and 13 <= web.day < 34) or (
                url == PROGRAM and web.day == 3) or (url == DIRECTORY+'2' and 40 <= web.day < 44)
            self.missed[url] = 0 if down or url in web.reads else self.missed[url]+1
            # Raíces de canales: el retroceso exponencial tiene un techo de 7 días.
            require(self.missed[url] < (14 if kind=='website' else 1), stamp, url)
            attempted = any(s['url']==url for s in report['rastreo']['rendimiento'])
            if attempted:
                self.last[url] = stamp
                self.failures[url] = self.failures[url]+1 if down else 0
            if self.failures[url] >= 3 and stamp-self.last[url] < timedelta(days=7):
                expected.append(kind+' '+url+': fallo persistente')
        require(report['rastreo']['completo'] == (not web.offline), stamp, report['rastreo'])
        self.incomplete = self.incomplete+1 if web.offline else 0
        if set(events)-known:self.since = stamp
        if self.incomplete >= 3:
            expected.append('Tres o más rastreos incompletos')
        if stamp-self.since >= timedelta(days=30):
            expected.append('30 días sin descubrir eventos')
        expected.sort()
        require(sorted(report['alertas']) == expected, stamp, expected, report['alertas'])
        sent = [expected] if expected and self.previous != expected else []
        require(web.sent == sent, stamp, 'hook', web.sent, sent)
        self.alerts.update(set(expected)-set(self.previous))
        self.previous = expected
        return len(sent)


def run(days=365):
    web = Web()
    checks = Checks()
    monthly = []
    hooks = 0
    start = time.monotonic()
    with temporary() as tmp, sandbox(Path(tmp), web) as root, \
            closing(db.connect(root.parent/'datos/agenda.sqlite3')) as c:
        c.create_function('current_timestamp', 0, lambda: web.stamp.isoformat())
        for step in range(2*days):
            web.stamp = START+timedelta(hours=12*step)
            web.reads.clear()
            web.sent.clear()
            if step%8 == 0:
                submit.enqueue(c, f'https://alta{web.day%41}.example/{step}', 'organization')
            with redirect_stdout(StringIO()):
                actualizar.update(c, 'tick')
            hooks += checks.cycle(web, root, actualizar.read_report())
            if step == 2*days-1 or (web.stamp+timedelta(hours=12)).month != web.stamp.month:
                monthly.append(usage(c,root.parent))
        db.check(c)
        require(c.execute("SELECT count(*) FROM organizations").fetchone()[0]==2, 'alta externa')
        return dict(ciclos=days*2, segundos=round(time.monotonic()-start,2), eventos=len(checks.ids),
                    maxCola=checks.peak, avisos=hooks, incidencias=checks.alerts,
                    respuestas=web.statuses, meses=monthly)


def temporary():
    # fsync sobre un disco virtual puede dominar los 730 ciclos. tmpfs mantiene
    # la API de ficheros, los bloqueos, SQLite y los reemplazos reales.
    from shutil import disk_usage
    ram = Path('/dev/shm')
    fast = ram.is_dir() and os.access(ram,os.W_OK) and disk_usage(ram).free > 512*1024**2
    return TemporaryDirectory(prefix='osix-sim-',dir=ram if fast else None)


class Adversarial(Web):
    """Casos independientes para localizar fallos de los adaptadores."""
    SERIES = 'https://serie.example/'

    def response(self, url):
        if url == self.SERIES:
            text = 'Se celebrará el 5 de mayo de 2027.' if not self.day else ''
            return 200, '', '<h1>Encuentro</h1>Hackathon dirigido a estudiantes. Madrid. '+text
        if url.startswith('https://grupo') and '/canal/' in url:
            self.reads.add(url)
            return 200, '', '<main>Agenda del club</main>'
        if url == CLUB:
            status = ['Scheduled','Postponed','Cancelled'][min(2,self.day)]
            row = {'@type':'Event','name':'Taller Linux','startDate':'2027-01-15',
                   'organizer':{'name':'Club Linux'},'url':CLUB+'taller/1',
                   'location':{'address':{'addressLocality':'Madrid','addressCountry':'ES'}},
                   'eventStatus':'https://schema.org/Event'+status}
            return 200, '', '<script type="application/ld+json">'+json.dumps(row)+'</script>'
        return super().response(url)


def adapters(stress=False):
    """Recorre una retirada de fecha y un aplazamiento seguido de cancelación."""
    web = Adversarial()
    with temporary() as tmp, sandbox(Path(tmp),web) as root, closing(db.connect(':memory:')) as c:
        student.setup(c)
        settings = config()
        settings['events'] = [dict(series='encuentro',name='Encuentro',city='Madrid',
                                   adapter='event',url=web.SERIES)]
        urls = set()
        if stress:
            settings['directories'] = []
            for n in range(72):
                url = f'https://grupo{max(0,n-11)}.example/canal/{n}'
                name = 'Club de estudiantes '+str(n)
                student.organization(c,(url,name,None),name,'Club',name,links=[url],ident='g'+str(n))
                urls.add(url)
        student.CONFIG.write_text(json.dumps(settings))
        feeds = []
        for step in range(5):
            web.stamp = START+timedelta(hours=step*12)
            worker.cycle(c,'tick',root)
            feeds.append(published(root))
        require(not stress or len(urls)==c.execute('SELECT count(*) FROM organization_channels').fetchone()[0],
                'No se prepararon todos los canales')
        return feeds, urls-web.reads


def volume(retention=True):
    """Carga de escritura aparte. No multiplicar el número de auditorías HTML."""
    import canales
    import revision
    web = Web()
    start = time.monotonic()
    with temporary() as tmp, sandbox(Path(tmp), web) as root, \
            closing(db.connect(root.parent/'datos/agenda.sqlite3')) as c:
        folder = root.parent
        c.create_function('current_timestamp', 0, lambda: web.stamp.isoformat())
        student.setup(c)
        canales.visits(c)
        c.execute('CREATE TABLE gdg_past(url TEXT PRIMARY KEY, end TEXT NOT NULL)')
        for i in range(77):
            site = f'https://club{i}.example/'
            name = f'Club {i} de estudiantes'
            student.organization(c,(site,name,None),name,'Club',name,city='Madrid',
                                 links=[site] if i<41 else [],ident=f'club{i}')
        c.commit()
        months = []
        before = usage(c, folder)['MB']
        for day in range(365):
            web.stamp = START+timedelta(days=day)
            worker.backup(c,folder/'datos/backups',web.stamp)
            # Dos rondas de 120 detalles, ocho URL nuevas al día. Una alta
            # externa y una URL GDG terminada al día. Los cachés usan ETag.
            stamp = web.stamp.isoformat()
            urls = [f'https://club{i%41}.example/events/{i}' for i in range(day*8,day*8+124)]
            for offset in (0,4):
                reads = urls[offset:offset+120]
                c.executemany("INSERT OR REPLACE INTO channel_visits VALUES(?,'detail',?,?,0)",
                              [(u,stamp,stamp) for u in reads])
                c.executemany("INSERT OR REPLACE INTO monitored VALUES(?,'detail',?,?,NULL,0)",
                              [(u,stamp,stamp) for u in reads])
            for url in urls:
                path = estilos.HTTP_CACHE/sha256(url.encode()).hexdigest()
                if not path.exists():
                    estilos._store(path,b'"v1"',30,(url*1800).encode()[:60000])
                else:
                    os.utime(path, (web.time(),web.time()))
            estilos.prune_cache()
            c.execute('INSERT INTO gdg_past VALUES(?,?)',(urls[0],str(web.stamp.date()-timedelta(days=1))))
            submit.enqueue(c, f'https://alta{day%41}.example/{day}', 'organization')
            submit.process(c)
            student.hold(c,'event',urls[0],'model_review',dict(name='Taller '+str(day)))
            c.execute('INSERT INTO extraction_cache VALUES(?,?,?,?,?,?)',
                      (sha256(urls[0].encode()).hexdigest(),'event',json.dumps({'quote':urls[0]}),
                       None,'1',stamp))
            # Una sesión nueva al día, siete lecturas con metadatos volátiles.
            # El tamaño típico del texto privado en la muestra local ronda 2 KB.
            for i in range(max(0,day-6), day+1):
                target = f'https://club{i%41}.example/taller/{i}'
                when = str(START.date()+timedelta(days=i+6))
                item = dict(name='Taller de Linux '+str(i),type='Talleres',city='Madrid',
                            url=target,start=when,end=when,organizer=f'Club {i%41} de estudiantes')
                raw = json.dumps(dict(item,updated=stamp,description='Programa del taller. '*85))
                fields = {k:(v,raw) for k,v in item.items()}
                fields['eligibility'] = ('organizer',raw)
                student.save_event(c, 'taller'+str(i), item, 'club'+str(i%41),
                                   (target,raw,'Event'), fields)
            hygiene.maintain(c,web.stamp)
            if day%7 == 0:
                revision.clean(c,web.stamp)
                if retention:hygiene.retain(c,web.stamp)
            c.commit()
            if (web.stamp+timedelta(days=1)).month != web.stamp.month:
                values = usage(c,folder)
                values['deltaMB'] = {k:round(v-before[k],3) for k,v in values['MB'].items()}
                before = values['MB']
                months.append(values)
        db.check(c)
        require(not c.execute("""SELECT 1 FROM events e WHERE NOT EXISTS(
            SELECT 1 FROM evidence p JOIN documents d ON p.document_sha256=d.digest
            WHERE p.event_id=e.id AND p.field_path='eligibility')""").fetchone(),'prueba perdida')
        return dict(segundos=round(time.monotonic()-start,2), retencion=retention, meses=months)


if __name__ == '__main__':
    from argparse import ArgumentParser
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--carga',action='store_true',help='90 días con las 89 universidades y 600 canales')
    parser.add_argument('--volumen', action='store_true', help='medir un año de escrituras a escala')
    parser.add_argument('--sin-retencion', action='store_true', help='comparar el volumen sin la poda de SQLite')
    options = parser.parse_args()
    if options.sin_retencion and not options.volumen:
        parser.error('--sin-retencion requiere --volumen')
    if options.carga:
        import carga
        print(json.dumps(carga.run(),ensure_ascii=False,indent=2))
        raise SystemExit
    result = volume(not options.sin_retencion) if options.volumen else run()
    if not options.volumen:
        feeds,_ = adapters()
        _,unread = adapters(stress=True)
        result['casosAdicionales'] = dict(
            fechaRetirada=not any(e['start'] for e in feeds[-1]['events'] if e['name']=='Encuentro'),
            canceladoTrasAplazar=any(e['name']=='Taller Linux' for e in feeds[-1]['cancelled']),
            canalesSinLeer48h=len(unread))
    print(json.dumps(result, ensure_ascii=False, indent=2))
