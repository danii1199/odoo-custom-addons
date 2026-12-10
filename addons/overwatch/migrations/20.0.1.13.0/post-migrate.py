"""«En partida»: rasgos y counters de los héroes que ya estaban, y los mapas de OverFast (si no hay internet, se
quedan para la próxima búsqueda de actualizaciones, que también los trae)."""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo.addons.overwatch.services import mapas
    env = api.Environment(cr, SUPERUSER_ID, {})
    errores = []
    r = mapas.actualizar(env, None, errores)
    _logger.info("Overwatch: En partida: mapas %s; errores: %s", r, errores or "ninguno")
