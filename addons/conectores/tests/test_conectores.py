import json
from unittest.mock import patch

from odoo.tests import HttpCase, TransactionCase, tagged

from .comun import simular


@tagged("post_install", "-at_install")
class TestConectores(TransactionCase):

    def test_teclado(self):
        tg = self.env["conectores.telegram"]
        t = tg._teclado([[("Abrir", "https://x.example"), ("Vigilar", "rc:v:1")], [("Vacío", None)]])
        self.assertEqual(t, {"inline_keyboard": [[{"text": "Abrir", "url": "https://x.example"},
                                                  {"text": "Vigilar", "callback_data": "rc:v:1"}]]})
        self.assertIsNone(tg._teclado([[("x", None)]]))

    def test_envios_desactivados(self):
        self.env["ir.config_parameter"].set_str("conectores.envios_activos", "0")
        with patch("odoo.addons.conectores.models.conectores.requests.post") as post, \
                patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "t"}):
            self.assertFalse(self.env["conectores.telegram"].enviar("hola"))
            self.assertFalse(self.env["conectores.n8n"].evento("x", {}))
            post.assert_not_called()

    def test_recibir_reenvia_gmail_y_filtra_chat(self):
        with simular(self.env) as env, patch.dict("os.environ", {"TELEGRAM_CHAT_ID": "42"}):
            tg = self.env["conectores.telegram"]
            tg._recibir({"callback_query": {"id": "1", "data": "gm:t:abc", "from": {"id": 7}}})
            self.assertFalse(env["n8n"], "un chat ajeno no puede pulsar botones")
            tg._recibir({"callback_query": {"id": "1", "data": "gm:t:abc", "from": {"id": 42}}})
            self.assertEqual(env["n8n"][0][0], "telegram-gmail")
            tg._recibir({"callback_query": {"id": "2", "data": "zz:x", "from": {"id": 42}}})
            self.assertEqual(env["telegram"][-1][0], "answerCallbackQuery")


@tagged("post_install", "-at_install")
class TestWebhook(HttpCase):

    def test_secreto(self):
        with patch.dict("os.environ", {"TELEGRAM_WEBHOOK_SECRET": "s3"}):
            r = self.url_open("/conectores/telegram", data=json.dumps({}), headers={"Content-Type": "application/json"})
            self.assertEqual(r.status_code, 403)
            r = self.url_open("/conectores/telegram", data=json.dumps({}),
                              headers={"Content-Type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "s3"})
            self.assertEqual(r.status_code, 200)
