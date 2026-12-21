"""Contrastes de ediciones anteriores y recintos reutilizables."""
import json
from pathlib import Path
import estilos

def review_locations(c, put, geocode=False):
    # Las correcciones pertenecen a una edición. Respetar cambios posteriores de sede.
    checks={(r['url'],r['start']):r for r in json.loads(Path(__file__).with_name('contrastes.json').read_text())}
    venues={}
    for v in c.execute('''SELECT v.*,m.name AS city FROM venues v JOIN municipalities m
                        ON m.id=v.municipality_id WHERE v.longitude IS NOT NULL'''):
        key=estilos.norm(v['city']),v['normalized_name']
        # Homónimos sin dirección inequívoca requieren revisión.
        venues[key]=None if key in venues else dict(venue=v['name'],address=v['address'],
            point=[v['longitude'],v['latitude']],venueSource=v['source_url'])
    locations={(r['event_id'],r['start_date']):json.loads(r['details'])
               for r in c.execute('SELECT * FROM legacy_venues')}
    reviewed={row['id']:json.loads(row['original']) for row in c.execute('SELECT * FROM seeds')}
    for row in c.execute("SELECT * FROM events WHERE status IN ('pending','active') AND state IN ('confirmed','pending')").fetchall():
        e=json.loads(row['payload'])
        place=e.get('place') or {}
        seed=reviewed.get(e['id'],{})
        if seed.get('start')==e['start']:
            known=seed.get('place',{})
            if place.get('address') in known.get('aliases',[]) and not place.get('point'):
                e['place']=place=dict(known)
            # Algunas fichas marcan la hora de pared local como UTC en JSON-LD.
            if seed.get('timeZoneCorrection'):
                for field in ('startAt','endAt'):
                    raw=e.get(field) or ''
                    if raw.endswith(('+00:00','Z')) and raw[:16]==str(seed.get(field))[:16]:
                        e[field]=seed[field]
        # La edición debe identificar explícitamente el recinto, incluso en años posteriores.
        venue=venues.get((estilos.norm(e.get('city') or ''),estilos.norm(place.get('venue') or '')))
        if venue and not place.get('point') and place.get('source') and (
                not place.get('address') or estilos.norm(place['address'])==estilos.norm(venue['address'])):
            e['place']=place={**venue,**place,'point':venue['point']}
            e['venueSource']=venue['venueSource']
        record=locations.get((e['id'],e['start']))
        if record and 'point' not in record:
            venue=venues.get((estilos.norm(e.get('city') or ''),estilos.norm(record['venue'])))
            record={**venue,**record} if venue else None
        if record and record['start']==e['start'] and not place.get('point'):
            if place.get('address') and estilos.norm(place['address'])!=estilos.norm(record['address']) and place['address'] not in record.get('aliases',[]):continue
            e['place']={k:v for k,v in record.items() if k not in ('start','city','venueSource','aliases')}
            e['venueSource']=record['venueSource']
            if record.get('city'):e.update(city=record['city'],coords=record['point'])
        check=checks.get((e['url'],e['start']),{})
        if check.get('verifiedDetail') and e.get('listingUrl')==e.get('detailSource'):
            e['detailSource']=e['url']
            if place.get('source')==e.get('listingUrl'):place['source']=e['url']
        for field in ('organizer','organizerSource','organizerUrl'):
            if check.get(field):e[field]=check[field]
        if check.get('officialUrl'):e['officialUrl']=check['officialUrl']
        if check.get('ignoreRegistrationFrom') and e.get('registration',{}).get('source')==check['ignoreRegistrationFrom']:
            e.pop('registration')
        if geocode and e.get('place') and not e['place'].get('point'):
            from portales import enriquecer
            e=enriquecer(e)
        if e!=json.loads(row['payload']):
            put(c,e,checked=row['checked'])
            c.execute('UPDATE events SET due=?,failures=?,error=? WHERE id=?',(row['due'],row['failures'],row['error'],row['id']))
