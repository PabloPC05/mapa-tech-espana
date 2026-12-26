"""Recortes de los índices y capítulos públicos del 26/12/2026, sin miembros."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import os

from bs4 import BeautifulSoup
import auditar
import comunidades_red as red
import db
import descubrir
import estilos
import hygiene
import operacion
import release
import student
import seguimiento

WP = 'https://events.wordpress.org/upcoming-events/filtered/country/ES/format/in-person/type/meetup/'
GROUP = 'https://gdg.community.dev/gdg-lleida/'
DETAIL = 'https://gdg.community.dev/events/details/google-gdg-lleida-presents-taller-de-liquid-galaxy-y-robotica-con-gemini/'
ZAMORA = dict(title='Agentes de IA sin control: el riesgo invisible detrás de cada integración',
              url='https://www.meetup.com/zamora-wordpress-meetup-group/events/317912874/',
              type='Meetup',location='Zamora, Spain',timestamp=1800552600)
MEETING = dict(id=9,title='Taller de Liquid Galaxy y robótica con Gemini',url=DETAIL,
               chapter_slug='gdg-lleida',chapter_title='GDG Lleida',audience_type='IN_PERSON',status='Published',
               venue_city='Lleida',venue_zip_code='25003',venue_name='Parc Agrobiotech',
               start_date_iso='2026-12-29T09:30:00+01:00',end_date_iso='2026-12-29T13:30:00+01:00')


def wp(*rows):
    return (f'<span>{len(rows)} events</span><input checked name="country[]" value="ES">'
            '<input checked name="format_type[]" value="in-person"><input checked name="event_type[]" value="meetup">'
            '<script>globalEventsPayload["events13"] = '+json.dumps(dict(events=rows))+';</script>')


def bevy(**props):
    return '<script id="__NEXT_DATA__">'+json.dumps(dict(props=dict(pageProps=props)),ensure_ascii=False)+'</script>'


def chapter(**kw):
    data = dict(id=9,city='Lleida',country='ES',title='GDG Lleida',url=GROUP,is_active=True,
                membership_option='OPEN',is_hidden=False,allows_self_join=True)
    data.update(kw)
    block = dict(data=dict(results=[dict(title=MEETING['title'],chapter_id=9,url=DETAIL,
                                        start_date='2026-12-29T08:30:00Z')]))
    return bevy(chapterData=data,chapterSlug='gdg-lleida',customBlockData=dict(prefetchedData={
        '/api/event_slim/for_chapter/9/?page_size=4&status=Live':block}))


class Communities(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.at(26)
        for obj,key,fn in [(seguimiento,'now',lambda:self.stamp), (descubrir,'today',lambda:self.stamp.date()),(student,'now',lambda:self.stamp.isoformat())]:
            clock = patch.object(obj,key,fn)
            clock.start()
            self.addCleanup(clock.stop)
        self.pages = {GROUP:chapter(),DETAIL:bevy(eventData=MEETING),WP:wp(ZAMORA)}

    def at(self,day):
        self.stamp = datetime(2026,12,day,12,tzinfo=timezone.utc)

    def cycle(self):
        def read(url,binary=False,**kw):
            if url not in self.pages:raise OSError()
            return self.pages[url],url
        operacion.begin(self.c)
        with patch.object(estilos,'fetch',read):
            red.refresh(self.c,dict(comunidades=[dict(adapter='wp_next',url=WP)]))
            hygiene.maintain(self.c,self.stamp)
        return release.rows(self.c)

    def enqueue(self):
        red.gdg_index(self.c,[dict(url=GROUP,city='Lleida, Catalonia',country='Spain')])

    def parse(self,adapter,url,html,**src):
        soup = BeautifulSoup(html,'html.parser')
        red.process(self.c,dict(url=url,adapter=adapter,**src),(url,student.plain(soup),soup))

    def test_new_group_outage_cancel_and_disable(self):
        self.assertEqual(len(self.cycle()['organizations']),1)
        self.enqueue()
        self.at(27)
        first = self.cycle()
        self.assertEqual(len(first['organizations']),2)
        self.assertEqual({e['city'] for e in first['events']},{'Zamora','Lleida'})
        self.assertTrue(all(o['kind']==red.KIND and o['university'] is None for o in first['organizations']))
        self.assertTrue(all(e['kind']==red.KIND and e['modality']=='presencial' for e in first['events']))
        with patch.dict(os.environ,OSIX_COMUNIDADES='0'):
            for table in ('organizations','events'):
                self.assertEqual(release.rows(self.c)[table],[])
                release.guard(self.c,table,first[table],[],self.stamp)
        self.at(28)
        del self.pages[GROUP],self.pages[WP]
        self.pages[DETAIL]=bevy(eventData=dict(MEETING,status='Cancelled'))
        after = self.cycle()
        self.assertEqual([o['name'] for o in after['organizations']],['WordPress Zamora'])
        self.assertEqual([e['city'] for e in after['events']],['Zamora'])
        self.assertEqual(len(release.cancellations(self.c,self.stamp)),1)
        with patch.dict(os.environ,OSIX_COMUNIDADES='0'):
            self.assertFalse(release.cancellations(self.c,self.stamp))
        for table in ('organizations','events'):
            release.guard(self.c,table,first[table],after[table],self.stamp)

    def test_retirement_on_anniversary_and_return(self):
        self.assertEqual(red.cutoff('2028-02-29'),'2027-02-28')
        doc=red.evidence(GROUP,'Completed',title=MEETING['title'],city='Lleida',day='2025-12-27')
        org=red.admit(self.c,'GDG Lleida','Lleida',GROUP,doc,'2025-12-27')
        self.c.execute("INSERT INTO directory_presence VALUES(?,?,?)",(org,GROUP,student.now()))
        old=release.rows(self.c)['organizations']
        self.at(27)
        hygiene.maintain(self.c,self.stamp)
        self.assertFalse(release.rows(self.c)['organizations'])
        release.guard(self.c,'organizations',old,[],self.stamp)
        self.enqueue()
        self.assertIn(org,[o['id'] for o in self.cycle()['organizations']])

    def test_no_campus_by_venue_or_generic_approval(self):
        self.pages[DETAIL]=bevy(eventData=dict(MEETING,venue_name='Universitat de Lleida'))
        self.enqueue()
        self.assertTrue(all(not o['university'] for o in self.cycle()['organizations']))
        with self.assertRaises(ValueError):
            student.organization(self.c,(GROUP,'GDG Lleida',None),'GDG Lleida',red.KIND,'GDG Lleida','UdL','Lleida')
        self.assertFalse(self.c.execute('SELECT 1 FROM universities').fetchone())

    def test_online_abroad_private_and_non_members(self):
        self.enqueue()
        self.pages[WP]=wp()
        self.assertEqual(len(self.cycle()['events']),1)
        self.at(27)
        self.pages[DETAIL]=bevy(eventData=dict(MEETING,audience_type='VIRTUAL'))
        self.assertFalse(self.cycle()['events'])
        self.at(28)
        self.pages[DETAIL]=bevy(eventData=MEETING)
        self.assertEqual(len(self.cycle()['events']),1)
        self.at(29)
        self.pages[DETAIL]=bevy(eventData=dict(MEETING,venue_country_code='MX'))
        self.assertFalse(self.cycle()['events'])
        for changes in (dict(membership_option='CLOSED'),dict(is_hidden=True),dict(title='GDG on Campus UAB')):
            self.parse('gdg_city',GROUP,chapter(**changes),city='Lleida')
        self.assertFalse(release.rows(self.c)['organizations'])

    def test_wp_real_negatives_and_incomplete_index(self):
        bad=[dict(ZAMORA,title='WordCamp Valencia 2026',location='València, Spain',
                  url='https://www.meetup.com/wordpress-denia/events/317912874/'),
             dict(ZAMORA,title='WordPress Campus Connect IES Fernando Wirtz',type='Other'),
             dict(ZAMORA,title='[APLAZADO] Charla abierta: ser junior en la era de la IA'),
             dict(ZAMORA,location='Zamora, Mexico'),dict(ZAMORA,title="Organizer's Summer Meet up"),
             dict(ZAMORA,title='Encuentro privado'),dict(ZAMORA,title='Reunión online')]
        self.parse('wp_next',WP,wp(*bad))
        self.assertFalse(release.rows(self.c)['organizations'])
        with self.assertRaises(ValueError):
            self.parse('wp_next',WP,wp(ZAMORA).replace('in-person','online'))
        self.cycle()
        other=dict(ZAMORA,url='https://www.meetup.com/wordpressgranollers/events/317059368/',
                   title="SEO local en temps d'IA",location='Granollers, Spain')
        for _ in range(2):self.parse('wp_next',WP,wp(other).replace('1 events','11 events'))
        self.assertEqual(len(release.rows(self.c)['events']),2)
        for _ in range(2):self.parse('wp_next',WP,wp(other))
        self.assertEqual([e['city'] for e in release.rows(self.c)['events']],['Granollers'])
        self.assertFalse(release.cancellations(self.c,self.stamp))

    def test_static_audit(self):
        records=self.cycle()
        with TemporaryDirectory() as path:
            root=Path(path)
            (root/'index.html').write_text('<a href="agenda/">Agenda</a><a href="agenda.json">Datos</a>')
            meta=dict(schemaVersion=2,scope='student',updatedAt=student.now(),asOf='2026-12-26',revision='x')
            release.generate(root,records,meta,{'marcas.json':b'{}','paletas.json':b'{}'},[])
            self.assertFalse(auditar.audit(root=root)['errores'])
            file=root/'organizaciones.json'
            body=json.loads(file.read_text())
            body['organizations'][0]['university']=dict(name='Universidad')
            file.write_text(json.dumps(body))
            self.assertTrue(auditar.audit(root=root)['errores'])

    def test_cncf_and_aws_require_local_chapter(self):
        index='https://ocgroups.dev/explore?entity=groups&community[0]=cncf&region=europe&limit=100'
        path='/cncf/group/w4sd65g'
        self.parse('cncf_index',index,f"""
          <a href="{path}"><div class="card-title">Cloud Native Barcelona</div>
          <div class="icon-location"></div><span>Barcelona, Spain</span></a>
          <a href="/cncf/group/cloud-native-aachen"><div class="card-title">Cloud Native Aachen</div>
          <div class="icon-location"></div><span>Aachen, Germany</span></a>""")
        self.assertEqual(self.c.execute('SELECT count(*) FROM community_pages').fetchone()[0],1)
        self.pages['https://ocgroups.dev'+path]=f"""
          <h1>Cloud Native Barcelona</h1>Join group Location Barcelona, Spain
          <a href="{path}/event/725zb48"><div class="card-title">Cloud Native Sustainability Month 2026 - Barcelona Edition</div>
          <div class="icon-location"></div><span>SCRM, c/ Bergara 13, Barcelona</span>
          <div class="icon-date"></div><span>Nov 3, 2026 · 6:30 PM CET</span></a>"""
        self.pages[WP]=wp()
        self.assertEqual(self.cycle()['organizations'][0]['lastActivityAt'],'2026-11-03')
        groups=dict(barcelona='AWS User Group Barcelona',galicia='AWS User Group Galicia')
        sessions=[dict(userGroupId='barcelona',timezone='Europe/Madrid',city='Andorra la Vella',title='Hackathon AI + Finance — MoraBanc 2026 | AWS',
                       url='https://www.meetup.com/barcelona-amazon-web-services-meetup/events/317195188/',
                       startDate='2026-11-07T09:00:00.000Z',status='PAST'),
                  dict(userGroupId='galicia',timezone='Europe/Madrid',city='Santiago de Compostela',title='Workshop (Santiago): Save the date',
                       url='https://www.meetup.com/aws-ug-galicia/events/317484975/',
                       startDate='2027-01-21T18:00:00.000Z',status='AUTO_PUBLISHED')]
        def archive():
            return (f"""<event-archive data-groups='{json.dumps(groups)}' data-static='{json.dumps(dict(events=sessions))}'>
                    <a href="/user-groups/barcelona/">AWS User Group Barcelona</a>
                    <a href="/user-groups/galicia/">AWS User Group Galicia</a></event-archive>""")
        self.parse('aws_groups','https://awscommunity.es/events',archive())
        self.assertEqual(len(release.rows(self.c)['organizations']),1)
        sessions.append(dict(sessions[0],city='Barcelona',title='🐉 Agents & Dragons: Once Upon Agentic AI Workshop',
                             startDate='2026-11-09T17:00:00.000Z'))
        self.parse('aws_groups','https://awscommunity.es/events',archive())
        self.assertEqual(len(release.rows(self.c)['organizations']),2)

    def test_gdg_no_cohost_or_internal_meeting(self):
        for title,owner in [("Organizer's Summer Meet up",9),('KubeFest 2026',10)]:
            html = chapter().replace('status=Live','status=Completed').replace(MEETING['title'],title)
            html = html.replace('2026-12-29','2026-08-15').replace('"chapter_id": 9','"chapter_id": '+str(owner))
            self.parse('gdg_city',GROUP,html,city='Lleida')
        self.assertFalse(release.rows(self.c)['organizations'])

    def test_no_duplicate_revisions_from_calendar(self):
        self.cycle()
        before=self.c.execute('SELECT count(*) FROM revisions').fetchone()[0]
        self.at(27)
        self.cycle()
        self.assertEqual(self.c.execute('SELECT count(*) FROM revisions').fetchone()[0],before)
