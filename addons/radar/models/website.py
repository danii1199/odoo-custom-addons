from odoo import models

# Partes de la app: sus pestañas (conectores.web_pagina) y los subniveles de «Personalizar menú»
SECCIONES = [("/radar/precios", "💸 Precios"), ("/radar/segunda-mano", "🛍 Segunda mano"),
             ("/radar/conciertos", "🎤 Conciertos")]


class Website(models.Model):
    _inherit = "website"

    def partes_de_apps(self):
        return {**super().partes_de_apps(), "/radar": SECCIONES}
