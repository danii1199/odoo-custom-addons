from odoo import models


class Telegram(models.AbstractModel):
    _inherit = "conectores.telegram"

    def _boton_cu(self, cb, args):
        """cu:p:<id> marcar la cuota como pagada desde Telegram."""
        accion, ident = (args + [None, None])[:2]
        c = self.env["cuota.mensual"].browse(int(ident or 0)).exists()
        if not c:
            return "Esa cuota ya no existe"
        if accion == "p":
            c.action_marcar_pagado()
            filas = [[b for b in fila if b.get("callback_data") != cb["data"]]
                     for fila in cb["message"].get("reply_markup", {}).get("inline_keyboard", [])]
            self.cambiar_botones(cb["message"], [[(b["text"], b.get("callback_data") or b.get("url")) for b in f]
                                                 for f in filas if f])
            return f"✅ {c.participante_id.name}: pagado. No le llegan más recordatorios."
        return "No sé qué hacer con este botón"
