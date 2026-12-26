"""Recortes de la ronda 8 y modificaciones adversas. Sin HTTP real."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import actividad
import auditar
import convocatoria
import db
import descubrir
import estilos
import hygiene
import release
import seguimiento
import student
import test_comunidades_red as red
from test_directorio import page
from test_redes_estudiantiles import FORMULA


STAMP=datetime(2026,12,26,12,tzinfo=timezone.utc)
PUSH=dict(type='PushEvent',public=True,repo=dict(name='LinuxUPC/website'),created_at='2026-12-22T16:24:01Z',
          payload=dict(head='992ea9b135bf2ac3fce40d074d01e5e04e6a6d47',ref='refs/heads/main',
                       before='4b2c347507286105a5057f96312f3a014e87edaf'))
GRANADA=dict(title='Cervezas por Navidad',type='Meetup',location='Granada, AN, Spain',timestamp=1798572600,
             url='https://www.meetup.com/granada-wordpress-meetup/events/317921111/')


class Activity(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        for obj,key,value in [(descubrir,'today',STAMP.date()),(seguimiento,'now',STAMP),(student,'now',STAMP.isoformat())]:
            clock=patch.object(obj,key,return_value=value)
            clock.start()
            self.addCleanup(clock.stop)

    def group(self,name='Linux UPC'):
        return student.organization(self.c,('https://linuxupc.upc.edu/',name,None),name,'Asociación estudiantil',name)

    def org(self,stamp=STAMP):
        return release.rows(self.c,stamp)['organizations'][0]

    def test_calendar_months_future_and_registry(self):
        org=self.group()
        self.assertIsNone(self.org()['activityStatus'])
        self.c.execute("INSERT INTO directory_presence VALUES(?,?,?)",(org,'https://www.upc.edu/',student.now()))
        for day,status in [('2026-12-27','listed'),('2026-02-29','listed'),('2025-12-26','listed'),
                           ('2025-12-27','confirmed'),('2026-12-26','confirmed')]:
            self.c.execute('UPDATE organizations SET last_activity_at=?',(day,))
            item=self.org()
            self.assertEqual(item['activityStatus'],status)
            if day in ('2026-12-27','2026-02-29'):self.assertIsNone(item['lastActivityAt'])
        self.assertIsNone(self.org(STAMP+timedelta(days=600))['activityStatus'])

    def test_course_is_a_listing_only(self):
        org=self.group('URbots')
        url='https://www.urv.cat/ca/vida-campus/comunitat-urv/associacionisme/llista-associacions-agrupacions/'
        title="Llista d'associacions i agrupacions 2026-27"
        for field,text in [('scope','Associacions d’estudiants'),('directory_status',title)]:
            student.proof(self.c,'organization',org,(url,text,None),field,text,text)
        self.assertEqual(self.org()['activityStatus'],'listed')
        self.assertIsNone(self.org()['lastActivityAt'])
        self.assertIsNone(self.org(STAMP.replace(year=2027,month=9))['activityStatus'])

    def test_participant_not_directory_revision_or_previous_season(self):
        src=next(s for s in student.load()['directories'] if s.get('studentNetwork')=='formula' and not s.get('electric'))
        student.directories(self.c,src,page(src['url'],FORMULA))
        item=self.org()
        self.assertEqual((item['activityStatus'],item['activityEdition'],item['lastActivityAt']),('confirmed','2026',None))
        self.assertNotEqual(self.org(STAMP.replace(year=2027))['activityStatus'],'confirmed')

    def test_only_own_public_branch_and_once_per_week(self):
        org=self.group()
        url='https://github.com/LinuxUPC'
        student.channel(self.c,org,url,url)
        for other in [dict(type='WatchEvent'),dict(public=False),dict(repo=dict(name='LinuxUPCx/website')),
                      dict(created_at='2027-01-01T10:00:00Z'),dict(payload=dict(PUSH['payload'],head='0'*40)),
                      dict(payload=dict(PUSH['payload'],ref='refs/tags/demo'))]:
            self.assertIsNone(actividad.push([dict(PUSH,**other)],'LinuxUPC',STAMP))
        raw=json.dumps([dict(PUSH,actor=dict(login='no-conservar'))])
        with patch.object(estilos,'fetch',return_value=(raw,'')) as read:
            actividad.github(self.c)
            actividad.github(self.c)
        read.assert_called_once()
        self.assertTrue(read.call_args.kwargs['volatile'])
        self.assertEqual(self.org()['lastActivityAt'],'2026-12-22')
        self.assertEqual(self.org()['activityStatus'],'confirmed')
        self.assertTrue(any('/commit/' in s['url'] for s in self.org()['sources']))
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%no-conservar%'").fetchone())

    def test_shared_channel_and_403_do_not_count(self):
        url='https://github.com/LinuxUPC'
        first=self.group()
        student.channel(self.c,first,url,url)
        student.channel(self.c,self.group('Otro grupo'),url,url)
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 403')) as read:
            actividad.github(self.c)
            read.assert_not_called()
            self.c.execute('UPDATE organization_channels SET enabled=0 WHERE organization_id!=?',(first,))
            actividad.github(self.c)
            read.assert_called_once()
        self.assertIsNone(self.org()['activityStatus'])

    def wp(self,*events):
        red.red.process(self.c,dict(url=red.WP,adapter='wp_next'),page(red.WP,red.wp(*events)))

    def test_social_activity_without_leaking_into_agenda(self):
        self.wp(GRANADA)
        with patch.dict('os.environ',{'OSIX_ESCOLAR':'1'}):
            data=release.rows(self.c,STAMP)
        self.assertFalse(data['events'])
        item,=data['organizations']
        self.assertIsNone(item['activityStatus'])
        self.assertIsNone(item['nextEventAt'])
        self.assertEqual(item['scheduledActivityAt'],'2026-12-29')
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'index.html').write_text('<a href="agenda/">Agenda</a>')
            meta=dict(schemaVersion=2,scope='student',updatedAt=student.now(),asOf='2026-12-26',revision='x')
            release.generate(root,data,meta,{'marcas.json':b'{}','paletas.json':b'{}'},[])
            self.assertFalse(auditar.audit(root=root)['errores'])
            self.assertNotIn(GRANADA['title'],(root/'agenda.json').read_text())
        later=STAMP.replace(day=30)
        self.assertEqual(self.org(later)['activityStatus'],'confirmed')
        hygiene.maintain(self.c,later)
        self.assertEqual(self.org(later)['lastActivityAt'],'2026-12-29')

    def test_description_mixed_meeting_title_and_filters(self):
        self.wp(dict(GRANADA,description='Antes de las cervezas, taller de desarrollo de bloques.'),
                dict(red.ZAMORA,title=red.ZAMORA['title']+'\u200b'))
        self.group('Alemán')
        name='A.C.M. CAPITULO DE ESTUDIANTES'
        student.organization(self.c,('https://www.upm.es/',name,None),name,
                             'Asociación estudiantil',name,'Universidad Politécnica de Madrid')
        self.c.execute("UPDATE organizations SET last_activity_at='2026-11-10' WHERE name='WordPress Zamora'")
        data=release.rows(self.c,STAMP)
        self.assertEqual([e['name'] for e in data['events']],[GRANADA['title'],red.ZAMORA['title']])
        self.assertEqual(data['organizations'][0]['name'],'WordPress Zamora')
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            release.directory(root,'organizations',data['organizations'],data['events'])
            html=BeautifulSoup((root/'organizaciones/index.html').read_text(),'html.parser')
            self.assertEqual(len(html.select('[data-upcoming]')),2)
            self.assertIn('Actividad sin confirmar',html.get_text())
            self.assertIn('Granada',html.select_one('select[name=city]').get_text())
            self.assertNotIn('Madrid',html.select_one('select[name=city]').get_text())
            self.assertIn('Sede sin confirmar',html.find('strong',string=name+' ↗').find_parent('a').get_text())

    def test_social_and_technical_programs(self):
        for title,description in [('Cervezas por Navidad',''),('Verbena Revetlla WordPress Granollers\u200b',''),
                                  ('Cena de Navidad','Networking sin charlas ni talleres'),
                                  ('Encuentro mensual','Solo networking y cervezas')]:
            self.assertTrue(convocatoria.social(title,description))
        for title,description in [('5ª Jornada FP de Ciberseguridad Industrial e Infraestructuras Críticas - CiberFP 2027',
                'lightning talks, presentación de proyectos de Fin de Ciclo en entornos OT y networking con expertos'),
                ('Hackathon FP UP IV edición','estudiantes de FP ideen, diseñen, prototipen'),
                ('Install Party 2026',''),('Cañas y proyectos',''),('Networking','Xerrada sobre Linux'),
                ('Hackathon Economía Plateada Gijón 2027','14:10h brindis networking')]:
            self.assertFalse(convocatoria.social(title,description))

    def test_literal_event_title_from_same_year(self):
        title='Gijón impulsa la innovación en Economía Plateada con un hackathon intergeneracional que busca soluciones a los retos de la longevidad'
        name='Hackathon Economía Plateada Gijón 2027 – Memorial José Ángel García Tomás'
        description='Gijón celebrará el próximo 28 de enero de 2027 el '+name+', una iniciativa promovida por su grupo de colaboradores'
        event=dict(name=title,start='2027-01-28')
        self.assertEqual(convocatoria.title(event,description),name)
        self.assertEqual(convocatoria.title(event,description.replace('2027','2026')),title)
