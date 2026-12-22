from datetime import date
import unittest
from unittest.mock import patch
from bs4 import BeautifulSoup
import actualidad,db,student


class CommunityTests(unittest.TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.url='https://example.org/feed/'
        clock=patch('descubrir.today',return_value=date(2026,12,21))
        clock.start()
        self.addCleanup(clock.stop)

    def test_press_uses_real_dates_and_deduplicates(self):
        items=[
            ('Premios Ideas UPV','https://example.org/a','18 Dec 2026'),
            ('Taller de robótica','https://example.org/b','18 Dec 2025'),
            ('Hackathon nuevo','https://example.org/c','18 Dec 2027'),
            ('Otra noticia sobre startups','https://other.example.org/b','18 Dec 2026'),
            ('Cierre de la cafetería','https://example.org/d','18 Dec 2026')]
        xml='<rss><channel>'+''.join(f'<item><title>{t}</title><link>{u}</link><pubDate>Fri, {d} 10:30:00 +0100</pubDate></item>'
                                     for t,u,d in items)+'</channel></rss>'
        for _ in range(2):actualidad.feed(self.c,dict(publisher='Prueba'),xml,self.url)
        latest=actualidad.latest(self.c)
        self.assertEqual(len(latest),1)
        self.assertEqual(latest[0]['published'][:10],'2026-12-18')
        self.assertFalse(self.c.execute('SELECT * FROM events').fetchall())

    def test_student_teams(self):
        html='equipos universitarios de Formula Student en España'
        for status in ('active','inactive'):
            html+=f'''<a href="/equipo/{status}" class="team-card"><span class="badge-{status}"></span>
                <span class="team-card-name">Equipo {status}</span><span class="team-card-uni">US</span>
                <span class="team-card-meta"><span>📍 Sevilla</span></span></a>'''
        soup=BeautifulSoup(html,'html.parser')
        actualidad.directory(self.c,dict(adapter='formula'),(self.url,student.plain(soup),soup))
        names=list(self.c.execute('SELECT name FROM organizations'))
        self.assertEqual([x[0] for x in names],['Equipo active'])

    def test_community_rotation_and_redirects(self):
        import json
        club='https://luma.com/club'
        links=['https://lu.ma/'+str(i).zfill(8) for i in range(13)]
        doc=(club,'Club',BeautifulSoup(''.join(f'<a href="{url}">Evento</a>' for url in links),'html.parser'))
        def detail(target):
            item={'@type':'Event','name':'Taller de datos','url':target,'startDate':'2027-01-21',
                  'organizer':dict(name='Club',url='https://lu.ma/club'),
                  'location':dict(address=dict(addressLocality='Madrid',addressCountry='ES'))}
            body='<script type="application/ld+json">{</script><script type="application/ld+json">'+json.dumps(item)+'</script>'
            return target.replace('luma.com','lu.ma'),'',BeautifulSoup(body,'html.parser')
        with patch.object(student,'document',side_effect=detail):
            for expected in [12,13]:
                actualidad.community(self.c,dict(url='https://lu.ma/club',publisher='Club',quote='Club'),doc)
                self.assertEqual(self.c.execute('SELECT count(*) FROM community_links').fetchone()[0],expected)

    def test_calendar_requires_owner_and_hides_location(self):
        import json
        url='https://luma.com/club'
        event='https://luma.com/abc12345'
        doc=(url,'Con el club',BeautifulSoup('<a href="/abc12345">Sesión</a>','html.parser'))
        for owner,count in [('https://luma.com/other',0),(url,1)]:
            data=dict(name='Encuentro de tecnología',url=event,startDate='2026-12-24',endDate='2026-12-24',
                      organizer=[dict(name='Club',url=owner)],location=dict(address=dict(addressLocality='Madrid',addressCountry='ES')))
            data['@type']='Event'
            soup=BeautifulSoup('<script type="application/ld+json">'+json.dumps(data)+'</script>','html.parser')
            with patch.object(student,'document',return_value=(event,'',soup)):
                actualidad.community(self.c,dict(publisher='Club',quote='Con el club'),doc)
            self.assertEqual(len(actualidad.upcoming(self.c)),count)
        self.assertNotIn('coords',actualidad.upcoming(self.c)[0])
        with patch('descubrir.today',return_value=date(2026,12,25)):
            self.assertFalse(actualidad.upcoming(self.c))
