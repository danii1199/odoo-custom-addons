"""Cada usuario con sesión puede ocultarse entradas del menú del sitio (res.users.ini_menu_oculto). Solo esconde:
los permisos de cada módulo (group_ids del menú y de las rutas) siguen mandando. Tampoco salen sueltas las apps que
van dentro de un apartado que el usuario ve (SECCIONES: «Personal», «Juegos»…): le salen en su página."""
from odoo import api, models

from .red_privada import oculto_fuera
from .website import apps_en_secciones


class WebsiteMenu(models.Model):
    _inherit = "website.menu"

    @api.depends_context("uid")
    def _compute_visible(self):
        super()._compute_visible()
        user = self.env.user
        ocultos = apps_en_secciones(user)
        if not user._is_public():
            ocultos |= user.ini_menu_ocultos()
        for menu in self.filtered(lambda m: m.is_visible and (m.url in ocultos or oculto_fuera(m.url))):
            menu.is_visible = False
