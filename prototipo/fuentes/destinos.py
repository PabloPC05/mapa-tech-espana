"""La referencia del directorio y el destino actual de un canal son pruebas distintas."""
from collections import defaultdict
from urllib.parse import urlsplit
import estilos


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS channel_destinations(
        channel TEXT PRIMARY KEY REFERENCES organization_channels(id) ON DELETE CASCADE,
        final_host TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('ok','changed')),
        checked_at TEXT NOT NULL)""")


def identity(url):
    p=urlsplit(url)
    return (estilos.host(url).removeprefix('www.'),p.path.rstrip('/'),p.query)


def conflicts(c):
    owners=defaultdict(set)
    for org,url in c.execute("""SELECT ch.organization_id,ch.url FROM organization_channels ch
            JOIN organizations o ON o.id=ch.organization_id
            WHERE o.status='active' AND ch.kind='website' AND ch.enabled AND ch.verified_at IS NOT NULL"""):
        owners[identity(url)].add(org)
    return {key for key,ids in owners.items() if len(ids)>1}


def metrics(c):
    owners=conflicts(c)
    status=dict(c.execute("""SELECT d.state,count(*) FROM channel_destinations d
        JOIN organization_channels ch ON d.channel=ch.id
        JOIN organizations o ON o.id=ch.organization_id
        WHERE ch.enabled AND o.status='active' GROUP BY d.state"""))
    return dict(destinos_compartidos=len(owners),cambios_de_destino=status.get('changed',0),
                mismo_destino=status.get('ok',0))


def blocked(c):
    keys=conflicts(c)
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='channel_destinations'").fetchone():return keys
    keys.update(identity(row[0]) for row in c.execute("""SELECT ch.url FROM channel_destinations d
        JOIN organization_channels ch ON d.channel=ch.id WHERE d.state='changed' AND ch.enabled"""))
    return keys


def record(c,src,final):
    """Los errores de transporte no modifican el último veredicto de identidad."""
    from student import same_landing,hold,now
    url=src['url']
    host=estilos.host(final)
    ok=same_landing(url,final)
    c.execute("""INSERT INTO channel_destinations VALUES(?,?,?,?)
        ON CONFLICT(channel) DO UPDATE SET final_host=excluded.final_host,
        state=excluded.state,checked_at=excluded.checked_at""",
        (src['id'],host,'ok' if ok else 'changed',now()))
    c.execute("""DELETE FROM review_queue WHERE kind='source' AND source=?
        AND reason='channel_redirect' AND json_extract(draft,'$.channel')=?""",(url,src['id']))
    if not ok:
        # No guardar la URL completa de una pantalla de autenticación.
        hold(c,'source',url,'channel_redirect',dict(channel=src['id'],host=host))
    return ok


def public_links(item,excluded):
    """No reintroducir una URL suspendida por otra vía, tampoco en sameAs."""
    def visible(url):
        return identity(url) not in excluded
    item['channels']=[v for v in item['channels'] if visible(v['url'])]
    item['sources']=[v for v in item['sources'] if visible(v['url'])]
    for field in ('website','profile'):
        if item.get(field) and not visible(item[field]):item[field]=None


def revalidate(c,src,doc):
    """Una mudanza de portada exige corroborar tanto el dominio como la firma editorial."""
    from student import channel,plain,supplement,reviewed
    import campus_sources,re
    final,text,soup=doc
    url=src['url']
    oid=src['organization_id']
    if not soup or reviewed(c,'organization',oid):return
    first,new=identity(url),identity(final)
    if first[1:]!=('','') or new[2] or urlsplit(final).fragment or not final.startswith('https://'):return
    if campus_sources.institutional(url,src.get('source_url')) or campus_sources.generic_channel(final,url):return
    # Se admite el mismo blog tras la retirada del sufijo regional de Blogspot.
    blog=first[0].endswith('.blogspot.com.es') and first[0][:-3]==new[0]
    brand=estilos.norm(src['name'].split(' (')[0])
    if not blog and (len(brand)<5 or brand in {'asociacion','estudiantes','alumnos','club','delegacion','universidad'}
            or any(estilos.norm(host.split('.')[0])!=brand for host in (first[0],new[0]))):return
    if new[1] and (first[0]!=new[0] or not re.fullmatch('/[a-zA-Z0-9_-]+',new[1])):return
    if re.search(r'domain (?:is )?for sale|dominio en venta|buy this domain',text,re.I):return
    for node in soup.select('title,h1')[:3]:
        title=plain(node)
        if not title or title not in text:continue
        parts=[estilos.norm(s) for s in re.split(r'\s+[-–—|·:]\s+',title)]
        if brand not in parts and not (blog and len(brand)>=4 and brand in estilos.norm(title)):continue
        if c.execute("""SELECT 1 FROM organization_channels WHERE organization_id<>? AND
                      enabled=1 AND url IN (?,?)""",(oid,final,final.rstrip('/'))).fetchone():return
        channel(c,oid,final,url)
        supplement(c,'organization',oid,doc,'channelLanding',final,title)
        return
