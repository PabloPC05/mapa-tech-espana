"""Contrastar la agenda publicada con un rastreo aislado sin eventos editoriales."""
from collections import Counter
import argparse,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]


def identity(event):
    # Una sesión en otra ciudad o en otra fecha no recupera la misma ficha.
    from convocatorias import identity as source_identity
    return (source_identity(event['url']),event.get('city'),event.get('start'),event.get('end'))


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


def run():
    # Aislar tanto la salida como la caché, la BD, los envíos y las API opcionales.
    with tempfile.TemporaryDirectory(prefix='osix-control-') as tmp:
        folder=Path(tmp)/'prototipo'
        shutil.copytree(ROOT,folder,ignore=shutil.ignore_patterns('versiones','informe.json','__pycache__','.env*'))
        path=folder/'fuentes/student.json'
        config=json.loads(path.read_bytes())
        config['events']=[]
        path.write_text(json.dumps(config))
        (Path(tmp)/'datos').mkdir(mode=0o700)
        env={k:v for k,v in os.environ.items() if not k.startswith('OSIX_')}
        subprocess.run([sys.executable,'fuentes/actualizar.py','--full'],cwd=folder,
                       env=env,stdout=sys.stderr,check=True)
        return measure(folder)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--sin-semillas',action='store_true',help='Ejecutar un rastreo completo en un directorio temporal')
    mode.add_argument('--comparar',type=Path,help='Ruta de una copia de prototipo ya rastreada sin semillas')
    args=parser.parse_args()
    print(json.dumps(measure(args.comparar) if args.comparar else run(),ensure_ascii=False,indent=2))
