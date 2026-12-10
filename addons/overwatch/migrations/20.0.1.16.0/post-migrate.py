"""Mapas sin captura en OverFast (Grímsvötn, Neon Junction): la imagen de su página en la wiki. Se vuelven a
descargar los mapas (si no hay internet, lo hará la próxima búsqueda de actualizaciones)."""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo.addons.overwatch.services import mapas
    errores = []
    r = mapas.actualizar(api.Environment(cr, SUPERUSER_ID, {}), None, errores)
    _logger.info("Overwatch: mapas %s; errores: %s", r, errores or "ninguno")
