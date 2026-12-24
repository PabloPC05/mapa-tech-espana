"""Recortes de vTools v8, 24-12-2026. Casos de rechazo sobre esas mismas fichas."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
import json

import agregadores
import db
import descubrir
import estilos
import redes_eventos as redes
import release
import seguimiento
import student

ROOT = 'https://events.vtools.ieee.org/RST/events/api/public/v8/events/list.json'
CONFIG = {'agregadores':[dict(adapter='vtools',url=ROOT)]}
LOCAL = {'name':'IEEE Spain Section Cybersecurity Group','section_spoids':'R80023','type_code':'LGRP'}
UNED = {'name':'Universidad Nacional de Educacion a Distancia','section_spoids':'R80023',
        'type_code':'STBR','spoid':'STB63751'}
FP = {'title':'5ª Jornada FP de Ciberseguridad Industrial e Infraestructuras Críticas - CiberFP 2027',
      'description':'<p>presentaci&oacute;n de proyectos de Fin de Ciclo en entornos OT</p>',
      'start-time':'2027-02-18T16:00:00.000Z','end-time':'2027-02-18T19:30:00.000Z',
      'address1':'Calle Francos Rodríguez, 106','location-type':'physical','city':'Madrid',
      'postal-code':'28039','primary-host':LOCAL,'link':'https://events.vtools.ieee.org/m/596317'}
WINTER = {'title':'3rd Winter School on AI for 6G Communications',
          'description':'<p>the Winter School aims to equip students with the knowledge and connections</p>',
          'start-time':'2027-01-20T07:00:00.000Z','end-time':'2027-01-22T17:00:00.000Z',
          'primary-host':{'name':'Spain Section Jt. Chapter, SP01/COM19','section_spoids':'R80023','type_code':'JCHP'},
          'address1':'C/ Pérez del Toro, 1','city':'Las Palmas de Gran Canaria','postal-code':'35002',
          'location-type':'physical','link':'https://events.vtools.ieee.org/m/595133'}
ONLINE = {'title':'IEEE rama estudiantes UNED / IEEE HKN Nu Alpha UNED - Buenas prácticas para la concreción de los Proyectos Fin de Grado, Trabajos Fin de Máster y Tesis Doctorales',
          'start-time':'2025-04-07T17:00:00.000Z','end-time':'2025-04-07T18:20:00.000Z',
          'location-type':'virtual','primary-host':UNED,'link':'https://events.vtools.ieee.org/m/472332'}


def capture(*events,page=1,total=1):
    rows = []
    for record in events:
        attrs = {'publish':True,'cancelled':False,'time-zone':{'name':'Europe/Madrid'},**deepcopy(record)}
        country = None if attrs['location-type']=='virtual' else dict(type='countries',id='194')
        category = dict(type='categories',id='1' if record==WINTER else '2')
        rows.append(dict(type='events',id=attrs['link'].split('/')[-1],attributes=attrs,
                         relationships=dict(country=dict(data=country),category=dict(data=category))))
    return dict(data=rows,meta=dict(version='vTools Api::V8',paging=dict(page=str(page),total_pages=total,limit=150)),
                included=[dict(type='countries',id='194',attributes=dict(name='Spain',abbreviation='ES')),
                          dict(type='categories',id='2',attributes=dict(name='Technical')),
                          dict(type='categories',id='1',attributes=dict(name='Professional'))])


class VTools(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.now = datetime(2026,12,24,23,tzinfo=timezone.utc)
        for obj,key,func in [(student,'now',lambda:self.now.isoformat()),
                             (descubrir,'today',lambda:self.now.date()),
                             (seguimiento,'today',lambda:str(self.now.date()))]:
            p = patch.object(obj,key,side_effect=func)
            p.start()
            self.addCleanup(p.stop)

    def cycle(self,page,hours=0):
        self.now += timedelta(hours=hours)
        def get(url,**kwargs):
            self.assertEqual(kwargs['max_pause'],60)
            if isinstance(page,Exception):raise page
            return json.dumps(page),url
        with patch.object(estilos,'fetch',side_effect=get) as fetch:
            agregadores.refresh(self.c,CONFIG)
        return [call.args[0] for call in fetch.call_args_list]

    def rows(self):
        return release.rows(self.c)['events']

    def test_cursor_survives_midnight_and_failure_without_skipping(self):
        base = ROOT+'?span=2026-12-24~2027-06-24&limit=150&page='
        self.assertEqual(self.cycle(capture(FP,total=2)),[base+'1'])
        self.assertEqual(self.cycle(None),[])
        with patch.object(estilos,'policy') as policy:
            redes.prepare(self.c,CONFIG)
            policy.assert_not_called()
        self.assertEqual(self.cycle(ValueError('HTTP 503'),4),[base+'2'])
        self.assertEqual(self.cycle(capture(WINTER,page=2,total=2),4),[base+'2'])
        self.assertEqual(self.cycle(capture(),4),[])
        self.assertEqual(self.cycle(capture(FP,WINTER),12),[ROOT+'?span=2026-12-25~2027-06-25&limit=150&page=1'])
        self.assertEqual(len(self.rows()),2)
        self.assertEqual(set(map(tuple,self.c.execute("SELECT start,end,timezone,json_extract(payload,'$.nivel') FROM events"))),
                         {('2027-01-20','2027-01-22','Atlantic/Canary','universitario'),
                          ('2027-02-18','2027-02-18','Europe/Madrid','fp')})
        self.assertEqual(self.c.execute("SELECT count(*) FROM revisions WHERE actor='student'").fetchone()[0],2)
        self.assertTrue(self.c.execute("SELECT 1 FROM evidence WHERE field_path='nivel' AND selector LIKE '%596317%'").fetchone())

    def test_real_virtual_branch_and_administrative_meeting(self):
        self.now = self.now.replace(year=2025,month=4,day=1)
        name = 'Universidad de Educación a Distancia'
        org = student.organization(self.c,('https://ieeespain.org/grupos/ramas-estudiantes/',name,None),
                                   'IEEE · '+name,'IEEE Student Branch',name,name)
        self.cycle(capture(ONLINE))
        row, = self.rows()
        self.assertEqual((row['organizationId'],row['eligibility'],row['modality']),(org,'organizer','online'))
        self.assertIsNone(row['city'])
        self.assertIsNone(row['coords'])
        self.now = self.now.replace(year=2026,month=12,day=15)
        meeting = dict(ONLINE,title='IEEE Spain Section – Student Branches Meeting (December 2026)',
                       link='https://events.vtools.ieee.org/m/601799',**{'start-time':'2026-12-21T09:00:00.000Z',
                       'end-time':'2026-12-21T10:00:00.000Z'})
        self.cycle(capture(meeting))
        self.assertEqual(len(self.rows()),1)

    def test_only_confirmed_spanish_students(self):
        for invalid in [{'primary-host':dict(LOCAL,section_spoids='R80015')},{'postal-code':'35002'},
                        {'city':'Paris'},{'address1':''},{'publish':False},{'description':'Descuento para estudiantes'},
                        {'title':'Executive Committee','description':'Open to university students'},
                        {'title':'Winter School','description':'For industry professionals'},
                        {'title':'Seminar','description':'Universidad de Madrid'}]:
            with self.subTest(invalid=invalid):
                self.cycle(capture({**FP,**invalid}),24)
                self.assertEqual(self.rows(),[])
        for i,attrs in [(0,dict(name='France',abbreviation='FR')),(1,dict(name='Administrative'))]:
            page = capture(FP)
            page['included'][i]['attributes'] = attrs
            self.cycle(page,24)
            self.assertEqual(self.rows(),[])

    def test_absence_doubt_cancellation_and_recovery(self):
        self.cycle(capture(FP))
        old, = self.rows()
        self.cycle(capture(),24)
        self.cycle(capture(),24)
        self.assertEqual(len(self.rows()),1)
        for remaining in (1,0):
            self.cycle(capture(dict(FP,description='')),24)
            self.assertEqual(len(self.rows()),remaining)
        self.cycle(capture(FP),24)
        self.assertEqual(self.rows()[0]['id'],old['id'])
        self.cycle(capture(dict(FP,cancelled=True)),24)
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.c.execute("SELECT status_reason FROM events").fetchone()[0],'aggregate_cancelled')

    def test_mixed_audience_does_not_imply_a_university_or_branch(self):
        owasp = dict(FP,title='IEEE Cybersec Spain: Seguridad en la era de la IA - Modo práctico - OWASP Madrid',
                     description='<p>para acercar a profesionales, estudiantes e investigadores de ciberseguridad de Madrid.</p>',
                     link='https://events.vtools.ieee.org/m/596316',address1='Calle de Manuel Tovar, 33',
                     **{'postal-code':'28034','start-time':'2027-01-22T16:00:00.000Z',
                        'end-time':'2027-01-22T19:00:00.000Z'})
        self.cycle(capture(owasp))
        row, = self.rows()
        self.assertEqual((row['start'],row['eligibility']),('2027-01-22','audience'))
        self.assertIsNone(row['organizationId'])
        self.assertNotIn('nivel',json.loads(self.c.execute('SELECT payload FROM events').fetchone()[0]))

    def test_duplicate_and_partial_page(self):
        self.cycle(capture(FP))
        self.cycle(capture(dict(FP,link=WINTER['link'])),24)
        self.assertEqual(len(self.rows()),1)
        page = capture(dict(FP,cancelled=True),WINTER)
        page['included'].pop()
        self.cycle(page,24)
        self.assertEqual(len(self.rows()),1)
        self.assertEqual(self.c.execute("SELECT failures FROM aggregate_pages WHERE key=?",(ROOT,)).fetchone()[0],1)
