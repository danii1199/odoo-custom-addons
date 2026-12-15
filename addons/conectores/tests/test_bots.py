from unittest.mock import patch

from odoo.tests import HttpCase, TransactionCase, tagged

from .comun import comprobar_posts, post, simular

TOKEN = "123456789:" + "A" * 35
ENTORNO = {"TELEGRAM_WEBHOOK_SECRET": "s3", "TELEGRAM_CHAT_ID": "42", "TELEGRAM_BOT_TOKEN": "general"}
APPS = {"uno": "Uno", "dos": "Dos"}


class Comun:

    def preparar(self):
        self.env["ir.config_parameter"].set_str("web.base.url", "https://odoo.example")
        Telegram = type(self.env["conectores.telegram"])
        for p in (patch.dict("os.environ", ENTORNO), patch.object(Telegram, "_apps", lambda self: dict(APPS))):
            p.start()
            self.addCleanup(p.stop)


@tagged("post_install", "-at_install")
class TestBots(TransactionCase, Comun):

    def test_anadir_asignar_y_quitar(self):
        self.preparar()
        Bot, Telegram = self.env["conectores.bot"], self.env["conectores.telegram"]
        with simular(self.env) as enviados:
            bot = Bot.anadir(TOKEN, ["uno", "inventada"])
            self.assertEqual([e[0] for e in enviados["telegram"]], ["getMe", "setWebhook"])
            self.assertEqual(enviados["telegram"][1][1]["url"], f"https://odoo.example/conectores/telegram/{bot.id}")
            self.assertEqual(bot.apps, "uno")
            self.assertNotIn(TOKEN, bot.token_cifrado)
            self.assertEqual(bot.token(), TOKEN)
            Telegram.con_bot("uno").enviar("hola")
            Telegram.con_bot("dos").enviar("hola")
            self.assertEqual(enviados["bots"][-2:], [bot.id, ""])
            otro = Bot.create({"name": "Otro"})
            otro.asignar(["uno", "dos"])
            self.assertFalse(bot.apps, "cada app, un solo bot")
            bot.quitar()
            self.assertEqual(enviados["telegram"][-1][0], "deleteWebhook")
            with self.assertRaisesRegex(Exception, "no parece un token"):
                Bot.anadir("hola", [])
        with patch.dict("os.environ", {"TELEGRAM_WEBHOOK_SECRET": "otro"}):
            self.assertEqual(Bot.create({"name": "x"}).token(), "", "sin el secreto no hay token")

    def test_usa_el_token_del_bot(self):
        self.preparar()
        self.env["ir.config_parameter"].set_str("conectores.envios_activos", "1")
        with simular(self.env):
            self.env["conectores.bot"].anadir(TOKEN, ["uno"])
        with patch("odoo.addons.conectores.models.conectores.requests.post") as llamada:
            llamada.return_value.json.return_value = {"ok": True, "result": {}}
            self.env["conectores.telegram"].con_bot("uno").enviar("hola")
            self.assertIn(TOKEN, llamada.call_args.args[0])
            self.env["conectores.telegram"].con_bot("dos").enviar("hola")
            self.assertIn("/botgeneral/", llamada.call_args.args[0])


@tagged("post_install", "-at_install")
class TestWebBots(HttpCase, Comun):

    def test_web(self):
        self.preparar()
        Users = self.env["res.users"].with_context(no_reset_password=True)
        interno = self.env.ref("base.group_user")
        Users.create({"name": "Sin", "login": "web_sin", "password": "web-sin-1234", "group_ids": [(6, 0, [interno.id])]})
        Users.create({"name": "Con", "login": "web_con", "password": "web-con-1234",
                      "group_ids": [(6, 0, [interno.id, self.env.ref("base.group_system").id])]})
        ajustes = "/ajustes-automatizacion"
        existente = self.env["conectores.bot"].create({"name": "Viejo"})
        comprobar_posts(self, [f"{ajustes}/bot/nuevo", f"{ajustes}/bot/{existente.id}", f"{ajustes}/bot/{existente.id}/prueba",
                               f"{ajustes}/bot/{existente.id}/borrar"])
        with simular(self.env):
            r = post(self, f"{ajustes}/bot/nuevo", {"token": TOKEN, "apps": ["uno", "dos"]})
            self.assertIn("Bot guardado", r.text)
            self.assertNotIn(TOKEN, r.text + r.url)
            bot = self.env["conectores.bot"].search([("id", "!=", existente.id)])
            self.assertEqual(bot.apps, "dos,uno")
            post(self, f"{ajustes}/bot/{bot.id}", {"apps": "dos"})
            self.assertEqual((bot.apps, bot.token()), ("dos", TOKEN), "sin token nuevo conserva el suyo")
            self.assertIn("no parece un token", post(self, f"{ajustes}/bot/nuevo", {"token": "mal"}).text)
            self.assertIn("ya está en la lista", post(self, f"{ajustes}/bot/nuevo", {"token": TOKEN}).text)
            post(self, f"{ajustes}/bot/{bot.id}/prueba")
            post(self, f"{ajustes}/bot/{bot.id}/borrar")
            self.assertFalse(bot.exists())
