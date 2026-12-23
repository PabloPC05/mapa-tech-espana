"""Reintentos selectivos de índices. Las URL proceden del directorio vigente, nunca de los errores."""
from datetime import datetime, timedelta
import red_nacional

TRANSIENT={'dns','timeout','conexion','transporte','HTTP 500','HTTP 502','HTTP 503','HTTP 504'}


def indexes(c,config):
    configured={s['url'] for s in config.get('watch',()) if s.get('adapter')=='symposium'}
    return configured | {u for u,_ in red_nacional.network(c,config)}


def failures(c,urls):
    return [(u,datetime.fromisoformat(t),n) for u,t,n,err in c.execute("""
        SELECT url,last_attempt,failures,error FROM monitor_failures
        WHERE kind='symposium' ORDER BY last_attempt,url""")
        if u in urls and err.split(' · ')[0] in TRANSIENT]


def due(c,config,stamp,limit=4):
    # Incluso cuando se pierde la red en mitad del barrido, conservar el presupuesto por sondeo.
    return [u for u,t,n in failures(c,indexes(c,config))
            if stamp>=t+timedelta(minutes=min(360,15*2**min(5,n-1)))][:limit]


def run(c,config,urls):
    import student
    selected=[s for s in config['watch'] if s.get('adapter')=='symposium' and s['url'] in urls]
    if selected:student.each(c,selected,student.watch)
    learned=set(urls)-{s['url'] for s in selected}
    if learned:red_nacional.scan(c,config,only=learned)


def finish(c,config,stamp,warnings):
    # Mantener el último barrido completo aunque se hayan podido publicar otras fuentes.
    urls=indexes(c,config)
    count=len(failures(c,urls))
    if count and count*2>=len(urls):
        c.execute("INSERT OR REPLACE INTO jobs VALUES('student_incomplete',?)",(stamp,))
        if warnings is not None:
            warnings.append(f'Barrido parcial. Falló la conexión a {count} de {len(urls)} agendas. Reintento por lotes.')
        return
    c.execute("DELETE FROM jobs WHERE name='student_incomplete'")
    c.execute("INSERT OR REPLACE INTO jobs VALUES('student_full',?)",(stamp,))
