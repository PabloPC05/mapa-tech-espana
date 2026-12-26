"""Recortes de las agendas del 24/12/2026 y mutaciones, sin red."""
from datetime import date, datetime, timezone
import json
from unittest import TestCase
from unittest.mock import patch

import agregadores as agg
import campus
import cobertura
import db
import descubrir
import estilos
import seguimiento
import student
from test_agendas import EVENT, URL, sitemap
from test_agregadores import doc, ld

HOME = 'https://emprende.uca.es/'
ROOT = HOME+'actividades/'
PAGE = ROOT+'page/2/'
UCA = ROOT+'juernes-de-ucaemprende-microcreditos-experiencia-emprendedora/'
TITLE = 'Juernes de UCAEmprende: Microcréditos y experiencia emprendedora con Flavoom'
CARD = f"""<article class="card"><div class="card__text">
<h2 class="card__title h3-size"><a href="{UCA}">{TITLE}</a></h2>
<p class="card__date">22 de Oct de 2026</p></div></article>"""
DETAIL = f"""<h1 class="banner__title">{TITLE}</h1>
<article class="post"><div class="post__content">
<p class="wp-block-paragraph">La actividad está abierta a estudiantes, egresados, personas emprendedoras con iniciativas en cualquier fase de desarrollo</p>
<ul><li class="uca-datos__item"><div class="uca-datos__term"><span aria-hidden="true">🗓️</span> Fecha</div>
<div class="uca-datos__desc">22 de octubre de 2026</div></li>
<li class="uca-datos__item"><div class="uca-datos__term"><span aria-hidden="true">📍</span> Ciudad</div>
<div class="uca-datos__desc">Cádiz</div></li></ul></div></article>"""
UGR = 'https://canal.ugr.es/actividad/networking-de-mujeres-emprendedoras-de-la-universidad-de-granada/'
NETWORK = 'Networking de Mujeres Emprendedoras de la Universidad de Granada'
GRANADA = f"""<div class="elementor-location-single"><h1>{NETWORK}</h1>
<p>La jornada está pensada como un espacio abierto y cercano en el que estudiantado, PDI, PTGAS y comunidad emprendedora,
o que esté pensando en hacerlo, puedan conocerse, intercambiar ideas y generar nuevas colaboraciones.</p>
<ul><li><strong>Fecha:</strong> viernes 20 de noviembre de 2026</li>
<li><strong>Lugar:</strong> Centro de Emprendimiento de la Universidad de Granada, situado en el Espacio V Centenario</li>
<li>Horario: de 11:00 a 12:00 horas</li></ul></div>"""
RIOJA = 'https://www.unirioja.es/actividades/hackathon-ur-start-up-camp-2026/'
CAMP = """<div class="elementor-location-single"><h1>Hackathon UR Startup Camp 2026</h1>
<div class="elementor-shortcode">22 Oct 2026 - 29 Oct 2026</div>
<div>22 Oct 2026 – 29 Oct 2026</div><div>De 16:00 horas – 20:00 horas</div>
<div>Universidad de La Rioja</div><div>Aula 105. Edificio Politécnico</div>
<h2>Para quién</h2><p>Estudiantes de la Universidad de La Rioja</p>
<div>Actividades relacionadas</div><article><div>12 Ene 2027</div></article></div>"""
DRUPAL = """<div class="views-row"><h3>
<a href="/universidade/comunicacion/axenda/exposicion-jose-suarez-vida-obra" hreflang="gl">Exposición 'José Suárez. Vida e obra'</a>
</h3><div class="date-container">13 de novembro ás 10:00 15 de xaneiro de 2027 ás 10:00</div></div>"""
LIFERAY = """<li class="asset-summary item-0">
<a href="https://www.ehu.eus/es/web/campusa/-/hitzaldiak-teak-eta-konspirazioak-lyceum-club-femenino-1926-1939-erakusketa">
<div class="journal-content-article"><div class="event">
<p>Conspirando entre conferencias y tés: Lyceum Club Femenino, 1926-1939</p>
<p><small><span class="date">02/11/2026 - 31/12/2026</span></small></p></div></div></a></li>"""


class Campus(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.cfg = dict(agendas=[dict(adapter='universidad',url=ROOT)])
        for p in (patch.object(descubrir,'today',return_value=date(2026,10,1)),
                  patch.object(seguimiento,'today',return_value='2026-10-01'),
                  patch.object(estilos,'policy')):
            p.start()
            self.addCleanup(p.stop)

    def test_views_asset_and_empty_siblings(self):
        for url,raw in [('https://www.uvigo.gal/universidade/comunicacion/axenda',DRUPAL),
                        ('https://www.ehu.eus/es/web/campusa/eventos',LIFERAY)]:
            index = campus.parse(url,raw)
            self.assertTrue(index.dated)
            self.assertFalse(index.links)
        self.assertFalse(campus.parse(ROOT,CARD.replace('22 de Oct de 2026','')+DRUPAL).links)

    def test_only_the_detail_supplies_fields(self):
        pages = {ROOT:CARD.replace('22 de Oct de 2026','29 de Oct de 2026'),UCA:DETAIL}
        with patch.object(estilos,'fetch',side_effect=lambda u,**kw:(pages[u],u)):
            self.assertEqual(agg.refresh(self.c,self.cfg)['verified'],1)
        self.assertEqual(tuple(self.c.execute("SELECT start,source_url FROM events").fetchone()),('2026-10-22',UCA))
        self.assertEqual({r[0] for r in self.c.execute("SELECT source_url FROM evidence")},{UCA})

    def test_badges_and_ambiguous_details_are_not_eligible(self):
        for raw in [CARD,DETAIL+DETAIL,DETAIL.replace('Fecha','Fecha de inscripción'),
                    DETAIL.replace('22 de octubre de 2026','22 de octubre'),
                    DETAIL.replace('abierta','no abierta'),DETAIL.replace('abierta a estudiantes','dirigida al profesorado'),
                    DETAIL.replace('Cádiz','Ciudad desconocida'),DETAIL+'<div>Cancelado</div>',
                    DETAIL.replace('<ul>','<ul><li><b>Ciudad</b><div>Madrid</div></li>'),
                    DETAIL.replace('<ul>','<ul><li><b>Fecha</b><div>23 de octubre de 2026</div></li>')]:
            with self.subTest(raw=raw):
                self.assertEqual(agg.ingest(self.c,doc(UCA,raw),campus=True),'discarded')

    def test_recover_from_home_and_stop_after_next(self):
        broken = ROOT+'anterior/'
        pages = {broken:'<h1>Agenda</h1>',HOME:'<a href="/actividades/">Agenda</a>',
                 ROOT:CARD+'<a rel="next" href="page/2/">2</a>',
                 PAGE:CARD+'<a rel="next" href="../3/">3</a>'}
        for failure in (False,True):
            def fetch(url,**kw):
                if failure and url==broken:raise ValueError('HTTP 404')
                return pages[url],url
            with patch.object(estilos,'fetch',side_effect=fetch) as read:
                self.assertEqual(campus.read(dict(url=broken))[2],(UCA,))
                self.assertEqual([x.args[0] for x in read.call_args_list],[broken,HOME,ROOT,PAGE])

    def test_broken_index_is_visible_despite_recent_detail(self):
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 404')):
            self.assertEqual(agg.refresh(self.c,self.cfg)['failed'],1)
        self.c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen,last_read,result)
            VALUES(?,?,'campus',?,?,'discarded')""",(UCA,UCA,student.now(),student.now()))
        rows = cobertura.report(self.c,self.cfg,datetime.now(timezone.utc))
        row = next(r for r in rows if r['universidad']=='Universidad de Cádiz')
        self.assertEqual((row['agenda'],row['avisosAgenda']),('parada',[ROOT]))

    def test_structured_listing_must_have_a_local_link(self):
        root = 'https://eventos.us.es/'
        raw = ld({'@graph':[EVENT,dict(EVENT,url='https://externa.es/ficha/')]})
        self.assertEqual(list(campus.parse(root,raw).links),[URL])
        self.assertEqual(agg.ingest(self.c,doc(root,raw),campus=True),'discarded')
        with patch.object(estilos,'fetch',side_effect=lambda u,**kw:(ld(EVENT) if u==URL else sitemap(URL),u)):
            self.assertEqual(campus.read(dict(url=root+'sitemap.xml'))[2],(URL,))

    def test_rss_and_calendar_never_supply_dates_or_attendance(self):
        feed = f'<rss><channel><item><title>{TITLE}</title><link>{UCA}</link></item></channel></rss>'
        ics = f"""BEGIN:VCALENDAR
BEGIN:VEVENT
DTSTART:20260228T000000
SUMMARY:{TITLE}
DESCRIPTION:{UCA}
END:VEVENT
END:VCALENDAR"""
        for raw in (feed,ics):
            self.assertEqual(list(campus.parse(ROOT,raw).links),[UCA])
        self.assertFalse(campus.parse(ROOT,ics.replace('SUMMARY','STATUS:CANCELLED\nSUMMARY')).links)
        self.assertFalse(campus.has_date('<time class="published">22 de octubre de 2026</time>'))

    def test_wordpress_type_and_editorial_date(self):
        api = 'https://canal.ugr.es/wp-json/wp/v2/'
        types = json.dumps({'actividad':{'rest_base':'actividad'}})
        page = campus.parse(api+'types',types).follow[0]
        rows = json.dumps([dict(date='2026-11-19T12:22:19',link=UGR,title=dict(rendered=NETWORK))])
        index = campus.parse(page,rows)
        self.assertEqual((list(index.links),index.dated),([UGR],0))
        self.assertEqual(agg.ingest(self.c,doc(UGR,GRANADA),campus=True),'verified')
        self.assertEqual(self.c.execute("SELECT start FROM events").fetchone()[0],'2026-11-20')

    def test_announced_feed_needs_a_dated_detail(self):
        feed = HOME+'canal.xml'
        pages = {ROOT:f'<link rel="alternate" type="application/atom+xml" href="{feed}">',
                 feed:f'<feed><entry><title>{TITLE}</title><link href="{UCA}"/></entry></feed>',
                 UCA:DETAIL}
        with patch.object(estilos,'fetch',side_effect=lambda u,**kw:(pages[u],u)):
            self.assertEqual(campus.read(dict(url=ROOT))[2],(UCA,))
            pages[UCA] = '<time class="published">22 de octubre de 2026</time>'
            with self.assertRaises(ValueError):campus.read(dict(url=ROOT))

    def test_related_activity_does_not_change_the_date(self):
        self.assertEqual(agg.ingest(self.c,doc(RIOJA,CAMP),campus=True),'verified')
        self.assertEqual(tuple(self.c.execute('SELECT start,end,municipality_id FROM events').fetchone()),
                         ('2026-10-22','2026-10-29',None))
        with patch.object(descubrir,'today',return_value=date(2026,12,24)):
            self.assertIsNone(campus.detail(doc(RIOJA,CAMP),{}))

    def test_eventon_venue_and_audience_need_the_same_event(self):
        url = 'https://agenda.ual.es/eventos/preparate-y-juegatela-lo-que-aprendi-emprendiendo-antes-de-los-30/'
        name = '¡Prepárate y juégatela! Lo que aprendí emprendiendo antes de los 30'
        row = dict(name=name,url=url,startDate='2026-11-24T12:30+0:00',endDate='2026-11-24T13:30+0:00',
                   description='En esta conferencia contará, en primera persona, qué aprendió emprendiendo antes de los 30. '
                               'Una cita pensada para inspirar a los estudiantes de la UAL y animarles a jugársela por su futuro.',
                   eventAttendanceMode='https://schema.org/OfflineEventAttendanceMode')
        heading = f'<h1>{name}</h1>'+ld({'@type':'Event',**row})
        venue = """<div class="evcal_evdata_cell">
<h3 class="evo_h3">Lugar de realización del evento (especifique edificio y espacio)</h3>
<div class="evo_custom_content evo_data_val"><p>Auditorio de la Universidad de Almería</p></div></div>"""
        for other in ['<footer>'+venue+'</footer>',venue+venue,venue.replace('Almería','Lisboa')]:
            self.assertNotEqual(agg.ingest(self.c,doc(url,heading+other),campus=True),'verified')
        self.assertEqual(agg.ingest(self.c,doc(url,heading+venue),campus=True),'verified')
        self.assertEqual(tuple(self.c.execute('SELECT start,municipality_id FROM events').fetchone()),('2026-11-24',None))

    def test_discovery_from_robots_rejects_external_urls_and_false_dates(self):
        broken = HOME+'actos/'
        pages = {broken:'<h1>Agenda</h1>',HOME:'<a href="https://uca.es.example.org/agenda/">Agenda</a>',
                 HOME+'mapa.xml':sitemap(ROOT),ROOT:CARD}
        with patch.object(estilos,'fetch',side_effect=lambda u,**kw:(pages[u],u)) as read:
            estilos.policy.return_value.site_maps.return_value = [HOME+'mapa.xml']
            self.assertEqual(campus.read(dict(url=broken))[2],(UCA,))
            self.assertEqual([x.args[0] for x in read.call_args_list],list(pages))
        self.assertFalse(campus.parse(ROOT,CARD.replace('22 de Oct de 2026','2 marcas')).dated)

    def test_contradictory_date_in_prose(self):
        raw = DETAIL.replace('<ul>','<p>Se celebrará el 2 de noviembre de 2026.</p><ul>')
        self.assertEqual(agg.ingest(self.c,doc(UCA,raw),campus=True),'discarded')
