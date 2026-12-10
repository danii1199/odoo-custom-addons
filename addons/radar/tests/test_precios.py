from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.conectores.tests.comun import simular

from ..models.precios import analizar


@tagged("post_install", "-at_install")
class TestPrecios(TransactionCase):

    def test_analizar(self):
        self.assertTrue(analizar(90, [100, 110, 95])[0])
        real, texto = analizar(100, [80, 120, 130])
        self.assertFalse(real)
        self.assertIn("subió hasta 130.00", texto)
        self.assertFalse(analizar(50, [])[0])

    def test_objetivo_e_historico(self):
        p = self.env["precio.producto"].create({"url": "https://tienda.example/p", "precio_objetivo": 100})
        H = self.env["precio.historico"]
        hoy = fields.Date.today()
        for d, precio in ((5, 130), (3, 120)):
            H.create({"producto_id": p.id, "fecha": hoy - timedelta(days=d), "precio": precio, "precio_min": precio,
                      "precio_max": precio})
        precios = [110, 99, 98, 105, 95]

        def worker(ruta, datos):
            return {"precio": precios.pop(0), "titulo": "Auriculares", "disponible": True, "tienda": "tienda.example"}

        with simular(self.env, worker) as env:
            p.revisar()
            self.assertEqual(p.name, "Auriculares")
            self.assertFalse(env["telegram"])
            p.revisar()                                     # 99 ≤ 100 → aviso
            self.assertEqual(len(env["telegram"]), 1)
            self.assertIn("Mínimo real", env["telegram"][0][1]["text"])
            self.assertEqual(env["n8n"][0][1]["tipo"], "precio_objetivo")
            p.revisar()                                     # 98: ya avisado
            self.assertEqual(len(env["telegram"]), 1)
            p.revisar()                                     # 105: se rearma
            self.assertFalse(p.avisado)
            p.revisar()                                     # 95: avisa otra vez
            self.assertEqual(len(env["telegram"]), 2)
        dia = H.search([("producto_id", "=", p.id), ("fecha", "=", hoy)])
        self.assertEqual(len(dia), 1, "un registro por día")
        self.assertEqual((dia.precio, dia.precio_min, dia.precio_max), (95, 95, 110))
