from odoo import models


class Telegram(models.AbstractModel):
    _inherit = "conectores.telegram"

    def _apps(self):
        return {**super()._apps(), "coche": "Coche"}

    def _boton_co(self, cb, args):
        """co:hecho:<id> / co:pospon:<id> (avisos de mantenimiento)."""
        accion, ident = (args + [None, None])[:2]
        m = self.env["coche.mantenimiento"].browse(int(ident or 0)).exists()
        if not m:
            return "Ese mantenimiento ya no existe"
        if accion == "hecho":
            nuevo = m.hecho_hoy()
            self.cambiar_botones(cb["message"])
            return f"Apuntado: {nuevo.tipo_id.name} hoy. Próximo: {nuevo.resumen_proximo}"
        if accion == "pospon":
            m.posponer()
            self.cambiar_botones(cb["message"])
            return f"Te lo recuerdo más adelante ({m.resumen_proximo})"
        return "No sé qué hacer con este botón"
