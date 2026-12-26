"""Organizadores citados sin enlace en la agenda de su propia universidad."""
from functools import lru_cache
import re

import cobertura
import estilos


# No construir siglas con iniciales ni tomar por nombre una palabra corriente.
GENERIC = re.compile(
    r'(?:agora|novis|best|jedi|crea|ieee|erasmus|aula lliure|ciberseguridad|emprendimiento|'
    r'club de (?:lectura|debate|ajedrez|emprendimiento|robótica)|'
    r'(?:delegación|consejo|asociación) de (?:alumnos|estudiantes))',re.I)
ABBR = re.compile(r'[A-Z][A-Z0-9-]{4,13}')
ROLE = re.compile(r'\b(?:co[- ]?)?organit?za\w*\b|\bcelebra\b',re.I)
PREVIOUS = re.compile(
    r'\b(?:no|nunca|ni|tampoco|sin|anterior\w*|pasad[ao]s?|passat\w*|última edición|'
    r'en (?:el año )?20\d\d|edició anterior|organizó|organizaron|ha organizado|(?:ha|han) (?:estat|sido) organit?za\w*|va organitzar|'
    r'anteriors?|participó|asistió|ganó|premiad\w*|ponente\w*|representante\w*|históricamente|altres edicions)\b',re.I)
# Admitir una lista de entidades, no saltar desde «Organiza» hasta los ponentes.
OTHER_ROLE = re.compile(
    r'\b(?:patrocin\w*|colabora\w*|col·labora\w*|apoyo|suport|participa\w*|'
    r'invita[dt]\w*|miembr\w*|ganador\w*|premi\w*|sponsor\w*)\b',re.I)
ARTICLE = r"(?:(?:el|la|los|las|els|les) |l[’'])?"
GROUP = r"(?:(?:asociación|associació|delegación|delegació|club) )?"
PARTNER = (ARTICLE+r"(?:universi[dt]a[dt]|faculta[dt]|escola|escuela|departament[o]?|"
           r"institut[o]?|fundación|fundació|ayuntamiento|ajuntament|(?-i:[A-Z]{3,8})\b)"
           r"[\w ’'()-]{0,80}?(?: *, *| [yei] )")
OBJECT = re.compile(
    r'\b(?:co[- ]?)?(?:organiza(?:n?\s*:|dor(?:a|es|as)?\s*:|d[ao]s? por)|'
    r'organitza(?:n?\s*:|d[ae]s? per|t per))\s+(?:'+PARTNER+r'){0,2}'+ARTICLE+GROUP+r'$',re.I)
VERB = re.compile(r' (?:co[- ]?)?(?:organiza(?:n|rán?)?|organitza(?:n|ran|rà)?)\b',re.I)
SUBJECT = re.compile(r'(?:^|[,:¡!]\s*|\b(?:y|e|i) )'+ARTICLE+GROUP+r'$',re.I)


def aliases(name):
    for value in (name,*re.findall(r'\(([A-Z0-9-]+)\)',name)):
        if GENERIC.fullmatch(value) or estilos.norm(value)=='agora':continue
        if ABBR.fullmatch(value) or (' ' in value and len(value)>=10) or re.fullmatch(
                r'\w{3,}@\w{2,}|[A-Z][a-z]+[A-Z]\w{2,}',value):
            yield value


class Catalog(dict):
    """Conservar las claves (nombre, web) y separar los alias locales sin URL."""
    def __init__(self,c,url):
        super().__init__()
        self.local = {}
        owner = cobertura.institution(None,url) if url else None
        if not owner:return
        _,names = cobertura.lookup()
        for uid,university in c.execute('SELECT id,name FROM universities'):
            if names.get(estilos.norm(university))!=owner:continue
            for ident,name in c.execute("""SELECT id,name FROM organizations WHERE university_id=?
                    AND status='active' AND verified_at IS NOT NULL AND kind!='Comunidad tecnológica'""",(uid,)):
                for value in aliases(name):
                    key = value.casefold()
                    if key in self.local and self.local[key]!=(ident,name):self.local[key] = None
                    else:self.local[key] = (ident,name)


@lru_cache(maxsize=96)
def pattern(names):
    return re.compile(r'(?<![\w@-])(?:'+'|'.join(map(re.escape,names))+r')(?![\w@-])',re.I)


def organizer(text,catalog,*,structured=False,title=''):
    local = getattr(catalog,'local',None)
    if not local or not (structured or ROLE.search(text)):return
    matches = {}
    for m in pattern(tuple(sorted(local,key=len,reverse=True))).finditer(text):
        org = local.get(m[0].casefold())
        if not org:continue
        if ABBR.fullmatch(m[0].upper()) and not m[0].isupper():continue
        if structured:
            if m[0]!=text:continue
            return org,text
        left = re.split(r'[.;!?\n]',text[max(0,m.start()-240):m.start()])[-1]
        right = re.split(r'[.;!?\n]',text[m.end():m.end()+130])[0]
        if PREVIOUS.search(left+' '+right) or OTHER_ROLE.search(left):continue
        if re.search(r'\b(?:soci[oa]|alumn[oa]|president[ae]?|director[ae]?) de (?:la )?$',left,re.I):continue
        if title and left.startswith(title+' '):left = left[len(title):].lstrip()
        if role:=OBJECT.search(left):
            if not re.match(r'^(?:$|\s*[,():]| (?:y|e|i|con|junto|amb|en|para|el|la)\b|'
                            r' (?:fecha|data|lugar|lloc):)',right,re.I):continue
            quote = role[0]+m[0]
        elif SUBJECT.search(left.lstrip()):
            verb = VERB.match(right)
            if not verb and (event:=re.match(r' celebra (?:el |la )?[^,;]{0,70}',right,re.I)):
                # «Celebra» requiere el nombre de la propia convocatoria.
                if any(w in event[0] for w in re.findall(r'\b[A-Z]\w*[a-z][A-Z]\w+\b',title)):verb = event
            if not verb:continue
            quote = m[0]+verb[0].rstrip()
        else:continue
        matches[org] = quote
    if len(matches)==1:return next(iter(matches.items()))
