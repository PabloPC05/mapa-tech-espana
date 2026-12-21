import os
import unittest
from unittest.mock import patch
import contacto


class Contacto(unittest.TestCase):
    def setUp(self):
        self.base = dict(nombre='Prueba', mensaje='Colaboración')
        self.config = dict(OSIX_SMTP_HOST='smtp.example.org', OSIX_SMTP_FROM='web@example.org')

    def test_campos(self):
        for datos in ({}, {'correo':'a@'}, {'telefono':'123'},
                      {'correo':'x@example.org\nBcc: spam@example.org'},
                      {'correo':'x@example.org','destino':'otro@example.org'},
                      {'correo':'x@example.org','nombre':'  '}):
            with self.assertRaises(ValueError):
                contacto.mensaje({**self.base, **datos})

    def test_telefono(self):
        mail=contacto.mensaje(dict(self.base,telefono='+34 600 000 000'))
        self.assertIsNone(mail['Reply-To'])
        self.assertIn('+34 600 000 000',mail.get_content())

    def test_entrega(self):
        mail=contacto.mensaje(dict(self.base,correo='abc@example.org',telefono='600000000'))
        with patch.dict(os.environ,self.config,clear=True),patch.object(contacto,'ultimo',None),patch(
                'contacto.smtplib.SMTP_SSL') as transport:
            self.assertEqual(contacto.enviar(mail),204)
            transport.return_value.__enter__.return_value.send_message.assert_called_once_with(
                mail,from_addr='web@example.org',to_addrs=['action@osix.tech'])
            self.assertEqual(mail['Reply-To'],'abc@example.org')
            self.assertIn('600000000',mail.get_content())
            self.assertEqual(contacto.enviar(mail),429)

    def test_sin_servicio(self):
        mail=contacto.mensaje(dict(self.base,correo='abc@example.org'))
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(contacto.enviar(mail),503)
        with patch.dict(os.environ,self.config,clear=True),patch.object(contacto,'ultimo',None),patch(
                'contacto.smtplib.SMTP_SSL',side_effect=TimeoutError):
            self.assertEqual(contacto.enviar(mail),502)

    def test_retry_after_failure(self):
        mail=contacto.mensaje(dict(self.base,correo='abc@example.org'))
        with patch.dict(os.environ,self.config,clear=True),patch.object(contacto,'ultimo',None),patch(
                'contacto.smtplib.SMTP_SSL',side_effect=TimeoutError):
            self.assertEqual(contacto.enviar(mail),502)
            self.assertEqual(contacto.enviar(mail),502)

    def test_public_origin(self):
        from unittest.mock import Mock
        from email.message import Message
        handler=Mock(path='/api/contacto',headers=Message())
        handler.headers['Origin']='https://action.example.org'
        with patch.dict(os.environ,OSIX_PUBLIC_URL='https://action.example.org/'):
            self.assertEqual(contacto.recibir(handler),415)
            handler.headers.replace_header('Origin','https://action.example.org.test')
            self.assertEqual(contacto.recibir(handler),403)

    def test_limite_independiente_por_cliente(self):
        with patch.dict(os.environ,self.config,clear=True),patch.object(contacto,'ultimo',{}),patch('contacto.smtplib.SMTP_SSL'):
            def submit(client):
                return contacto.enviar(contacto.mensaje(dict(self.base,correo='abc@example.org')),client)
            self.assertEqual([submit('a'),submit('a'),submit('b')],[204,429,204])
