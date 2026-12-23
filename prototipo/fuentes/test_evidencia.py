import os
import unittest
from unittest.mock import patch
import evidencia


@patch.dict(os.environ, OSIX_OLLAMA_MODEL='prueba')
class Evidence(unittest.TestCase):
    event = dict(name='Encuentro Tech',type='Hackathons')
    url = 'https://example.org/'

    def test_ranges(self):
        for label,start,end in [
            ('30 de abril al 2 de mayo de 2027','2027-04-30','2027-05-02'),
            ('25 y 26 de febrero de 2027','2027-02-25','2027-02-26'),
            ('12 al 14 de marzo de 2027','2027-03-12','2027-03-14'),
            ('12-14 marzo 2027','2027-03-12','2027-03-14'),
            ('May 15–17, 2027','2027-05-15','2027-05-17'),
            ('1/3/2027','2027-03-01','2027-03-01'),
            ('2027-04-30 a 2027-05-01','2027-04-30','2027-05-01'),
        ]:
            quote = 'Encuentro Tech ' + label
            answer = dict(quote=quote,start=start,end=end)
            with self.subTest(label=label),patch.object(evidencia,'ask',return_value=answer) as ask:
                result,digest = evidencia.fallback(self.event,quote,self.url,'2027-01-01')
                self.assertEqual(result['evidence']['quote'],quote)
                evidencia.fallback(self.event,quote,self.url,'2027-01-01',digest)
                ask.assert_called_once()

    def test_retry_unsupported_or_rejected(self):
        for label in ('March 14, 2027', 'March 12–14, 2027', 'registration 12 March 2027',
                      '12.3.2027','12/03/2027 provisional','31 de febrero de 2027'):
            quote = 'Encuentro Tech ' + label
            answer = dict(quote=quote,start='2027-03-12',end='2027-03-12')
            with self.subTest(label=label),patch.object(evidencia,'ask',return_value=answer):
                self.assertEqual(evidencia.fallback(self.event,quote,self.url,'2027-01-01','old'),
                                 (self.event,'old'))

    def test_absence_only(self):
        with patch.object(evidencia,'ask',return_value=dict(start='',end='',quote='')):
            for label, saved in [('Próxima edición sin anunciar',True), ('12.3.2027',False)]:
                _,digest = evidencia.fallback(self.event,label,self.url,'2027-01-01')
                self.assertEqual(bool(digest),saved)
