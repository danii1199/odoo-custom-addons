import html

from odoo import models

from odoo.addons.conectores.controllers.web import euros

from .avisos import hoy_madrid, leer_efectivo

AYUDA = ("👋 Soy tu bot de Economía.\n\nPara apuntar efectivo, escríbeme:\n· <b>5 café</b> → gasto de 5 €\n"
         "· <b>+20 Lola</b> → te han dado 20 €\n\n/resumen te dice cómo va el día.")


class Telegram(models.AbstractModel):
    _inherit = "conectores.telegram"

    def _apps(self):
        return {**super()._apps(), "economia": "Economía"}

    # ── Lo que se escribe al bot de Economía (solo llega lo del usuario: conectores._recibir) ──
    def _mensaje_economia(self, texto):
        Aviso = self.env["economia.aviso"]
        if texto.startswith("/resumen"):
            return self.enviar(Aviso._texto_resumen())
        leido = None if texto.startswith("/") else leer_efectivo(texto)
        if not leido:
            return self.enviar(AYUDA if not texto or texto.startswith("/") else
                               "No lo he entendido. Escríbeme el importe y en qué: «5 café» o «+20 Lola».")
        importe, concepto = leido
        cuenta = Aviso._cuenta_efectivo()
        m = self.env["economia.movimiento"].create({
            "cuenta_id": cuenta.id, "importe": importe, "concepto": concepto, "fecha": hoy_madrid(), "origen": "manual"})
        return self.enviar(
            f"✅ {'Gasto' if importe < 0 else 'Ingreso'}: <b>{euros(abs(importe))}</b> · {html.escape(concepto)}\n"
            f"{html.escape(m.categoria_id.display_name or 'Sin categoría')} · Te queda en efectivo: {euros(cuenta.saldo)}",
            [[("↩ Deshacer", f"ec:x:{m.id}")]])

    def _boton_ec(self, cb, args):
        """ec:g|i|n:<aviso> gasto, ingreso o ignorar; ec:x:<movimiento> deshacer un apunte en efectivo."""
        accion, ident = (args + ["", "0"])[:2]
        ident = int(ident) if ident.isdigit() else 0
        if accion == "x":
            m = self.env["economia.movimiento"].browse(ident).exists()
            self.cambiar_botones(cb["message"])
            if not m or m.origen != "manual":
                return "Ese apunte ya no está"
            m.unlink()
            return "↩ Borrado"
        accion = {"g": "gasto", "i": "ingreso", "n": "ignorar"}.get(accion)
        aviso = self.env["economia.aviso"].browse(ident).exists()
        if not accion:
            return "No sé qué hacer con este botón"
        if aviso and accion != "ignorar" and not (aviso.importe and aviso.cuenta_id):
            return "Faltan los euros o la cuenta: ábrelo en la web"
        self.cambiar_botones(cb["message"])
        if not aviso:
            return "Ese aviso ya estaba resuelto"
        m = aviso.resolver(accion)
        return f"✅ Apuntado: {euros(abs(m.importe))}" if m else "Ignorado"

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
