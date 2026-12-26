"""Recortes de índices, agendas y portadas públicas del 26-12-2026."""
from datetime import datetime, timedelta, timezone
import json
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import agregadores
import comunidades_locales as local
import db
import descubrir
import descubridores
import estilos
import student


# Portadas verificadas también completas en la copia de medición. Solo título y dominio.
NEGATIVES = [
    ('www.telefonica.com', 'Telefónica', 'Telefónica: compañía líder en telecomunicaciones'),
    ('www.santander.com', 'Santander', 'Santander Corporate Website'),
    ('www.bbva.com', 'BBVA', 'BBVA | Acompañar tu voluntad de llegar más lejos | Banco BBVA'),
    ('www.indracompany.com', 'Indra Group', 'Indra Group | Home'),
    ('www.esri.es', 'Esri España', 'Esri España | Líder en software GIS y soluciones geoespaciales'),
    ('www.plainconcepts.com', 'Plain Concepts', 'Plain Concepts | From Thought to Value'),
    ('www.cabify.com', 'Cabify', 'La ciudad es tuya. Viaja con nosotros | Cabify'),
    ('www.caixabank.com', 'CaixaBank', 'Portal web corporativo | CaixaBank'),
    ('www.seat.es', 'SEAT', 'SEAT Coches, ofertas y noticias - Configurador y prueba'),
    ('www.ironhack.com', 'Ironhack', 'Learn Web Development, Data Analytics, Cybersecurity & UX/UI Design | Ironhack'),
    ('www.thebridge.tech', 'The Bridge', 'The Bridge | Upskilling en IA para profesionales y empresas'),
    ('www.upgrade-hub.com', 'Upgrade Hub', 'Upgrade Hub | Formación en IA, datos y tecnología'),
    ('www.lewagon.com', 'Le Wagon', 'Coding Bootcamp | Le Wagon'),
    ('www.tokioschool.com', 'Tokio School', 'Tokio School – Centro de formación en nuevas tecnologías'),
    ('www.masterd.es', 'MasterD', 'MasterD: Oposiciones, Cursos y FP'),
    ('www.keepcoding.io', 'KeepCoding', 'Los Mejores Bootcamps Online | KeepCoding'),
    ('www.tajamar.es', 'Tajamar', 'Colegio concertado Madrid | TAJAMAR #Libresypunto'),
    ('www.barcelona.cat', 'Ajuntament de Barcelona', 'El portal web oficial de Barcelona | Ajuntament de Barcelona'),
    ('www.zaragoza.es', 'Ayuntamiento de Zaragoza', 'La Web de la Ciudad de Zaragoza. Ayuntamiento de Zaragoza'),
    ('www.valencia.es', 'Ayuntamiento de la ciudad de Valencia', 'Portal del Ayuntamiento de la ciudad de Valencia - València'),
    ('www.sevilla.org', 'Ayuntamiento de Sevilla', 'Ayuntamiento de Sevilla'),
    ('www.vigo.org', 'Concello de Vigo', 'Concello de Vigo. Web oficial da cidade de Vigo'),
    ('www.coruna.gal', 'Concello da Coruña', 'Concello da Coruña'),
    ('www.juntadeandalucia.es', 'Junta de Andalucía', 'Junta de Andalucía - Portal oficial'),
    ('www.comunidad.madrid', 'Comunidad de Madrid', 'Comunidad de Madrid |'),
    ('www.aticco.com', 'Aticco', 'Espacios de coworking y trabajo | Aticco'),
    ('www.coworkingspain.es', 'Coworking Spain', 'Coworking Spain | Coworking y oficinas compartidas en España'),
    ('www.impacthub.net', 'Impact Hub', 'Home | Impact Hub'),
    ('www.loomic.es', 'LOOMIC', 'Desarrollo de software e integración en Málaga | LOOMIC'),
    ('www.utopicus.es', 'Utopicus', 'Utopicus | Espacios de Trabajo Flexibles, Oficinas Privadas, Coworking y Salas de Reunión, Formación y Eventos., Coworking, Salas de Reunión'),
]
INDEX = 'https://directory.communitybuilders.dev/data/communities.json'
HOME = 'https://xauendevs.io/'
AGENDA = 'https://www.xauendevs.io/eventos'
ROW = dict(name='XauenDevs',status='active',communityType='tech-meetup',eventFormat='hybrid',
           locations=[dict(name='Jaén')],communityUrl=HOME)
PROFILE = """<title>XauenDevs 🫒 Desarrollo en Jaén</title>
<h1>La comunidad de desarrollo de Jaén.</h1>Abierta a cualquiera con ganas de aprender.
<p>XauenDevs nace en 2017 como comunidad de desarrolladores de software de Jaén
y desde 2025 es una asociación sin ánimo de lucro inscrita en el Registro de Asociaciones de Andalucía.</p>
<a href="/eventos">Agenda</a>"""
MEETINGS = """<title>Eventos tech en Jaén · XauenDevs</title>
Nuestras Pivo&Code y las charlas, meetups y talleres de otras comunidades, todo en un mismo sitio.
<h2>Charlas anteriores</h2><a data-event-organizer="XauenDevs" data-past-event=""
href="/eventos/tu-rol-ha-cambiado-nuevas-competencias-y-consecuencias">
<time datetime="2026-11-20T18:00:00.000Z"><span>20 nov 2026</span></time>
<h3>Tu rol ha cambIAdo: Nuevas competencIAs y consecuencIAs</h3></a>"""
GROUP = {'@type':'Organization','name':'XauenDevs','url':HOME}
EVENT = {'@type':'Event','organizer':GROUP,'name':'Tu rol ha cambIAdo','url':AGENDA,
         'location':{'@type':'Place','address':{'addressCountry':'ES','addressLocality':'Jaén'}},
         'startDate':'2026-11-20'}


def doc(url,html):
    soup = BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


def ld(row):
    return '<script type="application/ld+json">'+json.dumps(row)+'</script>'


class Local(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        local.setup(self.c)
        self.clock = datetime(2026,12,26,tzinfo=timezone.utc)
        for obj,key,fn in [(student,'now',lambda:self.clock.isoformat()),(descubrir,'today',lambda:self.clock.date())]:
            p = patch.object(obj,key,fn)
            p.start()
            self.addCleanup(p.stop)
        self.pages = {INDEX:json.dumps([ROW]),HOME:PROFILE,AGENDA:MEETINGS}
        self.config = dict(comunidades_locales=[dict(url=INDEX,adapter='community_builders')])

    def crawl(self,hours=0):
        self.clock += timedelta(hours=hours)
        calls = []
        def read(url,*,allow):
            self.assertTrue(allow(url))
            self.assertFalse(allow('https://instagram.com/'))
            calls.append(url)
            return self.pages[url],('https://www.xauendevs.io/' if url==HOME else url)
        with patch.object(estilos,'fetch',side_effect=read):
            self.stats = agregadores.refresh(self.c,self.config)
        return calls

    def count(self,table='organizations'):
        return self.c.execute('SELECT count(*) FROM '+table).fetchone()[0]

    def test_calendar_evidence_and_rotation(self):
        self.assertEqual(self.crawl(),[INDEX,HOME,AGENDA])
        self.assertEqual(self.crawl(4),[])
        self.assertEqual(self.crawl(12),[HOME,AGENDA])
        row, = self.c.execute('SELECT * FROM organizations')
        self.assertEqual((row['name'],row['kind'],row['university_id'],row['last_activity_at']),
                         ('XauenDevs',local.KIND,None,'2026-11-20'))
        self.assertEqual(self.count('organization_channels'),1)
        self.assertEqual(self.c.execute('SELECT last_ok FROM organization_channels').fetchone()[0],student.now())
        self.assertEqual(self.count('revisions'),1)
        self.assertEqual(self.count('events'),0)
        self.assertEqual(self.c.execute("SELECT source_url FROM evidence WHERE field_path='activityDate'").fetchone()[0],AGENDA)
        del self.pages[AGENDA]
        self.crawl(16)
        self.assertEqual(self.stats['local_failed'],1)
        self.assertEqual(self.c.execute('SELECT status FROM organizations').fetchone()[0],'active')

    def test_not_our_event_not_current_or_not_an_event(self):
        for html in (MEETINGS.replace('organizer="XauenDevs"','organizer="Otra"'),
                     MEETINGS.replace('2026','2025'), MEETINGS.replace('2026','2027'),
                     MEETINGS.replace('20 nov','21 nov'), MEETINGS.replace('Tu rol','Cancelado Tu rol'),
                     '<article><time>20 nov 2026</time><h3>Tu rol ha cambIAdo</h3></article>'):
            self.pages[AGENDA] = html
            self.crawl(168)
            self.assertEqual(self.count(),0)
        self.pages[AGENDA] = MEETINGS
        self.crawl(168)
        self.assertEqual(self.count(),1)

    def test_real_negative_titles_and_borrowed_nonprofit_status(self):
        self.assertGreaterEqual(len(NEGATIVES),25)
        for host,name,title in NEGATIVES:
            with self.subTest(host=host):
                url = 'https://'+host+'/'
                src = dict(name=name,url=url,city='Jaén',host=host.removeprefix('www.'))
                home = doc(url,'<title>'+title+'</title>')
                self.assertIsNone(local.process(self.c,src,[home]))
        for description in ('es una empresa que apoya a una asociación sin ánimo de lucro',
                            'no es una asociación sin ánimo de lucro','es un coworking sin ánimo de lucro',
                            'es una academia sin ánimo de lucro','es un club de negocios sin ánimo de lucro'):
            self.pages[HOME] = PROFILE.split('<p>')[0]+'<p>XauenDevs '+description+'</p><a href="/eventos">Agenda</a>'
            self.crawl(168)
        self.assertEqual(self.count(),0)

    def test_discovery_without_directory_and_without_people(self):
        self.pages[INDEX] = '[]'
        person = dict(GROUP,name='Ponente',url='https://personal.example/')
        person['@type'] = 'Person'
        row = dict(EVENT,organizer=[person,GROUP],coOrganizer={'@type':'Organization','name':'Coruña JUG',
                                                             'url':'https://corunajug.org/'})
        local.observe(self.c,doc('https://agenda.example/',ld(row)))
        self.assertEqual(self.count('local_sites'),2)
        self.assertEqual(self.count(),0)
        self.crawl()
        self.assertEqual(self.count(),1)
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%Ponente%'").fetchone())

    def test_luma_and_sarao_are_only_hints(self):
        url = 'https://luma.com/5ac4ppqw'
        host = {'@type':'Organization','name':'AI Socratic - Madrid','url':'https://luma.com/aimadrid'}
        html = '<a aria-label="Website: aisocratic.org/chapters" href="https://www.aisocratic.org/chapters?utm_source=luma"></a>'
        local.observe(self.c,doc(url,html+ld(dict(EVENT,url=url,organizer=[host]))))
        descubridores.route(self.c,dict(EVENT,name='Encuentro',startDate='2027-01-21',
                                        url='https://saraoia.com/evento/2027-01-21-hackathon'),student.now(),set())
        self.assertEqual({r[0] for r in self.c.execute('SELECT host FROM local_sites')},{'aisocratic.org','xauendevs.io'})
        self.assertEqual(self.count(),0)

    def test_inactive_network_and_ambiguous_municipality(self):
        for change in (dict(status='inactive'),dict(parentId=0),dict(locations=[]),
                       dict(eventFormat='online'),dict(name='GDG Jaén'),dict(communityUrl='https://www.meetup.com/test/'),
                       dict(communityUrl='https://www.ujaen.es/'),dict(locations=[dict(name='Jaén'),dict(name='Vigo')])):
            local.directory(self.c,INDEX,[dict(ROW,**change)])
        self.assertEqual(self.count('local_sites'),0)

    def test_existing_student_channel(self):
        student.organization(self.c,doc(HOME,PROFILE),'XauenDevs','Asociación','XauenDevs',links=[HOME])
        self.assertEqual(self.crawl(),[INDEX])
        self.assertEqual(self.count(),1)
        self.assertEqual(self.count('local_sites'),0)

    def test_open_tech_events_coorganizer(self):
        url = 'https://cascarillatech.org/'
        row = dict(name='AI-Assisted Domain-Driven Development (segunda parte)',startDate='2026-12-17T19:15',
                   endDate='2026-12-17T21:30',timezone='Europe/Madrid',attendanceMode='in-person',
                   location=dict(address=dict(locality='A Coruña',country='ES')),status='scheduled',
                   organizers=[dict(name='Cascarilla Tech',url=url),dict(name='Coruña JUG',url='https://corunajug.org/')])
        src = dict(url=url,name='Cascarilla Tech',host='cascarillatech.org',city='A Coruña')
        feed = json.dumps(dict(license='CC-BY-4.0',events=[row]))
        activity, = local.structured(self.c,src,(url+'feed.json',feed,'OTE'))
        self.assertEqual(activity[0],'2026-12-17')
        self.assertIsNone(activity[2])
        self.assertEqual({r[0] for r in self.c.execute("SELECT name FROM local_sites")},{'Cascarilla Tech','Coruña JUG'})

    def test_future_event_requires_public_access_locality_and_owner(self):
        # Mutaciones adversas de la sesión. En la agenda de prueba solo cambia el anuncio.
        row = dict(EVENT,name='Taller de software',startDate='2027-01-20',description='Entrada libre')
        for change in (dict(description='Solo para socios'),dict(eventAttendanceMode='OnlineEventAttendanceMode'),
                       dict(location={'address':dict(addressCountry='US',addressLocality='Jaén')}),
                       dict(organizer={'@type':'Person','name':'XauenDevs'}),dict(eventStatus='EventCancelled')):
            self.pages[AGENDA] = ld(dict(row,**change))
            self.crawl(168)
            self.assertEqual(self.count(),0)
        self.clock = datetime(2026,12,26,tzinfo=timezone.utc)
        self.c.execute('DELETE FROM monitored')
        self.pages[AGENDA] = ld(row)
        self.crawl()
        self.assertEqual(self.count(),1)
        self.assertEqual(self.count('events'),1)
        self.pages[AGENDA] = ld(dict(row,eventStatus='EventCancelled'))
        self.crawl(16)
        self.assertEqual(self.c.execute('SELECT state FROM events').fetchone()[0],'cancelled')
        self.assertEqual(self.count('activity'),0)

    def test_calendar_lists_and_activity_with_parenthesized_year(self):
        src = dict(name='La Jaquería',city='Almería')
        page = doc('https://lajaqueria.org/sesiones/',"""
            <title>Sesiones – La Jaquería – El HackSpace de Almería</title>
            <h2>Próximos eventos</h2><ul><li><span>30 Nov 2026</span> »
            <a href="/actividades/2026/11/30/reading-party.html">Reading Party</a></li></ul>""")
        self.assertEqual([a[0] for a in local.cards(src,page)],['2026-11-30'])
        page = doc('https://www.galpon.org/index.php/content/obradoiro-practico-sobre-gravacion-e-difusion-de-eventos',
                   """<title>Obradoiro práctico sobre gravación e difusión de eventos | GALPon</title>
                   <h1>Obradoiro práctico sobre gravación e difusión de eventos</h1>
                   <article><p>📅 Sábado 27 de xuño (2026)<br/>Comezaremos sobre as 11 da mañá,
                   xantaremos, seguiremos e, após, a xuntanza mensual de #GALPon</p></article>""")
        self.assertEqual([a[0] for a in local.cards(dict(name='GALPon'),page)],['2026-06-27'])

    def test_rotation_and_failed_site(self):
        self.pages[INDEX] = json.dumps([dict(ROW,communityUrl=f'https://{n}.example/') for n in range(5)]+[ROW])
        self.assertEqual(len(self.crawl()),5)
        self.assertEqual(self.stats['local_failed'],4)
        self.assertEqual(set(self.crawl()),{'https://4.example/',HOME,AGENDA})
        self.assertEqual(self.count(),1)
        self.c.execute("UPDATE organization_channels SET enabled=0")
        self.assertEqual(self.crawl(12),[])
