"""Presentación y selección de convocatorias sin alterar el historial de actividad."""
import json
import re
import unicodedata


def clean(name):
    return ' '.join(''.join(c for c in name if unicodedata.category(c)!='Cf').split())


SOCIAL=re.compile(r'\b(?:cervezas?|canyes|cañas|birras?|beers?|copas|pintas|verm[uú]t?|brindis|'
                  r'cenas?|sopar|ceas?|dinner|verbenas?|revetlla|fiesta|festa|party|after[ -]?work|'
                  r'happy hour|drinks|networking|quedada social|encuentro social|social (?:event|meetup))\b',re.I)
CONTENT=re.compile(r'\b(?:taller(?:es|s)?|workshops?|charlas?|xerrad[ae]s?|talks?|ponencias?|'
                   r'conferencias?|conferències?|seminarios?|hackath?[oó]n|hackat[oó]|ctf|'
                   r'proyect[oa]s?|proxectos?|project(?:es|s)?|demos?|demostraci[oó]n|'
                   r'mesa redonda|debate|concurso|competici[oó]n|formaci[oó]n|codelab|'
                   r'(?:install|lan|coding) party|presentaci[oó]n (?:t[eé]cnica|de resultados)|live coding)\b',re.I)
NEGATED=re.compile(r'\b(?:sin|sense|no habr[aá]|no hay|sen|without|no) +(?:(?:una?|ninguna?|ni|charlas?|talleres?) +)*$',re.I)


def content(text):
    return next((m for m in CONTENT.finditer(text)
                 if not NEGATED.search(text[max(0,m.start()-55):m.start()])),None)


def social(name,description=''):
    """Un brindis al final de un taller no convierte la jornada en una fiesta."""
    text=clean(name+' '+description)
    return bool(SOCIAL.search(text) and not content(text))


def excerpt(description):
    """Para adaptadores que proyectan JSON, conservar solo las expresiones pertinentes."""
    if not isinstance(description,str):return {}
    words=[m[0] for m in (SOCIAL.search(description),content(description)) if m]
    return {'programExcerpt':' '.join(words)} if words else {}


def details(c,ident,event):
    """Solo el bloque que acredita el título actual. Nunca mezclar tarjetas de un índice."""
    name=event.get('name') or ''
    if isinstance(event.get('description'),str) and event['description'].strip():return event['description']
    if not name:return ''
    row=c.execute("""SELECT d.body FROM evidence e JOIN documents d ON d.digest=e.document_sha256
            WHERE e.event_id=? AND e.field_path='name' AND json_extract(e.value_json,'$')=?
            ORDER BY e.id DESC LIMIT 1""",(ident,name)).fetchone()
    if not row:return ''
    raw=row[0]
    if raw.startswith(('{','[')):
        try:data=json.loads(raw)
        except (ValueError,RecursionError):return ''
        if isinstance(data,dict):
            if isinstance(data.get('props'),dict):
                props=data['props'].get('pageProps')
                if isinstance(props,dict) and isinstance(props.get('eventData'),dict):data=props['eventData']
            data=data.get('@graph',[data])
        if isinstance(data,list):
            for node in data:
                if isinstance(node,dict) and name in (node.get('title'),node.get('name')):
                    text=node.get('description') or node.get('programExcerpt') or node.get('audienceExcerpt')
                    if isinstance(text,str):return text
    # Texto de una noticia o ficha individual, no el menú o pie de la web.
    if name in raw and not raw.startswith(('{','[','<')):
        block=raw.rsplit(name,1)[-1][:900]
        return re.split(r'\b(?:artículos relacionados|otras noticias|próximos eventos|contacto)\b',block,flags=re.I)[0]
    return ''


def title(event,description):
    """Extraer solo denominaciones literales de la convocatoria y de la misma edición."""
    name=clean(event['name'])
    host=re.fullmatch(r'.{2,65} (?:volverá a ser|será) sede del? (.+? (?:Challenge|Hackathon|CTF))(?: en su [IVX]+ edición)?',name)
    if host:return host[1]
    if len(name)>85 and 'hackathon' in name.lower() and event.get('start'):
        year=event['start'][:4]
        match=re.search(r'celebrará [^.;]{1,60}'+year+r' el (Hackathon [^,.;]{2,80} '+year+
                        r'(?: [–-] [A-ZÁÉÍÓÚ][^,.;]{3,60})?)(?=,|\.)',description)
        if match:return clean(match[1])
    return name
