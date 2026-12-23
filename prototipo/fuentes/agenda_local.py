"""Agendas de campus con traducciones, ficha HTML y un identificador común."""
from datetime import date,timedelta
from urllib.parse import urlsplit
import re
import charlas,descubrir,estilos,geografia,panorama,rastreo

PATH=re.compile(r'/(?:es|ca|gl|eu|en)/agenda/(\d+)/[^/?#]*')
CANCEL=re.compile(r'\b(?:cancel·lad[ae]s?|cancelad[ao]s?|ajornad[ae]s?|aplazad[ao]s?|suspendid[ao]s?)\b',re.I)


def links(tree,prefix):
    result={}
    for node in tree.findall('./{*}url/{*}loc'):
        url=(node.text or '').strip()
        match=PATH.fullmatch(url[len(prefix)-1:]) if url.startswith(prefix) else None
        if match:result.setdefault(int(match[1]),url)
    return result


def targets(c,tree,versions,domain):
    """Si la traducción al castellano solo recoge parte de la agenda, unir por ID."""
    from defusedxml import ElementTree
    from indices_web import unpack
    prefix='https://'+domain+'/'
    pages=links(tree,prefix)
    if not pages:raise ValueError('Sin fichas reconocibles en el índice')
    for lang in ('ca','gl','eu'):
        if lang not in versions or 'es' not in versions:continue
        raw,final=estilos.fetch(versions[lang],binary=True)
        if final!=versions[lang]:raise ValueError('Cambio de agenda de idioma')
        for ident,url in links(ElementTree.fromstring(unpack(raw)),prefix).items():
            pages.setdefault(ident,url)
    active=[]
    for url, in c.execute("SELECT source_url FROM events WHERE status='active' AND source_url LIKE ?",(prefix+'%',)):
        match=PATH.fullmatch(urlsplit(url).path)
        if match:
            active.append(url)
            pages.pop(int(match[1]),None)
    checked=dict(c.execute("SELECT url,last_attempt FROM monitored WHERE kind='symposium_detail' AND url LIKE ?",(prefix+'%',)))
    ordered=sorted(pages,key=lambda ident:(checked.get(pages[ident],''),-ident))
    # Reservar huecos tanto para novedades como para charlas y convocatorias estudiantiles.
    interesting=[]
    for ident in ordered:
        label=pages[ident].replace('-',' ')
        if (charlas.AI.search(label) or charlas.TALK.search(label)
                or re.search('olimpiad|estudiant|alumn|batxiller|estudante|ikasle',label,re.I)):
            interesting.append(pages[ident])
    return list(dict.fromkeys([*active,*(pages[i] for i in ordered[:10]),*interesting[:6]]))


def detail(c,src,doc):
    from student import plain,save_event,key,hold
    import symposium
    url,_,page=doc
    boxes=page.select('main .agenda-fitxa')
    if len(boxes)!=1:raise ValueError('Plantilla de agenda desconocida')
    box=boxes[0]
    def field(css):
        node=box.select_one(css)
        return plain(node) if node else ''
    title=field('h1')
    body=field('.agenda-fitxa__text')
    modality=field('.agenda-fitxa__loc')
    kind=field('.agenda-fitxa__categ')
    ident=key('agenda_local',url)
    active=c.execute("SELECT 1 FROM events WHERE id=? AND status='active'",(ident,)).fetchone()
    def reject(reason):
        if active:rastreo.review_status(c,url,None,ident=ident,reason=reason)
    if (box.select_one('.agenda-fitxa__loc--online') or symposium.EXCLUDE.search(title+' '+modality)
            or CANCEL.search(title+' '+body)):return reject('status_review')
    audience=symposium.audience_match(body)
    if not audience or not 5<len(title)<190:return reject('eligibility_changed')
    times=box.select('.agenda-fitxa__date time[datetime]')
    if len(times)!=1:return reject('date_review')
    day=date.fromisoformat(times[0]['datetime'])
    if day<descubrir.today() or day>descubrir.today()+timedelta(days=400):
        if active:hold(c,'event',url,'date_review',dict(id=ident))
        return
    places={}
    for node in box.select('.agenda-fitxa__loc > span'):
        if node.find('a'):continue
        literal=plain(node).split(',')[-1].strip()
        city=geografia.canonical_city(literal)
        if city:places[city]=literal
    if len(places)!=1:return reject('location_review')
    city,quote=next(iter(places.items()))
    category=panorama.category(title+' '+kind)
    if re.search(r'\b(?:concurs|olimp[ií]ada)\b',kind+' '+title,re.I):category='Competiciones'
    if category=='Conferencias' and not re.search(r'confer[eè]ncia|congr[eé]s|jornad',kind,re.I):return
    item=dict(name=title,url=url,start=str(day),city=city,type=category)
    fields=dict(name=(title,title),city=(city,quote),eligibility=('audience',audience[0]),type=(category,kind or title))
    proof=[((url,str(times[0]),'time[datetime]'),'start',str(day),str(day))]
    clock=field('.agenda-fitxa__time')
    if re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d(?: h)?',clock):
        item['startAt']=str(day)+'T'+clock[:5]+':00'
        fields['startAt']=(item['startAt'],clock)
    save_event(c,ident,item,None,(url,plain(box),None),fields,reschedule=True,extra_proofs=proof)
