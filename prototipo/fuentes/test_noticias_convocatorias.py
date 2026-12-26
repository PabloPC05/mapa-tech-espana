"""Recortes de prensa y agendas de las muestras, con mutaciones adversas."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch
from urllib.robotparser import RobotFileParser

import db
import descubrir
import noticias as n
import prosa
import student
from test_agregadores import doc
from test_noticias import ARTICLE, NEWS, HACK, CTF


class Convocatorias(TestCase):
    def setUp(self):
        for obj,key,value in ((descubrir,'today',date(2026,1,1)),(student,'now','2026-01-01T10:00:00+00:00')):
            mock = patch.object(obj,key,return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def test_publicacion_diciembre_acto_enero(self):
        text = 'La competición se celebrará el viernes 22 de enero.'
        quote = 'Publicada el 29.Dic.2026'
        proof = n.editorial(doc(CTF,'<div>'+quote+'</div>')[2])
        day, = proof
        start,end,fields = n.schedule(text,day,proof[day])
        self.assertEqual((start,end),('2027-01-22','2027-01-22'))
        self.assertEqual(fields['published'],('2026-12-29',quote))
        self.assertIn(fields['start'][1],text)
        self.assertFalse(n.schedule(text,day,None))
        for bad in (text.replace('viernes','jueves'),text.replace('enero','enero de la edición 2026'),
                    text.replace('La competición','El plazo de inscripción'),
                    'La competición se celebró el pasado viernes 22 de enero.',
                    'Se celebrará el 2 de mayo.', 'El próximo viernes 22 de enero cierra el registro.'):
            with self.subTest(bad=bad):self.assertFalse(n.schedule(bad,day,quote))

    def test_curso_asociado_sin_usar_el_reloj(self):
        text = 'El encuentro del curso académico 2026/27 tendrá lugar el 22 de enero.'
        start,_,fields = n.schedule(text,None,None)
        self.assertEqual(start,'2027-01-22')
        self.assertIn(fields['academicYear'][1],text)
        self.assertFalse(n.schedule(text.replace('/27','/28'),None,None))
        self.assertFalse(n.schedule(text,'2025-12-19','19 de diciembre de 2025'))
        self.assertFalse(n.schedule('Curso 2026/27. El encuentro tendrá lugar el 22 de enero.',None,None))

    def test_periodo_unico_y_plazos(self):
        text = 'Fecha de inicio : 20 de octubre de 2026 Fecha de fin : 9 de diciembre de 2026'
        self.assertEqual(n.schedule(text,None,None)[:2],('2026-10-20','2026-12-09'))
        self.assertEqual(prosa.dates(doc(CTF,text)[2],text).citation,text)
        self.assertFalse(n.schedule('Plazo de inscripción. Inscripciones: '+text,None,None))
        with self.assertRaises(n.ediciones.Conflict):n.schedule(text+'. '+text.replace('20 de','21 de'),None,None)
        self.assertFalse(n.schedule('Fecha y hora 20 de octubre de 2026. Fecha y hora 24 de octubre de 2026.',None,None))

    def test_ficha_con_preguntas_y_edicion(self):
        name = 'V Olimpiada Informática de Santa Cruz de Tenerife (OITF)'
        page = ('<h1>Abiertas las inscripciones para la '+name+'</h1>'
                '<p>¿Cuándo? viernes 22 de enero de 2027</p><p>¿Dónde? Aula 16, Campus de Gandia.</p>'
                '<p>¿A quién va dirigido? Estudiantes de Secundaria.</p>')
        item,fields,_ = n.notice(doc(CTF,page),None)
        self.assertEqual((item['name'],item['city'],item['start']),(name,'Gandia','2027-01-22'))
        self.assertEqual(fields['name'],(name,name))
        self.assertFalse(n.notice(doc(CTF,page.replace('viernes','lunes')),None))
        self.assertFalse(n.notice(doc(CTF,page.replace('Estudiantes','Profesores')),None))
        for title in ('Abiertas las inscripciones para la jornada', 'Abiertas las inscripciones para el Taller de programación',
                      'Abiertas las inscripciones para la V Olimpiada hasta el viernes'):
            self.assertEqual(n.event_name(title),title)

    def test_ediciones_con_guion_fuera_del_cuerpo(self):
        name = 'X Olimpiada Informática de Sevilla – V Olimpiada Informática Andaluza'
        page = '<title>'+name+' – 6 de marzo de 2026</title><header><h1>'+name+'</h1></header><main>Bienvenida</main>'
        self.assertEqual(n.headline(doc(CTF,page)[2]),name)

    def test_sede_local_y_final_nacional(self):
        page = """<h1>Olimpiada de Ingenierías Industriales</h1>
          <p>Dirigida a estudiantes de Bachillerato.</p>
          Fase regional en la ETSI de Algeciras el 24 de febrero de 2027.
          La fase nacional se celebrará en Madrid el 23 de junio de 2027."""
        item,_,_ = n.notice(doc(CTF,page),None)
        self.assertEqual((item['city'],item['start']),('Algeciras','2027-02-24'))
        with self.assertRaises(n.ediciones.Conflict):
            n.notice(doc(CTF,page+' Lugar: Burgos.'),None)

    def test_escuela_nombrada_no_domicilio_por_defecto(self):
        venue = 'Se desarrollará de manera presencial en la Escuela Superior de Ingeniería Informática de la Universidad de Vigo.'
        city,fields = n.local_venue('https://oig.gal/',venue,[])
        self.assertIsNone(city)
        self.assertEqual(fields['country'][0],'ES')
        self.assertFalse(n.local_venue(CTF,'Información de la Universidad de Vigo.',[venue]))
        self.assertFalse(n.local_venue(CTF,'Se celebrará online. '+venue,[]))

    def test_pdi_no_es_convocatoria_abierta(self):
        url = 'https://eventos.uco.es/'
        for phrase in ('invita al personal docente e investigador de la universidad','convocamos a investigadores, doctorandos y equipos'):
            self.assertFalse(n.agg.campus_open(url,'Hackathon Universitario',phrase))
        self.assertTrue(n.agg.campus_open(url,'Taller de CTF','Más información del taller'))
        self.assertFalse(n.agg.paid_course_risk('CTF: Hackea el fin de curso',''))
        self.assertTrue(n.agg.paid_course_risk('Curso de programación',''))

    def test_un_salto_sin_formularios_ni_otra_edicion(self):
        c = db.connect(':memory:')
        self.addCleanup(c.close)
        student.setup(c)
        n.setup(c)
        page = ARTICLE.replace('</main>','<a href="https://forms.cloud.microsoft/example">Web oficial</a>'
                               '<a href="https://otro.es/">Más información</a></main>')
        def read(url,html):
            row = dict(c.execute('SELECT * FROM news_pages WHERE url=?',(url,)).fetchone())
            return n.process(c,row,(url,doc(url,html)[2],[]),set())
        n.enqueue(c,NEWS,'article')
        read(NEWS,page)
        self.assertEqual([r[0] for r in c.execute("SELECT url FROM news_pages WHERE kind='series'")],[HACK])
        self.assertEqual(read(HACK,'<h1>Hackathon Universitario</h1>'),'discarded')
        self.assertFalse(n.same_event('UAB THE HACK! 2026','UAB THE HACK! 2027'))
        self.assertFalse(n.same_event('VI Olimpiada Informática Galega','V Olimpiada Informática Galega'))
        self.assertTrue(n.same_event('La hackató UAB THE HACK!','UAB THE HACK!'))
        read(HACK,'<h1>UAB THE HACK!</h1><a href="/2027/">Próxima edición</a>')
        self.assertEqual(c.execute('SELECT count(*) FROM news_pages').fetchone()[0],2)

    def test_solo_publica_la_ficha_del_mismo_evento(self):
        from test_agregadores import OITF, EVENT, TITLE, DESCRIPTION, ld
        c = db.connect(':memory:')
        self.addCleanup(c.close)
        student.setup(c)
        n.setup(c)
        page = '<h1>Abiertas las inscripciones para la '+TITLE+'</h1><a href="'+OITF+'">Web oficial</a>'
        n.enqueue(c,CTF,'article')
        def read(url,html):
            row = dict(c.execute('SELECT * FROM news_pages WHERE url=?',(url,)).fetchone())
            return n.process(c,row,(url,doc(url,html)[2],[]),set())
        self.assertEqual(read(CTF,page),'lead')
        target = '<h1>'+TITLE+'</h1>'+ld(EVENT)+DESCRIPTION
        self.assertEqual(read(OITF,target.replace('V Olimpiada','IV Olimpiada')),'discarded')
        self.assertEqual(read(OITF,target),'verified')
        self.assertEqual({r[0] for r in c.execute('SELECT source_url FROM evidence')},{OITF})

    def test_control_de_centros_y_profesorado(self):
        self.assertFalse(n.participants('Concurso, dirigido a centros educativos de primaria. Categoría Junior.'))
        self.assertFalse(n.participants('Descuento dirigido a estudiantes de grado.'))
        self.assertFalse(n.participants('No está dirigido a estudiantes de grado.'))
        self.assertFalse(n.participants('Premio para estudiantes de la edición anterior.'))
        self.assertFalse(n.candidate('agenda','/taller','Ganadores del taller de programación'))
        self.assertTrue(n.candidate('map','/actividades/taller/','Taller de resolución de problemas para estudiantes'))

    def test_cupo_enlaces_independiente_del_tamano_de_la_cola(self):
        c = db.connect(':memory:')
        self.addCleanup(c.close)
        student.setup(c)
        n.setup(c)
        for i in range(800):n.enqueue(c,f'https://evento{i}.es/','series',NEWS)
        self.assertEqual(len(list(n.select(c,set()))),n.QUOTAS['series'])

    def test_web_lenta_no_alarga_el_ciclo(self):
        rows = [dict(url=f'https://www.salleurl.edu/ca/noticia-{i}') for i in range(35)]
        rows += [dict(url=f'https://www.uca.es/noticia-{i}') for i in range(35)]
        rows += [dict(url='https://www.usal.es/noticia')]
        def policy(host,*,allow=None):
            rules = RobotFileParser()
            rules.parse(['User-agent: *','Crawl-delay: 10'] if 'salle' in host else [])
            return rules
        with patch.object(n.estilos,'policy',side_effect=policy) as robots:
            hosts = [n.estilos.host(r['url']) for r in n.paced(rows)]
        self.assertEqual([hosts.count(h) for h in ('www.salleurl.edu','www.uca.es','www.usal.es')],[9,35,1])
        self.assertEqual(robots.call_count,2)

    def test_intervalo_repetido_con_dia_de_la_semana(self):
        text = ('Entre los días 13 y 14 de febrero la empresa pública Navantia celebra en la Universidad '
                'Politécnica de Cartagena el primer Hackathon. El evento comenzará a las 16:00 del jueves '
                '13 de febrero y durará 24 horas.')
        with patch.object(descubrir,'today',return_value=date(2025,1,29)):
            proof = 'Publicada el 29.Ene.2025'
            self.assertEqual(n.schedule(text,'2025-01-29',proof)[:2],('2025-02-13','2025-02-14'))
            self.assertFalse(n.schedule(text.replace('jueves','viernes'),'2025-01-29',proof))
            self.assertFalse(n.schedule(text.replace('jueves 13','jueves 20'),'2025-01-29',proof))
            self.assertFalse(n.schedule(text,'2025-01-29',None))

    def test_fecha_de_inicio_y_texto_local_deben_coincidir(self):
        text = ('Fecha de inicio : 06/11/2026 00:00 Fecha final : 06/11/2026 23:59. '
                'El próximo tendrá lugar el viernes 6 de noviembre en la Facultad de Turismo.')
        self.assertEqual(n.schedule(text,None,None)[:2],('2026-11-06','2026-11-06'))
        self.assertFalse(n.schedule(text.replace('viernes','lunes'),None,None))
        self.assertFalse(n.schedule(text.replace('viernes 6','viernes 13'),None,None))
