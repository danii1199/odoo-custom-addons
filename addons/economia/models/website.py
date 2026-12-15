from odoo import models

# Partes de la app: sus pestañas (conectores.web_pagina) y los subniveles de «Personalizar menú»
SECCIONES = [("/economia/resumen", "📊 Resumen"), ("/economia/cuentas", "🏦 Cuentas"),
             ("/economia/movimientos", "🧾 Movimientos"), ("/economia/recibos", "🔁 Recibos"),
             ("/economia/avisos", "📲 Avisos"), ("/economia/presupuesto", "🎯 Presupuesto"), ("/economia/cuotas", "🤝 Cuotas")]


class Website(models.Model):
    _inherit = "website"

    def partes_de_apps(self):
        return {**super().partes_de_apps(), "/economia": SECCIONES}
