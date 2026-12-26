"""Recortes de las páginas oficiales del 23-12-2026. Las mutaciones son controles."""
import unittest
import os
from datetime import date
from unittest import TestCase
from unittest.mock import patch

import agregadores as agg
import db
import descubrir
import estilos
import plataformas as p
import release
import seguimiento
import student
from test_agregadores import doc,ld

MAD = 'https://olimpiada-informatica.madrid'
EDITION = MAD+'/2027/'
HOME = """<title>Olimpiada Informática de Madrid</title><a href="/2027">Concurso</a>
<p>Si estudias ESO, Bachillerato o un Ciclo Medio de Formación Profesional en la Comunidad de Madrid
y te apasiona la informática, las Olimpiadas de Informática de Madrid son tu oportunidad de ser olímpico el año 2027.</p>
<h3><strong>Viernes 5 y sábado 6 de febrero de 2027</strong></h3>
<h3><strong>Participa</strong> en las olimpiadas</h3>
<p>Organizada desde la <a>Facultad de Informática</a> de la <a>Universidad Complutense de Madrid</a></p>"""
DETAIL = """<h2>VII Olimpiada Informática de Madrid</h2><h3>5 y 6 de febrero de 2027</h3>
<p>La Olimpiada Informática de Madrid se celebrará los días 5 y 6 de febrero de 2027 en la
<a>Facultad de Informática</a> de la <a>Universidad Complutense de Madrid</a>.</p>"""
CANT = 'https://olimpiadainformatica.unican.es/'
REGION = """<h1>Olimpiada Informática de Cantabria</h1>
<p>La <strong>Olimpiada de Informática de Cantabria</strong> es un concurso individual de programación
algorítmica para estudiantes de educación secundaria, bachillerato y ciclos formativos de grado medio que
forma parte de la Olimpiada Informática Española (OIE).
La <strong>Olimpiada de Informática de Cantabria</strong> se celebrará el <strong>20 de febrero de 2027</strong>
en la Facultad de Ciencias. De ahí saldrán los dos representantes de la región que participarán del 9 al 11
de abril de 2027 en la Olimpiada Informática Española, la cual se celebrará en Palma de Mallorca.</p>
<div class="footer-links"><h4>Facultad de Ciencias - Grado de Ingeniería Informática</h4>
<ul><li><i class="bi bi-house-door-fill"></i> Avda. de Los Castros S/N. 39005 Santander</li></ul></div>"""
ADA = 'https://ada-byron.es/2026/reg/valencia/'
VAL = """<div class="subheaderCenter"><h3>Organiza la Escuela Técnica Superior de Ing. Informática (UPV)</h3></div>
<div class="subheaderRight"><h3>28 de febrero de 2026</h3></div>
<div class="mainContent"><h1>Presentación</h1><p>AdaByron Valencia se celebrará en la Escuela Técnica Superior
de Ingeniería Informática (ETSINF) de la Universitat Politècnica de València (UPV) el sábado 28 de febrero de 2026.</p>
<p>En el concurso pueden participar estudiantes de grado de las cinco universidades públicas de la Comunidad Valenciana.</p></div>"""
LUMA = 'https://luma.com/'
CAL = LUMA+'calendar/cal-SwgNsCT59oGXlK1'
BEYOND = dict(organizer=[{'@type':'Organization','name':'BeyondCode','url':CAL}],
              name='BeyondCode Hackaton',url=LUMA+'6hfklip9',startDate='2027-02-08T10:00:00.000+01:00',
              endDate='2027-02-12T20:00:00.000+01:00',location={'@type':'Place','address':{
              '@type':'PostalAddress','addressCountry':'ES','addressLocality':'Fuenlabrada'}},
              description='Beyond Code Hackathon 2027 brings together students who are passionate about technology and engineering and love building things.')
BEYOND['@type'] = 'Event'


def setUpModule():
    """Las fichas de ejemplo incluyen olimpiadas. Aquí se prueba su lectura, no su exclusión."""
    env = patch.dict(os.environ,OSIX_ESCOLAR='1')
    env.start()
    unittest.addModuleCleanup(env.stop)


class Platforms(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.day = date(2026,12,23)
        for obj,result in ((descubrir,lambda:self.day),(seguimiento,lambda:str(self.day))):
            clock = patch.object(obj,'today',side_effect=result)
            clock.start()
            self.addCleanup(clock.stop)

    def test_ada_follows_only_this_seasons_regions(self):
        self.day = date(2026,1,1)
        links = """<a href="/2026/reg/valencia/">Valencia</a><a href="/2026/reg/clm">Castilla-La Mancha</a>
            <a href="/2025/reg/madrid/">Madrid</a><a href="/2026/reg/">Información general</a>
            <a href="//example.org/2026/reg/valencia/">Valencia</a>"""
        self.assertEqual(list(p.regionals(doc('https://ada-byron.es/2026/nac/',links))),
                         [ADA,'https://ada-byron.es/2026/reg/clm/'])
        self.assertEqual(agg.ingest(self.c,doc(ADA,VAL)),'verified')
        row, = release.rows(self.c)['events']
        self.assertEqual((row['city'],row['start'],row['name']),('Valencia','2026-02-28','AdaByron Valencia'))
        self.assertTrue(row['organizer'].endswith('(UPV)'))
        self.assertIsNotNone(row['seriesId'])
        for bad in (VAL.replace('València','Madrid'),VAL.replace('28','29',1),VAL.replace('2026','2025'),
                    VAL.replace('pueden participar','hay descuentos para'),VAL.replace('Presentación','Multisede'),
                    VAL+' Cancelado'):
            self.assertIsNone(agg.extract(doc(ADA,bad)))
        self.day = date(2026,3,1)
        self.assertIsNone(agg.extract(doc(ADA,VAL)))

    def test_cantabria_does_not_take_national_final_or_unrelated_address(self):
        self.assertEqual(agg.ingest(self.c,doc(CANT,REGION)),'verified')
        row, = release.rows(self.c)['events']
        self.assertEqual((row['city'],row['start'],row['end']),('Santander','2027-02-20','2027-02-20'))
        for bad in (REGION.replace('Ciencias -','Derecho -'),REGION.replace('para estudiantes','para profesionales'),
                    REGION.replace('20 de febrero','31 de febrero'),REGION.replace('Santander',''),
                    REGION.replace('se celebrará el','no se celebrará el')):
            self.assertIsNone(agg.extract(doc(CANT,bad)))

    def test_index_does_not_accredit_institution(self):
        html = f'<p>Web: <a href="{CANT}">{CANT}</a><br>Organizan: Universidad de Cantabria , Consejería de Educación de Cantabria</p>'
        p.hosts(self.c,doc(p.OIE,html+html))
        host, = self.c.execute('SELECT * FROM platform_hosts')
        self.assertEqual(host['root'],CANT)
        self.assertNotIn('Contacto',host['quote'])
        self.assertFalse(release.rows(self.c)['organizations'])

    def crawl(self,home,edition):
        cfg = {'agregadores':[dict(url=p.OIE,adapter='html')]}
        pages = {p.OIE:f'<main><a href="{MAD}">Olimpiada Informática de Madrid</a></main>',
                 MAD:home,EDITION:edition}
        def fetch(url,binary=False):
            return pages[url],url
        with patch.object(estilos,'fetch',side_effect=fetch) as mock:
            agg.refresh(self.c,cfg)
        return [call.args[0] for call in mock.call_args_list]

    def test_madrid_quotes_each_official_page_and_respects_budget(self):
        with patch.object(agg,'LIMIT',1):
            self.assertEqual(self.crawl(HOME,DETAIL),[p.OIE])
        self.assertEqual(self.crawl(HOME,DETAIL),[MAD,EDITION])
        self.assertEqual(self.crawl(HOME,DETAIL),[])
        row, = release.rows(self.c)['events']
        self.assertEqual((row['start'],row['end']),('2027-02-05','2027-02-06'))
        fields = {e['field_path']:e['source_url'] for e in self.c.execute('SELECT * FROM evidence')}
        self.assertEqual((fields['start'],fields['city'],fields['eligibility']),(EDITION,EDITION,MAD))
        self.c.execute('UPDATE aggregate_pages SET next_read=NULL')
        self.crawl(HOME,DETAIL+' Evento cancelado')
        self.assertFalse(release.rows(self.c)['events'])

    def test_madrid_needs_same_year_dates_and_host(self):
        for href in ('//example.org/2027','/2027?next=/otro','/2027/inscripcion.php'):
            self.assertIsNone(p.edition_link(doc(MAD,HOME.replace('/2027',href))))
        for bad in (DETAIL.replace('2027','2028'),DETAIL.replace('5 y 6','6 y 7'),
                    DETAIL.replace('Madrid','Otra'),DETAIL+' Abierto a todos'):
            self.assertIsNone(agg.extract(doc(MAD,HOME),doc(EDITION,bad)))

    def test_expired_edition_is_not_overwritten(self):
        self.crawl(HOME,DETAIL)
        old, = release.rows(self.c)['events']
        self.c.execute("UPDATE events SET status='archived',state='past'")
        self.day = date(2027,12,23)
        # Cambio de edición simulado sobre ambos recortes.
        home = doc(MAD,HOME.replace('2027','2028').replace('Viernes','Sábado').replace('sábado','domingo'))
        new = doc(MAD+'/2028/',DETAIL.replace('2027','2028'))
        self.assertEqual(p.edition_link(home),new[0])
        self.assertEqual(agg.ingest(self.c,home,edition=new),'verified')
        row, = release.rows(self.c)['events']
        self.assertNotEqual(row['id'],old['id'])
        self.assertEqual(row['seriesId'],old['seriesId'])
        self.assertEqual(row['start'],'2028-02-05')

    def test_restricted_platforms_are_not_queued(self):
        for href in ('https://www.eventbrite.es/e/entradas-digital-jove-2026-1985230347410',
                     'https://hackupc-2026.devpost.com/','https://x.com/HackUPC'):
            page = doc(p.OIE,f'<main><a href="{href}">HackUPC 2026</a></main>')
            self.assertFalse(list(agg.candidates(dict(adapter='html'),page)))

    def test_calendar_recovered_from_verified_evidence_and_scoped(self):
        self.assertEqual(agg.ingest(self.c,doc(BEYOND['url'],ld(BEYOND))),'verified')
        self.assertEqual(list(p.remembered(self.c)),[CAL])
        self.c.execute("UPDATE events SET status='archived',state='past'")
        self.assertEqual(list(p.remembered(self.c)),[CAL])
        index = {'@type':'ItemList','itemListElement':[{'@type':'ListItem','item':BEYOND}]}
        src = dict(adapter='luma_calendar',url=CAL)
        self.assertEqual(list(agg.candidates(src,doc(CAL,ld(index)))),[(BEYOND['url'],'official')])
        self.assertFalse(list(agg.candidates(src,doc(CAL+'2',ld(index)))))
        self.assertFalse(list(agg.candidates(src,doc(CAL,ld(index).replace(CAL,CAL+'2')))))
        self.assertFalse(list(p.calendars({'organizer':[{'@type':'Person','url':CAL},
                               {'@type':'Organization','url':'https://luma.com.evil.org/public'}]})))
        self.day = date(2028,4,1)
        self.assertFalse(list(p.remembered(self.c)))

    def test_student_city_hint_never_proves_eligibility(self):
        row = dict(BEYOND,organizer=[dict(BEYOND['organizer'][0],name='Student Branch')])
        row.pop('description')
        src = dict(adapter='jsonld')
        self.assertEqual(list(agg.candidates(src,doc(LUMA+'madrid',ld(row)))),
                         [(row['url'],'official'),(CAL,'luma_calendar')])
        self.assertNotEqual(agg.ingest(self.c,doc(row['url'],ld(row))),'verified')
        self.assertFalse(release.rows(self.c)['events'])
