from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

from odoo.addons.conectores.tests.comun import comprobar_posts, comprobar_web, post, simular


@tagged("post_install", "-at_install")
class TestWebCuotas(HttpCase):

    def test_web(self):
        s = self.env["cuota.suscripcion"].create({"name": "Música web", "datos_bizum": "al 600"})
        p = self.env["cuota.participante"].create({"suscripcion_id": s.id, "name": "Pepe Web",
                                                   "telefono": "34600000001", "importe": 3.5})
        mes = fields.Date.today().replace(day=1)
        c = self.env["cuota.mensual"].create({"participante_id": p.id, "importe": 3.5, "mes": mes})
        comprobar_web(self, "/economia/cuotas", "economia.group_user", "ini-economia")
        comprobar_posts(self, [f"/economia/cuotas/{c.id}/pagado", f"/economia/cuotas/{c.id}/pendiente", f"/economia/cuotas/{c.id}/reanudar",
                               f"/economia/cuotas/suscripcion/{s.id}/generar", "/economia/cuotas/suscripcion/nueva",
                               f"/economia/cuotas/suscripcion/{s.id}", f"/economia/cuotas/suscripcion/{s.id}/participante",
                               f"/economia/cuotas/participante/{p.id}", f"/economia/cuotas/participante/{p.id}/borrar",
                               "/economia/cuotas/plantilla/nueva", "/ajustes-automatizacion/cuotas"])
        for url in ("/economia/cuotas/suscripciones", "/economia/cuotas/plantillas", "/economia/cuotas/envios",
                    f"/economia/cuotas?mes={mes - relativedelta(months=1):%Y-%m}", "/economia/cuotas?mes=basura"):
            self.assertEqual(self.url_open(url).status_code, 200, url)
        texto = self.url_open("/economia/cuotas").text
        self.assertIn("Música web", texto)
        self.assertIn("Pepe Web", texto)
        self.assertNotIn("Abrir en Odoo", texto)

        # Pagado y deshacer
        r = post(self, f"/economia/cuotas/{c.id}/pagado")
        self.assertIn("Pagado: Pepe Web", r.text)
        self.assertEqual(c.estado, "pagado")
        r = post(self, f"/economia/cuotas/{c.id}/pendiente")
        self.assertIn("Vuelve a estar pendiente", r.text)
        self.assertEqual((c.estado, c.fecha_pago), ("pendiente", False))
        c.write({"detenida": True, "recordatorios": 7})
        post(self, f"/economia/cuotas/{c.id}/reanudar")
        self.assertEqual((c.detenida, c.recordatorios), (False, 0))

        # Suscripción nueva con participantes, y la cuota del mes generada a mano (con su primer aviso)
        r = post(self, "/economia/cuotas/suscripcion/nueva", {"name": "Nube web", "importe_total": "9,99", "dia_cobro": "28",
                                                     "datos_bizum": "al 611"})
        self.assertIn("Suscripción guardada: Nube web", r.text)
        nube = self.env["cuota.suscripcion"].search([("name", "=", "Nube web")])
        self.assertEqual((nube.importe_total, nube.dia_cobro), (9.99, 28))
        r = post(self, "/economia/cuotas/suscripcion/nueva", {"name": "Mala", "dia_cobro": "31", "datos_bizum": "x"})
        self.assertIn("No se ha guardado", r.text)
        r = post(self, f"/economia/cuotas/suscripcion/{nube.id}/participante", {"name": "Ana Web", "telefono": "+34 611 222 333",
                                                                      "importe": "3,33"})
        self.assertIn("Participante guardado: Ana Web", r.text)
        ana = nube.participante_ids
        self.assertEqual((ana.telefono, ana.importe), ("34611222333", 3.33))
        r = post(self, f"/economia/cuotas/suscripcion/{nube.id}/participante", {"name": "Sin prefijo", "telefono": "611",
                                                                      "importe": "1"})
        self.assertIn("No se ha guardado", r.text)
        post(self, f"/economia/cuotas/participante/{ana.id}", {"name": "Ana Web", "telefono": "34611222333", "importe": "4",
                                                      "activo": "1"})
        self.assertEqual(ana.importe, 4.0)
        self.assertIn("Sin cuotas este mes", self.url_open("/economia/cuotas").text)
        with simular(self.env) as enviados:
            r = post(self, f"/economia/cuotas/suscripcion/{nube.id}/generar")
        self.assertIn("Nube web: 1 cuotas nuevas", r.text)
        self.assertEqual(enviados["n8n"][0][0], "whatsapp-cuotas")
        self.assertIn("Ana Web", self.url_open("/economia/cuotas/envios").text)
        # Con historial no se borra (se desactiva)
        r = post(self, f"/economia/cuotas/participante/{ana.id}/borrar")
        self.assertIn("desactívalo", r.text)
        r = post(self, f"/economia/cuotas/suscripcion/{nube.id}", {"name": "Nube web", "dia_cobro": "28", "datos_bizum": "al 611"})
        self.assertFalse(nube.activa)

        # Mensajes: alta (con variables válidas), edición y borrado
        r = post(self, "/economia/cuotas/plantilla/nueva", {"name": "Web 1", "tipo": "recordatorio", "texto": "Hola {nombre}"})
        self.assertIn("Mensaje guardado: Web 1", r.text)
        r = post(self, "/economia/cuotas/plantilla/nueva", {"name": "Web 2", "tipo": "recordatorio", "texto": "Hola {nadie}"})
        self.assertIn("No se ha guardado", r.text)
        pl = self.env["cuota.plantilla"].search([("name", "=", "Web 1")])
        post(self, f"/economia/cuotas/plantilla/{pl.id}", {"name": "Web 1", "tipo": "primer_aviso", "texto": "Hey {nombre}"})
        self.assertEqual((pl.tipo, pl.texto, pl.activa), ("primer_aviso", "Hey {nombre}", False))
        post(self, f"/economia/cuotas/plantilla/{pl.id}/borrar")
        self.assertFalse(pl.exists())

    def test_ajustes_max_envios(self):
        """El máximo de WhatsApps al día se cambia en /ajustes-automatizacion, solo como administrador."""
        Users = self.env["res.users"].with_context(no_reset_password=True)
        Users.create({"name": "Cuotas admin", "login": "cu_admin", "password": "cu-admin-1234",
                      "group_ids": [(6, 0, [self.env.ref("base.group_system").id,
                                            self.env.ref("economia.group_user").id])]})
        self.authenticate("cu_admin", "cu-admin-1234")
        with simular(self.env):
            self.assertIn("Máximo de envíos al día", self.url_open("/ajustes-automatizacion").text)
        r = post(self, "/ajustes-automatizacion/cuotas", {"max_envios_dia": "9"})
        self.assertIn("máximo 9 WhatsApps", r.text)
        self.assertEqual(self.env["ir.config_parameter"].get_str("cuotas_compartidas.max_envios_dia"), "9")
        r = post(self, "/ajustes-automatizacion/cuotas", {"max_envios_dia": "0"})
        self.assertIn("No se ha guardado", r.text)
