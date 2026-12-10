"""Rasgo principal de cada héroe (cuenta el doble en «En partida»): el primero de su lista en services/partida.py.
`partida.completar` solo lo pone a los que no tienen y si está entre sus rasgos."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    from odoo.addons.overwatch.services import partida
    partida.completar(api.Environment(cr, SUPERUSER_ID, {}))
