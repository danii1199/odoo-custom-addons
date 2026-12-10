from odoo.tests import TransactionCase, tagged

from odoo.addons.conectores.tests.comun import simular


def art(i, titulo, precio, **kw):
    return {"id": str(i), "titulo": titulo, "precio": precio, "url": f"https://x/{i}", "imagen": None, **kw}


@tagged("post_install", "-at_install")
class TestSegundaMano(TransactionCase):

    def setUp(self):
        super().setUp()
        self.b = self.env["segunda.busqueda"].create({
            "name": "nintendo switch", "plataforma": "wallapop", "precio_max": 200, "estado": "bueno",
            "excluir": "rota, piezas"})

    def test_filtro_completo(self):
        b = self.b
        self.assertTrue(b.cumple(art(1, "Nintendo Switch OLED", 180, estado="como_nuevo"))[0])
        self.assertFalse(b.cumple(art(2, "Nintendo Switch", 250))[0])
        self.assertFalse(b.cumple(art(3, "Mando para switch", 20))[0], "faltan palabras")
        self.assertFalse(b.cumple(art(4, "Nintendo Switch rota", 50))[0])
        self.assertFalse(b.cumple(art(5, "Nintendo Switch", 90, estado="aceptable"))[0], "estado peor")
        self.assertFalse(b.cumple(art(6, "Nintendo Switch", 90, reservado=True))[0])

    def test_sin_duplicados_y_aviso_solo_de_nuevos(self):
        lote = [[art(1, "Nintendo Switch", 150), art(2, "Funda switch", 10)],
                [art(1, "Nintendo Switch", 150), art(3, "Nintendo Switch Lite", 90), art(4, "Nintendo Switch", 300)]]

        def worker(ruta, datos):
            self.assertEqual(ruta, "/wallapop/buscar")
            return {"articulos": lote.pop(0)}

        with simular(self.env, worker) as env:
            self.b.revisar()
            self.assertEqual(len(self.b.articulo_ids), 2)
            self.assertFalse(env["telegram"], "la primera revisión no avisa")
            self.b.revisar()
            self.assertEqual(len(self.b.articulo_ids), 4, "el 1 no se duplica")
            self.assertEqual(len(env["telegram"]), 1, "solo avisa del 3 (el 4 se pasa de precio)")
            self.assertIn("Lite", env["telegram"][0][1]["text"])

    def test_ampliar_el_limite_no_avisa_de_lo_antiguo(self):
        tienda = [art(i, f"Nintendo Switch {i}", 100) for i in range(70)]
        pedidos = []

        def worker(ruta, datos):
            pedidos.append(datos["limite"])
            return {"articulos": tienda[:datos["limite"]]}

        with simular(self.env, worker) as env:
            self.b.revisar()
            self.assertEqual(len(self.b.articulo_ids), 40)
            self.b.limite = "60"
            tienda.insert(0, art("nuevo", "Nintendo Switch recién subida", 100))
            self.b.revisar()
            self.assertEqual(pedidos, [40, 60])
            self.assertEqual(len(self.b.articulo_ids), 60)
            self.assertEqual(len(env["telegram"]), 1, "solo avisa del recién subido")
            self.assertEqual(self.b.nuevos_count, 1)
            tienda.insert(0, art("otro", "Nintendo Switch otra", 100))
            self.b.revisar()
            self.assertEqual(len(env["telegram"]), 2)
