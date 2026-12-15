"""Bots de Telegram que el usuario añade desde /ajustes-automatizacion y qué apps los usan. El general (el del despliegue)
lo usa todo lo que no tenga otro.

El token se guarda **cifrado** con una clave que sale de un secreto del despliegue (TELEGRAM_WEBHOOK_SECRET): con la base o
una copia de ella no basta para usarlo. No se vuelve a enseñar. Si ese secreto cambia, hay que volver a pegar los tokens."""
import base64
import hashlib
import re

from cryptography.fernet import Fernet, InvalidToken

from odoo import api, fields, models

from .conectores import ConectorError, secreto

FORMATO = re.compile(r"\d{6,14}:[A-Za-z0-9_-]{30,}")


def _cifrador():
    base = secreto("TELEGRAM_WEBHOOK_SECRET")
    if not base:
        raise ConectorError("falta TELEGRAM_WEBHOOK_SECRET en el servidor: sin él no se pueden guardar tokens")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"conectores.bot:" + base.encode()).digest()))


class Bot(models.Model):
    _name = "conectores.bot"
    _description = "Bot de Telegram"
    _order = "name"

    name = fields.Char("Nombre", required=True)
    usuario = fields.Char("Usuario de Telegram", readonly=True)
    telegram_id = fields.Char(readonly=True)
    token_cifrado = fields.Char(readonly=True, copy=False, groups="base.group_system")
    apps = fields.Char(help="Claves de las apps que lo usan (conectores.telegram._apps), separadas por comas")

    _telegram_unico = models.Constraint("UNIQUE (telegram_id)", "Ese bot ya está añadido")

    def lista_apps(self):
        return {a for a in (self.apps or "").split(",") if a}

    def token(self):
        """El token en claro, solo para llamar a Telegram. "" si no se puede descifrar (cambió el secreto)."""
        self.ensure_one()
        try:
            return _cifrador().decrypt((self.sudo().token_cifrado or "").encode()).decode()
        except (InvalidToken, ConectorError):
            return ""

    def hablar(self):
        """conectores.telegram hablando por este bot."""
        return self.env["conectores.telegram"].with_context(telegram_bot=self.id)

    @api.model
    def de_app(self, app):
        return self.sudo().search([("apps", "!=", False)]).filtered(lambda b: app in b.lista_apps())[:1]

    def asignar(self, apps):
        """Estas apps pasan a usar este bot (y dejan el que tuvieran)."""
        self.ensure_one()
        apps = {a for a in apps if a in self.env["conectores.telegram"]._apps()}
        for otro in self.search([("id", "!=", self.id)]):
            if otro.lista_apps() & apps:
                otro.apps = ",".join(sorted(otro.lista_apps() - apps)) or False
        self.apps = ",".join(sorted(apps)) or False

    def poner_token(self, token):
        """Guarda el token tras comprobarlo con Telegram y deja el bot listo para recibir mensajes y botones."""
        self.ensure_one()
        token = (token or "").strip()
        if not FORMATO.fullmatch(token):
            raise ConectorError("eso no parece un token de BotFather (son números, dos puntos y letras)")
        if token == self.env["conectores.config"].valor("telegram_bot_token"):
            raise ConectorError("ese es el bot general, que ya está puesto")
        numero = token.split(":")[0]
        if self.search_count([("telegram_id", "=", numero), ("id", "!=", self.id)]):
            raise ConectorError("ese bot ya está en la lista")
        self.token_cifrado = _cifrador().encrypt(token.encode()).decode()
        yo = self.hablar()._api("getMe")
        if not isinstance(yo, dict):
            raise ConectorError("Telegram no reconoce ese token (o los envíos están desactivados)")
        self.write({"name": yo.get("first_name") or yo.get("username") or self.name, "usuario": yo.get("username"),
                    "telegram_id": numero})
        self.hablar().registrar_webhook()

    @api.model
    def anadir(self, token, apps):
        bot = self.create({"name": "Bot"})
        bot.poner_token(token)
        bot.asignar(apps)
        return bot

    def quitar(self):
        """Lo borra de aquí (en Telegram sigue existiendo); sus apps vuelven al general."""
        for bot in self:
            bot.hablar()._api("deleteWebhook")
        self.unlink()
