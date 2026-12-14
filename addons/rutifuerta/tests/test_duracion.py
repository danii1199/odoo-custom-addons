"""La duración de la versión de casa manda sobre la nominal de FuertaFit (2026-12-09)."""
from odoo.tests import TransactionCase, tagged

from ..services import catalog


@tagged("post_install", "-at_install")
class TestDuracion(TransactionCase):

    def test_version_casa(self):
        desc = ("🥗 MENÚ DEL DÍA … 💪🏻 VERSIÓN CASA ◽ Duración total: 28 minutos ◽ Bloques: 4 bloques "
                "🏋🏼‍♂️ VERSIÓN GIMNASIO [ Sentadilla ] 3 series")
        it = catalog.enrich({"title": "28 de enero", "durationMinutes": 20, "format": "4x5MIN", "description": desc})
        self.assertEqual(it["durationMinutes"], 28)
        self.assertEqual(it["nominalMinutes"], 20)

    def test_duracion_diaria(self):
        desc = "🥗 MENÚ DEL DÍA … ⏱️ Duración: 24 min (4 bloques) 🏋🏻 Material: Sin material"
        self.assertEqual(catalog.enrich({"title": "x", "durationMinutes": 20, "description": desc})["durationMinutes"], 24)

    def test_sin_dato_usa_la_nominal(self):
        desc = "La duración de la rutina es de 10 minutos aproximadamente. 4 bloques: 28 minutos (rutina completa)"
        self.assertEqual(catalog.enrich({"title": "x", "durationMinutes": 20, "description": desc})["durationMinutes"], 20)

    def test_dato_del_marcador(self):
        it = catalog.clean_item({"id": 1, "title": "x", "durationMinutes": 20, "homeMinutes": 33, "description": ""})
        self.assertEqual(catalog.enrich(it)["durationMinutes"], 33)
        self.assertNotIn("homeMinutes", catalog.clean_item({"id": 1, "title": "x", "homeMinutes": "9; drop"}))
        rec = self.env["fuerta.routine"].create({"fuerta_id": 999999, "data": it})
        self.assertEqual(rec.duration_minutes, 33)

    def test_calentamiento_incluido(self):
        clase = "Entrenadores: Ana y Jorge Minutado: 1:33 saludos 05:28 calentamiento 15:35 empieza la rutina"
        self.assertTrue(catalog.enrich({"title": "AMRAP 1", "description": clase})["warmupIncluded"])
        self.assertTrue(catalog.enrich({"title": "x", "description": "Bloque 1 (calentamiento): 3 minutos."})["warmupIncluded"])
        for aparte in ("◽ Calentamiento: Pulsa aquí", "te recomendamos hacer previamente un calentamiento."):
            self.assertFalse(catalog.enrich({"title": "x", "description": aparte})["warmupIncluded"])

    def test_sin_calentamiento_aparte(self):
        from ..services import generator
        from .test_cardio import _rutina
        self.env["fuerta.history"].search([]).unlink()
        self.env["fuerta.routine"].search([]).unlink()
        filas = [_rutina(1, "Calentamiento 1", "Calentamiento", 5), _rutina(2, "AMRAP 1", "Fuerza", 20),
                 _rutina(3, "Abdominales 1", "Fuerza", 5)]
        filas[1]["data"]["description"] = "Minutado: 1:33 saludos 05:28 calentamiento 15:35 empieza la rutina"
        self.env["fuerta.routine"].create(filas)
        res = generator.generate(self.env, {"minutes": 25, "groups": ["Fullbody", "Core"], "warmup": True, "seed": 1})
        self.assertEqual([b["id"] for b in res["blocks"]], [2, 3])
