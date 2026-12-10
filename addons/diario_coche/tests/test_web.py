from odoo.tests import HttpCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_posts, comprobar_web, post


@tagged("post_install", "-at_install")
class TestWebCoche(HttpCase):

    def test_web(self):
        comprobar_web(self, "/coche", "diario_coche.group_user", "ini-coche")
        for url in ("/coche/repostajes", "/coche/mantenimiento", "/coche/vehiculos"):
            self.assertEqual(self.url_open(url).status_code, 200, url)
        v = self.env["coche.vehiculo"].search([], limit=1) or self.env["coche.vehiculo"].create({"name": "Prueba"})
        comprobar_posts(self, ["/coche/repostaje", f"/coche/vehiculo/{v.id}", "/coche/vehiculo", "/coche/tipo",
                               "/coche/mantenimiento/nuevo"])
        self.assertNotIn("Abrir en Odoo", self.url_open("/coche").text)

        km = v.km_actuales + 500
        r = post(self, "/coche/repostaje", {"vehiculo_id": v.id, "km": str(km), "litros": "30,5", "importe": "45,75",
                                            "lleno": "1", "gasolinera": "Prueba"})
        self.assertIn("Repostaje guardado", r.text)
        rep = self.env["coche.repostaje"].search([("vehiculo_id", "=", v.id), ("km", "=", km)])
        self.assertEqual(rep.litros, 30.5)
        self.assertEqual(rep.precio_litro, 1.5)
        # Datos que no valen: no se guarda y se avisa
        r = post(self, "/coche/repostaje", {"vehiculo_id": v.id, "km": str(km + 10), "litros": "abc"})
        self.assertIn("No se ha guardado", r.text)
        self.assertFalse(self.env["coche.repostaje"].search([("vehiculo_id", "=", v.id), ("km", "=", km + 10)]))

        # Editar: con litros e importe se recalcula el precio por litro
        r = post(self, f"/coche/repostaje/{rep.id}", {"km": str(km), "litros": "40", "importe": "60",
                                                      "precio_litro": "1,5", "lleno": "1", "gasolinera": "Prueba"})
        self.assertIn("Repostaje actualizado", r.text)
        self.assertEqual((rep.litros, rep.importe, rep.precio_litro), (40.0, 60.0, 1.5))
        self.assertIn("Prueba", self.url_open("/coche/repostajes").text)
        r = post(self, f"/coche/repostaje/{rep.id}/borrar")
        self.assertIn("Repostaje borrado", r.text)
        self.assertFalse(rep.exists())

        # Tipos de mantenimiento: alta, edición (recalcula el próximo) y borrado bloqueado si se usa
        r = post(self, "/coche/tipo", {"name": "Filtro web", "intervalo_km": "100", "intervalo_meses": "0"})
        self.assertIn("Tipo guardado: Filtro web", r.text)
        tipo = self.env["coche.mantenimiento.tipo"].search([("name", "=", "Filtro web")])
        r = post(self, "/coche/mantenimiento/nuevo", {"vehiculo_id": v.id, "tipo_id": tipo.id, "km": str(km - 50),
                                                      "fecha": "2026-01-10", "importe": "35,5", "taller": "Taller web"},
                 {"adjunto": ("factura.pdf", b"%PDF-1.4 prueba", "application/pdf")})
        self.assertIn("Apuntado: Filtro web", r.text)
        m = self.env["coche.mantenimiento"].search([("tipo_id", "=", tipo.id)])
        self.assertEqual((m.km, m.importe, m.adjunto_nombre, m.proximo_km), (km - 50, 35.5, "factura.pdf", km + 50))
        self.assertIn("Filtro web", self.url_open("/coche").text)
        post(self, f"/coche/tipo/{tipo.id}", {"name": "Filtro web", "intervalo_km": "1000", "intervalo_meses": "0"})
        self.assertEqual(m.proximo_km, km + 950)
        r = post(self, f"/coche/tipo/{tipo.id}/borrar")
        self.assertIn("tiene mantenimientos", r.text)
        self.assertTrue(tipo.exists())

        # Editar el mantenimiento (próximo a mano), hecho hoy y borrado
        r = post(self, f"/coche/mantenimiento/{m.id}", {"tipo_id": tipo.id, "fecha": "2026-01-10", "km": str(km - 50),
                                                        "proximo_km": str(km + 5000), "notas": "con nota"})
        self.assertIn("Mantenimiento actualizado", r.text)
        self.assertEqual((m.proximo_km, m.notas), (km + 5000, "con nota"))
        self.assertEqual(m.adjunto_nombre, "factura.pdf", "sin archivo nuevo se queda el que había")
        r = post(self, f"/coche/mantenimiento/{m.id}/hecho", {"volver": "/coche/mantenimiento"})
        self.assertIn("Apuntado: Filtro web", r.text)
        self.assertFalse(m.vigente)
        nuevo = self.env["coche.mantenimiento"].search([("tipo_id", "=", tipo.id), ("vigente", "=", True)])
        post(self, f"/coche/mantenimiento/{nuevo.id}/borrar")
        post(self, f"/coche/mantenimiento/{m.id}/borrar")
        r = post(self, f"/coche/tipo/{tipo.id}/borrar")
        self.assertIn("Tipo borrado", r.text)

        # Vehículos: alta, edición y archivado
        r = post(self, "/coche/vehiculo", {"name": "Moto web", "matricula": "1234abc", "combustible": "gasolina",
                                           "km_manual": "1200"})
        self.assertIn("Vehículo guardado: Moto web", r.text)
        moto = self.env["coche.vehiculo"].search([("name", "=", "Moto web")])
        self.assertEqual((moto.matricula, moto.km_actuales), ("1234ABC", 1200))
        self.assertIn("Moto web", self.url_open(f"/coche?v={moto.id}").text)
        post(self, f"/coche/vehiculo/{moto.id}", {"name": "Moto web", "combustible": "gasolina", "active": "0"})
        self.assertFalse(moto.active)
        r = post(self, "/coche/vehiculo", {"name": ""})
        self.assertIn("No se ha guardado", r.text)
