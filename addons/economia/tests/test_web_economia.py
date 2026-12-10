from unittest.mock import patch

from odoo.tests import HttpCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_posts, comprobar_web, post


@tagged("post_install", "-at_install")
class TestWebEconomia(HttpCase):

    def test_web(self):
        Cuenta = self.env["economia.cuenta"]
        norte = Cuenta.create({"name": "Online", "banco": "BancoNorte", "modo": "extracto", "saldo": 1000})
        Cuenta.create({"name": "Nómina", "banco": "BancoSur", "modo": "extracto", "saldo": 500})
        hucha = Cuenta.create({"name": "Hucha", "banco": "Efectivo", "saldo": 20})
        mov = self.env["economia.movimiento"].create({"cuenta_id": norte.id, "importe": -9.5, "concepto": "PANADERIA PEPE",
                                                      "origen": "extracto"})
        recibo = self.env["economia.recibo"].create({"name": "Gimnasio", "importe": 30})
        cat = self.env.ref("economia.categoria_ocio")
        regla = self.env["economia.regla"].search([], limit=1)
        comprobar_web(self, "/economia/resumen", "economia.group_user", "ini-economia")
        comprobar_posts(self, [
            "/economia/banco/conectar", "/economia/sincronizar", f"/economia/cuenta/{norte.id}/sincronizar",
            "/economia/cuenta/nueva", f"/economia/cuenta/{norte.id}", f"/economia/cuenta/{hucha.id}/borrar",
            f"/economia/cuenta/{norte.id}/extracto", "/economia/movimiento/nuevo", f"/economia/movimiento/{mov.id}",
            f"/economia/movimiento/{mov.id}/borrar", "/economia/recibo/nuevo",
            f"/economia/recibo/{recibo.id}", f"/economia/recibo/{recibo.id}/borrar", "/economia/categoria/nueva",
            f"/economia/categoria/{cat.id}", f"/economia/categoria/{cat.id}/borrar", "/economia/regla/nueva",
            f"/economia/regla/{regla.id}/borrar", "/ajustes-automatizacion/economia/probar"])

        for url in ("/economia/resumen?banco=BancoNorte", "/economia/resumen?banco=nada", "/economia/cuentas",
                    "/economia/cuentas?banco=BancoSur", "/economia/movimientos", "/economia/movimientos?mes=2020-01",
                    "/economia/movimientos?categoria=sin&q=pan", "/economia/recibos", "/economia/presupuesto",
                    "/economia/presupuesto?mes=basura", "/economia/cuotas"):
            r = self.url_open(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertNotIn("Abrir en Odoo", r.text)
        # Cada banco por separado y la suma
        texto = self.url_open("/economia/cuentas").text
        self.assertIn("1.520,00", texto)
        self.assertIn("BancoSur", texto)
        self.assertEqual(self.env["economia.conexion"].bancos_conocidos(), ["BancoNorte", "BancoSur"])
        self.assertIn("1.000,00", self.url_open("/economia/resumen?banco=BancoNorte").text)
        # /economia y las direcciones antiguas de cuotas
        r = self.url_open("/economia", allow_redirects=False)
        self.assertTrue(r.headers["Location"].endswith("/economia/resumen"))
        r = self.url_open("/cuotas/suscripciones?x=1", allow_redirects=False)
        self.assertEqual(r.status_code, 301)
        self.assertTrue(r.headers["Location"].endswith("/economia/cuotas/suscripciones?x=1"))

        # Gasto e ingreso a mano en la hucha
        r = post(self, "/economia/movimiento/nuevo", {"tipo": "ingreso", "importe": "50", "concepto": "Ayuda con un recado",
                                                      "cuenta_id": str(hucha.id),
                                                      "categoria_id": str(self.env.ref("economia.categoria_ayudas").id)})
        self.assertIn("Ingreso apuntado", r.text)
        r = post(self, "/economia/movimiento/nuevo", {"tipo": "gasto", "importe": "5,5", "concepto": "Café",
                                                      "cuenta_id": str(hucha.id)})
        self.assertEqual(hucha.saldo, 64.5)
        r = post(self, "/economia/movimiento/nuevo", {"tipo": "gasto", "importe": "5", "concepto": "Mal",
                                                      "categoria_id": str(self.env.ref("economia.categoria_nomina").id)})
        self.assertIn("No se ha guardado", r.text)

        # Recategorizar creando una regla: también clasifica los demás sin categoría
        otro = self.env["economia.movimiento"].create({"cuenta_id": norte.id, "importe": -3, "concepto": "PANADERIA PEPE 2",
                                                       "origen": "extracto"})
        r = post(self, f"/economia/movimiento/{mov.id}", {"categoria_id": str(cat.id), "regla": "panaderia pepe"})
        self.assertIn("regla creada", r.text)
        self.assertEqual((mov.categoria_id, otro.categoria_id), (cat, cat))
        r = post(self, f"/economia/movimiento/{mov.id}/borrar")
        self.assertIn("Borrado", r.text)

        # Extracto subido desde la web
        csv = b"Fecha;Concepto;Importe;Saldo\n01/12/2026;BIZUM DE ANA;20,00;1020,00\n"
        r = post(self, f"/economia/cuenta/{norte.id}/extracto", archivos={"archivo": ("extracto.csv", csv, "text/csv")})
        self.assertIn("1 nuevos", r.text)
        self.assertEqual(norte.saldo, 1020)

        # Cuenta nueva, recibo y presupuesto
        r = post(self, "/economia/cuenta/nueva", {"name": "Efectivo cartera", "banco": "Efectivo", "saldo": "35",
                                                  "incluir": "1", "modo": "manual"})
        self.assertIn("Cuenta guardada", r.text)
        self.assertEqual(Cuenta.search([("name", "=", "Efectivo cartera")]).saldo, 35)
        r = post(self, "/economia/recibo/nuevo", {"name": "Spotify", "importe": "10,99", "periodo": "1",
                                                  "proxima_fecha": "2026-12-20", "patron": "spotify"})
        self.assertIn("Recibo guardado: Spotify", r.text)
        r = post(self, f"/economia/categoria/{cat.id}", {"name": cat.name, "icono": "🎉", "presupuesto": "80",
                                                         "activa": "1"})
        self.assertEqual(cat.presupuesto, 80)
        self.assertIn("80,00", self.url_open("/economia/presupuesto").text)

        # Conectar un banco: sin configurar avisa; configurado, lleva al banco
        r = post(self, "/economia/banco/conectar", {"banco": "BancoNorte"})
        self.assertIn("Falta configurar", r.text)
        Banco = type(self.env["economia.banco"])
        with patch.object(Banco, "configurado", lambda self: True), \
                patch.object(Banco, "iniciar", lambda self, banco, estado, url: "https://banco.example/auth"):
            r = self.url_open("/economia/banco/conectar", data={"csrf_token": self.csrf_token(), "banco": "BancoNorte"},
                              allow_redirects=False)
        self.assertEqual(r.headers["Location"], "https://banco.example/auth")
        conexion = self.env["economia.conexion"].search([("name", "=", "BancoNorte")])
        r = self.url_open("/economia/banco/vuelta?state=otro&code=x")
        self.assertIn("no corresponde", r.text)
        r = self.url_open(f"/economia/banco/vuelta?state={conexion.token_estado}&error=access_denied")
        self.assertIn("no ha dado el permiso", r.text)
