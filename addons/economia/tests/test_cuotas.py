from datetime import date, datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.conectores.tests.comun import simular

from ..models.cuotas import TOPE_RECORDATORIOS


@tagged("post_install", "-at_install")
class TestCuotas(TransactionCase):

    def setUp(self):
        super().setUp()
        self.s = self.env["cuota.suscripcion"].create({
            "name": "Spotify", "importe_total": 18, "dia_cobro": 5, "datos_bizum": "al 600000000",
            "participante_ids": [(0, 0, {"name": "Ana López", "telefono": "+34 600 111 222", "importe": 3}),
                                 (0, 0, {"name": "Bea", "telefono": "34600333444", "importe": 3})]})
        self.C = self.env["cuota.mensual"]

    def _dia(self, d):
        """Simula que «hoy» es el día d (de diciembre de 2026) para la cuota y los envíos."""
        return date(2026, 12, d)

    def test_genera_el_dia_5_y_manda_primer_aviso(self):
        with simular(self.env) as env:
            self.assertFalse(self.C._generar(self._dia(4)))
            nuevas = self.C._generar(self._dia(5))
            self.assertEqual(len(nuevas), 2)
            self.assertEqual(nuevas.mapped("telefono"), ["34600111222", "34600333444"])
            ruta, datos = env["n8n"][0]
            self.assertEqual(ruta, "whatsapp-cuotas")
            self.assertEqual((datos["pausa_min"], datos["pausa_max"]), (15, 45))
            textos = {m["nombre"]: m["texto"] for m in datos["mensajes"]}
            self.assertIn("Ana", textos["Ana López"])
            self.assertNotIn("López", textos["Ana López"], "solo el nombre de pila")
            self.assertIn("3,00 €", textos["Bea"])
            self.assertFalse(self.C._generar(self._dia(6)), "no duplica")

    def test_recordatorios_pagado_y_tope(self):
        with simular(self.env) as env:
            cuotas = self.C._generar(self._dia(5))
            ana, bea = cuotas.sorted(lambda c: c.participante_id.name)
            bea.action_marcar_pagado()
            cuotas.write({"ultimo_envio": False})
            # el primer aviso fue "ayer": se fuerza la fecha de creación para el test
            self.env.cr.execute("UPDATE cuota_mensual SET create_date = %s WHERE id IN %s",
                                (datetime(2026, 12, 5, 9), tuple(cuotas.ids)))
            self.env.invalidate_all()
            for i in range(TOPE_RECORDATORIOS):
                hoy = self._dia(6 + i)
                enviadas = self.C._recordar(hoy)
                self.assertEqual(enviadas, ana, "solo a quien sigue pendiente")
                ana.ultimo_envio = datetime(2026, 12, 6 + i, 9)
            self.assertEqual(ana.recordatorios, TOPE_RECORDATORIOS)
            self.assertTrue(ana.detenida)
            self.assertIn(f"{TOPE_RECORDATORIOS} recordatorios sin pagar", env["telegram"][-1][1]["text"])
            self.assertFalse(self.C._recordar(self._dia(20)), "parado: no manda más")
            ana.action_reanudar()
            ana.action_marcar_pagado()
            self.assertFalse(self.C._recordar(self._dia(21)), "todos pagados: nada")

    def test_n8n_caido_no_cuenta(self):
        with simular(self.env, n8n_ok=False) as env:
            cuotas = self.C._generar(self._dia(5))
            self.assertFalse(cuotas.filtered("ultimo_envio"))
            self.assertIn("n8n no aceptó", env["telegram"][-1][1]["text"])
            self.assertEqual(set(cuotas.envio_ids.mapped("resultado")), {"error"})
