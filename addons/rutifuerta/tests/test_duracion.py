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
