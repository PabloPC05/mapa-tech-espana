"""Fechas previstas en páginas de una sola edición, separadas de las confirmadas."""
from datetime import date
from html import unescape
import re
from descubrir import MONTHS
from estilos import norm

MONTH='('+'|'.join(MONTHS)+')'
RANGE=re.compile(r'\bdel (\d{1,2}) al (\d{1,2}) de '+MONTH+r' de (20\d\d)\b',re.I)
APPROX=re.compile(r'(?:próximamente|fecha prevista|edición prevista)\s*[·:–-]?\s*(?:en )?'+MONTH+r' (?:de )?(20\d\d)\b',re.I)


def enrich(event,html,url,today):
    if event.get('sharedPage') or event.get('type')!='Hackathons':
        return event
    # Incluir el texto alternativo de aplicaciones JS sin procesar sus scripts.
    body=re.sub(r'<(script|style|svg)\b[^>]*>.*?</\1>', ' ',html,flags=re.I|re.S)
    text=' '.join(unescape(re.sub('<[^>]+>',' ',body)).split())[:12000]
    title=re.search(r'<title[^>]*>(.*?)</title>',body,re.I|re.S)
    if not title or norm(event['name'].split(' · ')[0]) not in norm(unescape(title[1])):
        return event
    result=dict(event)
    if event.get('start'):
        for k in ('expectedMonth','expectedStart','expectedEnd','expectedSource','expectedQuote','expected'):
            result.pop(k,None)
        return result
    found=[]
    confirmed=[]
    for match in RANGE.finditer(text):
        context=text[max(0,match.start()-65):match.start()].lower()
        if re.search('inscrip|registro|solicitud|plazo',context):
            continue
        definite=event.get('osixAction') and re.search(r'(?:se celebrará|tendrá lugar|fechas confirmadas)\s*:?\s*$',context) and not re.search('previst|estimad|provisional',context)
        if not definite and not re.search(r'(?:previst[ao]|provisional|estimad[ao])\s*:?\s*$',context):
            continue
        a,b,month,year=match.groups()
        try:
            days=[date(int(year),MONTHS.index(month.lower())+1,int(d)).isoformat() for d in (a,b)]
        except ValueError:
            continue
        if days[0]<=days[1] and days[1]>=today:
            if definite:
                confirmed.append((days,match[0]))
                continue
            found.append(dict(expectedMonth=days[0][:7],expectedStart=days[0],expectedEnd=days[1],
                              expected='Previsto '+match[0].lower(),expectedQuote=match[0]))
    if len(confirmed)==1 and not found:
        (start,end),quote=confirmed[0]
        if start[:4]==(event.get('expectedMonth') or start)[:4]:
            result.update(start=start,end=end,evidence=dict(source=url,quote=quote))
            for key in ('expected','expectedMonth','expectedStart','expectedEnd','expectedSource','expectedQuote'):
                result.pop(key,None)
            return result
    if not found:
        for match in APPROX.finditer(text):
            month,year=match.groups()
            key=f'{year}-{MONTHS.index(month.lower())+1:02d}'
            if key>=today[:7] and not re.search('inscrip|registro',text[max(0,match.start()-40):match.start()],re.I):
                found.append(dict(expectedMonth=key,expected=f'{month.capitalize()} de {year} · Día por confirmar',expectedQuote=match[0]))
    if len(found)==1:
        result.pop('expectedStart',None)
        result.pop('expectedEnd',None)
        result.update(found[0],expectedSource=url)
    return result


def osix_page(html,url,today):
    """Descubrir convocatorias en subdominios oficiales sin exigir JSON-LD."""
    from urllib.parse import urlsplit
    from geografia import coords, CITY_KEYS
    from organizaciones import REGIONES
    source=urlsplit(url)
    domain=source.hostname or ''
    if not domain.endswith('.osix.tech') or source.path not in ('','/') or source.scheme!='https':
        return
    title=re.search(r'<title[^>]*>(.*?)</title>',html,re.I|re.S)
    if not title or not re.search(r'\bhackath[oó]n\b',title[1],re.I):
        return
    name=re.split(r'[.|]| [–—-] ',unescape(title[1]))[0].strip()
    if not 3<=len(name)<=90 or not norm(name).startswith(norm(domain.split('.')[0])):
        return
    body=re.sub(r'<(script|style|svg)\b[^>]*>.*?</\1>', ' ',html,flags=re.I|re.S)
    text=' '.join(unescape(re.sub('<[^>]+>',' ',body)).split())
    descriptions=' '.join(re.findall(r'<meta [^>]*name="description"[^>]*content="([^"]+)"',body,re.I))
    if not re.search(r'\b(?:organiza|organizado por) OSIX\b',text+' '+descriptions,re.I):
        return
    # Usar el municipio anunciado en la descripción o la región expresa del título.
    regions=[region for region in REGIONES if re.search(r'\ben '+re.escape(region)+r'\b',title[1],re.I)]
    town=re.search(r'Universidad de ([^.,;]+)',descriptions)
    city=CITY_KEYS.get(norm(town[1])) if town else None
    if not city and len(regions)!=1:
        return
    event=dict(name=name,type='Hackathons',url=url,origin=domain,organizer='OSIX Tech',
               organizerUrl='https://osix.tech/',organizerSource=url,osixAction=True,
               city=city,coords=coords(city,{}) if city else None,start=None,end=None)
    if len(regions)==1:event['region']=regions[0]
    result=enrich(event,html,url,today)
    if result.get('expectedMonth') or result.get('start'):
        return result
