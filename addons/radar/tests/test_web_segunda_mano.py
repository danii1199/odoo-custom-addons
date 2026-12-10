import re

from odoo.tests import HttpCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_posts, comprobar_web, post, simular


@tagged("post_install", "-at_install")
class TestWebSegundaMano(HttpCase):

    def test_web(self):
        b = self.env["segunda.busqueda"].create({"name": "bici web"})
        a = self.env["segunda.articulo"].create({
            "busqueda_id": b.id, "plataforma": "wallapop", "id_externo": "w1", "name": "Bici web de carretera",
            "precio": 300, "url": "https://es.wallapop.com/item/bici-web", "cumple": True})
        comprobar_web(self, "/radar/segunda-mano", "radar.group_user", "ini-radar")
        comprobar_posts(self, ["/radar/segunda-mano/busqueda/nueva", f"/radar/segunda-mano/busqueda/{b.id}/editar",
                               f"/radar/segunda-mano/busqueda/{b.id}/activar", f"/radar/segunda-mano/busqueda/{b.id}/borrar",
                               f"/radar/segunda-mano/articulo/{a.id}/borrar", "/radar/segunda-mano/vistos"])
        texto = self.url_open("/radar/segunda-mano").text
        self.assertIn("Bici web de carretera", texto)
        self.assertIn("Nuevo", texto)
        self.assertNotIn("Abrir en Odoo", texto)
        self._comprobar_orden_y_paginas()
        r = self.url_open(f"/radar/segunda-mano/abrir/{a.id}", allow_redirects=False)
        self.assertEqual(r.headers["Location"], a.url)
        self.env.invalidate_all()
        self.assertTrue(a.visto)
        a.visto = False
        r = post(self, "/radar/segunda-mano/vistos")
        self.assertIn("marcados como vistos", r.text)
        self.assertTrue(a.visto)

        # Búsquedas: alta con todos los filtros, edición, pausa, revisar ya y borrado
        r = post(self, "/radar/segunda-mano/busqueda/nueva", {
            "name": "cámara web", "plataforma": "vinted", "precio_min": "50", "precio_max": "200,5",
            "estado": "bueno", "frecuencia": "60", "limite": "80", "excluir": "rota, piezas", "todas_palabras": "1", "avisar": "1",
            "activa": "1"})
        self.assertIn("Búsqueda guardada: cámara web", r.text)
        nueva = self.env["segunda.busqueda"].search([("name", "=", "cámara web")])
        self.assertEqual((nueva.plataforma, nueva.precio_min, nueva.precio_max, nueva.estado, nueva.frecuencia,
                          nueva.excluir, nueva.incluir_reservados, nueva.activa),
                         ("vinted", 50.0, 200.5, "bueno", "60", "rota, piezas", False, True))
        r = post(self, "/radar/segunda-mano/busqueda/nueva", {"name": "x", "precio_min": "300", "precio_max": "100"})
        self.assertIn("No se ha guardado", r.text)
        self.assertEqual(nueva.limite, "80")
        self.assertIn("cámara web", self.url_open("/radar/segunda-mano/busquedas").text)
        post(self, f"/radar/segunda-mano/busqueda/{nueva.id}/editar", {
            "name": "cámara réflex web", "plataforma": "ambas", "estado": "cualquiera", "frecuencia": "30",
            "incluir_reservados": "1", "activa": "1", "excluir": "rota"})
        self.assertEqual((nueva.name, nueva.plataforma, nueva.incluir_reservados, nueva.avisar),
                         ("cámara réflex web", "ambas", True, False))
        post(self, f"/radar/segunda-mano/busqueda/{nueva.id}/activar", {"activa": "0"})
        self.assertFalse(nueva.activa)

        def worker(ruta, datos):
            return {"articulos": [{"id": "v9", "titulo": "Cámara réflex web", "precio": 120, "url": "https://x.example/9"},
                                  {"id": "v10", "titulo": "Cámara réflex web rota", "precio": 20, "descripcion": "rota"}]}
        with simular(self.env, worker=worker):
            r = post(self, f"/radar/segunda-mano/busqueda/{nueva.id}/revisar", {"volver": f"/radar/segunda-mano/busqueda/{nueva.id}"})
        self.assertIn("Revisada:", r.text)
        texto = self.url_open(f"/radar/segunda-mano/busqueda/{nueva.id}").text
        self.assertIn("Cámara réflex web", texto)
        self.assertIn("Descartados", texto)

        # Quitar un artículo: no se borra (volvería como nuevo), se descarta
        r = post(self, f"/radar/segunda-mano/articulo/{a.id}/borrar")
        self.assertIn("Quitado", r.text)
        self.assertFalse(a.cumple)
        self.assertNotIn("Bici web de carretera", self.url_open("/radar/segunda-mano").text)

        r = post(self, f"/radar/segunda-mano/busqueda/{nueva.id}/borrar")
        self.assertIn("Búsqueda borrada", r.text)
        self.assertFalse(nueva.exists())

    def _comprobar_orden_y_paginas(self):
        """Orden y paginador en la portada de la parte y en la página de una búsqueda."""
        otra = self.env["segunda.busqueda"].create({"name": "orden"})
        comun = {"busqueda_id": otra.id, "plataforma": "vinted"}
        articulos = self.env["segunda.articulo"].create([{
            **comun, "id_externo": f"o{i}", "name": f"Orden-{i:03d}-", "precio": 1000 + i, "estado": estado, "cumple": True}
            for i, estado in enumerate(["bueno", "nuevo", False, "como_nuevo"] + ["aceptable"] * 37)])
        self.env["segunda.articulo"].create([{
            **comun, "id_externo": f"d{i}", "name": f"Fuera-{i:03d}-", "precio": i, "cumple": False} for i in range(25)])
        ruta = f"/radar/segunda-mano/busqueda/{otra.id}"

        def nombres(que="Orden", **params):
            return re.findall(rf"{que}-(\d+)-", self.url_open(ruta, params=params).text)
        # 41 artículos: 20 + 20 + 1, sin repetir ni saltarse ninguno
        paginas = [nombres(orden="precio", pagina=n) for n in (1, 2, 3)]
        self.assertEqual([len(p) for p in paginas], [20, 20, 1])
        self.assertEqual(sum(paginas, []), [f"{i:03d}" for i in range(41)])
        self.assertEqual(nombres(orden="precio", pagina=99), ["040"], "una página que no existe, la última")
        self.assertEqual(len(nombres(orden="x", pagina="7; drop")), 20, "lo no válido, por defecto")
        self.assertEqual(nombres(orden="precio_desc")[:2], ["040", "039"])
        self.assertEqual(nombres(orden="estado")[:3], ["001", "003", "000"])
        self.assertEqual(nombres(orden="estado", pagina=3), ["002"])
        # Los descartados van con su propio paginador, sin mover el otro
        self.assertEqual(len(nombres("Fuera")), 20)
        self.assertEqual(len(nombres("Fuera", descartados=2)), 5)
        self.assertEqual(len(nombres(descartados=2)), 20)
        texto = self.url_open(ruta, params={"orden": "precio", "pagina": 3}).text
        self.assertIn("41–41 de 41", texto)
        self.assertIn(f'href="{ruta}?orden=precio&amp;pagina=2#articulos"', texto)
        self.assertIn(f'value="{ruta}?orden=precio&amp;pagina=3"', texto, "las acciones vuelven a la misma página")
        # Al quitar el único de la última página se cae en la anterior
        r = post(self, f"/radar/segunda-mano/articulo/{articulos[40].id}/borrar", {"volver": f"{ruta}?orden=precio&pagina=3"})
        self.assertIn("Quitado: Orden-040-", r.text)
        self.assertIn("21–40 de 40", r.text)
        # Portada de la parte
        texto = self.url_open("/radar/segunda-mano?orden=precio_desc&pagina=2").text
        self.assertLessEqual(len(re.findall(r"Orden-\d+-", texto)), 20)
        self.assertIn('href="/radar/segunda-mano?orden=precio_desc&amp;pagina=1#articulos"', texto)
        otra.unlink()
