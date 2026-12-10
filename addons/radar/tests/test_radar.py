from odoo.tests import HttpCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_web


@tagged("post_install", "-at_install")
class TestRadarWeb(HttpCase):
    """Lo común de la app: /radar, sus tres secciones, el menú del sitio y las direcciones antiguas."""

    def test_secciones_y_menu(self):
        comprobar_web(self, "/radar/conciertos", "radar.group_user", "ini-radar")
        r = self.url_open("/radar")
        self.assertTrue(r.url.endswith("/radar/precios"))
        for url in ("/radar/precios", "/radar/segunda-mano", "/radar/conciertos/artistas"):
            texto = self.url_open(url).text
            self.assertIn("cx-secciones", texto, url)
            for seccion in ('href="/radar/precios"', 'href="/radar/segunda-mano"', 'href="/radar/conciertos"'):
                self.assertIn(seccion, texto, (url, seccion))
            self.assertIn('href="/radar"', texto, "una sola entrada en el menú del sitio")
            self.assertNotIn("/automatizacion", texto, "sin el desplegable antiguo")
        # Las secciones no salen sueltas en el menú del sitio
        menus = self.env["website.menu"].search([("url", "in", ["/precios", "/segunda-mano", "/conciertos"])])
        self.assertFalse(menus)

    def test_direcciones_antiguas(self):
        comprobar_web(self, "/radar", "radar.group_user", "ini-radar")
        for vieja, nueva in (("/precios", "/radar/precios"), ("/precios/7", "/radar/precios/7"),
                             ("/segunda-mano/busquedas", "/radar/segunda-mano/busquedas"),
                             ("/conciertos/artistas?aviso=hola", "/radar/conciertos/artistas?aviso=hola")):
            r = self.url_open(vieja, allow_redirects=False)
            self.assertEqual(r.status_code, 301, vieja)
            self.assertTrue(r.headers["Location"].endswith(nueva), (vieja, r.headers["Location"]))
        # Sin el grupo, ni redirección: 404
        self.authenticate("web_sin", "web-sin-1234")
        self.assertEqual(self.url_open("/precios", allow_redirects=False).status_code, 404)
        self.assertEqual(self.url_open("/radar", allow_redirects=False).status_code, 404)

    def test_ocultar_una_parte(self):
        """Una parte oculta en «Personalizar menú» (inicio_web) pierde su pestaña; su dirección sigue funcionando."""
        if "ini_menu_oculto" not in self.env["res.users"]._fields:
            self.skipTest("sin inicio_web")
        comprobar_web(self, "/radar/conciertos", "radar.group_user", "ini-radar")
        user = self.env["res.users"].search([("login", "=", "web_con")])
        radar = next(e for e in self.env.ref("base.default_website").with_user(user).inicio_menu() if e["url"] == "/radar")
        self.assertEqual([h["url"] for h in radar["hijas"]], ["/radar/precios", "/radar/segunda-mano", "/radar/conciertos"])
        user.ini_menu_oculto = "/radar/precios"
        r = self.url_open("/radar")
        self.assertTrue(r.url.endswith("/radar/segunda-mano"), "abre la primera que se ve")
        self.assertNotIn('href="/radar/precios"', r.text)
        self.assertIn('href="/radar/precios"', self.url_open("/radar/precios").text, "la actual sale siempre")
        user.ini_menu_oculto = "/radar/precios /radar/segunda-mano /radar/conciertos"
        self.assertTrue(self.url_open("/radar").url.endswith("/radar/precios"))
