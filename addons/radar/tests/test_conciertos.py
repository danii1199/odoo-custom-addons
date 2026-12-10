from odoo.tests import TransactionCase, tagged

from odoo.addons.conectores.tests.comun import simular


@tagged("post_install", "-at_install")
class TestRadar(TransactionCase):

    def setUp(self):
        super().setUp()
        self.artista = self.env["radar.artista"].create({"name": "Grupo Prueba"})
        self.fuente = self.env["radar.fuente"].create({"name": "TM", "plataforma": "ticketmaster"})

    def test_descubrir_sin_duplicados(self):
        ev = {"id": "E1", "nombre": "Grupo Prueba en Madrid", "fecha": "2027-05-01T19:00:00Z", "recinto": "WiZink",
              "ciudad": "Madrid", "url": "https://tm.example/e1", "estado": "proxima",
              "venta_inicio": "2027-01-10T09:00:00Z"}

        def worker(ruta, datos):
            self.assertEqual(datos["plataforma"], "ticketmaster")
            return {"eventos": [ev]}

        with simular(self.env, worker) as env:
            E = self.env["radar.evento"]
            nuevos = E._descubrir(self.artista, self.fuente)
            self.assertEqual(len(nuevos), 1)
            self.assertEqual(str(nuevos.fecha), "2027-05-01 19:00:00")
            self.assertIn("rc:v:", str(env["telegram"][0][1]["reply_markup"]))
            self.assertFalse(E._descubrir(self.artista, self.fuente), "el mismo evento no es nuevo")

    def test_transiciones(self):
        t = self.env["radar.evento"]._transicion
        self.assertEqual(t("proxima", "en_venta")[0], "en_venta")
        self.assertEqual(t("en_venta", "agotado")[0], "vigilando_reventa")
        estado, aviso = t("vigilando_reventa", "en_venta")
        self.assertEqual(estado, "reventa")
        self.assertIn("otra vez", aviso)
        self.assertEqual(t("vigilando_reventa", "agotado"), ("vigilando_reventa", None))
        self.assertEqual(t("en_venta", "desconocido"), ("en_venta", None))

    def test_vigilar_y_boton(self):
        e = self.env["radar.evento"].create({"name": "X", "artista_id": self.artista.id, "fuente_id": self.fuente.id,
                                             "id_externo": "E9", "estado": "agotado", "url": "https://tm.example/e9"})
        with simular(self.env, lambda r, d: {"estado": "en_venta"}) as env:
            msg = {"chat": {"id": 1}, "message_id": 5}
            self.env["conectores.telegram"]._boton_rc({"id": "c", "data": f"rc:v:{e.id}", "message": msg}, ["v", str(e.id)])
            self.assertTrue(e.vigilar)
            self.assertEqual(e.estado, "vigilando_reventa")
            self.env["radar.evento"]._cron_vigilar()
            self.assertEqual(e.estado, "reventa")
            self.assertIn("Hay entradas otra vez", env["telegram"][-1][1]["text"])

    def test_agenda(self):
        """La Ganzúa: nombre del artista en la URL, conciertos repetidos fuera y sin botón de vigilar."""
        self.artista.name = "Rosalía & Amigos"
        agenda = self.env["radar.fuente"].create({"name": "Agenda", "plataforma": "laganzua"})
        pedidos = []

        def worker(ruta, datos):
            pedidos.append(datos)
            comun = {"nombre": "En Madrid", "fecha": "2027-04-09T20:30:00+02:00", "recinto": "Sala"}
            return {"eventos": [{**comun, "id": "a1"}, {**comun, "id": "a2"}, {**comun, "id": "a3", "fecha": "2027-04-10T20:30:00+02:00"}]}
        with simular(self.env, worker) as env:
            nuevos = self.env["radar.evento"]._descubrir(self.artista, agenda)
            self.assertEqual(nuevos.mapped("id_externo"), ["a1", "a3"])
            self.assertFalse(self.env["radar.evento"]._descubrir(self.artista, agenda))
            self.assertNotIn("rc:v:", str(env["telegram"]))
            self.assertIn("rc:i:", str(env["telegram"]))
        self.assertEqual(pedidos[0]["plataforma"], "personalizada")
        self.assertEqual(pedidos[0]["url_busqueda"], "https://www.laganzua.net/conciertos/entradas-rosalia-amigos")
        self.assertFalse(nuevos[0].vigilable())

    def test_bloqueadas(self):
        dice = self.env["radar.fuente"].create({"name": "D", "plataforma": "dice"})

        def worker(ruta, datos):
            raise AssertionError("no se pregunta a una ticketera que bloquea")
        with simular(self.env, worker):
            self.env["radar.evento"]._descubrir(self.artista, dice)
        self.assertTrue(dice.bloqueada())
        dice.url_busqueda = "https://dice.example/{artista}"
        self.assertFalse(dice.bloqueada())
