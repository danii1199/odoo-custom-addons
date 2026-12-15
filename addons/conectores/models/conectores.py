"""Clientes de los servicios externos. Contrato de cada uno en la memoria del operador (contratos/).

Configuración: secreto del despliegue (`secreto()`: archivo `<VARIABLE>_FILE`, lo recomendado, o variable de entorno)
o, si no está, el parámetro del sistema `conectores.<clave>` (solo para lo que no es secreto). Envíos reales solo con
`conectores.envios_activos` = 1 (en bases de pruebas, 0).
"""
import json
import logging
import os

import requests

from odoo import api, models
from odoo.exceptions import UserError

_log = logging.getLogger(__name__)

CLAVES = {
    "telegram_bot_token": "TELEGRAM_BOT_TOKEN",
    "telegram_chat_id": "TELEGRAM_CHAT_ID",
    "telegram_webhook_secret": "TELEGRAM_WEBHOOK_SECRET",
    "worker_url": "WORKER_URL",
    "worker_token": "WORKER_TOKEN",
    "n8n_url": "N8N_URL",
    "n8n_webhook_token": "N8N_WEBHOOK_TOKEN",
}
# Botones de Telegram que no resuelve Odoo sino un flujo de n8n: prefijo → ruta del webhook
REENVIOS_N8N = {"gm": "telegram-gmail"}


def secreto(nombre):
    """Valor de un secreto del despliegue. Lo más seguro es un archivo montado en solo lectura (secrets de Docker
    Compose, /run/secrets/…) cuya ruta llega en `<NOMBRE>_FILE`: no sale en `docker inspect` ni en el entorno del
    proceso. Si no hay archivo, la variable de entorno `<NOMBRE>` (como antes). Nunca se registra en el log."""
    ruta = os.environ.get(f"{nombre}_FILE")
    if ruta:
        try:
            with open(ruta, encoding="utf-8") as f:
                valor = f.read().strip()
            if valor:
                return valor
        except OSError as e:
            _log.warning("No se puede leer el secreto %s del archivo indicado en %s_FILE (%s)",
                         nombre, nombre, type(e).__name__)
    return (os.environ.get(nombre) or "").strip()


class ConectorError(UserError):
    pass


def en_tests():
    """True mientras corren los tests de Odoo (no se puede hacer commit/rollback del cursor)."""
    from odoo.modules import module
    return bool(module.current_test)


def guardar(env):
    """Commit en un cron largo para no perder lo hecho si algo falla después (nada en tests)."""
    if not en_tests():
        env.cr.commit()


def deshacer(env):
    if not en_tests():
        env.cr.rollback()


class ConectoresConfig(models.AbstractModel):
    _name = "conectores.config"
    _description = "Conectores: configuración"

    @api.model
    def valor(self, clave):
        return (secreto(CLAVES.get(clave, clave.upper()))
                or self.env["ir.config_parameter"].sudo().get_str(f"conectores.{clave}"))

    @api.model
    def envios_activos(self):
        return self.env["ir.config_parameter"].sudo().get_str("conectores.envios_activos", "1") == "1"


class Telegram(models.AbstractModel):
    """Avisos al chat del usuario. `botones`: filas de (texto, dato); el dato es una URL (botón enlace) o un
    callback «prefijo:...» (≤ 64 bytes) que el webhook reparte a `_boton_<prefijo>` (ver controllers/main.py)."""
    _name = "conectores.telegram"
    _description = "Conectores: Telegram"

    # ── Varios bots: el general (despliegue) y los que el usuario añade en la web (conectores.bot) ──
    @api.model
    def _apps(self):
        """{clave: nombre} de las apps que mandan mensajes, para elegirles bot. Cada una añade la suya y envía con
        `con_bot(clave)`."""
        return {}

    @api.model
    def bot_propio(self, app):
        return bool(self.env["conectores.bot"].de_app(app))

    @api.model
    def con_bot(self, app):
        """Este modelo, pero hablando por el bot de la app; si no tiene, por el general."""
        return self.with_context(telegram_bot=self.env["conectores.bot"].de_app(app).id)

    @api.model
    def _teclado(self, botones):
        if not botones:
            return None
        filas = []
        for fila in botones:
            fila = [{"text": t, "url": d} if str(d).startswith("http") else {"text": t, "callback_data": d}
                    for t, d in fila if d]
            if fila:
                filas.append(fila)
        return {"inline_keyboard": filas} if filas else None

    @api.model
    def _api(self, metodo, datos=None, archivos=None):
        cfg = self.env["conectores.config"]
        bot = self.env.context.get("telegram_bot")
        token = self.env["conectores.bot"].sudo().browse(bot).token() if bot else cfg.valor("telegram_bot_token")
        if not token:
            _log.warning("Telegram sin token (bot %s): no se envía %s", bot or "general", metodo)
            return False
        if not cfg.envios_activos():
            _log.info("Telegram (envíos desactivados en esta base) %s: %s", metodo, str(datos)[:300])
            return False
        url = f"https://api.telegram.org/bot{token}/{metodo}"
        try:
            if archivos:
                datos = {k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in (datos or {}).items()
                         if v is not None}
                r = requests.post(url, data=datos, files=archivos, timeout=60)
            else:
                r = requests.post(url, json={k: v for k, v in (datos or {}).items() if v is not None}, timeout=20)
            res = r.json()
        except (requests.RequestException, ValueError) as e:
            _log.warning("Telegram %s falló: %s", metodo, type(e).__name__)   # el texto del error lleva el token en la URL
            return False
        if not res.get("ok"):
            _log.warning("Telegram %s: %s", metodo, res.get("description"))
            return False
        return res.get("result") or True

    @api.model
    def enviar(self, texto, botones=None, chat_id=None, silencioso=False):
        return self._api("sendMessage", {
            "chat_id": chat_id or self.env["conectores.config"].valor("telegram_chat_id"),
            "text": texto[:4096], "parse_mode": "HTML", "disable_web_page_preview": True,
            "disable_notification": silencioso or None, "reply_markup": self._teclado(botones)})

    @api.model
    def enviar_foto(self, foto_url, texto, botones=None):
        res = self._api("sendPhoto", {
            "chat_id": self.env["conectores.config"].valor("telegram_chat_id"), "photo": foto_url,
            "caption": texto[:1024], "parse_mode": "HTML", "reply_markup": self._teclado(botones)})
        return res or self.enviar(texto, botones)

    @api.model
    def enviar_documento(self, nombre, contenido, texto, botones=None):
        """`contenido`: bytes del archivo (PDF, foto…)."""
        res = self._api("sendDocument", {
            "chat_id": self.env["conectores.config"].valor("telegram_chat_id"), "caption": texto[:1024],
            "parse_mode": "HTML", "reply_markup": self._teclado(botones)},
            archivos={"document": (nombre, contenido)})
        return res or self.enviar(texto + "\n(no se pudo adjuntar el documento)", botones)

    @api.model
    def responder_boton(self, callback_id, texto):
        return self._api("answerCallbackQuery", {"callback_query_id": callback_id, "text": texto[:200]})

    @api.model
    def cambiar_botones(self, mensaje, botones=None):
        """Sustituye (o quita, sin `botones`) los botones del mensaje del que vino el callback."""
        return self._api("editMessageReplyMarkup", {
            "chat_id": mensaje["chat"]["id"], "message_id": mensaje["message_id"],
            "reply_markup": self._teclado(botones) or {"inline_keyboard": []}})

    @api.model
    def registrar_webhook(self):
        cfg = self.env["conectores.config"]
        base = self.env["ir.config_parameter"].sudo().get_str("web.base.url")
        if not base.startswith("https://"):
            raise ConectorError(f"Telegram necesita HTTPS público; web.base.url es {base}")
        bot = self.env.context.get("telegram_bot")
        url = f"{base}/conectores/telegram" + (f"/{bot}" if bot else "")
        res = self._api("setWebhook", {"url": url,
                                       "secret_token": cfg.valor("telegram_webhook_secret"),
                                       "allowed_updates": ["callback_query", "message"],
                                       "drop_pending_updates": True})
        if not res:
            raise ConectorError("Telegram no aceptó el webhook (mira el log de Odoo)")
        return url

    # ── Webhook: lo que llega de Telegram ──
    @api.model
    def _recibir(self, update):
        cfg = self.env["conectores.config"]
        mio = str(cfg.valor("telegram_chat_id"))
        if "callback_query" in update:
            cb = update["callback_query"]
            if str((cb.get("from") or {}).get("id")) != mio:
                return
            prefijo = str(cb.get("data", "")).split(":", 1)[0]
            if prefijo in REENVIOS_N8N:
                ok = self.env["conectores.n8n"].webhook(REENVIOS_N8N[prefijo], update)
                if not ok:
                    self.responder_boton(cb["id"], "n8n no responde: inténtalo más tarde")
                return
            metodo = getattr(self, f"_boton_{prefijo}", None)
            if not metodo:
                self.responder_boton(cb["id"], "Este botón ya no hace nada")
                return
            texto = metodo(cb, cb["data"].split(":")[1:])
            self.responder_boton(cb["id"], texto or "Hecho")
        elif "message" in update:
            msg = update["message"]
            chat = str(msg.get("chat", {}).get("id"))
            bot = self.env.context.get("telegram_bot")
            if bot:   # un bot añadido: solo le habla el usuario; lo atiende `_mensaje_<app>` de la primera app suya que lo tenga
                if chat != mio or str((msg.get("from") or {}).get("id")) != mio:
                    return
                texto = (msg.get("text") or "").strip()
                for app in sorted(self.env["conectores.bot"].sudo().browse(bot).lista_apps()):
                    if hasattr(self, f"_mensaje_{app}"):
                        getattr(self, f"_mensaje_{app}")(texto)
                        return
                if texto.startswith("/start"):
                    self.enviar("👋 Listo: por aquí te llegarán los avisos.")
                return
            if (msg.get("text") or "").startswith("/start") or (msg.get("text") or "").startswith("/id"):
                self.enviar(f"Tu chat id es <code>{chat}</code>.\nPonlo en TELEGRAM_CHAT_ID del .env del servidor.",
                            chat_id=chat)


class Worker(models.AbstractModel):
    _name = "conectores.worker"
    _description = "Conectores: worker de navegador"

    @api.model
    def llamar(self, ruta, datos=None, timeout=180):
        cfg = self.env["conectores.config"]
        if not cfg.valor("worker_url"):
            raise ConectorError("Falta WORKER_URL en el despliegue")
        url = cfg.valor("worker_url").rstrip("/") + ruta
        try:
            r = requests.post(url, json=datos or {}, timeout=timeout, headers={"X-Token": cfg.valor("worker_token")})
        except requests.RequestException as e:
            raise ConectorError(f"El worker no responde ({url}): {e}") from e
        if r.status_code == 451:
            raise ConectorError((r.json().get("detail") or {}).get("error") or "La web bloquea el acceso automatizado")
        if r.status_code != 200:
            try:   # los fallos esperables traen su explicación: {"detail": "…"}
                detalle = r.json().get("detail")
            except (ValueError, AttributeError):
                detalle = None
            if r.status_code == 400 and isinstance(detalle, str):
                raise ConectorError(detalle)
            raise ConectorError(f"Worker {ruta}: {r.status_code} {r.text[:300]}")
        return r.json()

    @api.model
    def salud(self):
        """(responde, detalle) con `GET /salud` del worker (sin token, 5 s)."""
        url = self.env["conectores.config"].valor("worker_url")
        if not url:
            return False, "falta WORKER_URL en el despliegue"
        try:
            r = requests.get(url.rstrip("/") + "/salud", timeout=5)
            datos = r.json() if r.status_code == 200 else {}
        except (requests.RequestException, ValueError) as e:
            return False, f"no responde ({type(e).__name__})"
        if not datos.get("ok"):
            return False, f"responde {r.status_code}"
        return True, "responde" + ("" if datos.get("navegador", True) else " (sin navegador)")


class N8n(models.AbstractModel):
    _name = "conectores.n8n"
    _description = "Conectores: n8n"

    @api.model
    def webhook(self, ruta, datos, timeout=20):
        cfg = self.env["conectores.config"]
        if not cfg.envios_activos():
            _log.info("n8n (envíos desactivados en esta base) %s: %s", ruta, str(datos)[:300])
            return False
        if not cfg.valor("n8n_url"):
            _log.warning("Falta N8N_URL en el despliegue: no se llama a %s", ruta)
            return False
        url = f"{cfg.valor('n8n_url').rstrip('/')}/webhook/{ruta}"
        try:
            r = requests.post(url, data=json.dumps(datos, default=str), timeout=timeout,
                              headers={"Content-Type": "application/json", "X-Token": cfg.valor("n8n_webhook_token")})
        except requests.RequestException as e:
            _log.warning("n8n %s no responde: %s", ruta, e)
            return False
        if r.status_code >= 300:
            _log.warning("n8n %s: %s %s", ruta, r.status_code, r.text[:300])
            return False
        return True

    @api.model
    def salud(self):
        """(responde, detalle) con `GET /healthz` de n8n (5 s)."""
        url = self.env["conectores.config"].valor("n8n_url")
        if not url:
            return False, "falta N8N_URL en el despliegue"
        try:
            r = requests.get(url.rstrip("/") + "/healthz", timeout=5)
        except requests.RequestException as e:
            return False, f"no responde ({type(e).__name__})"
        return (True, "responde") if r.status_code == 200 else (False, f"responde {r.status_code}")

    @api.model
    def evento(self, tipo, datos):
        """Aviso informativo a n8n (flujo «Odoo: eventos»): no falla si n8n no está."""
        return self.webhook("odoo-eventos", {"tipo": tipo, "datos": datos}, timeout=5)
