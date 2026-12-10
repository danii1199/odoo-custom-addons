"""Rutinas bloqueadas por el usuario: no se proponen nunca (2026-12-09)."""
from odoo.tests import TransactionCase, tagged

from ..services import catalog, generator, planner
from .test_cardio import _rutina


@tagged("post_install", "-at_install")
class TestBloqueadas(TransactionCase):

    def setUp(self):
        super().setUp()
        self.env["fuerta.history"].search([]).unlink()
        self.env["fuerta.plan"].search([]).unlink()
        self.env["fuerta.routine"].search([]).unlink()
        self.env["fuerta.routine"].create([_rutina(10 + i, f"Fuerza torso {i}", "Fuerza", 20) for i in range(3)])
        self.settings = self.env["fuerta.settings"]

    def test_generador_no_las_propone(self):
        self.assertEqual(self.settings.set_blocked(10), [10])
        self.settings.set_blocked(11)
        for seed in range(20):
            res = generator.generate(self.env, {"minutes": 20, "groups": ["Torso"], "seed": seed})
            self.assertEqual([b["id"] for b in res["blocks"]], [12])
        self.assertEqual(self.settings.set_blocked(10, False), [11])

    def test_guardar_ajustes_no_pisa_la_lista(self):
        self.settings.set_blocked(10)
        self.settings.save_settings({"dailyMinutes": 30, "blocked": []})
        self.assertEqual(self.settings.get_settings()["blocked"], [10])

    def test_cambiar_en_el_plan(self):
        self.env["fuerta.plan"].save_plan("2030-01-07", [10], "Torso")
        self.settings.set_blocked(10)
        ids = planner.replace_in_plan(self.env, "2030-01-07", 10)
        self.assertEqual(len(ids), 1)
        self.assertNotEqual(ids[0], 10)
        self.assertEqual(self.env["fuerta.plan"].get_plans("2030-01-07", "2030-01-07")["2030-01-07"]["postIds"], ids)

    def test_backend(self):
        rutina = self.env["fuerta.routine"].search([("fuerta_id", "=", 11)])
        rutina.action_block()
        self.assertTrue(rutina.blocked)
        self.assertEqual(self.env["fuerta.routine"].search([("blocked", "=", True)]), rutina)
        mine = self.settings._mine()
        self.assertEqual(mine.blocked_routine_ids, rutina)
        mine.blocked_routine_ids = False
        self.assertEqual(self.settings.get_settings()["blocked"], [])
        self.assertIn(10, catalog.get(self.env).by_id)
