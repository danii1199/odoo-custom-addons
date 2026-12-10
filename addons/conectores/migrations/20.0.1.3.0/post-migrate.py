"""Sin desplegable «Automatización» en el menú del sitio (petición del usuario, 2026-12-09): sus entradas pasan al
primer nivel. Cada módulo vuelve a poner su secuencia al actualizarse (conectores_entrada_web)."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["website.menu"].conectores_quitar_desplegable()
