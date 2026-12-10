import base64
import json
from datetime import date, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.conectores.tests.comun import simular

from ..models.banco import firmar_jwt
from ..models.importar import leer_extracto


def banco_falso(respuestas):
    """Sustituye economia.banco.llamar: `respuestas` = {(método, ruta): respuesta o función(datos, params)}."""
    llamadas = []

    def llamar(self, metodo, ruta, datos=None, params=None):
        llamadas.append((metodo, ruta, datos, params))
        r = respuestas.get((metodo, ruta), {})
        return r(datos, params) if callable(r) else r
    return llamadas, llamar


def tx(importe, dia, concepto, ref, indicador=None, **extra):
    return {"transaction_amount": {"amount": str(abs(importe)), "currency": "EUR"},
            "credit_debit_indicator": indicador or ("DBIT" if importe < 0 else "CRDT"), "status": "BOOK",
            "booking_date": dia, "remittance_information": [concepto], "entry_reference": ref, **extra}


@tagged("post_install", "-at_install")
class TestEconomia(TransactionCase):

    def setUp(self):
        super().setUp()
        self.hoy = fields.Date.context_today(self.env["economia.movimiento"])
        self.Cat = self.env["economia.categoria"]
        self.super = self.env.ref("economia.categoria_supermercado")

    # ── Extractos ──
    def test_extracto_csv(self):
        csv = ("Movimientos de la cuenta\n\nFecha;Fecha valor;Concepto;Importe;Saldo\n"
               "03/12/2026;03/12/2026;COMPRA MERCADONA VALENCIA;-45,30;1.154,70\n"
               "01/12/2026;01/12/2026;NOMINA EMPRESA SL;1.200,00;1.200,00\n").encode("cp1252")
        filas, saldo = leer_extracto("extracto.csv", csv)
        self.assertEqual([(f["fecha"], f["importe"]) for f in filas],
                         [(date(2026, 12, 3), -45.3), (date(2026, 12, 1), 1200.0)])
        self.assertEqual(saldo, 1154.7)

    def test_extracto_cargo_abono_xlsx(self):
        import io

        import openpyxl
        libro = openpyxl.Workbook()
        hoja = libro.active
        hoja.append(["Extracto BancoNorte"])
        hoja.append(["F. Operación", "Concepto", "Movimiento", "Cargo", "Abono", "Disponible"])
        hoja.append([date(2026, 11, 2), "Bizum", "De Lola", None, 50, 550])
        hoja.append([date(2026, 11, 3), "Recibo", "NETFLIX.COM", 12.99, None, 537.01])
        datos = io.BytesIO()
        libro.save(datos)
        filas, saldo = leer_extracto("x.xlsx", datos.getvalue())
        self.assertEqual([f["importe"] for f in filas], [50.0, -12.99])
        self.assertEqual(filas[1]["concepto"], "Recibo · NETFLIX.COM")
        self.assertEqual(saldo, 537.01)

    def test_extracto_norma43(self):
        lineas = [
            "11" + "0" * 78,
            "22" + "    " + "0001" + "261201" + "261201" + "12" + "345" + "1" + "00000000004530" + "0" * 10
            + "COMPRA MERCADONA".ljust(28),
            "23" + "01" + "TARJETA 1234".ljust(76),
            "22" + "    " + "0001" + "261202" + "261202" + "12" + "345" + "2" + "00000000120000" + "0" * 10
            + "NOMINA".ljust(28),
            "33" + " " * 56 + "2" + "00000000115470",
        ]
        filas, saldo = leer_extracto("cuenta.n43", "\n".join(lineas).encode())
        self.assertEqual([(f["fecha"], f["importe"]) for f in filas],
                         [(date(2026, 12, 1), -45.3), (date(2026, 12, 2), 1200.0)])
        self.assertIn("MERCADONA", filas[0]["concepto"])
        self.assertIn("TARJETA 1234", filas[0]["concepto"])
        self.assertEqual(saldo, 1154.7)

    def test_importar_sin_repetir_y_reglas(self):
        cuenta = self.env["economia.cuenta"].create({"name": "Nómina", "banco": "BancoSur", "modo": "extracto"})
        csv = ("Fecha;Concepto;Importe;Saldo\n03/12/2026;MERCADONA 123;-45,30;954,70\n"
               "03/12/2026;MERCADONA 123;-45,30;1000,00\n").encode()
        r = cuenta.importar_extracto("a.csv", csv)
        self.assertEqual((r["leidos"], r["nuevos"]), (2, 2))   # dos compras iguales el mismo día son dos
        self.assertEqual(cuenta.saldo, 954.7)
        self.assertEqual(cuenta.movimiento_ids.categoria_id, self.super)
        r = cuenta.importar_extracto("a.csv", csv)
        self.assertEqual(r["nuevos"], 0)

    # ── Banco (Enable Banking simulado) ──
    def test_firmar_jwt(self):
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()).decode()
        token = firmar_jwt("app-1", pem, ahora=1000)
        cab, cuerpo, firma = token.split(".")
        dec = lambda t: base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))  # noqa: E731
        self.assertEqual(json.loads(dec(cab))["kid"], "app-1")
        self.assertEqual(json.loads(dec(cuerpo))["exp"], 4600)
        clave.public_key().verify(dec(firma), f"{cab}.{cuerpo}".encode(), padding.PKCS1v15(), hashes.SHA256())

    def test_conectar_y_sincronizar(self):
        Conexion = self.env["economia.conexion"]
        hasta = (fields.Datetime.now() + timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
        dia = str(self.hoy - timedelta(days=2))
        respuestas = {
            ("POST", "/auth"): {"url": "https://banco.example/auth"},
            ("POST", "/sessions"): {"session_id": "s1", "access": {"valid_until": hasta}, "accounts": [
                {"uid": "u1", "account_id": {"iban": "ES1100000000000000000001"}, "identification_hash": "h1",
                 "name": "Cuenta Online", "currency": "EUR", "cash_account_type": "CACC"},
                {"uid": "u2", "account_id": {"iban": "ES1100000000000000000002"}, "identification_hash": "h2",
                 "currency": "EUR", "cash_account_type": "SVGS"}]},
            ("GET", "/accounts/u1/balances"): {"balances": [
                {"balance_amount": {"amount": "999.00"}, "balance_type": "OTHR"},
                {"balance_amount": {"amount": "1500.25"}, "balance_type": "CLAV"}]},
            ("GET", "/accounts/u2/balances"): {"balances": [{"balance_amount": {"amount": "3000"}, "balance_type": "ITAV"}]},
            ("GET", "/accounts/u1/transactions"): {"transactions": [
                tx(-30.5, dia, "COMPRA MERCADONA", "r1"),
                tx(-100, dia, "TRASPASO A AHORRO", "r2", creditor_account={"iban": "ES1100000000000000000002"}),
                {**tx(-5, dia, "PENDIENTE", "r3"), "status": "PDNG"}]},
            ("GET", "/accounts/u2/transactions"): {"transactions": [tx(100, dia, "TRASPASO DESDE NOMINA", "r4")]},
        }
        llamadas, llamar = banco_falso(respuestas)
        with patch.object(type(self.env["economia.banco"]), "llamar", llamar):
            conexion = Conexion.create({"name": "BancoNorte"})
            self.assertEqual(conexion.iniciar("https://x/economia/banco/vuelta"), "https://banco.example/auth")
            self.assertTrue(conexion.token_estado)
            cuentas = conexion.completar("codigo")
            nuevos = cuentas.sincronizar()
            self.assertEqual(len(nuevos), 3)
            # Otra sincronización no repite
            self.assertFalse(cuentas.sincronizar())
        self.assertEqual(conexion.estado, "activa")
        self.assertGreater(conexion.dias_restantes, 170)
        online, ahorro = cuentas.sorted("iban")
        self.assertEqual((online.name, online.saldo, online.banco), ("Cuenta Online", 1500.25, "BancoNorte"))
        self.assertEqual((ahorro.tipo, ahorro.saldo), ("ahorro", 3000.0))
        compra = online.movimiento_ids.filtered(lambda m: m.importe == -30.5)
        self.assertEqual((compra.tipo, compra.categoria_id), ("gasto", self.super))
        traspaso = online.movimiento_ids.filtered(lambda m: m.importe == -100)
        self.assertEqual(traspaso.tipo, "traspaso")
        # El traspaso no cuenta como gasto
        res = self.env["economia.movimiento"].resumen(self.hoy - timedelta(days=5), self.hoy + timedelta(days=1), "BancoNorte")
        self.assertEqual(res["gastos"], 30.5)
        self.assertEqual(self.env["economia.cuenta"].bancos(), ["BancoNorte"])

        # Al renovar, el banco da uids nuevos: se reconocen las mismas cuentas por su huella
        respuestas[("POST", "/sessions")]["accounts"][0]["uid"] = "u9"
        respuestas[("POST", "/sessions")]["session_id"] = "s2"
        with patch.object(type(self.env["economia.banco"]), "llamar", llamar):
            conexion.completar("otro")
        self.assertEqual(online.uid, "u9")
        self.assertEqual(self.env["economia.cuenta"].search_count([("conexion_id", "=", conexion.id)]), 2)
        self.assertIn(("DELETE", "/sessions/s1", None, None), llamadas)

    def test_sincronizar_caducada(self):
        from odoo.exceptions import UserError
        conexion = self.env["economia.conexion"].create({"name": "BancoSur", "estado": "activa", "session_id": "s"})
        cuenta = self.env["economia.cuenta"].create({"name": "C", "banco": "BancoSur", "modo": "api", "uid": "ux",
                                                     "conexion_id": conexion.id})

        def llamar(self, metodo, ruta, datos=None, params=None):
            raise UserError("Enable Banking: 401 Session expired")
        with patch.object(type(self.env["economia.banco"]), "llamar", llamar):
            cuenta.sincronizar()
        self.assertEqual(conexion.estado, "caducada")
        self.assertIn("expired", cuenta.ultimo_error)
        with simular(self.env) as enviados:
            self.env["economia.cuenta"]._avisar_caducidad(self.hoy)
            self.assertIn("caducado", enviados["telegram"][0][1]["text"])
            self.assertTrue(conexion.avisado_caducidad)

    # ── Movimientos a mano, presupuesto y recibos ──
    def test_a_mano_mueve_saldo(self):
        hucha = self.env["economia.cuenta"].create({"name": "Hucha", "banco": "Efectivo", "saldo": 100})
        Mov = self.env["economia.movimiento"]
        ayuda = Mov.create({"cuenta_id": hucha.id, "importe": 50, "concepto": "Ayuda con un recado",
                            "categoria_id": self.env.ref("economia.categoria_ayudas").id})
        self.assertEqual((hucha.saldo, ayuda.tipo), (150, "ingreso"))
        cena = Mov.create({"cuenta_id": hucha.id, "importe": -20, "concepto": "Cena"})
        self.assertEqual(hucha.saldo, 130)
        cena.importe = -25
        self.assertEqual(hucha.saldo, 125)
        cena.unlink()
        self.assertEqual(hucha.saldo, 150)
        self.assertEqual(Mov.resumen(self.hoy.replace(day=1), self.hoy + timedelta(days=1))["ingresos"], 50)

    def test_presupuesto(self):
        self.super.presupuesto = 100
        cuenta = self.env["economia.cuenta"].create({"name": "X"})
        self.env["economia.movimiento"].create({"cuenta_id": cuenta.id, "importe": -120, "concepto": "MERCADONA",
                                                "fecha": self.hoy})
        with simular(self.env) as enviados:
            self.Cat._avisar_presupuesto(self.hoy)
            self.Cat._avisar_presupuesto(self.hoy)
            self.assertEqual(len(enviados["telegram"]), 1)
            self.assertIn("Supermercado", enviados["telegram"][0][1]["text"])

    def test_recibos(self):
        cuenta = self.env["economia.cuenta"].create({"name": "X", "banco": "BancoNorte"})
        recibo = self.env["economia.recibo"].create({"name": "Netflix", "importe": 12.99, "patron": "netflix",
                                                     "proxima_fecha": self.hoy + timedelta(days=1)})
        self.assertAlmostEqual(recibo.anual, 155.88)
        with simular(self.env) as enviados:
            self.env["economia.recibo"]._avisar(self.hoy)
            self.env["economia.recibo"]._avisar(self.hoy)
            self.assertEqual(len(enviados["telegram"]), 1)
            self.assertIn("mañana", enviados["telegram"][0][1]["text"])
            cargo = self.env["economia.movimiento"].create({"cuenta_id": cuenta.id, "importe": -13.99,
                                                            "concepto": "NETFLIX.COM", "fecha": self.hoy})
            self.assertEqual(cargo.recibo_id, recibo)
            self.assertEqual(recibo.proxima_fecha, self.hoy + timedelta(days=1) + __import__(
                "dateutil.relativedelta", fromlist=["relativedelta"]).relativedelta(months=1))
            # Sin cargo visto, a los días de gracia avanza solo
            trimestral = self.env["economia.recibo"].create({"name": "Seguro", "importe": 90, "periodo": "3",
                                                             "proxima_fecha": self.hoy - timedelta(days=10)})
            self.env["economia.recibo"]._avisar(self.hoy)
            self.assertGreater(trimestral.proxima_fecha, self.hoy)

    def test_cron_diario(self):
        self.env["economia.cuenta"].create({"name": "Hucha", "saldo": 10})
        with simular(self.env):
            self.env["economia.diario"]._cron()
            self.assertTrue(self.env["economia.saldo"].search_count([("fecha", "=", self.hoy)]))
