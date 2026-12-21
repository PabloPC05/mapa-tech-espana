import unittest
from unittest.mock import patch
import descubrir
from previsiones import enrich, osix_page

URL='https://demo.osix.tech/'
HEAD='<title>Demo. Hackathon en Galicia</title><meta name="description" content="Organiza OSIX.">'
TODAY='2026-12-01'

class Previsiones(unittest.TestCase):
    def test_descubrimiento_sin_sede(self):
        html=HEAD+'<noscript>Edición prevista del 1 al 4 de septiembre de 2027.</noscript>'
        with patch.object(descubrir,'fetch',return_value=(html,URL)),patch.object(descubrir,'today',return_value=TODAY):
            rows,_=descubrir.scan(URL)
        self.assertEqual(len(rows),1)
        item=rows[0]
        self.assertIsNone(item['start'])
        self.assertIsNone(item['coords'])
        self.assertEqual(item['expectedEnd'],'2027-09-04')
        self.assertEqual(item['region'],'Galicia')
        self.assertEqual(item['expectedSource'],URL)
        confirmed=enrich(dict(item,start='2027-09-03'),html,URL,TODAY)
        self.assertNotIn('expectedMonth',confirmed)
        self.assertNotIn('expected',confirmed)

    def test_mes_sin_dia(self):
        html=HEAD+'Próximamente · Abril 2027'
        event=osix_page(html,URL,TODAY)
        self.assertEqual(event['expectedMonth'],'2027-04')
        self.assertNotIn('expectedStart',event)
        self.assertIsNone(osix_page(html,'https://demo.osix.tech.example/',TODAY))

    def test_no_interpreta_inscripciones_ni_fechas_ambiguas(self):
        for text in ['Inscripción prevista del 2 al 4 de marzo de 2027',
                     'Edición prevista del 1 al 31 de febrero de 2027',
                     'Próximamente · Marzo 2027. Próximamente · Abril 2027',
                     'Próximamente · Marzo 2025','<script>Próximamente · Marzo 2027</script>']:
            with self.subTest(text=text):
                self.assertIsNone(osix_page(HEAD+text,URL,TODAY))

    def test_confirmacion_explicita(self):
        item=osix_page(HEAD+'Próximamente · Abril 2027',URL,TODAY)
        html=HEAD+'El encuentro se celebrará del 3 al 4 de abril de 2027.'
        confirmed=enrich(item,html,URL,TODAY)
        self.assertEqual(confirmed['start'],'2027-04-03')
        self.assertEqual(confirmed['end'],'2027-04-04')
        self.assertNotIn('expectedMonth',confirmed)
        self.assertIsNone(enrich(item,html.replace('2027','2028'),URL,TODAY)['start'])
