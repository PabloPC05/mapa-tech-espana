"""Recortes de las convocatorias de desarrollo y mutaciones con plazos y crónicas."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

import descubrir
import noticias as n
from test_agregadores import doc


OVIEDO = 'https://ciencias.uniovi.es/'
HACK = """<title>III Hackaton Facultad de Ciencias - Facultad de Ciencias</title>
<h1>Facultad de Ciencias</h1><main><article>
<h2>III Hackaton Facultad de Ciencias</h2>
<div class="text-metadata">Fecha <span>20 enero 2025</span></div>
<p>Se celebrará durante los dias 5, 6 y 7 de febrero de 2025 en la Sala de Grados</p>
<p>La temática central del III Hackaton Facultad de Ciencias será la Inteligencia Artificial (IA).</p>
</article></main>"""
UAB = 'https://www.uab.cat/ca/'
MOSTRA = """<meta property="article:published_time" content="2025-10-27">
<header><h1>Inspira't, aprèn i activa el teu jo emprenedor a la 4a Mostra d'Emprenedoria Universitària</h1></header>
<main><article>La Xarxa d’Emprenedoria Universitària organitza la 4a. Mostra d’Emprenedoria Universitària,
que tindrà lloc a la Universitat Pompeu Fabra (UPF) el dijous 13 de novembre, de 15.30 a 19.00 h,
a l’auditori del campus de la Ciutadella de la UPF de Barcelona.
<p>La Mostra d’Emprenedoria Universitària és gratuïta i oberta a tots els estudiants interessats a emprendre.</p>
</article></main>"""


class Contexto(TestCase):
    def setUp(self):
        clock = patch.object(descubrir,'today',return_value=date(2025,1,20))
        clock.start()
        self.addCleanup(clock.stop)

    def test_titular_fecha_y_cita(self):
        item,fields,_ = n.notice(doc(OVIEDO,HACK),None)
        self.assertEqual(item['name'],'III Hackaton Facultad de Ciencias')
        self.assertEqual((item['start'],item['end']),('2025-02-05','2025-02-07'))
        self.assertIsNone(item['city'])
        self.assertIn('5, 6 y 7 de febrero de 2025',fields['start'][1])
        self.assertEqual(fields['country'][0],'ES')
        self.assertFalse(n.notice(doc(OVIEDO,HACK.replace('6 y 7','6 y 9')),None))

    def test_solo_participativos_en_la_propia_universidad(self):
        self.assertFalse(n.notice(doc('https://example.org/',HACK),None))
        for extra in ('Solo para docentes.', 'Reservado exclusivamente a investigadores.',
                      'Evento cancelado.', 'Se celebrará en cada sede.'):
            with self.subTest(extra=extra):
                self.assertFalse(n.notice(doc(OVIEDO,HACK.replace('</article>',extra+'</article>')),None))
        self.assertFalse(n.notice(doc(OVIEDO,HACK.replace('Hackaton','Jornada de IA')),None))

    @patch.object(descubrir,'today',lambda:date(2025,10,27))
    def test_titular_externo_y_publico_catalan(self):
        item,fields,_ = n.notice(doc(UAB,MOSTRA),None)
        self.assertEqual(item['start'],'2025-11-13')
        self.assertEqual(fields['published'][0],'2025-10-27')
        self.assertIn('estudiants',fields['eligibility'][1])
        self.assertFalse(n.notice(doc(UAB,MOSTRA.replace('dijous','dilluns')),None))
        self.assertFalse(n.notice(doc(UAB,MOSTRA.replace('published_time','modified_time')),'2025-10-27'))

    @patch.object(descubrir,'today',lambda:date(2025,10,27))
    def test_candidata_incompleta_separada_de_vetos(self):
        partial = MOSTRA.split('<p>')[0]+'</article></main>'
        candidate = n.assess(doc(UAB,partial),None)
        self.assertIsInstance(candidate,n.Candidate)
        self.assertEqual(candidate.missing,('audience',))
        self.assertGreater(candidate.score,0)
        self.assertFalse(n.notice(doc(UAB,partial),None))
        self.assertIsNone(n.assess(doc(UAB,partial.replace('dijous','divendres')),None))
        self.assertIsNone(n.assess(doc(UAB,partial.replace('Mostra','Congreso')),None))

    def test_fecha_numerica_y_plazos(self):
        text = 'Plazo de inscripción hasta el 02/02/2025. Se celebrará el 05.02.2025. En la edición anterior, el 20 de enero de 2025.'
        self.assertEqual(n.schedule(text,None,None)[:2],('2025-02-05','2025-02-05'))
        self.assertFalse(n.schedule(text+' Tendrá lugar el 06/02/2025.',None,None))
        self.assertFalse(n.schedule('El 05.02.2025 cierra el plazo de inscripción.',None,None))
        self.assertFalse(n.schedule('Fecha de publicación: 05.02.2025 13:00. Lugar: Madrid.',None,None))
        self.assertFalse(n.schedule('El taller se celebró el 05.02.2025 en Madrid.',None,None))

    def test_titular_con_dias_y_conflicto_de_fin(self):
        title = 'Hackathon PCUV el 16 y el 17 de octubre'
        schedule,_ = n.fechas.choose(title,'2026-09-07','7 septiembre de 2026',title)
        self.assertEqual(schedule[:2],('2026-10-16','2026-10-17'))
        self.assertFalse(n.schedule('La Game Jam tendrá lugar del 30 de enero al 1 de febrero de 2026. '
                                    'Se celebrará del 30 de enero al 2 de febrero de 2026.',None,None))

    def test_fechas_en_varios_idiomas(self):
        for text,day in (('Noiz eta non 2026/07/03, 10:00 Kokapena Ekitaldi aretoa','2026-07-03'),
                         ('O obradoiro terá lugar o 7 de febreiro de 2026.','2026-02-07'),
                         ('The workshop will be held on February 7, 2026.','2026-02-07')):
            with self.subTest(text=text):self.assertEqual(n.schedule(text,None,None)[0],day)

    def test_microdatos_aislados_y_estado(self):
        dates = ('<time itemprop="startDate" datetime="2025-02-05"></time>'
                 '<time itemprop="endDate" datetime="2025-02-07"></time>')
        page = HACK.replace('<article>','<article itemscope itemtype="https://schema.org/Event">')
        page = page.replace('Se celebrará durante los dias 5, 6 y 7 de febrero de 2025',dates+' Lugar:')
        item,fields,_ = n.notice(doc(OVIEDO,page),None)
        self.assertEqual((item['start'],item['end']),('2025-02-05','2025-02-07'))
        self.assertIn('startDate',fields['start'][1].selector)
        for mutation in (page.replace('schema.org/Event','schema.org/Article'),
                         page.replace(dates,dates+'<link itemprop="eventStatus" href="https://schema.org/EventCancelled">'),
                         page.replace(dates,dates+' Se celebrará el 12 de marzo de 2025')):
            self.assertFalse(n.notice(doc(OVIEDO,mutation),None))

    def test_intervalo_y_dias_separados(self):
        context = 'La competición tendrá lugar, entre el 14 y el 16 de abril, en el campus de Móstoles.'
        proof = '13 de abril de 2026'
        result = n.schedule(context,'2026-04-13',proof)
        self.assertEqual(result[:2],('2026-04-14','2026-04-16'))
        self.assertIn(result[2]['start'][1],context)
        self.assertFalse(n.schedule(context.replace('entre el','el'),'2026-04-13',proof))

    def test_fecha_de_cierre_no_es_el_acto(self):
        for phrase in ('Inscripciones. El plazo de inscripción se celebrará el 5 de febrero de 2025.',
                       'Inscripciones hasta el 5 de febrero de 2025 a las 14:00 en la Sala de Grados.',
                       'El 5 de febrero de 2025 acaba el plazo para inscribirse al taller.'):
            with self.subTest(phrase=phrase):self.assertFalse(n.schedule(phrase,None,None))

    def test_fecha_numerica_sin_ano_necesita_ancla(self):
        text = 'El obradoiro terá lugar o 07/02 na facultade.'
        self.assertIsNone(n.schedule(text,'2025-01-20',None))
        result = n.schedule(text,'2025-01-20','20 de enero de 2025')
        self.assertEqual(result[:2],('2025-02-07','2025-02-07'))
        self.assertIn('07/02',result[2]['start'][1])
        self.assertIsNone(n.schedule(text.replace('07/02','07/09'),'2025-01-20','20 de enero de 2025'))
