import re
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_posts, comprobar_web, post, simular


@tagged("post_install", "-at_install")
class TestWebPrecios(HttpCase):

    def test_web(self):
        hoy = fields.Date.today()
        p = self.env["precio.producto"].create({"name": "Auriculares web", "url": "https://tienda.example/auris-web",
                                                "precio_objetivo": 50, "precio_actual": 45})
        H = self.env["precio.historico"]
        H.create({"producto_id": p.id, "fecha": hoy - timedelta(days=1), "precio": 60, "precio_min": 60, "precio_max": 60})
        H.create({"producto_id": p.id, "fecha": hoy, "precio": 45, "precio_min": 45, "precio_max": 45})
        self.assertIn(p, self.env["precio.producto"].bajadas_hoy())
        comprobar_web(self, "/radar", "radar.group_user", "ini-radar")
        comprobar_posts(self, ["/radar/precios/nuevo", f"/radar/precios/{p.id}/editar", f"/radar/precios/{p.id}/activar",
                               f"/radar/precios/{p.id}/revisar", f"/radar/precios/{p.id}/borrar"])
        texto = self.url_open("/radar/precios").text
        self.assertIn("Auriculares web", texto)
        self.assertIn("En objetivo", texto)
        self.assertIn("▼ hoy", texto)
        self.assertNotIn("Abrir en Odoo", texto)
        # Histórico con gráfico
        texto = self.url_open(f"/radar/precios/{p.id}").text
        self.assertIn("<polyline", texto)
        self.assertIn("mín. 45,00 €", texto)

        # Alta pegando la URL; repetida o sin URL no
        r = post(self, "/radar/precios/nuevo", {"url": "https://tienda.example/tele-web", "precio_objetivo": "399,90",
                                          "frecuencia": "6"})
        self.assertIn("Guardado: https://tienda.example/tele-web", r.text)
        tele = self.env["precio.producto"].search([("url", "=", "https://tienda.example/tele-web")])
        self.assertEqual((tele.precio_objetivo, tele.frecuencia, tele.activo), (399.9, "6", True))
        r = post(self, "/radar/precios/nuevo", {"url": "https://tienda.example/tele-web", "precio_objetivo": "300"})
        self.assertIn("ya está vigilado", r.text)
        r = post(self, "/radar/precios/nuevo", {"url": "tele", "precio_objetivo": "300"})
        self.assertIn("No se ha guardado", r.text)

        # Editar, pausar, activar, revisar ya (worker simulado) y borrar
        post(self, f"/radar/precios/{tele.id}/editar", {"url": tele.url, "precio_objetivo": "350", "name": "Tele web",
                                                  "frecuencia": "24", "volver": f"/radar/precios/{tele.id}"})
        self.assertEqual((tele.name, tele.precio_objetivo, tele.frecuencia), ("Tele web", 350.0, "24"))
        r = post(self, f"/radar/precios/{tele.id}/activar", {"activo": "0"})
        self.assertIn("En pausa: Tele web", r.text)
        self.assertFalse(tele.activo)
        self.assertIn("En pausa (1)", self.url_open("/radar/precios").text)
        post(self, f"/radar/precios/{tele.id}/activar", {"activo": "1"})
        self.assertTrue(tele.activo)
        with simular(self.env, worker=lambda ruta, datos: {"precio": 340.0, "disponible": True, "tienda": "Tienda"}):
            r = post(self, f"/radar/precios/{tele.id}/revisar")
        self.assertIn("Tele web: 340,00 €", r.text)
        self.assertEqual(tele.precio_actual, 340.0)
        r = post(self, f"/radar/precios/{tele.id}/borrar")
        self.assertIn("Borrado: Tele web", r.text)
        self.assertFalse(tele.exists())

        # Paginador de los vigilados y de los que están en pausa
        self.env["precio.producto"].search([]).write({"activo": False})
        self.env["precio.producto"].create([{
            "name": f"Página-{i:03d}-", "url": f"https://tienda.example/p{i}", "precio_objetivo": 10}
            for i in range(45)])
        vistos = [n for p in (1, 2, 3) for n in re.findall(r"Página-(\d+)-", self.url_open(f"/radar/precios?pagina={p}").text)]
        self.assertEqual(sorted(vistos), [f"{i:03d}" for i in range(45)])
        texto = self.url_open("/radar/precios?pagina=3").text
        self.assertIn("41–45 de 45", texto)
        self.assertIn('value="/radar/precios?pagina=3"', texto)
