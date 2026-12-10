from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestPortada(HttpCase):

    def setUp(self):
        super().setUp()
        self.user = self.env["res.users"].create({
            "name": "Lola Prueba", "login": "lola", "password": "lola-lola-1",
            "group_ids": [(6, 0, [self.env.ref("base.group_user").id])]})
        website = self.env.ref("base.default_website")
        self.menu = self.env["website.menu"].create({
            "name": "Rincón de prueba", "url": "/rincon-prueba", "parent_id": website.menu_id.id, "website_id": website.id})

    def test_portada_publica(self):
        r = self.url_open("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("ini-app", r.text)
        self.assertIn("rincón privado", r.text)
        self.assertNotIn("Personalizar menú", r.text)
        self.assertEqual(r.text.count('class="ini-app"'), 1, "un solo panel, el del módulo")
        self.assertIn('data-ini-cielo="arco"', r.text)
        self.assertIn("window.iniSol", r.text)

    def test_ocultar_entrada_del_menu(self):
        self.authenticate("lola", "lola-lola-1")
        r = self.url_open("/")
        self.assertIn("Personalizar menú", r.text)
        self.assertIn('href="/rincon-prueba"', r.text)
        # Guarda sin marcar «Rincón de prueba»: desaparece del menú solo para ella
        r = self.url_open("/inicio/menu", data={"csrf_token": self.csrf_token(), "visible": []})
        self.assertEqual(r.status_code, 200)
        self.assertIn("/rincon-prueba", self.user.ini_menu_oculto)
        self.assertNotIn('href="/rincon-prueba"', self.url_open("/").text)
        self.assertTrue(self.menu.with_user(self.env.ref("base.user_admin")).is_visible)
        # Y vuelve al marcarla
        self.url_open("/inicio/menu", data={"csrf_token": self.csrf_token(), "visible": ["/rincon-prueba"]})
        self.assertNotIn("/rincon-prueba", self.user.ini_menu_oculto or "")
        self.assertIn('href="/rincon-prueba"', self.url_open("/").text)

    def test_portal_desde_el_perfil(self):
        """Un usuario de portal lo cambia desde «Personalizar menú» del desplegable del perfil (/mi-menu)."""
        self.env["res.users"].create({"name": "Pepa", "login": "pepa", "password": "pepa-pepa-1",
                                      "group_ids": [(6, 0, [self.env.ref("base.group_portal").id])]})
        self.authenticate("pepa", "pepa-pepa-1")
        r = self.url_open("/mi-menu")
        self.assertEqual(r.status_code, 200)
        self.assertIn('href="/mi-menu"', r.text)  # el enlace del desplegable
        self.assertIn('value="/rincon-prueba"', r.text)
        r = self.url_open("/inicio/menu", data={"csrf_token": self.csrf_token(), "volver": "mi-menu"})
        self.assertTrue(r.url.endswith("/mi-menu?guardado=1"))
        self.assertIn("Guardado", r.text)
        self.assertNotIn('href="/rincon-prueba"', r.text)

    def test_admin_desde_la_ficha_del_usuario(self):
        """El administrador marca entradas ocultas en la ficha del usuario (pestaña «Menú del sitio»)."""
        admin = self.env.ref("base.user_admin")
        user = self.user.with_user(admin)
        self.assertIn(self.menu, self.env["website.menu"].search(
            self.env["res.users"]._fields["ini_menu_oculto_ids"].domain))
        user.ini_menu_oculto = "/ya-no-existe"
        user.ini_menu_oculto_ids = [(6, 0, self.menu.ids)]
        self.assertEqual(set(self.user.ini_menu_oculto.split()), {"/rincon-prueba", "/ya-no-existe"})
        self.assertEqual(user.ini_menu_oculto_ids, self.menu)
        self.assertFalse(self.menu.with_user(self.user).is_visible)
        user.ini_menu_oculto_ids = [(5,)]
        self.assertEqual(self.user.ini_menu_oculto, "/ya-no-existe")
        self.menu.invalidate_recordset(["is_visible"])
        self.assertTrue(self.menu.with_user(self.user).is_visible)

    def test_entradas_de_un_desplegable(self):
        """Las entradas de dentro de un desplegable («Automatización») también se pueden ocultar, una a una."""
        website = self.env.ref("base.default_website")
        padre = self.env["website.menu"].create({"name": "Cajón", "url": "/cajon", "parent_id": website.menu_id.id,
                                                 "website_id": website.id})
        hija = self.env["website.menu"].create({"name": "Cosa", "url": "/cajon-cosa", "parent_id": padre.id,
                                                "website_id": website.id})
        self.assertIn(hija, self.env["website.menu"].search(
            self.env["res.users"]._fields["ini_menu_oculto_ids"].domain))
        self.assertNotIn(padre, self.env["website.menu"].search(
            self.env["res.users"]._fields["ini_menu_oculto_ids"].domain))
        self.authenticate("lola", "lola-lola-1")
        r = self.url_open("/mi-menu")
        self.assertIn('value="/cajon-cosa"', r.text)
        self.assertIn("Cajón", r.text)
        self.assertNotIn('value="#"', r.text)
        self.assertIn('href="/cajon-cosa"', r.text)
        self.url_open("/inicio/menu", data={"csrf_token": self.csrf_token(), "visible": ["/rincon-prueba"]})
        self.assertNotIn('href="/cajon-cosa"', self.url_open("/").text)

    def test_personal(self):
        """«Personal»: solo con su grupo. Sus apps salen en /personal y desaparecen sueltas del menú y la portada."""
        website = self.env.ref("base.default_website")
        sueltas = self.env["website.menu"].create([
            {"name": n, "url": u, "parent_id": website.menu_id.id, "website_id": website.id}
            for n, u in (("Rutifuerta", "/rutifuerta"), ("Solicitudes IG", "/solicitudes-ig"))])
        # Sin el grupo: ni entrada en el menú ni página (404), y sus apps siguen como siempre
        self.authenticate("lola", "lola-lola-1")
        self.assertNotIn('href="/personal"', self.url_open("/").text)
        self.assertEqual(self.url_open("/personal").status_code, 404)
        self.assertTrue(sueltas.with_user(self.user).mapped("is_visible") == [True, True])
        # Con el grupo
        self.user.group_ids = [(4, self.env.ref("inicio_web.group_personal").id)]
        sueltas.invalidate_recordset(["is_visible"])
        self.assertFalse(any(sueltas.with_user(self.user).mapped("is_visible")))
        portada = self.url_open("/").text
        self.assertIn('href="/personal"', portada)
        self.assertNotIn('href="/rutifuerta"', portada)
        self.assertIn('value="/rutifuerta"', portada, "en «Personalizar menú», dentro de Personal")
        r = self.url_open("/personal")
        self.assertEqual(r.status_code, 200)
        self.assertIn("ini-seccion", r.text)
        self.assertNotIn("ini-ajustes", r.text)  # sin el formulario de «Personalizar menú» del panel
        datos = website.with_user(self.user).inicio_datos(seccion="personal")
        self.assertTrue(all(t["url"] in ("/rutifuerta", "/coche", "/solicitudes-ig") for t in datos["tarjetas"]))
        self.assertIn("personal", [t["clave"] for t in website.with_user(self.user).inicio_datos()["tarjetas"]])

    def test_subniveles(self):
        """«Personalizar menú» en árbol: lo de dentro de un apartado se oculta sin tocar el apartado, y al revés."""
        website = self.env.ref("base.default_website")
        Menu = self.env["website.menu"]
        for n, u in (("Dead by Daylight", "/dbd"), ("Overwatch", "/overwatch")):
            if not Menu.search([("url", "=", u), ("parent_id", "=", website.menu_id.id)]):
                Menu.create({"name": n, "url": u, "parent_id": website.menu_id.id, "website_id": website.id})
        yo = website.with_user(self.user)
        juegos = next(e for e in yo.inicio_menu() if e["url"] == "/juegos")
        self.assertEqual([h["url"] for h in juegos["hijas"]], ["/dbd", "/overwatch"])
        self.assertNotIn("/overwatch", [e["url"] for e in yo.inicio_menu()], "solo dentro de su apartado")
        self.authenticate("lola", "lola-lola-1")

        def guardar(*ocultas):
            self.url_open("/inicio/menu", data={"csrf_token": self.csrf_token(),
                                                "visible": sorted(yo.inicio_menu_urls() - set(ocultas))})
            self.env.invalidate_all()
        self.user.ini_menu_oculto = "/de-otro-sitio"
        guardar("/overwatch")
        self.assertEqual(self.user.ini_menu_ocultos(), {"/overwatch", "/de-otro-sitio"})
        texto = self.url_open("/juegos").text
        self.assertNotIn('href="/overwatch"', texto)
        self.assertIn('href="/juegos"', texto)
        guardar("/juegos")
        portada = self.url_open("/").text
        self.assertNotIn('href="/juegos"', portada, "ni en el menú ni como tarjeta")
        self.assertNotIn('href="/overwatch"', portada, "ni sueltas sus apps")
        self.assertIn('value="/juegos"', portada, "se puede volver a marcar")

    def test_juegos(self):
        """«Juegos»: para todos, también sin sesión. Dead by Daylight y Overwatch salen dentro y no sueltos."""
        website = self.env.ref("base.default_website")
        sueltas = self.env["website.menu"].create([
            {"name": n, "url": u, "parent_id": website.menu_id.id, "website_id": website.id}
            for n, u in (("Dead by Daylight", "/dbd"), ("Overwatch", "/overwatch"))])
        for login in (None, "lola"):
            self.authenticate(login, "lola-lola-1" if login else None)
            portada = self.url_open("/").text
            self.assertIn('href="/juegos"', portada, login)
            self.assertNotIn('href="/dbd"', portada, login)
            self.assertNotIn('href="/overwatch"', portada, login)
            r = self.url_open("/juegos")
            self.assertEqual(r.status_code, 200, login)
            self.assertIn("ini-seccion", r.text)
            self.assertNotIn("rincón privado", r.text)
            if "dbd.killer" in self.env:
                self.assertIn('href="/dbd"', r.text, "tarjeta de DbD dentro de Juegos")
        self.assertFalse(any(sueltas.with_user(self.user).mapped("is_visible")))
        self.assertFalse(any(sueltas.with_user(self.env.ref("base.public_user")).mapped("is_visible")))
        # Sin tarjeta «Backend» (petición del usuario)
        self.assertNotIn('href="/odoo"', self.url_open("/").text.split('class="ini-tarjetas"')[-1])
