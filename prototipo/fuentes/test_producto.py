"""Reproducir cambios de convocatorias y directorios sobre SQLite temporal."""
from datetime import date
import json
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import academicas,db,listados,programas,release,student


def page(url,html):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Producto(TestCase):
    def setUp(self):
        for target in ['descubrir.today','seguimiento.today']:
            self.enterContext(patch(target,return_value=date(2026,12,22) if target.startswith('desc') else '2026-12-22'))
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.url='https://club.example.org/'
        self.org=student.organization(self.c,(self.url,'Club de estudiantes',None),
                    'Club','Club','Club de estudiantes','UPC','Barcelona',[self.url])

    def events(self):
        return release.rows(self.c)['events']

    def queue(self,reason):
        return [json.loads(row[0]) for row in self.c.execute('SELECT draft FROM review_queue WHERE reason=?',(reason,))]

    def test_change_and_revert_official_edition(self):
        seed=dict(id='session',name='Concurso',city='Barcelona',quote='Para estudiantes',
                  organization=self.org,dateMode='range')
        for d,m in [(3,'febrero'),(4,'marzo'),(3,'febrero')]:
            student.event(self.c,seed,page(self.url,f'Concurso de Barcelona. Para estudiantes. Evento del 3 al 4 de {m} de 2027.'))
            self.assertEqual([(r['id'],r['start']) for r in self.events()],
                             [('session','2027-02-03' if d==3 else '2027-03-03')])
        self.assertEqual(len(self.queue('date_changed')),2)
        student.event(self.c,seed,page(self.url,'Concurso de Barcelona. Para estudiantes. Evento del 3 al 4 de abril de 2028.'))
        self.assertEqual(self.queue('changed_session')[0]['id'],'session')
        self.assertFalse(self.events())

    def local(self,labels):
        html='2026/27 #temporada '+''.join(f"""<div class="elementor-accordion-item">
            <h2 class="elementor-tab-title">FLL {label}</h2>
            <table><tr><td>FIRST LEGO League Challenge</td><td>06 marzo 2027</td></tr></table>
            DIRECCIÓN DE CELEBRACIÓN: {city} CONTACTO</div>""" for label,city in labels)
        programas.first_calendar(self.c,page(self.url,html),(self.url,'Para estudiantes','estudiantes'))

    def test_cancel_one_site_and_rename_another(self):
        self.local([('Asturias – 06 marzo','Oviedo'),('Murcia – 06 marzo','Murcia')])
        ids={e['city']:e['id'] for e in self.events()}
        for i in range(2):
            self.local([('Asturias – CANCELADO','Oviedo'),('Región de Murcia – 06 marzo','Murcia')])
        self.assertEqual([x['id']for x in self.events()],[ids['Murcia']])
        self.assertEqual([r['ids'] for r in self.queue('status_review')],[[ids['Oviedo']]])

    def test_listing_omission_partial_and_return(self):
        sites=[(x,x) for x in ('Murcia','Madrid','Oviedo','Vigo')]
        self.local(sites)
        self.local(sites[:1])
        self.assertFalse(self.queue('listing_absence'))
        self.local(sites[:-1])
        self.local(sites[:-1])
        self.assertEqual(len(self.queue('listing_absence')),1)
        self.assertEqual(len(self.events()),4)
        self.assertEqual(self.c.execute('SELECT count(*) FROM source_records WHERE missing_since IS NOT NULL').fetchone()[0],1)
        self.local(sites)
        self.assertFalse(self.queue('listing_absence'))

    def test_directory_missing_and_partial(self):
        ids={self.org,'b','c','d'}
        def run(items,complete=True):
            listados.reconcile(self.c,self.url,'teams','organization',items,complete)
        run(ids)
        run(ids-{self.org},False)
        self.assertFalse(self.queue('listing_absence'))
        run(ids-{self.org})
        self.assertEqual(self.queue('listing_absence')[0]['id'],self.org)
        run(ids)
        self.assertFalse(self.queue('listing_absence'))

    def test_edition_date_and_participation_required(self):
        url='https://example.org/equipos'
        team=student.organization(self.c,(url,'Club Uno',None),'Club Uno','Formula Student','Club Uno')
        student.supplement(self.c,'organization',team,(url,'Perfil de Club Uno',None),'profile',
                           'https://example.org/equipo/uno','Perfil de Club Uno')
        idx=page(url,'<a href="/edicion/2025">2025</a>')
        for name in ('Otro','Club Uno'):
            doc=page('https://example.org/edicion/2025',f'''Estado Completada Fechas 01/08/2025 – 07/08/2025
                <table><tr><td><a href="/equipo/uno">{name}</a></td><td>ES</td></tr></table>''')
            with patch.object(student,'document',return_value=doc):
                listados.formula_results(self.c,{},idx)
            when=self.c.execute('select last_activity_at from organizations where id=?',(team,)).fetchone()[0]
            self.assertEqual(when,None if name=='Otro' else '2025-08-07')

    def test_conference_checks_edition(self):
        url='https://www.unav.edu/web/FORUN'
        text='Un congreso de estudiantes para estudiantes Tema Sábado, 6 de marzo de 2027 Ed. de Ciencias FORUN Campus Universitario Pamplona'
        academicas.conference(self.c,{},page(url,text+' FORUN 2028'))
        self.assertFalse(self.events())
        academicas.conference(self.c,{},page(url,text+' FORUN 2027'))
        self.assertEqual(self.events()[0]['start'],'2027-03-06')

    def test_awards_require_student_link(self):
        text=('Universidad de Navarra The Investinn Hour 17 | 04 | 2026 proyectos premiados. '
              'El primero fue para Proyecto Uno, desarrollado por A, alumni del Grado de Derecho. '
              'El segundo fue para Proyecto Dos, impulsado por B, estudiante de Biología.')
        academicas.awards(self.c,{},page('https://www.unav.edu/noticias',text))
        self.assertEqual([x['name']for x in release.rows(self.c)['startups']],['Proyecto Dos'])
        self.assertEqual(self.queue('founder_review')[0]['name'],'Proyecto Uno')

    def test_academic_group_title_can_mention_its_faculty(self):
        src=dict(adapter='fdi',university='Universidad Complutense de Madrid',city='Madrid')
        title='Asociación de Programación Competitiva de la Facultad de Informática'
        page1=page(self.url,f'<div class="contenido_vcard"><h2>{title}</h2></div>')
        student.directories(self.c,src,page1)
        self.assertIn(title,[r['name'] for r in release.rows(self.c)['organizations']])

    def test_exclusion_by_subject_is_reassessed_only_for_same_source(self):
        self.c.execute("UPDATE organizations SET status='quarantine',status_reason='outside_tech' WHERE id=?",(self.org,))
        for url,expected in [('https://another.example.org/','quarantine'),(self.url,'active')]:
            student.organization(self.c,(url,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                                 'UPC','Barcelona',ident=self.org)
            self.assertEqual(self.c.execute('select status from organizations where id=?',(self.org,)).fetchone()[0],expected)

    def test_shared_classification_uses_edition_and_separate_cities(self):
        url='https://olimpiada-informatica.cat/'
        target=url+'oicat-2027/'
        name='Olimpíada Informàtica Catalana'
        home=page(url,'<nav><a href="/oicat-2026/">oiCat 2026</a></nav><a href="/oicat-2027">Més informació</a>')
        detail=page(target,name+''' 2027 Classificatori Dissabte 16 de gener , de 16:00 a 20:00.
        presencialment a Barcelona (Campus de Barcelona ) presencialment a Lleida (Campus de Lleida )
        Final Dissabte 13 de febrer , per confirmar Inscripcions obertes''')
        src=dict(name=name,index=self.url,audience=(self.url,'Alumnado','Alumnado'))
        with patch.object(student,'document',return_value=detail)as read:
            self.assertTrue(academicas.regional_rounds(self.c,src,home))
            read.assert_called_once_with(target)
        self.assertEqual({(e['city'],e['start']) for e in self.events()},{('Barcelona','2027-01-16'),('Lleida','2027-01-16')})
        self.assertTrue(self.queue('regional_venue'))

    def test_school_card_with_graphic_heading(self):
        src=dict(adapter='telecos',url=self.url,city='Barcelona',university='UPC')
        doc=page(self.url,'<div class="card-body"><h4><img></h4><h4>Estel</h4></div>')
        student.directories(self.c,src,doc)
        self.assertTrue(self.c.execute("SELECT id FROM organizations WHERE name='Estel'").fetchone())

    def test_school_and_central_register(self):
        name='Atlas'
        source='https://www.ucm.es/asociaciones'
        ident=student.organization(self.c,(self.url,name,None),name,'Club',name,'UCM','Madrid')
        src=dict(adapter='complutense',url=source,university='UCM')
        doc=page(source,'Listado de asociaciones de Estudiantes UCM <div class="wg_txt"><p><strong>Atlas</strong></p>'
               '<p><strong>F</strong><strong>aro</strong></p><p><strong>No figuran asociaciones activas</strong></p></div>')
        for _ in range(2):student.directories(self.c,src,doc)
        result={r[0]:r[1] for r in self.c.execute("SELECT name,id FROM organizations")}
        self.assertEqual(result['Atlas'],ident)
        self.assertEqual(set(result),{'Club','Atlas','Faro'})

    def test_edition_evidence_required_for_winner(self):
        url='https://www.ucm.es/compluemprende/dream-big-ucm-2026'
        text='Dream BIG UCM 2026 Universidad Complutense. De los proyectos finalistas, %s del máster universitario en Arte resultaron ganadores con su propuesta Papel , una idea.'
        for role,n in [('tutores',0),('estudiantes',1),('estudiantes',1)]:
            academicas.dream_result(self.c,dict(url=url),page(url,text%role))
            self.assertEqual(self.c.execute('SELECT count(*) FROM startups').fetchone()[0],n)
        self.assertEqual(self.c.execute('SELECT name FROM startups').fetchone()[0],'Papel')

    def test_fair_needs_verified_organizer_and_matching_host(self):
        url='https://www.upm.es/ferias'
        text='Eventos de Empleo Madrid <p>ETS de Prueba: <a href="https://foro.%s/">Feria 2027</a> - del 12 al 13 de abril 2027</p>'
        student.organization(self.c,(url,'Feria',None),'Feria','Club','Feria','Universidad Politécnica de Madrid','Madrid',['https://feria.escuela.upm.es/'])
        for host,n in [('otro.escuela.upm.es',0),('feria.escuela.upm.es',1)]:
            academicas.faculty_fairs(self.c,dict(url=url),page(url,text%host))
            self.assertEqual(self.c.execute('SELECT count(*) FROM events').fetchone()[0],n)

    def test_partial_channel_is_not_a_website(self):
        self.assertFalse(student.usable_channel('https://asociacion/'))
        self.assertTrue(student.usable_channel('https://asociacion.example.org/'))
