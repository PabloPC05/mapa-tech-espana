"""Casos de control sin red con SQLite y los analizadores de producción."""
from datetime import date,datetime,timezone,timedelta
from unittest import TestCase
from unittest.mock import patch
import json
from bs4 import BeautifulSoup
import db,programas,rastreo,release,student


def page(url,html):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Crawl(TestCase):
    def setUp(self):
        for target in ['descubrir.today','seguimiento.today']:
            clock=patch(target,return_value=date(2026,12,22) if target.startswith('desc') else '2026-12-22')
            clock.start()
            self.addCleanup(clock.stop)
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.base='https://club.example.org/'
        self.org=student.organization(self.c,(self.base,'Club de estudiantes',None),
                             'Club','Club','Club de estudiantes','UPC','Barcelona',[self.base])
        self.src=dict(self.c.execute("SELECT * FROM organization_channels").fetchone(),name='Club')
        self.url=self.base+'eventos/concurso'
        self.audience=(self.base,'Para estudiantes','estudiantes')

    def events(self):
        return release.rows(self.c)['events']

    def test_round_robin_persistent(self):
        links=''.join(f'<a href="eventos/{i}">Taller</a>' for i in range(14))
        visited=[]
        def get(target):
            if target==self.base:return page(target,links)
            visited.append(target)
            return page(target,'')
        with patch.object(student,'document',side_effect=get):
            for _ in range(3):
                student.setup(self.c)
                student.channels(self.c,dict(events=[]))
            self.assertEqual(len(set(visited)),14)
            self.assertEqual(len(visited),18)
            self.c.execute("UPDATE organization_channels SET enabled=0")
            student.channels(self.c,dict(events=[]))
            self.assertEqual(len(visited),18)

    def jsonld(self,dates,**extra):
        template={'@type':'Event','name':'Taller de Linux','url':self.url,
                  'location':{'address':{'addressLocality':'Barcelona','addressCountry':'ES'}}}
        data=[dict(template,startDate=day,**extra) for day in dates]
        html='<script type="application/ld+json">'+json.dumps(data)+'</script>'
        student.structured(self.c,self.src,page(self.url,html))

    def test_reschedule_without_duplicate_and_stable_revision(self):
        self.jsonld(['2027-01-21'])
        first=self.events()[0]
        self.jsonld(['2027-02-01'])
        self.jsonld(['2027-02-01'])
        self.assertEqual([(e['id'],e['start']) for e in self.events()],[(first['id'],'2027-02-01')])
        self.assertEqual(self.c.execute("SELECT count(*) FROM revisions WHERE event_id=? AND actor='student'",(first['id'],)).fetchone()[0],2)

    def test_distinct_sessions_and_explicit_change(self):
        self.jsonld(['2027-01-21','2027-01-22'])
        self.jsonld(['2027-01-23'],eventStatus='EventRescheduled',previousStartDate='2027-01-22')
        self.assertEqual([x['start'] for x in self.events()],['2027-01-21','2027-01-23'])
        self.jsonld(['2027-01-21'],eventStatus='EventCancelled')
        self.assertEqual([x['start'] for x in self.events()],['2027-01-23'])

    def test_calendar_from_club_and_cancellation(self):
        landing='<link type="text/calendar" href="/club.ics"><a href="https://otro.example.org/t.ics">agenda</a>'
        with patch.object(student,'document',return_value=page(self.base,landing)):
            student.channels(self.c,dict(events=[]))
        channels=self.c.execute("SELECT url FROM organization_channels WHERE kind='ical'").fetchall()
        self.assertEqual([r[0] for r in channels],[self.base+'club.ics'])
        def apply(day,status):
            feed=f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:42
SUMMARY:Taller de programación en Python
URL:{self.url}
DTSTART:202701{day}T170000
STATUS:{status}
LOCATION:Barcelona, España
END:VEVENT
END:VCALENDAR"""
            with patch('conectores.fetch',return_value=(feed,channels[0][0])),patch.object(student,'document',return_value=page(self.base,landing)):
                student.channels(self.c,dict(events=[]))
        apply(20,'CONFIRMED')
        ident=self.events()[0]['id']
        apply(21,'CONFIRMED')
        self.assertEqual([(r['id'],r['start']) for r in self.events()],[(ident,'2027-01-21')])
        apply(21,'CANCELLED')
        self.assertFalse(self.events())

    def test_failed_scrape_keeps_public_record(self):
        self.jsonld(['2027-01-21'])
        with patch.object(student,'document',side_effect=TimeoutError):
            student.channels(self.c,dict(events=[]))
        self.assertEqual(len(self.events()),1)
        self.assertEqual(rastreo.metrics(self.c,{'events':[]})['fuentes_con_error'],1)

    def test_retry_backoff_and_watch(self):
        stamp=datetime(2027,1,1,tzinfo=timezone.utc)
        self.c.execute("INSERT INTO monitored VALUES(?,?,?,NULL,?,3)",(self.url,'event',stamp.isoformat(),'TimeoutError'))
        config=dict(events=[dict(id='new',url=self.url)],watch=[dict(url=self.base,adapter='mlh')])
        self.assertEqual([k for k,_ in rastreo.due(self.c,config,stamp+timedelta(minutes=90))],['watch'])
        self.assertEqual([k for k,_ in rastreo.due(self.c,config,stamp+timedelta(hours=3))],['events','watch'])

    def test_registration_not_inferred_from_ambiguous_links(self):
        def read(html):return rastreo.registration(page(self.base,html)[2],self.base)
        form='<a href="/registro">Formulario de inscripción</a>'
        self.assertEqual(read(form)[0],self.base+'registro')
        self.assertIsNone(read(form+'<a href="/otro">Registro</a>'))
        self.assertIsNone(read('<a href="/form?token=privado">Registro</a>'))
        self.assertIsNone(read('<a href="/registro">Inscripción cerrada</a>'))

    def first(self,rows):
        blocks=''.join(f"""<div class="elementor-accordion-item"><div class="elementor-tab-title">FLL {label} – 9 marzo</div>
            <table><tr><td>FIRST LEGO League Challenge</td><td>{stamp}</td></tr>
            <tr><td>FIRST LEGO League Explore</td><td>{stamp}</td></tr></table>
            DIRECCIÓN DE CELEBRACIÓN: {address} CONTACTO</div>""" for label,stamp,address in rows)
        programas.first_calendar(self.c,page(self.url,'2026/27 #temporada '+blocks),self.audience)

    def test_locations_dates_consolidation(self):
        address='Campus, Calle Doctor Fleming, 30202 Cartagena, Murcia'
        self.first([('Murcia','9 de marzo de 2027',address),('Murcia II','09 marzo 2027 (Tarde)',address),
                    ('Andorra','9 marzo 2027','AD500 Andorra la Vella'),('Madrid','Pendiente','Pendiente'),
                    ('Online','9 marzo 2027','Online'),('Madrid','31 febrero 2027','Campus')])
        self.assertEqual([(r['city'],r['start']) for r in self.events()],[('Cartagena','2027-03-09')])
        self.first([('Murcia','11 marzo 2027',address)])
        self.assertEqual([r['start'] for r in self.events()],['2027-03-11'])
        self.assertEqual(self.c.execute("SELECT count(*) FROM review_queue").fetchone()[0],2)

    def test_national_final(self):
        text='CanSat desafía a estudiantes a lanzar un mini satélite. La Final Nacional CanSat 2027 tendrá lugar en Granada los días 12 y 13 de mayo de 2027.'
        programas.cansat(self.c,{},page(self.url,text))
        self.assertEqual([(x['start'],x['end']) for x in self.events()],[('2027-05-12','2027-05-13')])

    def test_awards_require_same_course_and_student_team(self):
        url=self.base+'curso-2025-2026/premios'
        text='PROYECTOS GANADORES 1º Premio DEMO 2º Premio PROYECTO NOTA DE PRENSA Alicante. Lunes, 2 de marzo de 2026 Ideas Aula Emprende 2025-2026'
        result=page(url,text)
        with self.assertRaises(ValueError):programas.award_projects(self.c,result,page(url,'Premios universitarios'))
        self.assertFalse(release.rows(self.c)['startups'])
        rules=page(self.base+'bases','Desarrollar una idea de equipo, que estará formado por 3, 4 o 5 estudiantes matriculados en cualquier grado o estudio propio de la UA')
        for _ in range(2):programas.award_projects(self.c,result,rules)
        self.assertEqual([s['name'] for s in release.rows(self.c)['startups']],['DEMO','PROYECTO'])
        self.assertTrue(all(len(s['sources'])==2 for s in release.rows(self.c)['startups']))

    def test_bad_evidence_prevents_publication(self):
        self.jsonld(['2027-01-21'])
        rastreo.verify_documents(self.c)
        self.c.execute("UPDATE documents SET body='otro contenido'")
        with self.assertRaisesRegex(ValueError,'fuente de evidencia'):
            rastreo.verify_documents(self.c)

    def test_same_title_different_times(self):
        self.jsonld(['2027-01-21'])
        row=self.events()[0]
        with self.assertRaisesRegex(ValueError,'Sesión repetida'):
            rastreo.audit_records(dict(events=[row,row]))
        rastreo.audit_records(dict(events=[row,dict(row,startAt='2027-01-21T17:00:00')]))

    def test_resolved_balearic_venues_and_conflicting_postal(self):
        url='https://olimpiadainformatica.uib.es/'
        title='Olimpíada Informàtica de les Illes Balears'
        main=page(url,title+' se celebrará el día 22 de enero de 2027 en el campus de Mallorca y las sedes de Eivissa-Formentera y Menorca <a href="/localizacion/">Sedes</a>')
        second=page(url+'localizacion/','Ubicación Campus de Mallorca: Centro A – Calle Uno. 07122 Palma. Seu d’Eivissa i Formentera: Centro B – Calle Dos. 07800 Eivissa. Seu de Menorca: Prueba – Calle Tres. 28000 Madrid.')
        with patch.object(student,'document',return_value=second):
            programas.regional_sites(self.c,dict(name=title,index=self.url,audience=self.audience),main)
        self.assertEqual({e['city']for e in self.events()},{'Palma','Eivissa'})

    def test_workshops_require_own_date_and_registration(self):
        url=self.base+'programa/'
        main=page(self.base,'<a href="/programa/">STEM4Girls</a>')
        source=page(url,'Universidad Carlos III de Madrid. Talleres científicos y tecnológicos a niñas y jóvenes de ESO. '
                'Todos los talleres se impartirán en el campus de Leganés el viernes 5 de febrero de 2027. '
                '<div><h2>Robótica (AFORO COMPLETO)</h2>Fecha: 5 de febrero de 2027. <a href="/registro">Inscripción</a></div>'
                '<div><h2>Programación</h2>Fecha: 3 de enero de 2026.</div>')
        with patch.object(student,'document',return_value=source):
            programas.uc3m(self.c,{},main)
        self.assertEqual([(r['name'],r['registration']['status'])for r in self.events()],[('Robótica','soldout')])

    def test_multiple_slots_same_day(self):
        for _ in range(2):
            self.jsonld(['2027-01-21T11:00:00+01:00','2027-01-21T13:00:00+01:00'])
        self.assertEqual(len(self.events()),2)

    def test_explicit_rescheduling_is_idempotent(self):
        self.jsonld(['2027-01-20'])
        for _ in range(2):
            self.jsonld(['2027-02-02'],previousStartDate='2027-01-20',eventStatus='EventRescheduled')
        self.assertEqual(len(self.events()),1)
        self.assertEqual(self.c.execute('SELECT count(*) FROM review_queue').fetchone()[0],0)

    def test_deadlines_never_become_event_dates(self):
        src=dict(id='test',name='Demo',city='Madrid',quote='estudiantes',dateMode='day')
        info='Demo de estudiantes, Madrid. Inscripciones hasta el 18 de febrero de 2027.'
        student.event(self.c,src,page(self.url,info))
        self.assertFalse(self.events())
        student.event(self.c,src,page(self.url,info+' Se celebra el 25 de febrero de 2027.'))
        item=self.events()[0]
        self.assertEqual(item['start'],'2027-02-25')
        self.assertEqual(item['registration']['closes'],'2027-02-18')
        self.assertNotIn('status',item['registration'])
        self.assertEqual(rastreo.registration_dates(info+' Cierre de inscripciones el 15 de febrero de 2027.')[0],{})
