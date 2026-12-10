import re
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_posts, comprobar_web, post, simular


@tagged("post_install", "-at_install")
class TestWebConciertos(HttpCase):

    def test_web(self):
        artista = self.env["radar.artista"].create({"name": "Grupo web"})
        fuente = self.env["radar.fuente"].create({"name": "Fuente web", "plataforma": "personalizada",
                                                  "notas": "Nota de la fuente web", "activa": False})
        e = self.env["radar.evento"].create({
            "name": "Gira web", "artista_id": artista.id, "fuente_id": fuente.id, "id_externo": "x1",
            "fecha": fields.Datetime.now() + timedelta(days=30), "estado": "en_venta"})
        comprobar_web(self, "/radar/conciertos", "radar.group_user", "ini-radar")
        comprobar_posts(self, [f"/radar/conciertos/evento/{e.id}/vigilar", f"/radar/conciertos/evento/{e.id}/ignorar",
                               "/radar/conciertos/artista/nuevo", f"/radar/conciertos/artista/{artista.id}",
                               f"/radar/conciertos/artista/{artista.id}/activar", f"/radar/conciertos/artista/{artista.id}/buscar",
                               f"/radar/conciertos/artista/{artista.id}/borrar", f"/radar/conciertos/fuente/{fuente.id}/activar"])
        texto = self.url_open("/radar/conciertos").text
        self.assertIn("Gira web", texto)
        self.assertNotIn("Abrir en Odoo", texto)
        r = post(self, f"/radar/conciertos/evento/{e.id}/vigilar", {"vigilar": "1"})
        self.assertIn("Vigilando: Gira web", r.text)
        self.assertTrue(e.vigilar)
        post(self, f"/radar/conciertos/evento/{e.id}/vigilar", {"vigilar": "0"})
        self.assertFalse(e.vigilar)
        r = post(self, f"/radar/conciertos/evento/{e.id}/ignorar", {"ignorar": "1"})
        self.assertIn("Ignorado: Gira web", r.text)
        self.assertTrue(e.descartado)
        self.assertIn("Ignorados (1)", r.text)
        post(self, f"/radar/conciertos/evento/{e.id}/ignorar", {"ignorar": "0"})
        self.assertFalse(e.descartado)

        # Artistas: alta, edición, pausa, buscar ya (worker simulado) y baja
        r = post(self, "/radar/conciertos/artista/nuevo", {"name": "Artista web", "ciudad": "Valencia"})
        self.assertIn("Siguiendo a Artista web", r.text)
        nuevo = self.env["radar.artista"].search([("name", "=", "Artista web")])
        self.assertEqual((nuevo.ciudad, nuevo.activo), ("Valencia", True))
        post(self, f"/radar/conciertos/artista/{nuevo.id}", {"name": "Artista web", "ciudad": "Madrid", "notas": "gira 2027",
                                                       "activo": "1"})
        self.assertEqual((nuevo.ciudad, nuevo.notas), ("Madrid", "gira 2027"))
        post(self, f"/radar/conciertos/artista/{nuevo.id}/activar", {"activo": "0"})
        self.assertFalse(nuevo.activo)
        post(self, f"/radar/conciertos/artista/{nuevo.id}/activar", {"activo": "1"})

        # Fuentes: se ve la nota y se activan/desactivan
        texto = self.url_open("/radar/conciertos/fuentes").text
        self.assertIn("Nota de la fuente web", texto)
        r = post(self, f"/radar/conciertos/fuente/{fuente.id}/activar", {"activa": "1"})
        self.assertIn("Fuente web: activada", r.text)
        self.assertTrue(fuente.activa)
        bloqueada = self.env["radar.fuente"].create({"name": "Bloqueada web", "plataforma": "dice", "activa": False})
        r = post(self, f"/radar/conciertos/fuente/{bloqueada.id}/activar", {"activa": "1"})
        self.assertIn("no se puede activar", r.text)
        self.assertIn("No disponible", r.text)
        self.assertFalse(bloqueada.activa)
        sin_clave = self.env["radar.fuente"].create({"name": "TM web", "plataforma": "ticketmaster",
                                                     "ultimo_error": "Falta TICKETMASTER_API_KEY en el .env"})
        self.assertIn("Le falta su clave", self.url_open("/radar/conciertos/fuentes").text)
        sin_clave.unlink()
        self.env["radar.fuente"].search([("id", "!=", fuente.id)]).write({"activa": False})

        def worker(ruta, datos):
            return {"eventos": [{"id": "n1", "nombre": "Artista web en Madrid", "fecha": "2027-05-01T21:00:00Z"}]}
        with simular(self.env, worker=worker):
            r = post(self, f"/radar/conciertos/artista/{nuevo.id}/buscar")
        self.assertIn("Artista web: 1 fechas nuevas", r.text)
        self.assertIn("Artista web en Madrid", self.url_open("/radar/conciertos").text)
        r = post(self, f"/radar/conciertos/artista/{nuevo.id}/borrar")
        self.assertIn("Ya no sigues a Artista web", r.text)
        self.assertFalse(nuevo.exists())
        self.assertFalse(self.env["radar.evento"].search([("name", "=", "Artista web en Madrid")]))

        # Paginador: ningún evento se queda fuera, y cada acción vuelve a su página
        self.env["radar.evento"].search([]).write({"descartado": False, "vigilar": True})
        self.env["radar.evento"].create([{
            "name": f"Página-{i:03d}-", "artista_id": artista.id, "fuente_id": fuente.id, "id_externo": f"p{i}",
            "fecha": fields.Datetime.now() + timedelta(days=40), "descartado": i >= 65} for i in range(90)])
        vistos = [n for p in range(1, 5) for n in re.findall(r"Página-(\d+)-", self.url_open(
            f"/radar/conciertos?pagina={p}").text.split('id="ignorados"')[0])]
        self.assertEqual(sorted(vistos), [f"{i:03d}" for i in range(65)])
        texto = self.url_open("/radar/conciertos?pagina=2&ignorados=2").text
        self.assertIn("21–40 de 65", texto)
        self.assertIn("Ignorados (25)", texto)
        self.assertEqual(len(re.findall(r"Página-\d+-", texto.split('id="ignorados"')[1])), 5)
        self.assertIn('value="/radar/conciertos?pagina=2&amp;ignorados=2"', texto)
