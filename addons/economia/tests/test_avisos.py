import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_posts, comprobar_web, post, simular

from ..models.avisos import hoy_madrid, leer_aviso, leer_efectivo

TOKENS = {"TELEGRAM_CHAT_ID": "42", "TELEGRAM_WEBHOOK_SECRET": "s3"}


def poner_bot(env, apps="economia"):
    env["conectores.bot"].search([]).apps = False   # los que haya en la base de pruebas
    return env["conectores.bot"].create({"name": "Mi bot", "apps": apps})


@tagged("post_install", "-at_install")
class TestLeer(TransactionCase):
    """Textos inventados, parecidos a los que mandan los bancos."""

    def test_leer_aviso(self):
        for titulo, texto, esperado in (
                ("Compra con tarjeta", "Has pagado 12,50 € en SUPER EJEMPLO con tu tarjeta *1234", ("gasto", -12.5, "SUPER EJEMPLO")),
                ("Pago realizado", "Compra de 1.234,56€ en Tienda Ejemplo. Saldo disponible: 800,00 €", ("gasto", -1234.56, "Tienda Ejemplo")),
                ("Bizum", "Has recibido un Bizum de 20 € de Lola", ("ingreso", 20, "Lola")),
                ("Bizum", "Lola te ha enviado 20,00 EUR", ("ingreso", 20, "Lola")),
                ("Bizum enviado", "Has enviado 15 € a Pepe", ("gasto", -15, "Pepe")),
                ("Recibo", "Te han cobrado un recibo de 30,10 € de Luz Ejemplo", ("gasto", -30.1, "Luz Ejemplo")),
                ("Nómina", "Ingreso de 1.500,00 € en tu cuenta", ("ingreso", 1500, None))):
            clase, importe, concepto = leer_aviso(titulo, texto)
            self.assertEqual((clase, importe), esperado[:2], texto)
            if esperado[2]:
                self.assertEqual(concepto, esperado[2], texto)

    def test_lo_que_no_es_un_movimiento(self):
        for texto in ("Tu código es 123456 para la compra de 20 € en Tienda", "Confirma la compra de 20,00 € en Tienda",
                      "Consigue 50 € al domiciliar", "Has iniciado sesión en un dispositivo nuevo",
                      "Pago rechazado: 20 € en Tienda", "Pepe te ha solicitado 20 €"):
            self.assertEqual(leer_aviso("Banco", texto)[0], "nada", texto)
        for texto in ("Compra anulada de 20 € en Tienda", "Movimiento de 20 €", "Has pagado 10,00 USD en Shop",
                      "Consigue 10 € por cada compra", "Pago de 10 € y 20 € en Tienda"):
            self.assertEqual(leer_aviso("Banco", texto)[0], "duda", texto)

    def test_efectivo(self):
        for texto, esperado in (("5 café", (-5, "café")), ("+20 Lola", (20, "Lola")), ("12,50€ cena", (-12.5, "cena")),
                                ("café 1,20", (-1.2, "café")), ("3 euros pan", (-3, "pan")), ("1.200 alquiler", (-1200, "alquiler")),
                                ("hola", None), ("5", None), ("0 nada", None)):
            self.assertEqual(leer_efectivo(texto), esperado, texto)


@tagged("post_install", "-at_install")
class TestAvisos(TransactionCase):

    def setUp(self):
        super().setUp()
        self.env["conectores.bot"].search([]).apps = False
        self.Aviso, self.Mov = self.env["economia.aviso"], self.env["economia.movimiento"]
        self.cuenta = self.env["economia.cuenta"].create({"name": "Online", "banco": "BancoNorte", "modo": "extracto", "saldo": 100})
        self.app = self.env["economia.app"].create({"name": "Norte", "paquete": "es.norte", "estado": "activa", "cuenta_id": self.cuenta.id})

    def avisar(self, texto, ident="1", **extra):
        return self.Aviso._recibir({"paquete": "es.norte", "titulo": "Banco", "texto": texto, "ident": ident, **extra})

    def test_apunta_y_no_repite(self):
        self.assertEqual(self.avisar("Has pagado 10 € en SUPER"), "gasto")
        self.assertEqual(self.avisar("Has pagado 10 € en SUPER"), "repetido")
        self.assertEqual(self.avisar("Has pagado 10 € en SUPER", "2"), "gasto", "otra compra igual sí cuenta")
        self.assertEqual(self.cuenta.saldo, 80)
        ayer = fields.Datetime.now() - timedelta(days=1)
        self.avisar("Has pagado 1 € en KIOSCO", "3", cuando=ayer.isoformat() + "Z")
        self.assertEqual(self.Mov.search([("concepto", "=", "KIOSCO")]).fecha, hoy_madrid() - timedelta(days=1))

    def test_app_nueva_no_guarda_lo_que_decia(self):
        datos = {"paquete": "es.sur", "app": "Sur", "titulo": "Banco", "texto": "Has pagado 10 € en SUPER", "ident": "9"}
        self.assertEqual(self.Aviso._recibir(datos), "app sin cuenta")
        app = self.env["economia.app"].search([("paquete", "=", "es.sur")])
        self.assertEqual((app.name, app.estado), ("Sur", "nueva"))
        self.assertFalse(self.cuenta.movimiento_ids)
        app.estado = "ignorada"
        self.assertEqual(self.Aviso._recibir(datos), "ignorada")

    def test_duda_botones_y_reglas(self):
        with simular(self.env) as enviados, patch.dict("os.environ", TOKENS):
            bot = poner_bot(self.env)
            self.assertEqual(self.avisar("Movimiento de 7 € raro"), "por revisar")
            self.assertEqual(self.avisar("Movimiento de 7 € raro"), "repetido")
            self.assertEqual(enviados["bots"], [bot.id])
            aviso = self.Aviso.search([])
            tg = self.env["conectores.telegram"].con_bot("economia")
            boton = {"id": "1", "data": f"ec:g:{aviso.id}", "message": {"chat": {"id": 42}, "message_id": 5}}
            tg._recibir({"callback_query": {**boton, "from": {"id": 7}}})
            self.assertTrue(aviso.exists(), "otra persona no puede")
            tg._recibir({"callback_query": {**boton, "from": {"id": 42}}})
            self.assertFalse(aviso.exists())
            self.assertEqual(self.cuenta.movimiento_ids.importe, -7)
            tg._recibir({"callback_query": {**boton, "from": {"id": 42}}})
            self.assertEqual(len(self.cuenta.movimiento_ids), 1, "pulsar dos veces no lo repite")
            self.env["economia.aviso.regla"].create({"texto": "movimiento de", "accion": "ignorar"})
            self.assertEqual(self.avisar("Movimiento de 7 € raro", "2"), "nada")

    def test_un_codigo_no_se_guarda_ni_con_regla(self):
        self.env["economia.aviso.regla"].create({"texto": "compra", "accion": "gasto"})
        self.assertEqual(self.avisar("Tu código es 998877 para la compra de 20 €"), "nada")
        self.assertFalse(self.Aviso.search([]) or self.cuenta.movimiento_ids)

    def test_extracto_confirma_el_aviso(self):
        self.avisar("Has pagado 10 € en SUPER")
        mov = self.cuenta.movimiento_ids
        mov.nota = "mía"
        despues = mov.fecha + timedelta(days=2)
        filas = [{"fecha": despues, "importe": -10, "concepto": "COMPRA SUPER 123"},
                 {"fecha": despues, "importe": -10, "concepto": "COMPRA OTRA"}]
        self.assertEqual(len(self.Mov._desde_extracto(self.cuenta, filas)), 1, "la otra compra igual sí es nueva")
        self.assertEqual((mov.origen, mov.fecha, mov.nota, mov.concepto), ("extracto", despues, "mía", "COMPRA SUPER 123"))
        self.assertEqual(self.cuenta.saldo, 90)
        self.assertFalse(self.Mov._desde_extracto(self.cuenta, filas))

    def test_efectivo_por_telegram(self):
        with simular(self.env) as enviados, patch.dict("os.environ", TOKENS):
            poner_bot(self.env)
            tg = self.env["conectores.telegram"].con_bot("economia")

            def escribir(texto, quien=42):
                tg._recibir({"message": {"text": texto, "chat": {"id": quien}, "from": {"id": quien}}})
            escribir("5 café", 7)
            self.assertFalse(enviados["telegram"], "a otros ni les contesta")
            escribir("5 café")
            m = self.Mov.search([("concepto", "=", "café")])
            self.assertEqual((m.importe, m.origen, m.cuenta_id.tipo), (-5, "manual", "efectivo"))
            boton = enviados["telegram"][-1][1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
            tg._recibir({"callback_query": {"id": "1", "data": boton, "from": {"id": 42}, "message": {"chat": {"id": 42}, "message_id": 5}}})
            self.assertFalse(m.exists())
            escribir("hola")
            self.assertIn("No lo he entendido", enviados["telegram"][-1][1]["text"])

    def test_resumen_y_recordatorio(self):
        with simular(self.env) as enviados:
            self.Aviso._cron_resumen()
            self.assertFalse(enviados["telegram"], "sin bot propio no hay resumen")
            with patch.dict("os.environ", TOKENS):
                poner_bot(self.env)
                self.avisar("Has pagado 10 € en SUPER")
                self.Aviso._cron_resumen()
                self.assertIn("1 gasto, 10,00 €", enviados["telegram"][-1][1]["text"])
                Cuenta = self.env["economia.cuenta"]
                Cuenta.search([("id", "!=", self.cuenta.id)]).activa = False
                n = len(enviados["telegram"])
                Cuenta._recordar_extractos(hoy_madrid())
                self.assertEqual(len(enviados["telegram"]), n, "recién creada: aún no toca")
                siguiente = (hoy_madrid().replace(day=1) + timedelta(days=32)).replace(day=2)
                Cuenta._recordar_extractos(siguiente)
                Cuenta._recordar_extractos(siguiente)
                self.assertEqual(len(enviados["telegram"]), n + 1)


@tagged("post_install", "-at_install")
class TestWebAvisos(HttpCase):

    def mandar(self, token, cuerpo, **cabeceras):
        return self.url_open("/economia/aviso-movil", data=json.dumps(cuerpo),
                             headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}", **cabeceras})

    def test_movil(self):
        cuenta = self.env["economia.cuenta"].create({"name": "Online", "banco": "BancoNorte", "modo": "extracto"})
        cuerpo = {"schema_version": 1, "event_id": "e1", "message_type": "notification", "source": "es.norte", "source_name": "Norte",
                  "title": "Pago", "text": "Has pagado 10,00 € en SUPER", "occurred_at": fields.Datetime.now().isoformat() + "Z"}
        self.assertEqual(self.mandar("", cuerpo).status_code, 403, "sin token creado no entra nadie")
        token = self.env["economia.aviso"].nuevo_token()
        self.assertEqual(self.mandar("otro", cuerpo).status_code, 403)
        r = self.mandar(token, cuerpo)
        self.assertEqual((r.status_code, r.json()), (200, {"status": "accepted", "event_id": "e1"}))
        app = self.env["economia.app"].search([("paquete", "=", "es.norte")])
        app.write({"estado": "activa", "cuenta_id": cuenta.id})
        for _vez in range(2):
            self.assertEqual(self.mandar(token, cuerpo).status_code, 200)
        self.assertEqual(cuenta.movimiento_ids.mapped("importe"), [-10])
        self.assertEqual(self.mandar(token, {"message_type": "test", "event_id": "t"}).status_code, 200)
        self.assertEqual(self.mandar(token, ["mal"]).status_code, 400)
        if self.env["ir.module.module"].search_count([("name", "=", "inicio_web"), ("state", "=", "installed")]):
            # Desde internet no entra, ni con el token: 503 para que el móvil lo reintente con Tailscale
            internet = {"X-Forwarded-Host": "odoo.example", "X-Forwarded-Proto": "https", "X-Forwarded-For": "8.8.8.8"}
            self.assertEqual(self.mandar(token, {**cuerpo, "event_id": "e2"}, **internet).status_code, 503)
            self.assertEqual(len(cuenta.movimiento_ids), 1)

    def test_web(self):
        cuenta = self.env["economia.cuenta"].create({"name": "Online", "banco": "BancoNorte", "modo": "extracto"})
        app = self.env["economia.app"].create({"name": "Norte", "paquete": "es.norte"})
        aviso = self.env["economia.aviso"].create({"app_id": app.id, "fecha": hoy_madrid(), "texto": "Algo de <b>7</b> €", "importe": 7,
                                                   "concepto": "Algo", "id_externo": "a:1"})
        regla = self.env["economia.aviso.regla"].create({"texto": "zzz", "accion": "ignorar"})
        comprobar_web(self, "/economia/resumen", "economia.group_user", "ini-economia")
        comprobar_posts(self, ["/economia/avisos/token", "/economia/avisos/resumen", f"/economia/aviso/{aviso.id}",
                               f"/economia/app/{app.id}", f"/economia/aviso/regla/{regla.id}/borrar"])
        r = self.url_open("/economia/avisos")
        self.assertEqual(r.status_code, 200)
        self.assertIn("&lt;b&gt;7", r.text)
        post(self, f"/economia/app/{app.id}", {"cuenta_id": str(cuenta.id)})
        self.assertEqual((app.estado, app.cuenta_id), ("activa", cuenta))
        r = post(self, f"/economia/aviso/{aviso.id}", {"accion": "ingreso", "importe": "8,5", "concepto": "Devuelto", "regla": "algo de"})
        self.assertIn("lo recordaré", r.text)
        self.assertEqual((cuenta.movimiento_ids.importe, cuenta.movimiento_ids.concepto), (8.5, "Devuelto"))
        self.assertTrue(self.env["economia.aviso.regla"].search([("texto", "=", "algo de")]))
        r = post(self, "/economia/avisos/token")
        self.assertIn("Token del móvil", r.text)
        self.assertNotIn("token=", r.url)
        self.assertNotIn("Cópialo ahora", self.url_open("/economia/avisos").text)
        r = post(self, "/economia/avisos/resumen", {})
        self.assertFalse(self.env["economia.aviso"].resumen_activo())


@tagged("post_install", "-at_install")
class TestWebhookBot(HttpCase):

    def test_bot_propio(self):
        datos = json.dumps({"message": {"text": "5 café", "chat": {"id": 42}, "from": {"id": 42}}})
        cabeceras = {"Content-Type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "s3"}
        with simular(self.env) as enviados, patch.dict("os.environ", TOKENS):
            bot = poner_bot(self.env)
            url = f"/conectores/telegram/{bot.id}"
            self.assertEqual(self.url_open(url, data=datos).status_code, 403)
            self.assertEqual(self.url_open("/conectores/telegram/999999", data=datos, headers=cabeceras).status_code, 404)
            self.assertEqual(self.url_open(url, data=datos, headers=cabeceras).status_code, 200)
            self.assertEqual(enviados["bots"], [bot.id])
            self.assertIn("5,00 €", enviados["telegram"][-1][1]["text"])
