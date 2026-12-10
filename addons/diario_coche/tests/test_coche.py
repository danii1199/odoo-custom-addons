from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.conectores.tests.comun import simular


@tagged("post_install", "-at_install")
class TestCoche(TransactionCase):

    def setUp(self):
        super().setUp()
        self.v = self.env["coche.vehiculo"].create({"name": "Prueba", "km_manual": 1000})

    def _rep(self, km, litros=None, importe=None, precio=None, lleno=True):
        return self.env["coche.repostaje"].create({"vehiculo_id": self.v.id, "km": km, "litros": litros,
                                                   "importe": importe, "precio_litro": precio, "lleno": lleno})

    def test_consumo_lleno_a_lleno(self):
        a = self._rep(10000, 40, 60)
        self.assertEqual(a.precio_litro, 1.5)
        self.assertEqual(a.consumo, 0, "sin lleno anterior no hay consumo")
        self._rep(10300, 10, precio=1.6, lleno=False)          # parcial: suma al siguiente lleno
        c = self._rep(10800, importe=37.5, precio=1.5)
        self.assertEqual(c.litros, 25)
        self.assertEqual(c.km_recorridos, 800)
        self.assertAlmostEqual(c.consumo, 35 / 800 * 100, places=2)
        self.assertAlmostEqual(c.coste_km, (16 + 37.5) / 800, places=3)
        self.assertEqual(self.v.km_actuales, 10800)

    def test_avisos_por_fecha_y_km(self):
        tipo = self.env["coche.mantenimiento.tipo"].create({"name": "Aceite", "intervalo_km": 15000, "intervalo_meses": 12})
        hoy = fields.Date.today()
        m = self.env["coche.mantenimiento"].create({"vehiculo_id": self.v.id, "tipo_id": tipo.id,
                                                    "fecha": hoy - timedelta(days=200), "km": 1000})
        self.assertEqual(m.proximo_km, 16000)
        self.assertEqual(m.estado_aviso, "ok")
        self._rep(15200, 30, 45)          # faltan 800 km → próximo
        with simular(self.env) as env:
            self.env["coche.mantenimiento"]._cron_avisos()
            self.assertEqual(len(env["telegram"]), 1)
            self.assertIn("se acerca", env["telegram"][0][1]["text"])
            self.env["coche.mantenimiento"]._cron_avisos()
            self.assertEqual(len(env["telegram"]), 1, "no repite el aviso")
            nuevo = m.hecho_hoy()
            self.assertTrue(nuevo.vigente)
            self.assertFalse(m.vigente)
            self.assertEqual(nuevo.proximo_km, 15200 + 15000)
