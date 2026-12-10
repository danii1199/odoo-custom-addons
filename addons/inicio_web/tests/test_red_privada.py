import base64
import time

from odoo.addons.auth_totp.models.totp import hotp
from odoo.tests import HttpCase, tagged

from ..models.red_privada import ruta_privada

# Lo que pone Tailscale (Funnel) a una petición que llega de internet
INTERNET = {"X-Forwarded-Host": "odoo.example", "X-Forwarded-Proto": "https", "X-Forwarded-For": "8.8.8.8"}
TAILSCALE = {**INTERNET, "X-Forwarded-For": "100.100.100.100"}
# Quien intenta colarse poniendo una IP de Tailscale: el proxy añade la real al final
FALSA = {**INTERNET, "X-Forwarded-For": "100.100.100.100, 8.8.8.8"}


@tagged("post_install", "-at_install")
class TestRedPrivada(HttpCase):

    def test_rutas(self):
        for ruta in ("/personal", "/odoo", "/odoo/action-1", "/web", "/economia", "/economia/cuentas?banco=BancoNorte",
                     "/ajustes-automatizacion/cuotas", "/coche", "/radar/precios"):
            self.assertTrue(ruta_privada(ruta), ruta)
        for ruta in ("/", "/juegos", "/web/login", "/web/assets/x.css", "/dbd", "/overwatch", "/apachas", "/odoo-x",
                     "/economias", "/conectores/telegram"):
            self.assertFalse(ruta_privada(ruta), ruta)

    def setUp(self):
        super().setUp()
        self.interno = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Interno red", "login": "interno_red", "password": "interno-red-1234",
            "group_ids": [(6, 0, [self.env.ref("base.group_user").id, self.env.ref("inicio_web.group_personal").id])]})

    def test_desde_internet(self):
        self.authenticate("interno_red", "interno-red-1234")
        self.assertEqual(self.url_open("/personal", headers=TAILSCALE).status_code, 200)
        r = self.url_open("/odoo", headers=TAILSCALE, allow_redirects=False)
        self.assertNotEqual(r.status_code, 404)
        # Desde internet no existe, ni con la IP falsificada; y la sesión de un interno se cierra
        for cabeceras in (FALSA, INTERNET):
            self.authenticate("interno_red", "interno-red-1234")
            self.assertEqual(self.url_open("/personal", headers=cabeceras).status_code, 404, cabeceras)
            self.authenticate("interno_red", "interno-red-1234")
            self.assertEqual(self.url_open("/odoo", headers=cabeceras, allow_redirects=False).status_code, 404)
            self.authenticate("interno_red", "interno-red-1234")
            r = self.url_open("/web/session/get_session_info", data="{}", headers={**cabeceras, "Content-Type": "application/json"})
            self.assertNotIn('"uid": %d' % self.interno.id, r.text)
        # Lo público sigue siendo público
        self.authenticate(None, None)
        self.assertEqual(self.url_open("/juegos", headers=INTERNET).status_code, 200)
        portada = self.url_open("/", headers=INTERNET)
        self.assertEqual(portada.status_code, 200)
        self.assertNotIn('href="/personal"', portada.text)

    def test_login_desde_internet(self):
        # Un usuario interno no puede iniciar sesión desde internet; uno de portal, sí
        portal = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Portal red", "login": "portal_red", "password": "portal-red-1234",
            "group_ids": [(6, 0, [self.env.ref("base.group_portal").id])]})
        self.authenticate(None, None)
        r = self.url_open("/web/login", headers=INTERNET, data={
            "login": "interno_red", "password": "interno-red-1234", "csrf_token": self.csrf_token(), "redirect": "/mi-menu"})
        self.assertNotIn("/mi-menu", r.url)
        r = self.url_open("/web/login", headers=INTERNET, data={
            "login": portal.login, "password": "portal-red-1234", "csrf_token": self.csrf_token(), "redirect": "/mi-menu"})
        self.assertIn("/mi-menu", r.url)

    def test_login_con_dos_pasos(self):
        # El código de verificación funciona en la red privada (daba 403 al leer el usuario sin sesión) y no desde internet
        secreto = base64.b32encode(b"0123456789").decode()
        self.interno.sudo().totp_secret = secreto
        for cabeceras, entra in ((INTERNET, False), (TAILSCALE, True)):
            self.authenticate(None, None)
            self.url_open("/web/login", headers=TAILSCALE, data={
                "login": "interno_red", "password": "interno-red-1234", "csrf_token": self.csrf_token()})
            codigo = hotp(base64.b32decode(secreto), int(time.time() / 30))
            r = self.url_open("/web/login/totp", headers=cabeceras, data={
                "totp_token": f"{codigo:06d}", "csrf_token": self.csrf_token(), "redirect": "/mi-menu"})
            (self.assertIn if entra else self.assertNotIn)("/mi-menu", r.url)
