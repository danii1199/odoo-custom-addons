from odoo import api, fields, models

from .conectores import ConectorError


class Panel(models.TransientModel):
    """Ajustes → Conectores: qué está configurado y botones de prueba."""
    _name = "conectores.panel"
    _description = "Conectores: estado y pruebas"

    resumen = fields.Html(compute="_compute_resumen", sanitize=False)
    resultado = fields.Text(readonly=True)
    envios_activos = fields.Boolean(
        default=lambda self: self.env["conectores.config"].envios_activos(),
        help="Si está apagado, esta base no envía nada a Telegram ni a n8n (para bases de pruebas).")

    @api.depends("resultado")
    def _compute_resumen(self):
        cfg = self.env["conectores.config"]
        filas = []
        for clave, nombre in (("telegram_bot_token", "Bot de Telegram"), ("telegram_chat_id", "Chat de Telegram"),
                              ("telegram_webhook_secret", "Secreto del webhook de Telegram"),
                              ("worker_url", "Dirección del worker"), ("worker_token", "Token del worker"),
                              ("n8n_url", "Dirección de n8n"), ("n8n_webhook_token", "Token de n8n")):
            filas.append(f"<li>{nombre}: {'✅' if cfg.valor(clave) else '❌ falta en el .env'}</li>")
        for r in self:
            r.resumen = "<ul>" + "".join(filas) + "</ul>"

    def _probar(self, funcion):
        try:
            self.resultado = funcion()
        except ConectorError as e:
            self.resultado = f"❌ {e}"
        return {"type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id, "view_mode": "form",
                "target": "new"}

    def action_guardar(self):
        self.env["ir.config_parameter"].sudo().set_str("conectores.envios_activos", "1" if self.envios_activos else "0")
        return self._probar(lambda: f"Envíos {'activados' if self.envios_activos else 'desactivados'} en esta base")

    def action_probar_telegram(self):
        return self._probar(lambda: "✅ Mensaje enviado" if self.env["conectores.telegram"].enviar(
            "👋 Prueba de Odoo: los avisos por Telegram funcionan.") else "❌ No se pudo enviar (mira el log)")

    def action_registrar_webhook(self):
        return self._probar(lambda: "✅ Webhook registrado: " + self.env["conectores.telegram"].registrar_webhook())

    def action_probar_worker(self):
        def prueba():
            r = self.env["conectores.worker"].llamar("/precio", {"url": "https://example.com"}, timeout=60)
            return f"✅ Worker responde (título de example.com: {r.get('titulo')})"
        return self._probar(prueba)

    def action_probar_n8n(self):
        return self._probar(lambda: "✅ n8n responde" if self.env["conectores.n8n"].evento("prueba", {"desde": "odoo"})
                            else "❌ n8n no responde o el flujo «Odoo: eventos» no está activo")
