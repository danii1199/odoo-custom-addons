"""Rasgos de Grímsvötn y Neon Junction (no los tenían): `sembrar` se los pone porque aún no estaban sembrados."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    from odoo.addons.overwatch.services import partida
    partida.sembrar(api.Environment(cr, SUPERUSER_ID, {}))
