from datetime import date
from unittest.mock import patch

from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.conectores.controllers import web
from odoo.addons.conectores.models.conectores import N8n, Worker

from .comun import comprobar_posts, post, simular


@tagged("post_install", "-at_install")
class TestAyudasWeb(TransactionCase):

    def test_leer(self):
        self.assertEqual(web.leer_numero("1.234,5"), 1234.5)
        self.assertEqual(web.leer_numero("45.3"), 45.3)
        self.assertEqual(web.leer_numero(" 12 € "), 12.0)
        self.assertEqual(web.leer_numero(""), 0.0)
        with self.assertRaises(ValueError):
            web.leer_numero("abc")
        self.assertEqual(web.leer_entero("1500"), 1500)
        self.assertEqual(web.leer_numero("1.459"), 1.459, "un punto solo es decimal (precio por litro)")
        self.assertEqual(web.leer_fecha("2026-12-09"), date(2026, 12, 9))
        self.assertFalse(web.leer_fecha(""))
        with self.assertRaises(ValueError):
            web.leer_fecha("ayer")
        self.assertEqual(web.leer_opcion("b", [("a", "A"), ("b", "B")]), "b")
        self.assertEqual(web.leer_opcion("z", [("a", "A")], "a"), "a")
        with self.assertRaises(ValueError):
            web.leer_opcion("z", ["a"])
        self.assertEqual(web.decimal_campo(1.5), "1,5")
        self.assertEqual(web.decimal_campo(0), "")


@tagged("post_install", "-at_install")
class TestAjustesWeb(HttpCase):
    """/ajustes-automatizacion: solo administradores; envíos on/off, Telegram y estado de worker y n8n."""

    def setUp(self):
        super().setUp()
        p1 = patch.object(Worker, "salud", lambda self: (True, "responde"))
        p2 = patch.object(N8n, "salud", lambda self: (False, "no responde (ConnectTimeout)"))
        p1.start(), p2.start()
        self.addCleanup(p1.stop)
        self.addCleanup(p2.stop)

    def test_permisos_y_ajustes(self):
        Users = self.env["res.users"].with_context(no_reset_password=True)
        Users.create({"name": "Interno", "login": "aj_interno", "password": "aj-interno-1234",
                      "group_ids": [(6, 0, [self.env.ref("base.group_user").id])]})
        for login in (None, "aj_interno"):
            self.authenticate(login, "aj-interno-1234" if login else None)
            self.assertEqual(self.url_open("/ajustes-automatizacion").status_code, 404, login)
            r = self.url_open("/ajustes-automatizacion/envios", data={"csrf_token": self.csrf_token(),
                                                                      "envios_activos": "1"}, allow_redirects=False)
            self.assertEqual(r.status_code, 404, login)
        Users.create({"name": "Administrador", "login": "aj_admin", "password": "aj-admin-1234",
                      "group_ids": [(6, 0, [self.env.ref("base.group_system").id])]})
        self.authenticate("aj_admin", "aj-admin-1234")
        texto = self.url_open("/ajustes-automatizacion").text
        self.assertIn("Ajustes de automatización", texto)
        self.assertIn("✅ Responde", texto)
        self.assertIn("ConnectTimeout", texto)
        self.assertIn("TELEGRAM_BOT_TOKEN", texto)
        self.assertIn('href="/ajustes-automatizacion"', texto, "entrada en el menú del sitio")
        # Los secretos nunca se pintan, solo si están puestos
        with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "secreto-que-no-sale"}):
            texto = self.url_open("/ajustes-automatizacion").text
        self.assertNotIn("secreto-que-no-sale", texto)
        self.assertIn("Configurado", texto)

        Param = self.env["ir.config_parameter"]
        r = post(self, "/ajustes-automatizacion/envios", {"envios_activos": "1"})
        self.assertIn("Envíos activados", r.text)
        self.assertEqual(Param.get_str("conectores.envios_activos"), "1")
        post(self, "/ajustes-automatizacion/envios", {})
        self.assertEqual(Param.get_str("conectores.envios_activos"), "0")
        r = self.url_open("/ajustes-automatizacion/envios", data={"envios_activos": "1"}, allow_redirects=False)
        self.assertEqual(r.status_code, 400, "sin CSRF")

        with simular(self.env) as enviados:
            r = post(self, "/ajustes-automatizacion/telegram/prueba")
        self.assertEqual(enviados["telegram"][0][0], "sendMessage")
        self.assertIn("Mensaje de prueba enviado", r.text)
        Param.set_str("web.base.url", "http://localhost:8069")
        r = post(self, "/ajustes-automatizacion/telegram/webhook")
        self.assertIn("HTTPS", r.text)


@tagged("post_install", "-at_install")
class TestPaginador(TransactionCase):

    def test_paginar(self):
        pag = web.paginar("/x", 213, {"pagina": "5", "orden": "precio"}, conservar=["orden", "otra"], ancla="lista")
        self.assertEqual((pag["pagina"], pag["paginas"], pag["offset"], pag["limit"]), (5, 11, 80, 20))
        self.assertEqual((pag["desde"], pag["hasta"], pag["total"]), (81, 100, 213))
        self.assertEqual([n if url else None for n, url in pag["numeros"]], [1, None, 4, 5, 6, None, 11])
        self.assertEqual(pag["siguiente"], "/x?orden=precio&pagina=6#lista")
        self.assertEqual(pag["anterior"], "/x?orden=precio&pagina=4#lista")

    def test_paginas_que_no_existen(self):
        for valor, pagina in ((None, 1), ("", 1), ("0", 1), ("-3", 1), ("x", 1), ("²", 1), ("9" * 400, 1), ("99", 3), ("3", 3)):
            self.assertEqual(web.paginar("/x", 41, {"pagina": valor})["pagina"], pagina, valor)
        ultima = web.paginar("/x", 41, {"pagina": "3"})
        self.assertEqual((ultima["desde"], ultima["hasta"], ultima["siguiente"]), (41, 41, None))
        vacio = web.paginar("/x", 0, {})
        self.assertEqual((vacio["paginas"], vacio["offset"], vacio["desde"], vacio["hasta"]), (1, 0, 0, 0))

    def test_direccion(self):
        self.assertEqual(web.direccion("/x", {"pagina": "2", "aviso": "hola"}, ["orden", "pagina"]), "/x?pagina=2")
        self.assertEqual(web.direccion("/x", {}, ["pagina"]), "/x")
