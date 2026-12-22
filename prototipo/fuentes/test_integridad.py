"""Regresiones de ciclo de vida y procedencia de sesiones estudiantiles."""
from datetime import datetime,timezone
import json
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import db,release,student


class Lifecycle(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.site='https://club.example.org/'
        self.org=student.organization(self.c,(self.site,'Club de estudiantes',None),
            'Club','Club','Club de estudiantes','UPC','Barcelona',[self.site])
        self.src=dict(self.c.execute('SELECT * FROM organization_channels').fetchone(),name='Club')
        self.url=self.site+'events/taller'

    def ingest(self,state='EventScheduled',date='2098-01-03',city='Barcelona',title='Taller de Linux',**extra):
        obj={'@type':'Event','name':title,'eventStatus':state,'startDate':date+'T12:00:00+01:00',
             'location':dict(address=dict(addressLocality=city,addressCountry='ES')),'url':self.url,**extra}
        soup=BeautifulSoup('<script type="application/ld+json">'+json.dumps(obj)+'</script>','html.parser')
        student.structured(self.c,self.src,(self.url,'',soup))
        return release.rows(self.c)['events']

    def test_postponement_then_cancel(self):
        before=self.ingest()[0]
        self.assertIn('startAt',before)
        for _ in range(2):
            delayed=self.ingest('EventPostponed')[0]
            self.assertIsNone(delayed['start'])
            self.assertNotIn('startAt',delayed)
            self.assertEqual(delayed['eventState'],'postponed')
        self.assertFalse(self.ingest('EventCancelled'))
        self.assertEqual(release.cancellations(self.c)[0]['id'],before['id'])

    def test_postponement_then_reschedule(self):
        ident=self.ingest()[0]['id']
        self.ingest('EventPostponed')
        rows=self.ingest('EventRescheduled','2098-01-15',previousStartDate='2098-01-03')
        self.assertEqual([(r['id'],r['start']) for r in rows],[(ident,'2098-01-15')])

    def test_quarantine_sticky(self):
        ident=self.ingest()[0]['id']
        for _ in range(2):self.assertFalse(self.ingest(city='Madrid'))
        self.assertEqual(tuple(self.c.execute("SELECT status,status_reason FROM events WHERE id=?",(ident,)).fetchone()),
                         ('quarantine','changed_session'))
        self.assertEqual(self.c.execute("SELECT count(*) FROM revisions WHERE status='quarantine' AND actor='ingest'").fetchone()[0],1)

    def test_spurious_cancellation(self):
        self.ingest()
        self.assertEqual(len(self.ingest('EventCancelled',organizer={'name':'Otro club'})),1)

    def test_decline(self):
        stamp=datetime(2027,2,4,23,10,tzinfo=timezone.utc)
        rows=[dict(end='2027-02-04')]*4+[dict(end='2027-02-06')]*6
        release.check_decline(rows,6,'events',stamp)
        with self.assertRaisesRegex(ValueError,'30 %'):release.check_decline(rows,4,'events',stamp)
        # En las islas aún es día 4 y los anuncios sin fecha siguen vigentes.
        with self.assertRaises(ValueError):
            release.check_decline([dict(end='2027-02-04',timezone='Atlantic/Canary'),dict(end=None)],1,'events',stamp)

    def test_platforms(self):
        for profile,target,owner in [('https://www.eventbrite.es/o/club-111','https://eventbrite.com/e/taller-22','https://eventbrite.com/o/club-111/'),
                                     ('https://lu.ma/club','https://luma.com/taller','https://luma.com/club')]:
            student.channel(self.c,self.org,profile,self.site)
            item=dict(url=target,organizer='Club')
            src=dict(self.src,id=student.key(self.org,profile),owners=[owner])
            self.assertTrue(student.organizer_matches(self.c,src,item))
            self.assertFalse(student.organizer_matches(self.c,dict(src,owners=[owner+'otro']),item))
            direct=dict(self.src,url=profile,final=owner,direct=(self.site,profile),owners=[owner])
            self.assertTrue(student.organizer_matches(self.c,direct,item))
            self.assertFalse(student.organizer_matches(self.c,direct,dict(item,organizer='Otro')))

    def test_calendar_redirect(self):
        url=self.site+'club.ics'
        student.channel(self.c,self.org,url,url)
        for i,status in enumerate(('CONFIRMED','CANCELLED')):
            raw=f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:42
SUMMARY:Taller de programación en Python
URL:{self.url}
DTSTART:20980103T120000
STATUS:{status}
LOCATION:Barcelona, España
END:VEVENT
END:VCALENDAR"""
            with patch('conectores.fetch',return_value=(raw,self.site+str(i)+'.ics')),patch.object(
                    student,'document',return_value=(self.site,'',BeautifulSoup('','html.parser'))):
                student.channels(self.c,dict(events=[]))
            self.assertEqual(len(release.rows(self.c)['events']),1-i)
        self.assertEqual(self.c.execute("SELECT source_url FROM evidence WHERE field_path='eventState'").fetchone()[0],
                         self.site+'1.ics')

    def test_platform_name_without_link(self):
        profile='https://www.eventbrite.es/o/club-111'
        student.channel(self.c,self.org,profile,self.site)
        self.src.update(id=student.key(self.org,profile),url=profile)
        self.url='https://eventbrite.com/e/taller-22'
        self.assertEqual(len(self.ingest(organizer={'name':'Club'})),1)

    def test_publish_retry_after_scan(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import worker
        with TemporaryDirectory() as temp,patch.object(student,'refresh') as refresh,patch.object(
                worker,'backup'),patch.object(worker,'enrich',return_value={}) as enrich,patch.object(
                worker.release,'publish',side_effect=[ValueError('fallo de publicación'),{}]):
            root=Path(temp)
            with self.assertRaises(ValueError):worker.cycle(self.c,'full',root)
            self.assertTrue(self.c.execute("SELECT 1 FROM jobs WHERE name='student_scanned'").fetchone())
            worker.cycle(self.c,'tick',root)
            refresh.assert_called_once()
            self.assertEqual(enrich.call_count,2)
            self.assertTrue(self.c.execute("SELECT 1 FROM jobs WHERE name='student_full'").fetchone())
            self.assertFalse(self.c.execute("SELECT 1 FROM jobs WHERE name='student_scanned'").fetchone())

    def test_description_interval(self):
        from rastreo import description_interval
        valid='Hackathon de software libre. Del 26 al 28 de febrero de 2027.'
        self.assertEqual(tuple(map(str,description_interval(valid))),('2027-02-26','2027-02-28'))
        self.assertEqual(description_interval(valid+' Inscripciones cerradas.'),description_interval(valid))
        self.assertIsNone(description_interval('Inscripciones '+valid))
        self.assertIsNone(description_interval(valid+' Segunda fecha 10 de julio de 2027'))

    def test_calendar_from_description_without_seed(self):
        obj={'@type':'Event','name':'HackCampus','url':self.site.rstrip('/'),
             'location':dict(address=dict(addressLocality='Barcelona',addressCountry='ES')),
             'description':'Hackathon de estudiantes. Del 4 al 6 de febrero de 2098. Inscripciones cerradas.'}
        soup=BeautifulSoup('<script type="application/ld+json">'+json.dumps(obj)+'</script>','html.parser')
        with patch.object(student,'document',return_value=(self.site,'',soup)):
            student.channels(self.c,dict(events=[]))
        event,=release.rows(self.c)['events']
        self.assertEqual((event['start'],event['end'],event['type']),('2098-02-04','2098-02-06','Hackathons'))
