from datetime import date
import unittest
from unittest.mock import patch
import comunidad as c
import panorama as p
import seguimiento as s
import descubrir

class CommunityPolicy(unittest.TestCase):
    def setUp(self):
        self.row=dict(name='CTF',url='https://example.org/',place=dict(venue='Universidad de Vigo'))

    def test_sede_no_organiza(self):
        for org in ('Universidad de Vigo','USC','Empresa',''):
            self.assertFalse(c.evidence(dict(self.row,organizer=org)))
        self.assertTrue(c.evidence(dict(self.row,organizer='GPUL')))
        self.assertTrue(c.evidence(dict(self.row,organizer='Hackers@UPC')))
        details=descubrir.fields(dict(organizer=[dict(name='GPUL'),dict(name='Universidad de Vigo')]),self.row['url'])
        self.assertFalse(c.evidence({**self.row,**details}))

    def test_organizador_institucional_prevalece_sobre_canal(self):
        self.assertFalse(c.evidence(dict(self.row,source_id='python-madrid',organizer='Universidad de Madrid')))
        self.assertFalse(c.evidence(dict(self.row,url='https://hackvigo.com.malicioso.org')))

    def test_directorio(self):
        source=dict(name='Python local',communityUrl='https://www.meetup.com/es-ES/python-local/',
                    status='active',communityType='tech-meetup',locations=[dict(name='Madrid',latLon=dict(lat=40.42,lon=-3.71))])
        groups=list(c.channels([source,source,dict(source,status='inactive'),dict(source,communityUrl='https://otros.es/')]))
        self.assertEqual(len(groups),1)
        event=dict(self.row,communityCalendar=groups[0]['url'],source_id='cb-python-local')
        self.assertFalse(c.evidence(event))
        self.assertTrue(c.evidence(dict(event,url='https://www.meetup.com/python-local/events/123/')))

    def test_rss_no_es_fecha_del_evento(self):
        xml='<rss><channel><item><title>Próximo CTF</title><link>https://rootedcon.com/a</link><pubDate>Mon, 21 Dec 2026 12:00:00 GMT</pubDate></item></channel></rss>'
        src=dict(id='rss-rooted',name='RootedCON',url='https://rootedcon.com/feed/')
        with patch.object(p.d,'today',return_value=date(2026,12,21)):
            items=list(p.headlines(src,xml))
            self.assertEqual(list(p.headlines(src,xml.replace('rootedcon.com','other.org'))),[])
        db=s.db(':memory:')
        self.addCleanup(db.close)
        p.save_news(db,items+items)
        self.assertEqual(len(p.latest(db,'2026-12-21')),1)
        self.assertEqual(p.latest(db,'2027-03-01'),[])
        self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],0)

    def test_ctf(self):
        self.assertEqual(p.category('Capture the Flag'),'CTF')
        self.assertEqual(p.category('Competición de robótica'),'Competiciones')
        data=dict(name='CTF',startDate='2099-01-10',location=dict(address=dict(addressLocality='Madrid',addressCountry='ES')))
        src=dict(kind='luma',url='https://luma.com/expresso')
        row=p.session(data,'https://luma.com/example',src)
        self.assertNotIn('point',row.get('place',{}))
        self.assertFalse(p.session(dict(data,location=dict(address=dict(addressCountry='PT',addressLocality='Madrid'))),row['url'],src))
