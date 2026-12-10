"""Web /ajustes-automatizacion: lo de Ajustes → Conectores, desde el sitio web y solo para administradores (404 al
resto). Los secretos no se ven ni se cambian aquí (siguen llegando por variables de entorno): solo si están puestos.

Los módulos añaden sus propios ajustes heredando `conectores.web_ajustes` (xpath en `//div[@id='cx_ajustes_modulos']`)
y con su ruta POST protegida con `exigir_ajustes()`."""
from odoo import http
from odoo.http import request

from ..models.conectores import ConectorError
from .web import exigir, valores, volver

URL = "/ajustes-automatizacion"
GRUPO = "base.group_system"
SECRETOS = (("telegram_bot_token", "Bot de Telegram (TELEGRAM_BOT_TOKEN)"),
            ("telegram_chat_id", "Chat de Telegram (TELEGRAM_CHAT_ID)"),
            ("telegram_webhook_secret", "Secreto del webhook (TELEGRAM_WEBHOOK_SECRET)"),
            ("worker_url", "Dirección del worker (WORKER_URL)"), ("worker_token", "Token del worker (WORKER_TOKEN)"),
            ("n8n_url", "Dirección de n8n (N8N_URL)"), ("n8n_webhook_token", "Token de n8n (N8N_WEBHOOK_TOKEN)"))


def exigir_ajustes():
    return exigir(GRUPO)


class AjustesWeb(http.Controller):

    @http.route(URL, type="http", auth="public", methods=["GET"], website=True)
    def ajustes(self, **kw):
        env = exigir_ajustes()
        cfg = env["conectores.config"].sudo()
        return request.render("conectores.web_ajustes", valores(
            secretos=[(nombre, bool(cfg.valor(clave))) for clave, nombre in SECRETOS],
            envios_activos=cfg.envios_activos(),
            base_url=env["ir.config_parameter"].sudo().get_str("web.base.url"),
            worker=env["conectores.worker"].sudo().salud(), n8n=env["conectores.n8n"].sudo().salud(),
            # Para los ajustes que añaden los módulos (parámetros del sistema)
            parametro=lambda clave, defecto="": env["ir.config_parameter"].sudo().get_str(clave, defecto)))

    @http.route(URL + "/envios", type="http", auth="public", methods=["POST"], website=True)
    def envios(self, **post):
        env = exigir_ajustes()
        activos = post.get("envios_activos") == "1"
        env["ir.config_parameter"].sudo().set_str("conectores.envios_activos", "1" if activos else "0")
        return volver(URL, f"Envíos {'activados' if activos else 'desactivados'} en esta base")

    @http.route(URL + "/telegram/prueba", type="http", auth="public", methods=["POST"], website=True)
    def telegram_prueba(self, **post):
        env = exigir_ajustes()
        ok = env["conectores.telegram"].sudo().enviar("👋 Prueba desde el sitio web: los avisos por Telegram funcionan.")
        return volver(URL, "✅ Mensaje de prueba enviado" if ok else
                      "❌ No se pudo enviar (¿envíos desactivados o falta el bot en el despliegue?)")

    @http.route(URL + "/telegram/webhook", type="http", auth="public", methods=["POST"], website=True)
    def telegram_webhook(self, **post):
        env = exigir_ajustes()
        try:
            destino = env["conectores.telegram"].sudo().registrar_webhook()
        except ConectorError as e:
            return volver(URL, f"❌ {e}")
        return volver(URL, f"✅ Webhook registrado: {destino}")
