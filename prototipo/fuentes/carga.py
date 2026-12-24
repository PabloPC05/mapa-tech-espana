"""Prueba de planificación a escala. Red y reloj simulados, colas y SQLite reales."""
from collections import Counter
from contextlib import closing, redirect_stdout
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zlib import crc32
import json
import time

import cobertura
import db
import estilos
import hygiene
import student
import turnos


def settings(universities):
    config = dict(directories=[],noticias=[],agendas=[],events=[],watch=[],startups=[])
    for u in universities:
        site = 'https://'+u['domains'][0]+'/'
        config['agendas'].append(dict(adapter='sitemap',url=site+'sitemap.xml'))
        config['noticias'].append(dict(url=site,channels=dict(wp=site+'wp-json/posts')))
    for i in range(300):
        u = universities[i%len(universities)]
        name = f'Club de estudiantes {i}'
        config['directories'].append(dict(adapter='branch',university=u['name'],kind='Club',
            url='https://'+u['domains'][0]+f'/club/{i}',name=name,quote=name,id=f'grupo{i}'))
    return config


class Network:
    def __init__(self):
        self.step = 0
        self.errors = Counter()
        self.reads = Counter()
        self.articles = {}
        self.first = {}
        self.success = {}

    def fetch(self,url,binary=False,**options):
        self.reads[url] += 1
        self.first.setdefault(url,self.step)
        # Averías puntuales de host y de página. Deterministas aun cambiando
        # el orden de terminación de los hilos. Cada 41 y 67 turnos.
        code = crc32(url.encode())
        host = estilos.host(url)
        if (self.step+crc32(host.encode()))%41==0 or (self.step+code)%67==0:
            failure = ('HTTP 503','HTTP 429','timeout','DNS')[code%4]
            self.errors[failure] += 1
            raise OSError(failure)
        self.success.setdefault(url,self.step)
        site = 'https://'+host+'/'
        if url.endswith('.ics'):
            raw = 'BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR'
        elif '/club/' in url:
            raw = '<main>Club de estudiantes '+url.split('/')[-1]+'</main>'
        elif url.endswith('sitemap.xml'):
            raw = f'<urlset><url><loc>{site}1/detail/hackathon-universitario.html</loc></url></urlset>'
        elif '/detail/' in url:
            event = dict(name='Hackathon universitario '+host,url=url,startDate='2027-05-04',
                endDate='2027-05-04',description='Dirigido a estudiantes universitarios',
                location=dict(address=dict(addressLocality='Madrid',addressCountry='ES')))
            event['@type'] = 'Event'
            if code%8==0:
                event['eventAttendanceMode'] = 'https://schema.org/OfflineEventAttendanceMode'
            raw = '<script type="application/ld+json">'+json.dumps(event)+'</script>'
        elif '/wp-json/' in url:
            issue = (self.step+code%23)//23
            article = site+'noticia/'+str(issue)
            self.articles.setdefault(article,self.step)
            raw = json.dumps([dict(link=article,date='2027-01-01',title=dict(rendered='Taller de programación'))])
        elif '/noticia/' in url:
            raw = '<article><h1>Taller de programación</h1>Entrega de premios del taller.</article>'
        else:
            raw = '<main>Escuela de Ingeniería</main>'
        return (raw.encode() if binary else raw),url


def run(days=90):
    import simulacion as sim
    start = time.monotonic()
    universities = cobertura.census()
    network = Network()
    web = sim.Web()
    config = settings(universities)
    steps = days*24//turnos.HOURS
    counts,monthly = Counter(),[]
    gaps = Counter()
    missed = Counter()
    last = {}
    with sim.temporary() as tmp, sim.sandbox(Path(tmp),web) as root, \
            closing(db.connect(root.parent/'datos/agenda.sqlite3')) as c, \
            patch.object(estilos,'fetch',network.fetch),patch.object(estilos,'policy') as policy:
        policy.return_value.site_maps.return_value = []
        student.setup(c)
        student.CONFIG.write_text(json.dumps(config))
        for i in range(600):
            # Un campus concentra un tercio de los canales.
            u = universities[0 if i<200 else i%len(universities)]
            url = 'https://'+u['domains'][0]+f'/agenda/{i}.ics'
            name = f'Asociación universitaria {i}'
            student.organization(c,(url,name,None),name,'Club',name,u['name'],links=[url],ident='org'+str(i))
        c.commit()
        for step in range(steps):
            network.step = step
            web.stamp = sim.START+timedelta(hours=step*turnos.HOURS)
            hygiene.retain(c,web.stamp)
            with redirect_stdout(StringIO()):
                result = student.refresh(c)
            sim.require(not result['gruposFallidos'] and not result['aplazados'],step,result['gruposFallidos'])
            for via,url,productive in c.execute('SELECT via,url,productive FROM source_state WHERE last_ok=?',(student.now(),)):
                if via=='convocatorias' and not productive:continue
                if '/noticia/' in url:continue
                gap = (step-last.get(url,0))*turnos.HOURS
                gaps[via] = max(gaps[via],gap)
                if gap>turnos.GOALS[via]:missed[via] += 1
                last[url] = step
                counts[via] += 1
            if (step+1)*turnos.HOURS%(30*24)==0 or step==steps-1:
                monthly.append(dict(dia=(step+1)*turnos.HOURS//24,
                    MB=round(c.execute('PRAGMA page_count').fetchone()[0]*c.execute('PRAGMA page_size').fetchone()[0]/1e6,3),
                    **{table:c.execute('SELECT count(*) FROM '+table).fetchone()[0]
                       for table in ('news_pages','aggregate_pages','source_state','channel_pending')}))
        waits = [network.first.get(url,steps)-step for url,step in network.articles.items() if step<steps-1]
        delayed = sum(network.success.get(url,steps)>step+1
                      for url,step in network.articles.items() if step<steps-1)
        for via,url,productive in c.execute('SELECT via,url,productive FROM source_state'):
            if via=='convocatorias' and not productive:continue
            if url not in last:continue
            age = (steps-1-last[url])*turnos.HOURS
            if age>turnos.GOALS[via]:missed[via] += 1
        active = c.execute("SELECT count(*) FROM events WHERE status='active'").fetchone()[0]
        channel_counts = [network.reads[r[0]] for r in c.execute('SELECT url FROM organization_channels')]
        sim.require(len(channel_counts)==600 and min(channel_counts)>0,'canal sin turno')
        sim.require(max(waits)<=1,'artículos pendientes',max(waits))
        sim.require(active>0,'sin convocatorias')
        sim.require(c.execute("SELECT count(*) FROM source_state WHERE via='asociaciones'").fetchone()[0]==300,
                    'directorio sin leer')
        for via,expected in [('canales',600),('agenda',89),('noticias',89),('portadas',89)]:
            sim.require(c.execute('SELECT count(*) FROM source_state WHERE via=?',(via,)).fetchone()[0]==expected,
                        'sin leer',via)
        if days>=90:
            sim.require(not missed,'plazos incumplidos',missed,gaps)
            sim.require(monthly[-1]['MB']<1.2*monthly[-2]['MB'],'crecimiento',monthly)
        db.check(c)
        return dict(ciclos=steps,universidades=len(universities),canales=len(channel_counts),
                    directorios=300,lecturasMinimasCanal=min(channel_counts),fallos=network.errors,
                    lecturas=counts,intervaloMaxHoras=gaps,fueraDePlazo=missed,
                    articulos=len(waits),esperaMaxCiclos=max(waits),reintentosArticulos=delayed,
                    publicadas=active,meses=monthly,
                    segundos=round(time.monotonic()-start,2))
