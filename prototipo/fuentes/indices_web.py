"""Índices anunciados por sitios acreditados. Los slugs son pistas, nunca evidencia del acto."""
import gzip,re,time
from io import BytesIO
from itertools import zip_longest
from urllib.parse import urlsplit,unquote
from defusedxml import ElementTree
import descubrir,charlas,estilos,campus_sources as campus

SOCIAL={'open.spotify.com','flickr.com','soundcloud.com','sites.google.com','gdg.community.dev',
        'forms.gle','docs.google.com','linktr.ee','notion.site','sites.google.es'}
SKIP=re.compile(r'(?:^|[-_/])(?:attachment|author|category|tag|image|news-comments|product|taxonomy|post_tag|wp-content|wp-admin)(?:[._/-]|$)',re.I)
HINT=re.compile(r'\b(?:charlas?|conferencias?|xerrades?|seminari[os]?s?|jornadas?|talleres?|meetup|congresos?|hackath\w*|workshops?|ctf|ponencias?|formaci[oó]n)\b',re.I)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS site_indexes(
        channel TEXT REFERENCES organization_channels(id) ON DELETE CASCADE,
        url TEXT,source TEXT,depth INTEGER,seen TEXT,reads INTEGER DEFAULT 0,
        checked TEXT,links INTEGER DEFAULT 0,PRIMARY KEY(channel,url))""")


def scoped(site,target):
    try:
        p=urlsplit(target)
        if p.scheme!='https' or p.query or p.fragment or estilos.host(target).removeprefix('www.')!=charlas.domain(site):return False
        path=unquote(p.path)
        if '..' in path.split('/') or '\\' in path or SKIP.search(path):return False
        return path.startswith(urlsplit(site).path.rstrip('/')+'/')
    except (ValueError,TypeError):return False


def record(c,channel,link,source,depth):
    from student import now
    c.execute("""INSERT INTO site_indexes(channel,url,source,depth,seen) VALUES(?,?,?,?,?)
        ON CONFLICT(channel,url) DO UPDATE SET seen=excluded.seen,source=excluded.source,
        depth=excluded.depth WHERE excluded.depth<=site_indexes.depth""",(channel,link,source,depth,now()))


def observe(c,src,doc):
    site=src['url']
    host=charlas.domain(site)
    if (not host or host in SOCIAL|charlas.PLATFORMS or campus.institutional(site,src.get('source_url'))
        or host!=charlas.domain(doc[0]) or urlsplit(site).query):return
    if not c.execute("""SELECT 1 FROM organization_channels WHERE id=? AND url=? AND enabled
                      AND kind='website' AND verified_at IS NOT NULL""",(src['id'],site)).fetchone():return
    domain=estilos.host(doc[0])
    expires,rules=estilos.policies.get(domain,(0,None))
    if not rules or expires<time.monotonic():return
    links=[x for x in rules.site_maps() or [] if scoped(site,x)]
    for link in sorted(set(links))[:2]:
        record(c,src['id'],link,'https://'+domain+'/robots.txt',0)


def unpack(raw,limit=2_500_000):
    if isinstance(raw,bytes) and raw.startswith(b'\x1f\x8b'):
        with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
            raw=stream.read(limit+1)
    if len(raw)>limit:raise ValueError('Índice demasiado grande')
    return raw


def scan(c,sources,queue,limit=32):
    from student import each,now
    homes={s['id']:s for s in sources if s.get('kind')=='website'}
    selected=[]
    used=set()
    rows=c.execute("""SELECT i.channel,i.url,i.depth FROM site_indexes i
            LEFT JOIN monitored m ON i.url=m.url
            WHERE datetime(i.seen)>datetime('now','-15 days') AND
            (coalesce(m.failures,0)=0 OR datetime(m.last_attempt)<datetime('now','-24 hours'))
            ORDER BY i.checked IS NOT NULL,i.checked,i.reads,i.depth,i.url""").fetchall()
    # Una raíz o un subíndice por club. Alternar profundidades sin relegar raíces antiguas.
    roots,children=[],[]
    for row in rows:
        if row[0] in used or row[0] not in homes or not scoped(homes[row[0]]['url'],row[1]):continue
        used.add(row[0])
        (children if row[2] else roots).append(row)
    for pair in zip_longest(roots,children):
        for row in pair:
            if row is None:continue
            channel,link,depth=row
            selected.append(dict(url=link,adapter='club_sitemap',owner=channel,level=depth))
            if len(selected)>=limit:break
        if len(selected)>=limit:break
    def parse(c,src,doc):
        owner=src['owner']
        site=homes[owner]['url']
        if not scoped(site,doc[0]):raise ValueError('Cambio de sitio en sitemap')
        tree=ElementTree.fromstring(unpack(doc[1]))
        kind=tree.tag.split('}')[-1]
        if kind not in ('sitemapindex','urlset'):raise ValueError('Índice de club no reconocido')
        listing=kind=='sitemapindex'
        nodes=tree.findall('./{*}sitemap/{*}loc' if listing else './{*}url/{*}loc')
        pending={}
        year=descubrir.today().year
        for node in nodes[:25000]:
            link=(node.text or '').strip()
            if not scoped(site,link) or link in (site,src['url']):continue
            if listing:
                if not src['level'] and link.endswith(('.xml','.xml.gz')):
                    pending[link]=int(not re.search(r'(?:post|event|agenda|page)',link))
                continue
            topic=re.sub(r'[-_/+.]+',' ',unquote(urlsplit(link).path))
            years=[int(y) for y in re.findall(r'\b20\d\d\b',topic)]
            if years and max(years)<year:continue
            if not (charlas.navigation(link,topic) or HINT.search(topic)):continue
            pending[link]=-2*bool(charlas.AI.search(topic))-bool(charlas.TALK.search(topic))
        for link in sorted(pending,key=lambda u:pending[u])[:6 if listing else 256]:
            if listing:record(c,owner,link,doc[0],1)
            else:queue(dict(homes[owner],_listing=doc[0]),link)
        c.execute("""UPDATE site_indexes SET reads=reads+1,checked=?,links=?
            WHERE channel=? AND url=?""",(now(),len(pending),owner,src['url']))
    if selected:each(c,selected,parse)


def metrics(c):
    values=c.execute("""SELECT count(DISTINCT channel),count(*),sum(reads>0),sum(reads>1),
            sum(CASE WHEN depth=1 THEN links ELSE 0 END)
            FROM site_indexes WHERE datetime(seen)>datetime('now','-15 days')""").fetchone()
    return dict(zip(('canales','indices','leidos','releidos','pistas_subindices'),[v or 0 for v in values]))


def trace(c,org,channel,chain):
    sources=dict(c.execute("""SELECT i.url,i.source FROM site_indexes i JOIN organization_channels ch
        ON ch.id=i.channel WHERE ch.organization_id=? AND ch.url=?""",(org,channel)))
    path=[]
    for url in chain:
        if url in sources:
            root=sources[url]
            if root in sources:path.append(sources[root])
            path.append(root)
        path.append(url)
    return list(dict.fromkeys(path))
