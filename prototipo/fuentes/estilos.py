"""Descubrimiento de paletas en sitios de eventos, sin navegador ni JS remoto."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter, defaultdict
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from publicacion import atomic, manifest
import colorsys, hashlib, ipaddress, json, re, socket, subprocess, threading, time, unicodedata
import turnos

ROOT = Path(__file__).resolve().parent.parent
AGENT = 'OSIXAgendaPreview'
locks = defaultdict(threading.Lock)
policies = {}
policy_locks = defaultdict(threading.Lock)
last = defaultdict(float)
cache = {}
etags = {}
HTTP_CACHE = ROOT.parent / 'datos' / 'http-cache'
ETAG = re.compile(rb'(?:W/)?"[!#-~]{0,250}"')

MODIFIED = re.compile(rb'[A-Z][a-z]{2}, [0-9]{2} [A-Z][a-z]{2} [0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2} GMT')

def host(url):
    u = urlsplit(url)
    domain = u.hostname or ''
    if u.scheme != 'https' or u.netloc.lower() != domain or not re.fullmatch(r'[a-z0-9.-]+',domain):
        raise ValueError('URL descartada')
    return domain

def _cached(path):
    """El validador y los bytes son una unidad, incluso entre procesos."""
    try:
        tag, ttl, digest, body = path.read_bytes().split(b'\n', 3)
        if ((ETAG.fullmatch(tag) or MODIFIED.fullmatch(tag)) and ttl.isdigit() and int(ttl) <= 30
                and digest == hashlib.sha256(body).hexdigest().encode()):
            return tag, int(ttl), body
    except (OSError, ValueError):
        pass
    return b'', 0, None


def _store(path, tag, ttl, body):
    try:
        if tag:
            digest = hashlib.sha256(body).hexdigest().encode()
            atomic(path, b'\n'.join((tag, str(ttl).encode(), digest, body)))
        else:
            path.unlink(missing_ok=True)
    except OSError:
        pass  # El rastreo sigue si el disco está lleno o es de solo lectura.


def prune_cache(max_bytes=256*1024*1024):
    """Conservar las copias recientes hasta agotar la cuota. Ignorar escrituras en curso."""
    cutoff = time.time() - 14*86400
    files = []
    try:
        for path in HTTP_CACHE.iterdir():
            if not re.fullmatch('[a-f0-9]{64}', path.name) or path.is_symlink():
                continue
            try:
                info = path.stat()
            except OSError:
                continue
            files.append((info.st_mtime_ns, path, info))
    except OSError:
        return 0
    used = removed = 0
    for _, path, info in sorted(files, reverse=True):
        used += info.st_size
        if info.st_mtime >= cutoff and used <= max_bytes:
            continue
        try:
            if path.stat() == info:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def request(url,binary=False,*,clean=False,robots=False,volatile=False):
    # policy y fetch mantienen el cerrojo del dominio durante la revalidación.
    domain = host(url)
    turnos.check()
    ip = socket.gethostbyname(domain)
    if not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast:
        raise ValueError('Destino no público')
    path = HTTP_CACHE / hashlib.sha256(url.encode()).hexdigest()
    tag, old_ttl, body = (b'', 0, None) if clean or volatile else _cached(path)
    condition = 'If-Modified-Since: ' if MODIFIED.fullmatch(tag) else 'If-None-Match: '
    headers = ['-H', condition + tag.decode('ascii')] if tag else []
    args = ['curl','-q','-gs','--compressed','--noproxy','*','--proto','=https','--max-time','9',
        '--max-filesize','2500000','--resolve',f'{domain}:443:{ip}','-A',AGENT+'/1.0 (+https://osix.tech/; mailto:action@osix.tech)',
        *headers,'-w','\n%{http_code}\n%{redirect_url}\n%header{etag}\t%header{last-modified}\n%header{cache-control}\n%header{vary}',
        '--',url]
    # Un segundo intento con la misma IP y el mismo validador. Nunca seguir saltos con curl.
    rules = policies.get(domain, (0, None))[1]
    pause = (rules.crawl_delay(AGENT) or 0) if rules else 0
    retry = not robots and urlsplit(url).path != '/robots.txt'
    for attempt in range(2):
        delay = max(attempt, last[domain]+max(0.65,pause)-time.monotonic(), 0)
        turnos.check(delay)
        time.sleep(delay)
        turnos.check()
        last[domain] = time.monotonic()
        try:
            raw = subprocess.check_output(args,timeout=12)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
            if attempt or not retry or getattr(exc,'returncode',28) not in (7,16,18,28,52,55,56,92):
                raise
            continue
        text,status,redirect,etag,control,vary=raw.rsplit(b'\n',5)
        etag,_,modified = etag.partition(b'\t')
        if len(text)>2500000:raise ValueError('Respuesta demasiado grande')
        if not retry or not 500 <= int(status) < 600:break
    etags.pop(url,None)
    ttl = old_ttl if status == b'304' else 30
    if status == b'304':
        if volatile:raise ValueError('HTTP 304 sin copia válida')
        mismatch = (etag and etag.removeprefix(b'W/') != tag.removeprefix(b'W/')) if ETAG.fullmatch(tag) else (
            modified and modified != tag)
        if body is None or mismatch:
            _store(path, b'', 0, None)
            cache.pop(url, None)
            if not clean:
                return request(url, binary, clean=True, robots=robots)
            raise ValueError('HTTP 304 sin copia válida')
        text, status, etag = body, b'200', etag or tag
    if status == b'200' and not volatile:
        control = control.lower()
        reusable = b'no-store' not in control and b'*' not in vary
        if b'no-cache' in control:
            ttl = 0
        elif age := re.search(rb'(?:^|,)\s*max-age\s*=\s*"?(\d{1,12})', control):
            ttl = min(30, int(age[1]))
        validator = b''
        if reusable:
            if ETAG.fullmatch(etag) or MODIFIED.fullmatch(etag):validator = etag
            elif MODIFIED.fullmatch(modified):validator = modified
        if ETAG.fullmatch(validator):
            etags[url] = validator.decode('ascii')
        if (validator or tag) and (validator != tag or text != body or ttl != old_ttl):
            _store(path, validator, ttl, text)
        if reusable and ttl:
            cache[url] = (time.monotonic()+ttl, text)
    if not binary:text=text.decode('utf-8','replace')
    redirect=redirect.decode('utf-8','replace')
    return text,int(status),redirect

def policy(domain,*,allow=None):
    # No mantener el candado de red de un host al seguir un salto a otro.
    with policy_locks[domain]:
        expires, rules = policies.get(domain, (0, None))
        if expires > time.monotonic():
            if rules is None:
                raise ValueError('robots sin confirmar')
            return rules
        target = 'https://'+domain+'/robots.txt'
        try:
            for _ in range(6):
                if allow and not allow(target):raise ValueError("Destino restringido")
                destination = host(target)
                with locks[destination]:
                    text, code, redirect = request(target,robots=True)
                if code in (301,302,303,307,308) and redirect:
                    target = urljoin(target, redirect)
                    continue
                # RFC 9309 §2.3.1.3 solo para robots.txt. Respetar límites 429.
                if code != 200 and not (400 <= code < 500 and code != 429):
                    raise ValueError('robots sin confirmar')
                rules = RobotFileParser()
                rules.parse(text.splitlines() if code == 200 else [])
                policies[domain] = (time.monotonic()+3600, rules)
                return rules
            raise ValueError('Demasiadas redirecciones en robots')
        except Exception:
            policies[domain] = (time.monotonic()+900, None)
            raise

def fetch(url,binary=False,*,volatile=False,allow=None,max_pause=10):
    for _ in range(5):
        if allow and not allow(url):raise ValueError("Destino restringido")
        domain=host(url)
        rules=policy(domain,allow=allow) if allow else policy(domain)
        with locks[domain]:
            if not rules.can_fetch(AGENT,url):raise ValueError('robots')
            expires, body = cache.get(url, (0, None))
            if not volatile and expires > time.monotonic():
                return (body if binary else body.decode('utf-8','replace')), url
            cache.pop(url, None)
            pause=rules.crawl_delay(AGENT) or 0
            if pause>max_pause:raise ValueError('espera larga')
            text,code,redirect=request(url,binary,volatile=volatile)
            if code==200:
                return text,url
            if not (300<=code<400 and redirect):raise ValueError('HTTP '+str(code))
            url=urljoin(url,redirect)
    raise ValueError('Redirecciones')

class Page(HTMLParser):
    def __init__(self,text):
        super().__init__()
        self.link=self.refresh=''
        self.theme=[]
        self.styles=[]
        self.css=[]
        self.tag=''
        self.words=[]
        self.feed(text)
    def handle_starttag(self,tag,attrs):
        self.tag=tag
        a={k:v or '' for k,v in attrs}
        if tag=='a':self.anchor=a.get('href','')
        if tag=='iframe' and 'event' in a.get('title','').lower():
            self.link=a.get('src','')
        if tag=='meta':
            if a.get('name') in ('theme-color','msapplication-TileColor'):
                self.theme.append(a.get('content',''))
            if a.get('property')=='og:title':self.words.append(a.get('content',''))
            if a.get('http-equiv','').lower()=='refresh':
                self.refresh=re.split('url=',a.get('content',''),flags=re.I)[-1].strip(" '\"")
        if tag=='link' and 'stylesheet' in a.get('rel',''):
            self.styles.append(a.get('href',''))
        if a.get('style'):self.css.append(a['style'])
    def handle_endtag(self,tag):
        self.tag=''
    def handle_data(self,data):
        if self.tag=='a' and data.strip()=='Visit' and not self.link:
            self.link=self.anchor
        if self.tag=='style':self.css.append(data)
        elif self.tag not in ('script','noscript'):self.words.append(data)

def colors(text):
    for match in re.finditer(r'#([0-9a-f]{6}|[0-9a-f]{3})(?![0-9a-f])',text.lower()):
        raw=match.group(1)
        if len(raw)==3:raw=''.join(v*2 for v in raw)
        rgb=[int(raw[i:i+2],16)/255 for i in (0,2,4)]
        h,s,v=colorsys.rgb_to_hsv(*rgb)
        if s>.38 and v>.38:yield '#'+raw

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if c.isalnum())

def theme(event):
    ref=event.get('watchUrl') or event['url']
    try:
        if 'eventbrite.' in host(ref):return None
        target=Page(fetch(ref)[0]).link if host(ref)=='dev.events' else ref
        page,url=fetch(target)
        parsed=Page(page)
        if parsed.refresh:
            nxt=urljoin(url,parsed.refresh)
            if host(nxt)==host(url):
                page,url=fetch(nxt)
                parsed=Page(page)
        words=norm(' '.join(parsed.words))
        tokens=[norm(w) for w in re.findall(r'\w+',event['name']) if len(w)>=4 and not w.isdigit() and w.lower() not in ('europe','conference','summit','global','barcelona','madrid','spain','international')]
        if not any(t in words for t in tokens or [norm(event['name'].split()[0])]):
            raise ValueError('Identidad sin confirmar')
        text=' '.join(parsed.css)
        used=[]
        for href in parsed.styles[:6]:
            path=urljoin(url,href)
            if len(used)>=2:break
            if urlsplit(path).netloc!=urlsplit(url).netloc or re.search('bootstrap|fontawesome|normalize|icons',path,re.I):continue
            try:
                css,final=fetch(path)
                text+=' '+css
                used.append(final)
            except Exception:continue
        weights=Counter(colors(text))
        for color in colors(' '.join(parsed.theme)):weights[color]+=200
        for color in colors(' '.join(re.findall(r'--[\w-]*(?:primary|brand|accent|main)[\w-]*\s*:[^;}]{1,60}',text,re.I))):weights[color]+=40
        # Colores de enlaces genéricos y valores por defecto de frameworks.
        for default in ('#007bff','#0000ff','#0d6efd','#3788d8'):
            weights.pop(default,None)
        if not weights:raise ValueError('Sin color identificable')
        layout=['orbit','grid','waves'][hashlib.sha256(event['id'].encode()).digest()[0]%3]
        return dict(accent=weights.most_common(1)[0][0],layout=layout,source=url,styles=used,checked=str(date.today()))
    except Exception as exc:
        print('Neutro:',event['name'],type(exc).__name__,str(exc)[:55] if isinstance(exc,ValueError) else '',flush=True)
        return None

def update(events=None,*,write=True):
    if events is None:events=json.loads((ROOT/'agenda.json').read_text())['events']
    output=ROOT/'paletas.json'
    old=json.loads(output.read_text()) if output.exists() else {}
    result={}
    pending=[]
    for event in events:
        item=old.get(event['id'])
        if item and item.get('accent') not in ('#007bff','#0000ff','#0d6efd','#3788d8') and (date.today()-date.fromisoformat(item['checked'])).days<7:
            result[event['id']]=item
        else:pending.append(event)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for event,item in zip(pending,pool.map(theme,pending)):
            if item:result[event['id']]=item
            elif event['id'] in old:
                result[event['id']]=old[event['id']]
    if write:atomic(output,json.dumps(result,ensure_ascii=False).encode())
    print(len(result),'paletas de',len(events),'eventos')
    return result

if __name__=='__main__':
    update()
    manifest()
