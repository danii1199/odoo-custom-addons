from odoo import models


class Website(models.Model):
    _inherit = "website"

    def partes_de_apps(self):
        """{url de la app: [(url, nombre)…]} de las apps con varias partes (las pestañas `secciones` de web_pagina).
        Cada módulo añade las suyas; «Personalizar menú» (inicio_web) las ofrece como subniveles."""
        return {}
