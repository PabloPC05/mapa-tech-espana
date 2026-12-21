"""Extrae recursos de marca como imágenes aisladas, nunca como HTML ejecutable."""
import base64, json, re, math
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
        if tag=='link' and 'icon' in (a.get('rel') or '').split():
            self.favicon = a.get('href')

def image(raw):
    if b'<svg' in raw[:1500]:mime='svg+xml'
    elif raw.startswith(b'\x89PNG'):mime='png'
    elif raw.startswith(b'\xff\xd8'):mime='jpeg'
    elif raw[8:12]==b'WEBP':mime='webp'
    else:raise ValueError('Formato')
    return 'data:image/'+mime+';base64,'+base64.b64encode(raw).decode()

def choose(event,html,url):
    name=norm(event['name'])
    if not own_brand(url,event):return {}
    parser=Logos(html)
    candidates=[]
    for i,(src,alt) in enumerate(parser.images[:50]):
        filename=unquote(src.split('/')[-1]).lower()
        token=norm(filename+' '+alt)
        if UNRELATED.search(filename):continue
        if not filename or re.search('photo|speaker|portrait|sponsor|linkedin|facebook|2026|partner|twitter|instagram|logo-aitechconf|x_logo',filename):continue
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
            return dict(logo=image(raw),asset=ref,dark=bool(re.search('white|light',ref.lower())))
        except Exception:continue
    return {}

def locate(event,html):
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

def update(local=None):
    def read(name):return json.loads((ROOT/name).read_text().split('=',1)[1].strip().rstrip(';'))
    palettes=read('paletas.js')
    old=read('marcas.js') if (ROOT/'marcas.js').exists() else {}
    def process(e):
        id=e['id']
        p=palettes.get(id)
        existing = old.get(id, {})
        url = p['source'] if p else e['url']
        if not own_brand(url,e) or UNRELATED.search(existing.get('asset','')):
            existing={k:v for k,v in existing.items() if k not in ('asset','logo','dark','attempted')}
            if not own_brand(url,e):return existing
        if not p and e['type'] != 'Hackathons':
            return existing
        check = p['checked'] if p else date.today().isoformat()
        if host(url) in IDENTITY_ICONS:
            icon=urljoin(url,'/favicon.svg')
            if existing.get('asset')==icon and existing.get('checked')==check:return existing
            try:
                raw,target=fetch(icon,True)
                if host(target)==host(url) and len(raw)<100000 and b'<svg' in raw[:1500]:
                    return dict(existing, source=url, checked=check, attempted=True, logo=image(raw),asset=target,dark=False)
            except Exception as exc:
                print(id,'icono no disponible',type(exc).__name__)
        if e.get('art') and existing:return existing
        if existing.get('checked') == check and existing.get('source') == url and (existing.get('logo') or existing.get('attempted')):
            return existing
        try:
            html=(local/id).read_text() if local and (local/id).exists() else fetch(url)[0]
            return dict(existing, source=url, checked=check, attempted=True, **locate(e,html), **choose(e,html,url))
        except Exception as exc:
            print(id,type(exc).__name__)
            return existing
    rows=read('agenda.js')['events']
    with ThreadPoolExecutor(5) as pool:
        result={e['id']:item for e,item in zip(rows,pool.map(process,rows)) if item}
    tmp=ROOT/'marcas.tmp'
    tmp.write_text('const brands='+json.dumps(result,ensure_ascii=False)+';\n')
    tmp.replace(ROOT/'marcas.js')
    print(sum('logo' in m for m in result.values()),'logos y',sum('point' in m for m in result.values()),'sedes ubicadas')
if __name__=='__main__':update()
