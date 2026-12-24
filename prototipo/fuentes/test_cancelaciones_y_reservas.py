"""Títulos con la cancelación en plural y sesiones para directivos (fichas reales de UHU y Loyola)."""
import json
import unittest

from bs4 import BeautifulSoup

import agregadores
import student


def ficha(name,description):
    url = 'https://eventos.uhu.es/1/detail/x.html'
    event = {'@context':'https://schema.org','@type':'Event','name':name,'url':url,'description':description,
             'startDate':'2099-06-25T09:00:00+02:00','endDate':'2099-06-25T12:00:00+02:00',
             'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
             'eventStatus':'https://schema.org/EventScheduled',
             'location':{'@type':'Place','name':'Facultad','address':{'addressLocality':'Huelva','addressCountry':'ES'}}}
    soup = BeautifulSoup(f'<title>{name}</title><h1>{name}</h1><script type="application/ld+json">'
                         +json.dumps(event)+'</script>','html.parser')
    return url,student.plain(soup),soup


class Vetos(unittest.TestCase):
    def test_titulo_suspendido_o_cancelado_en_plural(self):
        for word in ('Suspendidas','CANCELADAS','aplazados'):
            self.assertIsNone(agregadores.extract(ficha(f'XI Jornadas de Robótica ({word})','Taller para estudiantes.'),campus=True))

    def test_sesion_para_puestos_de_direccion_es_reservada(self):
        text = 'Una sesión pensada para personas en puestos de dirección, responsables de área y profesionales.'
        self.assertTrue(agregadores.RESERVED.search(text))
        self.assertFalse(agregadores.RESERVED.search('Taller pensado para estudiantes de cualquier grado.'))


if __name__=='__main__':
    unittest.main()
