"""Contrastar la agenda publicada con un rastreo aislado sin eventos editoriales."""
from collections import Counter
import argparse,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]


def identity(event):
    # Una sesión en otra ciudad o en otra fecha no recupera la misma ficha.
    from convocatorias import identity as source_identity
    return (source_identity(event['url']),event.get('city'),event.get('start'),event.get('end') or event.get('start'))


def compare(baseline,trial,seeds):
    manual=[e for e in baseline if e['id'] in seeds]
    auto=[e for e in baseline if e['id'] not in seeds]
    observed=Counter(identity(e) for e in trial)
    expected=Counter(identity(e) for e in auto)
    remaining=observed-expected
    restored,missing=[],[]
    for event in manual:
        key=identity(event)
        if remaining[key]>0:
            remaining[key]-=1
            restored.append(event['name'])
        else:
            missing.append(event['name'])
    return dict(publicados=len(baseline),editoriales=len(manual),descubiertos=len(auto),
                sin_semillas=len(trial),coincidencias_automaticas=sum((observed & expected).values()),
                editoriales_recuperados=sorted(restored),
                pendientes_de_recuperar=sorted(missing),
                dominios_sin_semillas=len({urlsplit(e['url']).hostname for e in trial}),
                por_categoria=dict(Counter(e['type'] for e in trial).most_common()))


def measure(sample):
    def events(root):
        return json.loads((root/'agenda.json').read_bytes())['events']
    def seeds(root):
        return {r['id'] for r in json.loads((root/'fuentes/student.json').read_bytes())['events']}
    if seeds(sample):raise ValueError('La muestra aún contiene semillas de eventos')
    report=compare(events(ROOT),events(sample),seeds(ROOT))
    stats=json.loads((sample/'fuentes/informe.json').read_bytes())
    if stats.get('eventos_manuales')!=0 or stats.get('eventos_descubiertos')!=report['sin_semillas']:
        raise ValueError('El informe y la publicación no coinciden')
    report['urls_monitorizadas']=sum(r.get('vigente',True) for r in stats['monitorizacion'])
    report['fuentes_con_error']=stats['calidad']['fuentes_con_error']
    return report


def contrast(previous,events):
    """Comparar contra todo el historial suministrado, también las etiquetas anteriores."""
    from charlas import AI,domain
    from estilos import norm
    known={identity(e):e for e in previous}
    ids={e['id']:e for e in previous}
    titles={norm(e['name']) for e in previous}
    stats=Counter()
    channels={}
    detail=[]
    changes=[]
    for event in sorted(events,key=lambda e:(e.get('start') or '9999',e['id'])):
        key=identity(event)
        title=norm(event['name'])
        prior=ids.get(event['id']) or known.get(key)
        if prior and norm(prior['name'])!=title:kind='titulo_modificado'
        elif prior and event['type']!=prior['type']:kind='reclasificada'
        elif prior and identity(prior)!=key:kind='datos_modificados'
        elif prior:kind='redescubierta'
        elif title in titles:kind='repeticion'
        else:kind='nueva'
        titles.add(title)
        stats[kind]+=1
        row=dict(titulo=event['name'],ciudad=event.get('city'),fecha=event.get('start'),
                 tipo=event['type'],fuente=event['url'],ia=bool(AI.search(event['name'])),resultado=kind)
        if kind!='redescubierta':changes.append(row)
        if event['type']!='Charlas':continue
        detail.append(row)
        channel=domain(event['url'])
        channels.setdefault(channel,Counter())[kind]+=1
    return dict(eventos=dict(stats),cambios=changes,sesiones_charlas=len(detail),
                titulos_charlas=len({norm(e['titulo'])for e in detail}),
                titulos_ia=len({norm(e['titulo'])for e in detail if e['ia']}),
                ciudades=sorted({e['ciudad'] for e in detail if e['ciudad']}),
                por_dominio=channels,charlas=detail)


def run(cycles=1):
    # Aislar tanto la salida como la caché, la BD, los envíos y las API opcionales.
    with tempfile.TemporaryDirectory(prefix='osix-control-') as tmp:
        folder=Path(tmp)/'prototipo'
        shutil.copytree(ROOT,folder,ignore=shutil.ignore_patterns('versiones','informe.json','__pycache__','.env*'))
        path=folder/'fuentes/student.json'
        config=json.loads(path.read_bytes())
        config['events']=[]
        config['startups']=[]
        path.write_text(json.dumps(config))
        (Path(tmp)/'datos').mkdir(mode=0o700)
        env={k:v for k,v in os.environ.items() if not k.startswith('OSIX_')}
        results=[]
        initial=json.loads((ROOT/'agenda.json').read_bytes())['events']
        previous=list(initial)
        for turn in range(cycles):
            subprocess.run([sys.executable,'fuentes/actualizar.py','--full'],cwd=folder,
                           env=env,stdout=sys.stderr,check=True)
            data=measure(folder)
            events=json.loads((folder/'agenda.json').read_bytes())['events']
            report=json.loads((folder/'fuentes/informe.json').read_bytes())
            stats=report['calidad']['charlas']
            if stats['ultimo_ciclo']['eventos'].get('manual'):raise ValueError('Altas manuales inesperadas')
            data.update(ciclo=turn+1,frente_al_catalogo=contrast(initial,events),
                        frente_a_lo_ya_observado=contrast(previous,events),rastreo=stats)
            previous.extend(events)
            results.append(data)
        return results[0] if cycles==1 else results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--sin-semillas',action='store_true',help='Ejecutar un rastreo completo en un directorio temporal')
    mode.add_argument('--comparar',type=Path,help='Ruta de una copia de prototipo ya rastreada sin semillas')
    parser.add_argument('--ciclos',type=int,choices=(1,2),default=1,
                        help='Reutilizar la misma SQLite aislada en una segunda lectura')
    args=parser.parse_args()
    if args.comparar and args.ciclos!=1:parser.error('--ciclos requiere --sin-semillas')
    print(json.dumps(measure(args.comparar) if args.comparar else run(args.ciclos),ensure_ascii=False,indent=2))
