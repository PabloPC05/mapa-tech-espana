"""Portales que publican la fecha de la noticia como texto suelto (ETSIAE, Oviedo, ULPGC, UB)."""
from datetime import date
from unittest.mock import patch
import unittest

from bs4 import BeautifulSoup

import descubrir
import fechas_noticias
import noticias


def read(around,head='',today=date(2025,2,10)):
    soup = BeautifulSoup(f'<html><head>{head}</head><body><main>{around}</main></body></html>','html.parser')
    with patch.object(descubrir,'today',return_value=today):return list(noticias.editorial(soup))


class FechaJuntoAlTitular(unittest.TestCase):
    def test_formatos_sin_etiqueta(self):
        for stamp in ('07.02.2025','7 febrero 2025','07/02/2025','Viernes, 7 de febrero de 2025','7 de febrero de 2025 12:36'):
            self.assertEqual(read(f'<h1>Vuelve el hackathon</h1><div>{stamp}</div><p>Texto.</p>'),['2025-02-07'],stamp)
        self.assertEqual(read('<span>07.02.2025</span><h1>Vuelve el hackathon</h1>'),['2025-02-07'])

    def test_no_es_publicacion(self):
        for html in ('<h1>Taller</h1><div>7 de marzo de 2025</div>',                       # futura, la del acto
                     '<h1>Taller</h1><b>Fecha:</b> <span>7 de febrero de 2025</span>',      # campo del acto
                     '<h1>Taller</h1><div>7 de febrero de 2025</div><div>3 de enero de 2025</div>',
                     '<h1>Taller</h1><aside><div>7 de febrero de 2025</div></aside>',
                     '<h1>Taller</h1><p>El 7 de febrero de 2025 se abrió el centro.</p>'):
            self.assertEqual(read(html),[],html)
        url = '<link rel="canonical" href="https://www.unirioja.es/actividades/olimpiada/">'
        self.assertEqual(read('<h1>Olimpiada</h1><div>7 de febrero de 2025</div>',url),[])

    def test_campo_fecha_con_varios_dias(self):
        text = 'Hackathon de Ciberseguridad. Fecha: del 18 al 21 de noviembre de 2025'
        with patch.object(descubrir,'today',return_value=date(2025,10,13)):
            dates,conflict = fechas_noticias.choose(text,None,None)
            self.assertEqual((dates[0],dates[1],conflict),('2025-11-18','2025-11-21',False))
            # Un único día rotulado solo «Fecha» puede ser el de publicación.
            self.assertIsNone(fechas_noticias.choose('Hackathon. Fecha: 18 de noviembre de 2025',None,None)[0])


if __name__=='__main__':
    unittest.main()
