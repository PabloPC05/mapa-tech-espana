"""Fechas de prensa. Se conserva la expresión entera y su contexto en el documento."""
from dataclasses import dataclass
from datetime import date, timedelta
import re

import descubrir
import ediciones
import evidencia
import prosa


WEEKS = (
    'lunes martes miércoles jueves viernes sábado domingo',
    'dilluns dimarts dimecres dijous divendres dissabte diumenge',
    'luns martes mércores xoves venres sábado domingo',
    'astelehena asteartea asteazkena osteguna ostirala larunbata igandea',
    'monday tuesday wednesday thursday friday saturday sunday',
)
DAYS = {name:i for week in WEEKS for i,name in enumerate(week.split())}
WEEKDAY = re.compile(r'\b('+'|'.join(DAYS)+r')\s*,?\s*$',re.I)
COURSE = re.compile(r'\bcurso(?: académico| escolar)? (20\d\d)\s*[/–-]\s*(20\d\d|\d\d)\b',re.I)
# Los intervalos completos preceden a sus componentes, incluso si son inválidos.
NUM = r'(?:20\d\d[./]\d{1,2}[./]\d{1,2}|\d{1,2}[.-]\d{1,2}[.-]20\d\d)'
SHORT_NUM = r'(?<![\d/])(?:0?[1-9]|[12]\d|3[01])/(?:0?[1-9]|1[0-2])(?![\d/])'
PAIR = r'(?P<pair>\d{1,2})\s+(?:y|e|i|and|al)\s+(?:el |o |the )(?P<last>'+evidencia.DM+r'(?:'+evidencia.YEAR_LINK+evidencia.YEAR+r')?)'
SHORT = (r'(?:(?:\d{1,2},\s*)*'+evidencia.DAY+r'(?:'+evidencia.DE+evidencia.MONTH+r')?'
         +evidencia.LINK+r')?'+evidencia.DM+r'|'+evidencia.MD)
EXPRESSION = re.compile(
    r'(?<!\w)(?:'+PAIR+r'|(?P<numeric>'+NUM+r'(?:'+evidencia.LINK+NUM+r')?)|'
    +ediciones.INTERVAL.pattern+r'|(?P<short>'+SHORT+r'|'+SHORT_NUM+r'))(?!\w)',re.I)

CELEBRATES = re.compile(
    r'\b(?:celebra(?:r[áà]n?|remos|n|rase)?|acog(?:e|erán?)|acoll(?:e|irà|erá)|albergará|'
    r'ten(?:drá|drán) lugar|terá lugar|tindr[àa] lloc|se (?:realizará|desarrollará|llevará a cabo|convertirá)|'
    r'comenzará|arrancará|impartirá|reunirán?|se enfrentarán|se darán cita|te esperamos|'
    r'dará inicio|será o día|celebrarase|se fará|es farà|es durà a terme|'
    r'will (?:host|run|be held)|takes? place|egingo da|izango da|ospatuko|'
    r'será (?:un[ao]? |la |el )?(?:jornada|evento|encuentro|sede)|ven los días|vine els dies)\b',re.I)
LABEL = re.compile(
    r'\b(?:fechas? (?:y hora\w*|del? (?:evento|encuentro|taller|concurso|celebración|la fase\w*))|'
    r'cuándo|quan|cando|when|noiz|event dates?|día\s*:|gran final\s*:)|📅',re.I)
DEADLINE = re.compile(
    r'\b(?:hasta|plazo\w*|prazos?|termini|fin[sz] a|ata o|l[ií]mit\w*|inscri\w*|rexistr\w*|registr\w*|'
    r'matr[ií]cul\w*|solicitu\w*|solicitar|cierre|cierr\w*|env[ií]o|presentación de (?:ideas|propuestas|solicitudes)|'
    r'entrega de (?:trabajos|proyectos|propuestas)|deadline|apply|applications?|signup|izen.emate\w*)\b',re.I)
STAMP = re.compile(r'\b(?:publica[dt]\w*|actualiza\w*|modifica\w*|published|posted|updated|argitarat\w*)\b',re.I)
PREVIOUS = re.compile(r'\b(?:pasad[ao]|anterior|darrer[ao]?|previous|last year|iaz|celebró|celebraron|'
                      r'acogió|tuvo lugar|took place|was held|va tenir lloc|ospatu zen)\b',re.I)
OTHER = re.compile(r'\b(?:rueda de prensa|entrega de premios|lliurament de premis|otra sede|'
                   r'pitch final|torneo nacional|gala final|dará paso|sesión informativa|reunión preparatoria|'
                   r'pre[- ]?hackath?on|clasificatorias?)\b',re.I)
PHASE = re.compile(r'\b(?:fase (?:local|regional)|semifinal\w*|sede (?:local|occidental|oriental))\b',re.I)
FINAL = re.compile(r'\b(?:fase nacional|final (?:de la|nacional|internacional))\b',re.I)
TIME = re.compile(r'\b(?:[01]?\d|2[0-3])[:.]\d{2}\b|\b\d{1,2}\s*h\b',re.I)
PLACE = re.compile(r'\b(?:lugar|lloc|dónde|sede|campus|facultad|escuela|aulas?|sala|etsi\w*|horario|venue|kokapena)\b',re.I)


@dataclass(frozen=True)
class Mention:
    start: date | None
    end: date | None
    quote: str | ediciones.Markup
    role: str
    score: int
    inferred: bool = False
    course: str | None = None


def numeric(value):
    numbers = []
    for raw in re.findall(NUM,value):
        a,b,c = map(int,re.split(r'[/.-]',raw))
        numbers.append(date(a,b,c) if a>31 else date(c,b,a))
    span = (numbers[-1]-numbers[0]).days
    if not 0<=span<=30 or span>1 and re.search(r'\b(?:y|i|e|and)\b',value):
        raise ValueError('Intervalo no consecutivo')
    return numbers[0],numbers[-1]


def resolve(m,anchor,context):
    """El año solo se completa con fecha editorial acreditada o curso en la misma frase."""
    if m['numeric']:return (*numeric(m[0]),None)
    if m['pair']:
        interval = ' al ' in m[0].lower() or re.search(r'\bentre (?:el |los días )?$',context.partition(m[0])[0],re.I)
        raw = m['pair']+(' al ' if interval else ' y ')+m['last']
        normalized = EXPRESSION.fullmatch(raw)
        if normalized:return resolve(normalized,anchor,context)
        return
    if not m['short']:
        result = next(ediciones.intervals(m[0]),None)
        if result:return (*result[1:],None)
        return
    course = COURSE.search(context)
    if not anchor and not course:return
    first = int(course[1]) if course else anchor.year
    if course and course[2] not in (str(first+1),str(first+1)[-2:]):return
    options = []
    for year in (first,first+1):
        raw = m[0]+('/' if '/' in m[0] else ' de ')+str(year)
        result = next(ediciones.intervals(raw),None)
        if not result or result[0][0]!=raw:continue
        _,a,b = result
        if anchor and not 0<(a-anchor).days<=120:continue
        if course and not date(first,9,1)<=a<=b<date(first+1,9,1):continue
        if any(y!=str(year) for y in re.findall(r'\b20\d\d\b',COURSE.sub('',context))):continue
        options.append((a,b,course[0] if course else None))
    if len(options)==1:return options[0]


def role(left,right,headline,local,spans=False):
    """El verbo que rige la fecha pesa más que una hora o un lugar próximos."""
    label = LABEL.search(left)
    verb = CELEBRATES.search(left)
    after = CELEBRATES.search(right)
    weekday = WEEKDAY.search(left)
    time = TIME.search(right[:65])
    place = PLACE.search(right[:110])
    field = re.search(r'\b(?:fecha[s]?|data|date)\s*:',left,re.I)
    # No heredar el plazo de la cláusula anterior ni el de un campo posterior.
    pivot = max((x.start() for x in (label,field,verb) if x),default=0)
    before = left[:pivot]
    governed = left[pivot:] if label or field or re.search(r'[,;]|\b(?:que|y el evento|para el)\b',before,re.I) else left
    if after and (between:=re.search(r'\bentre los días\s*$',left,re.I)) and not DEADLINE.search(right):
        governed = left[between.start():]
    if re.search(r'\b(?:plazo|inscripci[oó]n|registro|solicitudes|matr[ií]cula)\s*:?\s*$',before,re.I):
        governed = left
    if STAMP.search(governed):return 'publication',-10
    if PREVIOUS.search(governed):return 'past',-10
    if DEADLINE.search(governed) or re.match(
            r'\s*[,.:–-]?\s*(?:se |el |para |de )?(?:cierr\w*|(?:finaliza\w*|acaba|termina) el plazo|'
            r'plazo|solicitudes|registro|inscri\w*)\b',right,re.I) and not (label or field):
        return 'deadline',-10
    if OTHER.search(left) or OTHER.search(right[:65]) or FINAL.search(left) and (
            local or re.search(r'\b(?:clasificar\w*|accederán|ganador\w*|pasarán)\b',left,re.I)):
        return 'other',-7
    if ediciones.TENTATIVE.search(governed) or ediciones.TENTATIVE.match(right.strip(' ,(:')):
        return 'tentative',-10
    score = 7 if label or verb else 6 if after else 0
    if PHASE.search(left) and (place or PLACE.search(left) or ':' in left):score += 5
    if field:score += 5 if time or place or spans else 4
    if headline:score += 5
    if time and place:score += 3
    if time and weekday:score += 1
    if re.search(r'\b(?:edici[oó]n|edici[oó]|este año|enguany)\b[^.!?]{0,40}[(·]\s*$',left,re.I):score += 5
    if re.search(r'\bd[oó]nde\b.{0,50}\?\s*$',left,re.I) and place:score += 4
    if weekday:score += 2
    if time:score += 2
    if place:score += 1
    if re.search(r'\b(?:próxim[oa]s?|vinent|next|mañana)\b',left,re.I):score += 1
    if re.search(r'\b(?:taller|jornada|workshop|encuentro|hackath?[oó]n)\b',left[-45:],re.I):score += 2
    return 'event' if score>=5 else 'unknown',score


def mentions(text,anchor,title=''):
    """Ventanas de frase acotadas por las fechas vecinas, nunca por la URL."""
    matches = list(EXPRESSION.finditer(text))
    local = PHASE.search(text)
    for i,m in enumerate(matches):
        begin = max(m.start()-175,matches[i-1].end() if i else 0)
        end = min(m.end()+125,matches[i+1].start() if i+1<len(matches) else len(text))
        left = re.split(r'[.;!\n]|\?(?!\s*(?:\w+,? )?$)',text[begin:m.start()])[-1]
        right = re.split(r'[;!?\n]|\.(?!\d)',text[m.end():end])[0]
        if re.search(r'\b\d{1,2}(?:,| (?:y|al) el)\s*$',left,re.I):continue
        headline = bool(title and m.start()<len(title) and text.startswith(title))
        # «Fecha: del 18 al 21 de noviembre de 2025». Una publicación no dura varios días.
        spans = not m['short'] and bool(re.search(r'\d'+evidencia.LINK+r'\d',m[0],re.I))
        kind,score = role(left,right,headline,local,spans)
        context = left+m[0]+right
        try:resolved = resolve(m,anchor,context)
        except ValueError:resolved = None
        if not resolved:
            yield Mention(None,None,context.strip(),kind,score)
            continue
        a,b,course = resolved
        if anchor and a==b==anchor:kind = 'publication'
        if anchor and re.search(r'(?<!la )\bmañana\b',left[-25:],re.I) and (a-anchor).days!=1:kind = 'inconsistent'
        if kind=='event' and (weekday:=WEEKDAY.search(left)) and DAYS[weekday[1].lower()]!=a.weekday():
            kind = 'inconsistent'
        # Una invitación sin año y sin verbo de celebración no basta.
        inferred = bool(m['short'] or m['pair'] and not re.search(evidencia.YEAR,m['last']))
        if inferred and not (headline or course or WEEKDAY.search(left) or
                CELEBRATES.search(context) or LABEL.search(left)):
            continue
        if inferred and re.search(r'\b(?:ven los días|vine els dies)\b',left,re.I) and not WEEKDAY.search(left):continue
        # Mantener el verbo en la cita sin arrastrar cabeceras ni otras cláusulas.
        cue = CELEBRATES.search(left) or LABEL.search(left)
        if cue and kind=='event':context = left[cue.start():]+m[0]
        yield Mention(a,b,context.strip(),kind,score,inferred,course)


def marked_dates(body,title):
    """Microdatos de un Event individual. No usar fechas de ListItem, time genérico o publicidad."""
    events = body.select('[itemscope][itemtype$="/Event"]')
    if str(body.get('itemtype','')).endswith('/Event'):events.append(body)
    if len(events)!=1 or events[0].find_parent(attrs={'itemtype':re.compile('/(?:ItemList|ListItem)$')}):return
    event = events[0]
    if not any(node.get_text(' ',strip=True)==title for node in event.select('[itemprop=name],h1,h2')):return
    result = []
    for prop in ('startDate','endDate'):
        values = set()
        for node in event.select(f'[itemprop="{prop}"]'):
            value = descubrir.iso_day(node.get('datetime') or node.get('content'))
            if not value:raise ediciones.Conflict('invalid_dates')
            values.add(value)
        if len(values)>1:raise ediciones.Conflict('ambiguous_dates')
        if not values:return
        result.append(date.fromisoformat(values.pop()))
    a,b = result
    if not 0<=(b-a).days<=30:raise ediciones.Conflict('invalid_dates')
    return Mention(a,b,ediciones.Markup(str(event),'Event.startDate, Event.endDate'),'event',10)


def choose(text,day,proof,title='',typed=None,*,past=False):
    """Una celebración debe superar a cualquier alternativa independiente por tres puntos."""
    anchor = date.fromisoformat(day) if day and proof else None
    period = prosa.labelled_period(text)
    candidates = {}
    if typed:candidates[typed.start,typed.end] = typed
    if period:
        a,b = map(date.fromisoformat,(period.start,period.end))
        candidates[a,b] = Mention(a,b,period.citation,'event',8)
    for m in mentions(text,anchor,title):
        if not m.start:continue
        if m.role in ('inconsistent','tentative'):return None,True
        if m.role not in ('event','unknown'):continue
        if m.score<3:continue
        old = candidates.get((m.start,m.end))
        if not old or (not m.inferred,m.score)>(not old.inferred,old.score):
            candidates[m.start,m.end] = m
    if period:
        for m in EXPRESSION.finditer(text):
            if not m['short']:continue
            left,_ = ediciones.context(text,m)
            weekday = WEEKDAY.search(left)
            if not weekday or not CELEBRATES.search(left) or re.search(r'\bsalvo\b',left,re.I):continue
            try:start = evidencia.interval(m[0]+' de '+period.start[:4])[0]
            except ValueError:return None,True
            if str(start)!=period.start or DAYS[weekday[1].lower()]!=start.weekday():return None,True
    # El calendario de un mismo intervalo puede repetir el inicio o una sesión interior.
    ordered = sorted(candidates.values(),key=lambda m:(m.score,m.end-m.start),reverse=True)
    if not ordered or ordered[0].score<5:return None,False
    first = min(m.start for m in ordered)
    last = max(m.end for m in ordered)
    best = next((m for m in ordered if m.score>=5 and m.start==first and m.end==last),ordered[0])
    for m in ordered:
        if m==best:continue
        if best.start<=m.start<=m.end<=best.end:
            if m.start!=m.end and m.score>=5 and (best.start==m.start or best.end==m.end):return None,True
            continue
        if m.score>=5 or best.score-m.score<3:return None,True
    start,end = str(best.start),str(best.end)
    if start==end and isinstance(best.quote,str):
        # Una única franja rotulada junto a la fecha puede terminar de madrugada.
        night = re.search(r'\bHorari(?:o)?: de (?:1[89]|2[0-3]) h a [0-7] h\b',best.quote)
        if night:
            if typed:return None,True
            end = str(best.end+timedelta(days=1))
    if start<=max(str(descubrir.today()),day or ''):
        if not past or best.inferred or end>=str(descubrir.today()) or start<=(day or ''):return None,True
    fields = dict(start=(start,best.quote),end=(end,best.quote))
    if best.inferred and proof:fields['published'] = day,proof
    if best.course:fields['academicYear'] = best.course,best.course
    return (start,end,fields),False
