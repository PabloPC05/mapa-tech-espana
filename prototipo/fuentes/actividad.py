"""Actividad propia fechada, separada de la vigencia en un registro."""
from datetime import date, datetime, timedelta
from time import monotonic
import json
import re

import estilos
import hygiene
import student
import turnos
from event_schema import activity_cutoff, review_cutoff


def valid_day(value, today):
    try:
        if value and date.fromisoformat(value).isoformat()==value and value<=today:
            return value
    except (ValueError,TypeError):
        pass


def evidence(c,today):
    """Una lectura por tabla. No contar altas, visitas, convocatorias futuras ni bajas."""
    since=review_cutoff(today)
    records={(org,url) for org,url,seen in c.execute('SELECT organization_id,url,seen FROM directory_presence')
             if since<=seen[:10]<=today}
    listed={org for org, in c.execute("""SELECT organization_id FROM cb_registry
        WHERE misses<2 AND reviewed BETWEEN ? AND ?""",(since,today))}
    # Las redes antiguas acreditaron la pertenencia sin rellenar directory_presence.
    records.update((org,url) for org,url in c.execute("""SELECT e.organization_id,e.source_url FROM evidence e
        JOIN monitored m ON m.url=e.source_url AND m.kind IN ('ceet','ceune','best','euroavia')
        WHERE e.field_path='eligibility' AND e.organization_id IS NOT NULL
        AND date(e.fetched_at) BETWEEN ? AND ?""",(since,today)))
    days={}
    for org,day,url in c.execute("""SELECT a.organization_id,a.day,e.source_url FROM activity a
            JOIN events e ON e.id=a.event_id
            WHERE e.state IN ('confirmed','past') AND e.status IN ('active','archived')
            AND e.verified_at IS NOT NULL AND e.start=a.day AND a.day<=?
            AND e.organization_id=a.organization_id
            UNION ALL
            SELECT r.organization_id,e.start,e.source_url FROM event_organizations r JOIN events e ON e.id=r.event_id
            WHERE r.role IN ('organizer','coorganizer') AND e.state IN ('confirmed','past')
            AND e.status IN ('active','archived') AND e.verified_at IS NOT NULL AND e.start<=?""",(today,today)):
        if valid_day(day,today) and day>days.get(org,('',None))[0]:
            days[org]=(day,url)
    editions={}
    year=today[:4]
    course=int(year)-(today[5:7]<'09')
    courses={}
    for org,url,field,quote,value,verified in c.execute("""SELECT o.id,e.source_url,e.field_path,e.quote,
            json_extract(e.value_json,'$'),o.verified_at FROM evidence e
            JOIN organizations o ON o.id=e.organization_id WHERE o.status='active'
            AND e.field_path IN ('network','scope','directory_status')"""):
        if not verified or not since<=verified[:10]<=today:continue
        if field=='network' and value in ('formula','eurobot'):
            # El listado de participantes acredita el año, nunca un día de competición.
            if quote in (f'FSS {year} Participant Teams List',f'Participantes {year}'):
                editions[org]=year
            continue
        records.add((org,url))
        term=re.search(r'\b(20\d\d)[-/](?:20)?(\d\d)\b',quote or '')
        if term and int(term[2])==(int(term[1])+1)%100:
            courses.setdefault((org,url),set()).add(int(term[1]))
    listed.update(org for org,url in records if (org,url) not in courses or course in courses[org,url])
    return listed,days,editions


def annotate(item,row,sources,today,proof):
    listed,days,editions=proof
    org=row['id']
    day=valid_day(row['last_activity_at'],today)
    if org in days and days[org][0]>=(day or ''):
        day,url=days[org]
        estilos.host(url)
        sources[url].add('lastActivityAt')
    item['lastActivityAt']=day
    if day and activity_cutoff(today)<day:
        item['activityStatus']='confirmed'
    elif org in editions:
        item.update(activityStatus='confirmed',activityEdition=editions[org])
    else:
        item['activityStatus']='listed' if org in listed else None


def push(rows,login,stamp):
    """GitHub Events. Descartar actividad ajena, borrados de rama y perfiles personales."""
    if not isinstance(rows,list):raise ValueError('Respuesta de GitHub sin lista')
    for row in rows:
        if row.get('type')!='PushEvent' or row.get('public') is not True:continue
        repo=row['repo']['name']
        if not re.fullmatch(re.escape(login)+r'/[\w.-]+',repo,re.I):continue
        data=row['payload']
        head=data.get('head','')
        if not re.fullmatch('[a-f0-9]{40}',head) or head in ('0'*40,data.get('before')):continue
        if not data.get('ref','').startswith('refs/heads/'):continue
        instant=datetime.fromisoformat(row['created_at'].replace('Z','+00:00'))
        if not instant.tzinfo or instant>stamp:continue
        day=hygiene.local_day(instant)
        if day<=activity_cutoff(hygiene.local_day(stamp)):continue
        url=f'https://github.com/{repo}/commit/{head}'
        # Del objeto original se conserva solo la prueba, nunca actor ni mensaje.
        raw=json.dumps(dict(type=row['type'],public=True,repo=dict(name=repo),
                            created_at=row['created_at'],payload=dict(head=head)),sort_keys=True)
        selector=f'https://api.github.com/orgs/{login}/events?per_page=30 PushEvent[payload.head={head}].created_at'
        return day,(url,raw,selector)


def github(c):
    """Un único perfil de organización verificado por turno, como máximo una vez por semana."""
    stamp=datetime.fromisoformat(student.now())
    ch=c.execute("""SELECT ch.* FROM organization_channels ch JOIN organizations o ON o.id=ch.organization_id
        WHERE o.status='active' AND ch.kind='github' AND ch.verified_at IS NOT NULL AND ch.enabled
        AND (ch.next_check_at IS NULL OR julianday(ch.next_check_at)<=julianday(?))
        AND NOT EXISTS(SELECT 1 FROM organization_channels other WHERE other.kind='github'
            AND other.enabled AND lower(rtrim(other.url,'/'))=lower(rtrim(ch.url,'/'))
            AND other.organization_id!=ch.organization_id)
        ORDER BY julianday(ch.next_check_at),ch.id LIMIT 1""",(stamp.isoformat(),)).fetchone()
    if not ch:return
    match=re.fullmatch(r'https://github\.com/([a-zA-Z0-9-]{1,39})/?',ch['url'])
    due=(stamp+timedelta(days=7)).isoformat()
    if not match:
        c.execute('UPDATE organization_channels SET next_check_at=? WHERE id=?',(due,ch['id']))
        return
    url=f'https://api.github.com/orgs/{match[1]}/events?per_page=30'
    src=dict(url=url,adapter='github_activity')
    try:
        with turnos.until(monotonic()+4):
            body,_=estilos.fetch(url,volatile=True,allow=lambda u:u in (url,'https://api.github.com/robots.txt'))
            found=push(json.loads(body),match[1],stamp)
    except turnos.Deferred:
        return
    except Exception as exc:
        student.monitored(c,src,exc)
        found=None
    else:
        student.monitored(c,src,None)
    c.execute('UPDATE organization_channels SET next_check_at=? WHERE id=?',(due,ch['id']))
    if found:
        day,doc=found
        org=ch['organization_id']
        student.proof(c,'organization',org,doc,'lastActivityAt',day,doc[1])
        c.execute("""UPDATE organizations SET last_activity_at=?,activity_state='active'
            WHERE id=? AND coalesce(last_activity_at,'')<?""",(day,org,day))
