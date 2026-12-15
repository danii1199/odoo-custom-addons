import hmac
import json
import logging

from odoo import http
from odoo.http import request

_log = logging.getLogger(__name__)


class TelegramWebhook(http.Controller):
    """Telegram manda aquí los botones pulsados y los mensajes al bot (registrado con el panel de Conectores).
    Es público (Telegram no inicia sesión): solo se acepta con la cabecera secreta que se dio al registrarlo, y
    `_recibir` solo atiende botones del chat configurado."""

    @http.route(["/conectores/telegram", "/conectores/telegram/<int:bot>"], type="http", auth="public",
                methods=["POST"], csrf=False, save_session=False)
    def telegram(self, bot=0, **_kw):
        esperado = request.env["conectores.config"].sudo().valor("telegram_webhook_secret")
        recibido = request.httprequest.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not esperado or not hmac.compare_digest(esperado, recibido):
            return request.make_response("no", status=403)
        Telegram = request.env["conectores.telegram"].sudo()
        if bot and not request.env["conectores.bot"].sudo().browse(bot).exists():
            return request.make_response("no", status=404)
        try:
            update = json.loads(request.httprequest.get_data() or b"{}")
            Telegram.with_context(telegram_bot=bot)._recibir(update)
        except Exception:  # noqa: BLE001 (a Telegram siempre 200: si no, reintenta el mismo aviso sin fin)
            _log.exception("Error atendiendo un aviso de Telegram")
        return request.make_response("ok")
