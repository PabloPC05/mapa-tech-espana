"""Extrae recursos de marca como imágenes aisladas, nunca como HTML ejecutable."""
import hashlib, io, json, re, math, shutil, subprocess
from publicacion import atomic, manifest
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, unquote
from estilos import ROOT, norm, fetch, host, ThreadPoolExecutor
from descubrir import events, public_url

# Isotipos propios comprobados en las webs de los hackathones.
IDENTITY_ICONS = {'vixia.osix.tech', 'www.barcelonahackathon.com', 'humanai.solstic.io'}
PLATFORMS = {'urjc.es', 'luma.com', 'lu.ma', 'eventbrite.es', 'eventbrite.com', 'meetup.com', 'dev.events'}
UNRELATED = re.compile(r'logo[-_](?:ajbcn|urjc)|kccnc-eu-27-social-snackable|login|placeholder',re.I)

def own_brand(url,event):
    domain=host(url).removeprefix('www.')
    return not any(domain==p or domain.endswith('.'+p) for p in PLATFORMS) and not (
        domain in ('barcelona.cat','vividglobalsummits.com') and not norm(event['name']).startswith(norm(domain.split('.')[0])))

class Logos(HTMLParser):
    def __init__(self,source):
        super().__init__()
        self.images=[]
        self.metadata={}
        self.favicon=None
        self.feed(source)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='img' and a.get('src'):
            self.images.append((a['src'],a.get('alt') or ''))
        if tag=='meta' and a.get('property') in ('og:title','og:image') and a.get('content'):
            self.metadata[a['property']] = a['content']
        if tag=='link' and ('apple-touch-icon' in (a.get('rel') or '').split() or ('icon' in (a.get('rel') or '').split() and not self.favicon)):
            self.favicon = a.get('href')

def image(raw, event_id):
    """Descarta metadatos y contenido activo. Nunca sirve un SVG remoto en bruto."""
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',event_id):
        raise ValueError('Id de evento')
    if b'<svg' in raw[:1500]:
        if shutil.which('rsvg-convert'):
            # Desde stdin, sin URI base ni acceso a recursos externos.
            raw=subprocess.run(['rsvg-convert','-a','-w','512','-h','512'],
                               input=raw,capture_output=True,check=True,timeout=8).stdout
        else:
            from cairosvg import svg2png
            raw=svg2png(bytestring=raw,output_width=512,unsafe=False)
    if not (raw.startswith((b'\x89PNG',b'\xff\xd8')) or raw[8:12]==b'WEBP'):
        raise ValueError('Formato')
    try:
        from PIL import Image
    except ImportError:
        # Alternativa local si no hay Pillow.
        data=subprocess.run(['cwebp','-quiet','-size','35000','-o','-','--','-'],
                            input=raw,capture_output=True,check=True,timeout=8).stdout
    else:
        with Image.open(io.BytesIO(raw)) as im:
            if im.width*im.height>20000000:
                raise ValueError('Imagen demasiado grande')
            im=im.convert('RGBA')
            for size in (512,384,256,160,96):
                im.thumbnail((size,size),Image.Resampling.LANCZOS)
                out=io.BytesIO()
                im.save(out,format='WEBP',quality=88)
                data=out.getvalue()
                if len(data)<=48000:break
    if len(data)>48000 or data[8:12]!=b'WEBP':
        raise ValueError('Imagen sin optimizar')
    digest=hashlib.sha256(data).hexdigest()[:16]
    path=f'marcas/{event_id}-{digest}.webp'
    atomic(ROOT/path,data)
    return path

def choose(event,html,url):
    name=norm(event['name'])
    if not own_brand(url,event):return {}
    edition = str(event.get('start') or date.today())[:4]
    parser=Logos(html)
    candidates=[]
    for i,(src,alt) in enumerate(parser.images[:50]):
        filename=unquote(src.split('/')[-1]).lower()
        token=norm(filename+' '+alt)
        if UNRELATED.search(filename):continue
        if any(year != edition for year in re.findall(r'(?<!\d)20\d{2}(?!\d)',filename)):continue
        if not filename or re.search(r'photo|speaker|portrait|sponsor|linkedin|facebook|partner|twitter|instagram|logo-aitechconf|x_logo',filename):continue
        matched=name[:8] in token or (name.startswith('cloudnativeai') and 'cloudnativeai' in token)
        if 'linuxfoundation.org' in url and 'kccnc' in filename and not name.startswith(('kubecon','maintainer')):continue
        if 'linuxfoundation.org' in url and not matched and not (name.startswith('kubecon') and 'kccnc' in token):continue
        if not matched and ('logo' not in filename or i>3):continue
        if not re.search(r'\.(svg|png|webp|jpe?g)(\?|$)',filename):continue
        if not re.search('logo|color|horizontal',filename) and 'logo' not in alt.lower():continue
        candidates.append((i-60*matched-20*('logo' in filename)+10*('white' in filename),urljoin(url,src)))
    og_title = norm(parser.metadata.get('og:title', ''))
    domain = norm(host(url).removeprefix('www.').split('.')[0])
    if len(domain) >= 6 and domain in name and (icon := public_url(parser.favicon, url)):
        # Un logo que coincide con el nombre prima sobre el icono del navegador.
        candidates.append((15, icon))
    if (len(name) >= 6 and name[:min(10, len(name))] in og_title
            and (art := public_url(parser.metadata.get('og:image'), url))
            and not re.search(r'default|placeholder|generic', art, re.I)):
        candidates.append((100, art))
    for _,src in sorted(candidates)[:4]:
        if UNRELATED.search(src):continue
        try:
            raw,ref=fetch(src,True)
            if len(raw)>500000:continue
            return dict(logo=image(raw,event['id']),asset=ref,dark=bool(re.search('white|light',ref.lower())))
        except Exception:continue
    return {}

def locate(event,html):
    if not event.get('city'):return {}
    for text in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>',html,re.S|re.I):
        try:items=list(events(json.loads(text)))
        except Exception:continue
        for item in items:
            name=norm(item.get('name',''))
            if not name or norm(event['name'])[:12] not in name:continue
            loc=item.get('location')
            for place in loc if isinstance(loc,list) else [loc]:
                if not isinstance(place,dict):continue
                address=place.get('address',{})
                if not isinstance(address,dict) or norm(address.get('addressLocality',''))!=norm(event['city']):continue
                title=place.get('name','')
                if not title or norm(title)==norm(event['city']):continue
                if 'Fira Gran Via' in title and event['city']=='Barcelona':
                    return dict(venue=title,point=[2.1327,41.35508],geo='https://mapcarta.com/25260138')
                if name.startswith('hackudc') and 'Informática' in title:
                    return dict(venue='Facultad de Informática · Campus de Elviña',point=[-8.41094,43.33287],geo='https://www.openstreetmap.org/way/17539083')
                try:
                    geo=place['geo']
                    x,y=float(geo['longitude']),float(geo['latitude'])
                    if math.dist((x,y),event['coords'])<.35:return dict(venue=title,point=[x,y])
                except (KeyError,ValueError,TypeError):pass
                return dict(venue=title)
    return {}

def update(local=None,*,rows=None,palettes=None,write=True):
    def read(name):return json.loads((ROOT/name).read_text())
    if palettes is None:palettes=read('paletas.json')
    old=read('marcas.json') if (ROOT/'marcas.json').exists() else {}
    def process(e):
        id=e['id']
        p=palettes.get(id)
        existing = old.get(id, {})
        url = p['source'] if p else e.get('watchUrl') or e['url']
        if not own_brand(url,e) or UNRELATED.search(existing.get('asset','')):
            existing={k:v for k,v in existing.items() if k not in ('asset','logo','dark','attempted')}
            if not own_brand(url,e):return existing
        if not p and e['type'] != 'Hackathons':
            return existing
        today = date.today()
        check = today.isoformat()
        try:
            fresh = 0 <= (today-date.fromisoformat(existing.get('checked',''))).days < 7
        except (ValueError,TypeError):
            fresh = False
        logo = existing.get('logo')
        if fresh and existing.get('source') == url and (logo or existing.get('attempted')):
            if not logo or (ROOT/logo).is_file():
                return existing
        if host(url) in IDENTITY_ICONS:
            icon=urljoin(url,'/favicon.svg')
            try:
                raw,target=fetch(icon,True)
                if host(target)==host(url) and len(raw)<100000 and b'<svg' in raw[:1500]:
                    return dict(existing, source=url, checked=check, attempted=True, logo=image(raw,id),asset=target,dark=False)
            except Exception as exc:
                print(id,'icono no disponible',type(exc).__name__)
        try:
            html=(local/id).read_text() if local and (local/id).exists() else fetch(url)[0]
            return dict(existing, source=url, checked=check, attempted=True, **locate(e,html), **choose(e,html,url))
        except Exception as exc:
            print(id,type(exc).__name__)
            return existing
    if rows is None:rows=read('agenda.json')['events']
    with ThreadPoolExecutor(5) as pool:
        result={e['id']:item for e,item in zip(rows,pool.map(process,rows)) if item}
    if write:atomic(ROOT/'marcas.json',json.dumps(result,ensure_ascii=False).encode())
    print(sum('logo' in m for m in result.values()),'logos y',sum('point' in m for m in result.values()),'sedes ubicadas')
    return result

def prune():
    """Retira solo WebP generados sin referencias tras una publicación completa."""
    folder = ROOT/'marcas'
    if folder.is_symlink() or not folder.is_dir():
        return 0
    files = json.loads((ROOT/'manifest.json').read_text())['files']
    refs = set()

    def remember(data):
        refs.update(re.findall(rb'marcas/([a-zA-Z0-9_-]+[.]webp)', data))

    for name in ('marcas.json','agenda.json','paletas.json'):
        data = (ROOT/name).read_bytes()
        if hashlib.sha256(data).hexdigest() != files[name]['sha256']:
            return 0
        remember(data)
    for path in ROOT.iterdir():
        if path.suffix in ('.js','.css','.html') and not path.is_symlink() and path.is_file():
            remember(path.read_bytes())
    count = 0
    for path in folder.glob('*.webp'):
        match = re.fullmatch(r'([a-zA-Z0-9_-]+)-([a-f0-9]{16})[.]webp', path.name)
        if not match or match[1] == 'asturias' or path.name.encode() in refs:
            continue
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 48000:
            continue
        data = path.read_bytes()
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP' and hashlib.sha256(data).hexdigest()[:16] == match[2]:
            path.unlink()
            count += 1
    return count


if __name__=='__main__':
    update()
    manifest()
    prune()
