from odoo import models


class Telegram(models.AbstractModel):
    _inherit = "conectores.telegram"

    def _apps(self):
        return {**super()._apps(), "radar": "Radar"}

    def _boton_rc(self, cb, args):
        """rc:v:<id> vigilar / rc:i:<id> ignorar (avisos de fechas nuevas del radar)."""
        accion, ident = (args + [None, None])[:2]
        e = self.env["radar.evento"].browse(int(ident or 0)).exists()
        if not e:
            return "Ese evento ya no existe"
        if accion == "v":
            e.marcar_vigilar(True)
            self.cambiar_botones(cb["message"], [[("✅ Vigilando", e.url)]] if e.url else None)
            return "Vigilando: te aviso en cuanto cambie"
        if accion == "i":
            e.write({"descartado": True, "vigilar": False})
            self.cambiar_botones(cb["message"])
            return "Ignorado"
        return "No sé qué hacer con este botón"
