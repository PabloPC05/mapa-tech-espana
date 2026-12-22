"""Reproducción local de índices, convocatorias y programas. Sin depender de la red."""
from datetime import date
import json
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import db,programas,release,student,symposium


def page(url,html):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Agendas(TestCase):
    def setUp(self):
        for target in ['descubrir.today','seguimiento.today']:
            clock=patch(target,return_value=date(2026,12,22) if target.startswith('desc') else '2026-12-22')
            clock.start()
            self.addCleanup(clock.stop)
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.url='https://agenda.example.org/123/detail/hackathon-salud.html'
        self.src=dict(url=self.url,adapter='symposium_detail')
        self.obj={'@type':'Event','name':'Hackathon Salud','url':self.url,
                  'startDate':'2027-02-01','endDate':'2027-02-02',
                  'description':'Una invitación a estudiantes para mejorar la salud',
                  'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
                  'location':dict(name='Campus, Madrid, España',address=dict(addressLocality='Aula 206',addressCountry='ES'))}

    def test_academic_training_with_credits(self):
        item,=self.detail(name='Desarrollo de software',description='Curso para estudiantes de informática. Créditos ECTS\n 2')
        self.assertEqual(item['type'],'Talleres')

    def test_simultaneous_student_teams(self):
        sites='Simultáneamente en Facultad de Madrid, en Escuela de Sevilla y la Escuela de Bilbao'
        args=dict(name='Datathon abierto',description='Los equipos de estudiantes deberán resolver los retos.',
                  location=dict(name='Escuela, Sevilla, España',address=dict(addressCountry='ES',addressLocality=sites)))
        row,=self.detail(**args)
        self.assertEqual((row['city'],row['type']),('Sevilla','Hackathons'))
        self.assertEqual(row['place']['venue'],sites)
        self.assertNotIn('point',row['place'])
        args['location']['name']='Campus, Toledo, España'
        self.assertFalse(symposium.simultaneous_sites(args))
        self.assertFalse(symposium.audience_match('Los equipos de estudiantes y profesionales competirán.'))

    def detail(self,**changes):
        item=dict(self.obj,**changes)
        doc=page(self.url,'<script type="application/ld+json">'+json.dumps(item)+'</script>')
        symposium.detail(self.c,self.src,doc)
        return release.rows(self.c)['events']

    def test_literal_audience_with_nonbreaking_space(self):
        rows=self.detail(description='Dirigida a\u00a0Estudiantes de doctorado')
        self.assertEqual(len(rows),1)
        quote,body=self.c.execute("""SELECT quote,body FROM evidence JOIN documents ON document_sha256=digest
                        WHERE field_path='eligibility' AND event_id IS NOT NULL""").fetchone()
        self.assertEqual(quote,r'Dirigida a\u00a0Estudiantes')
        self.assertIn(quote,body)
        self.assertFalse(symposium.audience_match("Dirigida a\u00a0estudiantes y\nprofesionales"))
        self.assertFalse(symposium.audience_match("Dirigida a estudiantes. Everyone is welcome."))

    def test_professional_context_is_not_an_audience(self):
        for text in ['Dirigida a estudiantes de doctorado. Aplicaciones en ámbitos profesionales.',
                     'Una invitación a estudiantes para trabajar junto a profesionales.']:
            self.assertTrue(symposium.audience_match(text))
        for text in ['Dirigida a estudiantes de Madrid y profesionales', 'For students and professionals']:
            self.assertFalse(symposium.audience_match(text))

    def test_interest_is_not_targeting(self):
        for phrase in ('El curso resulta atractivo para estudiantes de física.',
                       'Puede ser de interés para estudiantes de lenguas.'):
            self.assertIsNone(symposium.audience_match(phrase))

    def test_reconsider_only_futures_still_in_index(self):
        other='https://agenda.example.org/1000/detail/removed.html'
        for link in (self.url,other):
            student.hold(self.c,'event',link,'eligibility_changed',dict(start='2027-02-01'))
        items=[self.url]+[f'https://agenda.example.org/{i}/detail/hackathon-nacional.html' for i in range(500,530)]
        xml='<urlset>'+''.join('<url><loc>'+a+'</loc></url>' for a in items)+'</urlset>'
        feed='https://agenda.example.org/sitemap.xml'
        with patch.object(student,'each') as each:
            symposium.index(self.c,dict(url=feed),(feed,xml,None))
            targets=[x['url']for x in each.call_args.args[1]]
            self.assertIn(self.url,targets)
            self.assertNotIn(other,targets)
            self.detail(description='Actividad general')
            symposium.index(self.c,dict(url=feed),(feed,xml,None))
            self.assertNotIn(self.url,[x['url']for x in each.call_args.args[1]])
            self.detail()
            self.assertFalse(self.c.execute("SELECT 1 FROM review_queue WHERE source=?",(self.url,)).fetchone())

    def test_requires_offline_local_student_target(self):
        for changes in [dict(description='Dirigido a estudiantes y profesionales'),dict(description='Hay descuentos para estudiantes'),dict(description='Abierto a todos'),
                        dict(eventAttendanceMode='https://schema.org/OnlineEventAttendanceMode'),
                        dict(location=dict(name='Centro educativo',address=dict(addressLocality='Madrid',addressCountry='ES'))),
                        dict(location=dict(name='Campus, Madrid, España',address=dict(addressCountry='MX'))),
                        dict(url='https://other.example.org/'),dict(name='Defensa de tesis sobre robótica')]:
            if 'url' in changes:
                with self.assertRaises(ValueError):self.detail(**changes)
            else:self.assertFalse(self.detail(**changes))

    def test_eligibility_lost_after_publication(self):
        self.assertEqual(len(self.detail()),1)
        self.assertFalse(self.detail(description='Seminario para profesionales'))
        self.assertEqual(self.c.execute("SELECT status FROM events").fetchone()[0],'quarantine')

    def test_offers_and_cancellation(self):
        offer=dict(availability='http://schema.org/InStock',url=self.url,validFrom='2027-01-01')
        record=self.detail(offers=[offer])[0]
        self.assertEqual(record['city'],'Madrid')
        self.assertNotEqual(record['registration'].get('status'),'open')
        updated=self.detail(offers=[dict(offer,validFrom='2026-11-01')])[0]
        self.assertEqual(updated['id'],record['id'])
        self.assertEqual(updated['registration']['status'],'open')
        self.assertFalse(self.detail(eventStatus='https://schema.org/EventCancelled'))

    def test_rotation_without_cross_domain_or_old_links(self):
        feed='https://agenda.example.org/sitemap.xml'
        urls=[self.url.replace('123',str(i)) for i in range(8)]
        links=urls+['https://other.example.org/555/detail/hackathon.html',self.url.replace('salud','2023')]
        xml='<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(
            '<url><loc>'+u+'</loc></url>' for u in links)+'</urlset>'
        def load(u):
            item=dict(self.obj,url=u,description='Sin información')
            return page(u,'<script type="application/ld+json">'+json.dumps(item)+'</script>')
        with patch.object(student,'document',side_effect=load) as read:
            for _ in range(2):symposium.index(self.c,dict(url=feed),(feed,xml,None))
            self.assertEqual({call.args[0] for call in read.call_args_list},set(urls))
            self.assertLessEqual(read.call_count,10)

    def test_final_distinct_from_qualifiers(self):
        src=dict(url='https://club.example.org/fases')
        body="""CyberLehia 2027 Fases de la competición
        Puede participar cualquier alumna o alumno de Centros Integrados de Formación Profesional de Euskadi.
        Primera fase (Online CTF): Del 14 al 18 de enero.
        Final: El 17 de marzo. Sede de la final: Bilbao .
        La inscripción estará abierta del 1 de diciembre de 2026 al 13 de enero de 2027.
        <a href="/registro">Inscríbete</a>"""
        for _ in range(2):programas.cyberlehia(self.c,src,page(src['url'],body))
        remote,record=sorted(release.rows(self.c)['events'],key=lambda x:x['start'])
        self.assertEqual((remote['type'],remote['modality'],remote['start'],remote['end'],remote.get('region')),
                         ('CTF','online','2027-01-14','2027-01-18','País Vasco'))
        self.assertIsNone(remote['city'])
        self.assertIsNone(remote['coords'])
        self.assertFalse(remote.get('place'))
        self.assertEqual((record['city'],record['start'],record['registration']['closes']),
                         ('Bilbao','2027-03-17','2027-01-13'))
        with self.assertRaises(ValueError):
            programas.cyberlehia(self.c,src,page(src['url'],body.replace('Bilbao','')))

    def test_workshops(self):
        src=dict(url='https://club.example.org/',location='https://campus.example.org/')
        body="""<h2>26 y 27 de enero de 2027</h2>
             <h3>XIV JORNADAS DE SEGURIDAD Y CIBERDEFENSA</h3>
             Organizan las Delegaciones de Estudiantes de la Escuela Politécnica Superior.
             Salón de Actos de la Escuela Politécnica Superior de la Universidad de Alcalá.
             <a href="/talleres">Talleres</a>"""
        workshop="""<h2>Talleres</h2>Dirigidos a estudiantes de la UAH.
             <h3>Viernes, 15 de enero de 2027</h3><span>12:00 · Aula A</span><h4>Workshop A</h4>
             <h3>Lunes, 18 de enero de 2027</h3><h4>Workshop sin sede</h4>
             <h3>Fecha por anunciar</h3><span>12:00 · Aula B</span><h4>Workshop B</h4>"""
        with patch('estilos.fetch',return_value=('Escuela Politécnica Superior. 28805 Alcalá de Henares (Madrid)',src['location'])),patch.object(
                student,'document',return_value=page(src['url']+'talleres',workshop)):
            programas.ciberseg(self.c,src,page(src['url'],body))
        a,b=release.rows(self.c)['events']
        self.assertEqual((a['startAt'],a['place']['venue']),('2027-01-15T12:00:00','Aula A'))
        self.assertEqual((b['start'],b['end']),('2027-01-26','2027-01-27'))

    def test_xhtml_same_id_only_conflicting_end_time(self):
        src=dict(url='https://eventos.uc3m.es/123/detail/robotica.html')
        target=src['url'].replace('/123/detail/','/agenda/show_event/123/')
        html="""<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE html><html>
        <ul class="ag_event"><li class="ag_title">Sesión Monográfica de robótica</li>
        <li class="ag_description">Destinatarios: Estudiantes UC3M Fecha: 21 de abril de 2027
        Hora: de 11:30 a 13:00 Campus: Leganés Aula: A</li>
        <li class="ag_date">Inicio: Miércoles, 21 abril 11:30 Fin: Miércoles, 21 abril 13:30</li>
        <li class="ag_place">Campus de la UC3M - Leganés</li></ul></html>"""
        with patch('estilos.fetch',return_value=(html,target)):
            doc=student.document(src['url'])
            with self.assertRaises(ValueError):symposium.detail(self.c,dict(url=src['url'].replace('123','124')),doc)
            symposium.detail(self.c,src,doc)
        record,=release.rows(self.c)['events']
        self.assertEqual(record['city'],'Leganés')
        self.assertNotIn('endAt',record)
        self.assertEqual(record['startAt'],'2027-04-21T11:30:00')
        self.assertEqual(self.c.execute("SELECT reason FROM review_queue").fetchone()[0],'time_disagreement')

        with self.assertRaises(ValueError):
            symposium.detail(self.c,src,(target+'?otro=1',doc[1],doc[2]))
        for old,new,reason in [('Fin:', 'Inicio:', 'date_review'),('Fecha:', 'Día:', 'date_review'),
                               ('Hora:', 'Modalidad: Online Hora:', 'modality_changed'),
                               ('Hora:', 'Cancelado. Hora:', 'status_review')]:
            symposium.detail(self.c,src,page(target,html.split('?>',1)[1].replace(old,new)))
            self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason=?",(reason,)).fetchone())
        second=src['url'].replace('123','124')
        symposium.detail(self.c,dict(url=second),page(target.replace('123','124'),html.split('?>',1)[1]))
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='possible_duplicate'").fetchone())
        self.assertFalse(release.rows(self.c)['events'])
        self.assertEqual(self.c.execute("SELECT status FROM events").fetchone()[0],'quarantine')

    def test_symposium_postponed_rescheduled(self):
        record,=self.detail()
        postponed,=self.detail(eventStatus='https://schema.org/EventPostponed')
        self.assertIsNone(postponed['start'])
        moved,=self.detail(eventStatus='https://schema.org/EventRescheduled',startDate='2027-03-01',endDate='2027-03-02')
        self.assertEqual((moved['id'],moved['start']),(record['id'],'2027-03-01'))
        self.detail(eventStatus='https://schema.org/EventRescheduled',startDate='TBD')
        self.assertEqual(self.c.execute("SELECT reason FROM review_queue").fetchone()[0],'date_review')

    def test_seedless_comparison_distinguishes_sessions(self):
        from medir_descubrimiento import compare
        demo=dict(id='control',type='Charlas',start='2027-01-21',end='2027-01-21',
                  name='Sesión',url=self.url,city='Leganés')
        second=dict(demo,id='detected',city='Getafe')
        result=compare([demo,second],[second,dict(demo,id='other',start='2027-01-20')],{'control'})
        self.assertEqual(result['coincidencias_automaticas'],1)
        self.assertEqual(result['editoriales_recuperados'],[])
        result=compare([demo,second],[dict(demo,id='new',url=self.url+'/')],{'control'})
        self.assertEqual(result['editoriales_recuperados'],['Sesión'])
        self.assertEqual(result['coincidencias_automaticas'],0)

    def test_title_as_positive_evidence(self):
        self.assertEqual(len(self.detail(name='Congreso Nacional de Estudiantes de Bellas Artes',description=None)),1)

    def test_explicit_distance_overrides_office_address(self):
        first=self.detail()[0]
        msg='Dirigida a estudiantes. Modalidad: Virtual. Lugar de impartición: Zoom.'
        for _ in range(2):
            event=self.detail(description=msg)[0]
            self.assertEqual((event['id'],event['modality'],event['region']),(first['id'],'online','España'))
            for field in ('city','coords','place'):self.assertFalse(event.get(field))
        self.assertFalse(self.detail(description='Dirigida a estudiantes. Modalidad: Virtual.'))

    def test_long_series_one_period(self):
        args=dict(endDate='2027-04-29',description='Liga de debate entre los estudiantes de la Universidad.')
        event=self.detail(**args)[0]
        self.assertEqual((event['end'],event['dateRangeOnly']),('2027-04-29',True))
        self.assertFalse(self.detail(endDate='2027-10-30'))

    def test_mixed_audience_does_not_qualify(self):
        self.assertFalse(self.detail(description='Una iniciativa dirigida a estudiantes y jóvenes titulados.'))
        self.assertTrue(self.c.execute("SELECT id FROM review_queue WHERE kind='event'").fetchone())

    def test_rotation_scales_without_repeating(self):
        feed='https://agenda.example.org/sitemap.xml'
        links=[self.url.replace('123',str(i)) for i in range(980)]
        xml='<urlset>'+''.join('<url><loc>'+u+'</loc></url>' for u in links)+'</urlset>'
        with patch.object(student,'document',side_effect=ValueError('fallo')),patch('builtins.print'):
            for _ in range(2):symposium.index(self.c,dict(url=feed),(feed,xml,None))
        self.assertEqual(self.c.execute("SELECT count(*) FROM monitored").fetchone()[0],48)
