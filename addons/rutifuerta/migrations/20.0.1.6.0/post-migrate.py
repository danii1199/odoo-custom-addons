"""La duración de cada rutina pasa a ser la de su versión de casa cuando la descripción la dice
(«VERSIÓN CASA ◽ Duración total: 24 minutos», catalog.enrich); si no, la nominal. Recalcula las columnas guardadas
de `fuerta.routine` (la web lee el JSON y se entera sola)."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    recs = env["fuerta.routine"].with_context(active_test=False).search([])
    env.add_to_compute(recs._fields["duration_minutes"], recs)
    recs.flush_recordset()
