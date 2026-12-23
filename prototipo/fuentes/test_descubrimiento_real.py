"""Regresiones con organizaciones y convocatorias sintéticas, sin alimentar el catálogo."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import agendas,charlas,db,destinos,diario,estilos,rastreo,release,student,symposium
from test_charlas import page


class Discovery(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.root='https://colectivo.example.org/'
        self.directory='https://campus.example.org/asociaciones/'
        self.org=student.organization(self.c,(self.directory,'Colectivo Robótica',None),
            'Colectivo Robótica','Club','Colectivo Robótica','Universidad del Campus','Barcelona',[self.root])
        self.src=dict(self.c.execute("SELECT * FROM organization_channels").fetchone(),name='Colectivo Robótica')
        self.url=self.root+'charlas/modelos'
        for clock in (patch('descubrir.today',return_value=date(2026,12,23)),
                      patch('seguimiento.today',return_value='2026-12-23')):
            clock.start()
            self.addCleanup(clock.stop)

    def test_suspension_visible_in_json_html_and_automatic_recovery(self):
        self.assertFalse(destinos.record(self.c,self.src,'https://tercero.example.net/?private=1'))
        self.assertNotIn('private',self.c.execute("SELECT draft FROM review_queue").fetchone()[0])
        self.assertFalse(student.organizer_matches(self.c,self.src,dict(url=self.url,organizer=self.src['name'])))
        src=release.rows(self.c)['organizations']
        self.assertEqual(len(src),1)
        self.assertNotIn(self.root,json.dumps(src))
        with TemporaryDirectory() as output:
            release.directory(Path(output),'organizations',src,[])
            self.assertNotIn(self.root,''.join(p.read_text() for p in Path(output).rglob('index.html')))
        with patch.object(student,'document',side_effect=TimeoutError()):
            student.channels(self.c,dict(events=[],directories=[],watch=[]))
        self.assertNotIn(self.root,json.dumps(release.rows(self.c)))
        self.assertTrue(destinos.record(self.c,self.src,self.root+'es/'))
        self.assertIn(self.root,json.dumps(release.rows(self.c)))
        self.assertFalse(self.c.execute("SELECT 1 FROM review_queue WHERE reason='channel_redirect'").fetchone())

    def test_shared_channel_cannot_claim_either_owner(self):
        alt='https://www.colectivo.example.org'
        other=student.organization(self.c,(self.directory,'Club de música',None),
            'Club de música','Club','Club de música','Universidad del Campus','Barcelona',[alt])
        with patch.object(student,'document') as read:
            student.channels(self.c,dict(events=[],directories=[],watch=[]))
            read.assert_not_called()
        self.assertTrue(all(not r['channels'] and not r['website'] for r in release.rows(self.c)['organizations']))
        self.c.execute("UPDATE organization_channels SET enabled=0 WHERE organization_id=?",(other,))
        self.assertIn(self.root,json.dumps(release.rows(self.c)))

    def test_no_inheritance_from_an_unrelated_redirect(self):
        alien=page('https://other.example.net/','<title>Colectivo Robótica</title>')
        destinos.revalidate(self.c,self.src,alien)
        self.assertNotIn(alien[0],json.dumps(release.rows(self.c)))

    def test_atom_discovers_detail_on_next_cycle(self):
        feed=self.root+'news.atom'
        markup='<link rel="alternate" type="application/atom+xml" href="/news.atom">'
        agendas.feed_links(self.c,self.src,page(self.root,markup))
        xml=f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
          <title>Xerrada d’intel·ligència artificial</title><link rel="edit" href="/edit"/>
          <link rel="alternate" href="{self.url}"/><published>2026-12-01T10:00:00Z</published></entry>
          <entry><title>Seminario de IA</title><link href="https://tercero.example.org/"/></entry></feed>"""
        seen=[]
        with patch.object(estilos,'fetch',return_value=(xml,feed)):
            agendas.feeds(self.c,[self.src],lambda src,target:seen.append(target))
        self.assertEqual(seen,[self.url])
        self.assertFalse(release.rows(self.c)['events'])

    def test_card_detects_a_talk_in_catalan_and_requires_attribution(self):
        detail=dict(self.src,adapter='detail',url=self.url,_channel=self.root)
        html="""<main><article><h1>Xerrada d’intel·ligència artificial</h1>
          <p>Organitza: Colectivo Robótica</p><p>Ponent: Grup Blau</p>
          <dl><dt>Data</dt><dd>18 de febrer de 2027</dd>
          <dt>Lloc</dt><dd>Auditori, Barcelona</dd></dl></article></main>"""
        for variant in (html.replace('Colectivo Robótica','Una altra entitat'),
                        html.replace('Data','Inscripción'),html.replace('Barcelona','por definir'),
                        html.replace('</article>','<p>Data: 19 de febrer de 2027</p></article>'),
                        html.replace('Xerrada','Xerrada online')):
            student.structured(self.c,detail,page(self.url,variant))
            self.assertFalse(release.rows(self.c)['events'])
        student.structured(self.c,detail,page(self.url,html))
        record,=release.rows(self.c)['events']
        self.assertEqual((record['start'],record['city'],record['type']),('2027-02-18','Barcelona','Charlas'))
        self.assertNotIn('startAt',record)
        rastreo.verify_documents(self.c)

    def test_linked_program_checks_name_campus_year_weekday_and_edition(self):
        index='https://eventos.escuela.es/72/detail/concurso.html'
        url=index.replace('/72/detail/','/agenda/show_event/72/')
        program='https://www.escuela.es/programa'
        doc=page(url,f"""<div class="ag_event"><h1 class="ag_title">Final Concurso Robótica Creativa</h1>
          <p class="ag_place">Escuela: Campus de Madrid</p>
          <p class="ag_date">Inicio: Miércoles, 21 abril 11:00 Fin: Miércoles, 21 abril 13:00</p>
          <div class="ag_description">Equipos finalistas de estudiantes de secundaria
          <a href="{program}">Más información</a><a href="https://otro.example.org/">Otra web</a></div></div>""")
        html="""<h1>Concurso de Robótica Creativa</h1><p>21 de abril de 2027 · Final en Campus de Madrid</p>"""
        for invalid in (html.replace('Creativa','Mecánica'),html.replace('Madrid','Sevilla'),
                        html.replace('2027','2026'),html.replace('Final','Inscripción final'),
                        html.replace('21 de abril','22 de abril'),html.replace('Final','Final cancelada')):
            with patch.object(student,'document',return_value=page(program,invalid)) as read:
                symposium.detail(self.c,dict(url=index),doc)
                read.assert_called_once_with(program)
            self.assertFalse(release.rows(self.c)['events'])
        with patch.object(student,'document',return_value=page(program,html)):
            symposium.detail(self.c,dict(url=index),doc)
            symposium.detail(self.c,dict(url=index),doc)
        record,=release.rows(self.c)['events']
        self.assertEqual(record['start'],'2027-04-21')
        self.assertEqual({s['url']for s in record['sources']},{url,program})
        self.assertEqual(self.c.execute("SELECT source_url FROM evidence WHERE field_path='start'").fetchone()[0],program)
        rastreo.verify_documents(self.c)

    def test_audience_and_price(self):
        for text in ('Dirixido ao alumnado de enxeñaría','Adreçat a l’alumnat de grau',
                     'Open only to undergraduate students','Equipos participantes de estudiantes de secundaria'):
            self.assertTrue(symposium.audience_match(text),text)
        for text in ('No está dirigida a estudiantes','No es para estudiantes de la facultad',
                     'Descuento para estudiantes de ingeniería','Open only to students and professionals'):
            self.assertFalse(symposium.audience_match(text),text)
        self.assertEqual(symposium.audience_reason('Taller','Tarifa para estudiantes'),'audience_pricing')
        self.assertEqual(symposium.audience_reason('Taller','Estudiantes y profesionales'),'audience_mixed')

    def test_publication_delay_only_from_timestamp_with_zone(self):
        event=dict(id='a',canal=self.root,ficha=self.url)
        with patch.object(student,'now',return_value='2026-12-22T12:00:00+00:00'):
            diario.stage(self.c,'2026-12-22T11:00:00+00:00',[event])
        with patch.object(student,'now',return_value='2026-12-23T12:00:00+00:00'):
            diario.stage(self.c,'2026-12-23T11:00:00+00:00',[event])
        at='2026-12-23T14:00:00+00:00'
        result=diario.timing(self.c,'a',self.root,self.url,at)
        self.assertEqual(result['primera_lectura'],'2026-12-22T12:00:00+00:00')
        self.assertNotIn('retraso_segundos',result)
        with patch.object(student,'supplement') as save:
            for d in ('2026-11-11','2026-11-11T09:00:00','incorrecto','2099-01-02T10:00:00Z'):
                diario.announcement(self.c,'a',self.url,dict(datePublished=d),d)
            save.assert_not_called()

    def test_calendar_can_link_relative_details_without_html_anchors(self):
        index='https://campus.example.org/agenda/'
        data=dict(url='/charla',name='Seminario de IA',startDate='2027-03-03',endDate='2027-03-03',
                  description='Dirigido a estudiantes de informática',
                  eventAttendanceMode='https://schema.org/OfflineEventAttendanceMode',
                  datePublished='2026-12-20T14:00:00+01:00',
                  location=dict(name='Aula 2',address=dict(addressLocality='Barcelona',addressCountry='ES')))
        data['@type']='Event'
        def html(*items):
            return '<script type="application/ld+json">'+json.dumps(items)+'</script>'
        url='https://campus.example.org/charla'
        main=dict(data,mainEntityOfPage={'@id':url})
        duplicate=dict(data,description='Resumen de la ponencia')
        pages={index:html(data,dict(data,url='https://unrelated.example.net/e/'),
                         dict(data,url='/anterior',startDate='2025-03-03',endDate='2025-03-03')),
               url:html(duplicate,main,duplicate)}
        self.c.execute("INSERT INTO discovered_agendas VALUES(?,?,?,?)",(self.directory,index,'Agenda',student.now()))
        with patch.object(student,'document',side_effect=lambda u:page(u,pages[u])) as fetch, patch.object(
                student,'now',return_value='2026-12-20T13:03:00+00:00'):
            agendas.scan(self.c,dict(directories=[dict(url=self.directory)],watch=[]))
        self.assertEqual([x.args[0] for x in fetch.call_args_list],[index,url])
        event,=release.rows(self.c)['events']
        self.assertEqual(event['url'],url)
        self.assertIn(index,[x['url']for x in event['sources']])
        with patch.object(student,'now',return_value='2026-12-20T13:33:00+00:00'):
            diario.stage(self.c,student.now(),[dict(id=event['id'],canal=index,ficha=url)])
        observed=diario.timing(self.c,event['id'],index,url,'2026-12-20T14:03:00+00:00')
        self.assertEqual(observed['retraso_segundos'],180)
        rastreo.verify_documents(self.c)
        # Una fecha contradictoria impide reutilizar la versión anterior como si fuera válida.
        changed=dict(duplicate,startDate='2027-03-04',endDate='2027-03-04')
        symposium.detail(self.c,dict(url=url),page(url,html(main,changed)))
        self.assertFalse(release.rows(self.c)['events'])
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='conflicting_details'").fetchone())

    def test_calendar_luma_requires_a_profile_and_a_calendar_label(self):
        src=dict(self.src,name='Club Robot')
        def detect(path,label):
            target='https://luma.com/'+path
            doc=page(self.root,f'<a href="{target}">{label}</a>')
            charlas.platform(self.c,src,doc,doc[2].a,target,'luma.com')
        detect('club-robot','Compra entradas')
        detect('event/club-robot','Calendario')
        detect('other','Agenda')
        self.assertFalse(self.c.execute("SELECT url FROM organization_channels WHERE kind='luma'").fetchone())
        detect('club-robot','Calendario del club')
        self.assertEqual(self.c.execute("SELECT url FROM organization_channels WHERE kind='luma'").fetchone()[0],
                         'https://luma.com/club-robot')
