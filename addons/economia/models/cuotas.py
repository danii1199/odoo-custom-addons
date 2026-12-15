import html
import logging
import random
import re
from datetime import date

from babel.dates import format_date

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

_log = logging.getLogger(__name__)
TOPE_RECORDATORIOS = 7
PARAM_MAX_DIA = "cuotas_compartidas.max_envios_dia"


def nombre_mes(d):
    return format_date(d, "LLLL 'de' y", locale="es_ES")


class Suscripcion(models.Model):
    _name = "cuota.suscripcion"
    _description = "Suscripción compartida"
    _order = "activa desc, name"

    name = fields.Char("Servicio", required=True, help="Spotify Familiar, Google One…")
    importe_total = fields.Float("Precio mensual total")
    dia_cobro = fields.Integer("Día de cobro", default=5, required=True,
                               help="Ese día se generan las cuotas del mes y sale el primer WhatsApp")
    datos_bizum = fields.Char("Datos para el Bizum", required=True, help="p. ej. «al 600 000 000 (Dani)»")
    activa = fields.Boolean(default=True)
    participante_ids = fields.One2many("cuota.participante", "suscripcion_id", "Participantes")
    cuota_ids = fields.One2many("cuota.mensual", "suscripcion_id", "Cuotas")
    pendiente_total = fields.Float("Pendiente", compute="_compute_pendiente")
    notas = fields.Text()

    @api.depends("cuota_ids.estado", "cuota_ids.importe")
    def _compute_pendiente(self):
        for s in self:
            s.pendiente_total = sum(s.cuota_ids.filtered(lambda c: c.estado == "pendiente").mapped("importe"))

    @api.constrains("dia_cobro")
    def _check_dia(self):
        for s in self:
            if not 1 <= s.dia_cobro <= 28:
                raise ValidationError("El día de cobro tiene que estar entre el 1 y el 28")

    def action_generar_mes(self):
        """Genera ya las cuotas de este mes que falten y manda su primer aviso."""
        self.env["cuota.mensual"]._generar(fields.Date.context_today(self), self, forzar=True)
        return True


class Participante(models.Model):
    _name = "cuota.participante"
    _description = "Participante de una suscripción"
    _order = "suscripcion_id, name"

    suscripcion_id = fields.Many2one("cuota.suscripcion", required=True, ondelete="cascade")
    name = fields.Char("Nombre", required=True)
    telefono = fields.Char("Teléfono (WhatsApp)", required=True, help="Con prefijo: 34600000000")
    importe = fields.Float("Cuota mensual", required=True)
    activo = fields.Boolean(default=True)

    @api.constrains("telefono")
    def _check_telefono(self):
        for p in self:
            limpio = re.sub(r"\D", "", p.telefono or "")
            if len(limpio) < 11:
                raise ValidationError(f"{p.name}: el teléfono necesita el prefijo del país (34 + 9 cifras)")

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if v.get("telefono"):
                v["telefono"] = re.sub(r"\D", "", v["telefono"])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("telefono"):
            vals = {**vals, "telefono": re.sub(r"\D", "", vals["telefono"])}
        return super().write(vals)


class Plantilla(models.Model):
    """Varios textos que se eligen al azar (para que no se mande siempre el mismo mensaje). Variables:
    {nombre} {servicio} {importe} {mes} {bizum} {dias}."""
    _name = "cuota.plantilla"
    _description = "Plantilla de WhatsApp"
    _order = "tipo, id"

    name = fields.Char(required=True)
    tipo = fields.Selection([("primer_aviso", "Primer aviso"), ("recordatorio", "Recordatorio")], required=True)
    texto = fields.Text(required=True)
    activa = fields.Boolean(default=True)

    @api.constrains("texto")
    def _check_texto(self):
        for p in self:
            try:
                p.texto.format(nombre="", servicio="", importe="", mes="", bizum="", dias="")
            except (KeyError, IndexError, ValueError) as e:
                raise ValidationError(f"Variable desconocida en la plantilla «{p.name}»: {e}") from e


class Cuota(models.Model):
    _name = "cuota.mensual"
    _description = "Cuota mensual"
    _order = "mes desc, suscripcion_id, participante_id"

    name = fields.Char(compute="_compute_name", store=True)
    participante_id = fields.Many2one("cuota.participante", required=True, ondelete="cascade", index=True)
    suscripcion_id = fields.Many2one(related="participante_id.suscripcion_id", store=True)
    telefono = fields.Char(related="participante_id.telefono")
    mes = fields.Date(required=True, help="Primer día del mes")
    importe = fields.Float(required=True)
    estado = fields.Selection([("pendiente", "Pendiente"), ("pagado", "Pagado")], default="pendiente", required=True)
    fecha_pago = fields.Datetime(readonly=True)
    recordatorios = fields.Integer("Recordatorios seguidos", readonly=True)
    detenida = fields.Boolean("Recordatorios parados", readonly=True,
                              help=f"Tras {TOPE_RECORDATORIOS} recordatorios sin pagar se dejan de mandar WhatsApps")
    ultimo_envio = fields.Datetime(readonly=True)
    ultima_plantilla_id = fields.Many2one("cuota.plantilla", readonly=True)
    envio_ids = fields.One2many("cuota.envio", "cuota_id", "Envíos")

    _unica = models.Constraint("UNIQUE (participante_id, mes)", "Esa cuota ya existe")

    @api.depends("participante_id.name", "suscripcion_id.name", "mes")
    def _compute_name(self):
        for c in self:
            c.name = f"{c.suscripcion_id.name} · {c.participante_id.name} · {nombre_mes(c.mes) if c.mes else ''}"

    def action_marcar_pagado(self):
        self.filtered(lambda c: c.estado == "pendiente").write(
            {"estado": "pagado", "fecha_pago": fields.Datetime.now(), "detenida": False})
        return True

    def action_marcar_pendiente(self):
        """Deshace «pagado» (p. ej. si se marcó por error). Los recordatorios siguen donde estaban."""
        self.filtered(lambda c: c.estado == "pagado").write({"estado": "pendiente", "fecha_pago": False})
        return True

    def action_reanudar(self):
        """Vuelve a mandar recordatorios (pone el contador a cero)."""
        self.write({"detenida": False, "recordatorios": 0})
        return True

    # ── Mensajes ──
    def _texto(self, tipo, cuotas_persona):
        """Texto de una plantilla al azar (distinta de la última usada con esta cuota si se puede)."""
        plantillas = self.env["cuota.plantilla"].search([("tipo", "=", tipo), ("activa", "=", True)])
        if not plantillas:
            raise UserError(f"No hay plantillas activas de tipo {tipo}")
        ultima = cuotas_persona.mapped("ultima_plantilla_id")
        candidatas = plantillas - ultima or plantillas
        plantilla = random.choice(candidatas)
        p = cuotas_persona[0].participante_id
        meses = sorted(set(cuotas_persona.mapped("mes")))
        dias = (fields.Date.context_today(self) - min(meses)).days
        texto = plantilla.texto.format(
            nombre=p.name.split()[0], servicio=" y ".join(sorted(set(cuotas_persona.mapped("suscripcion_id.name")))),
            importe=f"{sum(cuotas_persona.mapped('importe')):.2f}".replace(".", ",") + " €",
            mes=" y ".join(nombre_mes(m) for m in meses), bizum=cuotas_persona[0].suscripcion_id.datos_bizum,
            dias=max(dias, 0))
        return plantilla, texto

    @api.model
    def _enviar(self, grupos, tipo):
        """`grupos`: lista de recordsets de cuotas de la misma persona. Un WhatsApp por persona. Respeta el tope
        diario (anti-bloqueo); lo que no cabe se queda para mañana."""
        if not grupos:
            return self.browse()
        maximo = int(self.env["ir.config_parameter"].sudo().get_str(PARAM_MAX_DIA, "15") or 15)
        hoy = fields.Date.context_today(self)
        ya_hoy = self.env["cuota.envio"].search_count([("fecha", ">=", fields.Datetime.to_datetime(hoy)),
                                                       ("resultado", "=", "enviado")])
        random.shuffle(grupos)
        grupos = grupos[:max(0, maximo - ya_hoy)]
        mensajes, preparados = [], []
        for cuotas in grupos:
            plantilla, texto = self._texto(tipo, cuotas)
            p = cuotas[0].participante_id
            mensajes.append({"telefono": p.telefono, "nombre": p.name, "texto": texto, "cuotas": cuotas.ids})
            preparados.append((cuotas, plantilla, texto))
        if not mensajes:
            return self.browse()
        ok = self.env["conectores.n8n"].webhook("whatsapp-cuotas", {
            "mensajes": mensajes, "pausa_min": 15, "pausa_max": 45, "tipo": tipo})
        enviadas = self.browse()
        for cuotas, plantilla, texto in preparados:
            for c in cuotas:
                self.env["cuota.envio"].sudo().create({"cuota_id": c.id, "tipo": tipo, "texto": texto,
                                                "resultado": "enviado" if ok else "error"})
            if ok:
                vals = {"ultimo_envio": fields.Datetime.now(), "ultima_plantilla_id": plantilla.id}
                for c in cuotas:
                    c.write({**vals, "recordatorios": c.recordatorios + (1 if tipo == "recordatorio" else 0)})
                enviadas |= cuotas
        if not ok:
            self.env["conectores.telegram"].con_bot("economia").enviar(
                f"⚠️ <b>Cuotas</b>: n8n no aceptó {len(mensajes)} WhatsApp ({tipo}). Revisa n8n y WAHA; "
                "se reintentará en la próxima pasada.")
        return enviadas

    @api.model
    def _generar(self, hoy, suscripciones=None, forzar=False):
        """Cuotas del mes de las suscripciones cuyo día de cobro ya llegó (si el servidor estuvo apagado el día 5,
        se ponen al día después). Devuelve las creadas y manda su primer aviso."""
        mes = hoy.replace(day=1)
        suscripciones = suscripciones or self.env["cuota.suscripcion"].search([("activa", "=", True)])
        nuevas = self.browse()
        for s in suscripciones:
            if hoy.day < s.dia_cobro and not forzar:
                continue
            for p in s.participante_ids.filtered("activo"):
                if not self.search_count([("participante_id", "=", p.id), ("mes", "=", mes)]):
                    nuevas |= self.create({"participante_id": p.id, "mes": mes, "importe": p.importe})
        grupos = list(self._agrupar(nuevas).values())
        self._enviar(grupos, "primer_aviso")
        return nuevas

    @api.model
    def _agrupar(self, cuotas):
        grupos = {}
        for c in cuotas:
            grupos.setdefault(c.telefono, self.browse())
            grupos[c.telefono] |= c
        return grupos

    @api.model
    def _recordar(self, hoy):
        """Recordatorio diario a quien siga pendiente (no el mismo día del primer aviso). Tras el 7.º seguido sin
        pagar, se paran los WhatsApps de esa cuota y se avisa por Telegram."""
        inicio_hoy = fields.Datetime.to_datetime(hoy)
        pendientes = self.search([("estado", "=", "pendiente"), ("detenida", "=", False),
                                  ("create_date", "<", inicio_hoy),
                                  "|", ("ultimo_envio", "=", False), ("ultimo_envio", "<", inicio_hoy)])
        pendientes = pendientes.filtered(lambda c: hoy.day > c.suscripcion_id.dia_cobro or c.mes < hoy.replace(day=1))
        if not pendientes:
            return self.browse()
        enviadas = self._enviar(list(self._agrupar(pendientes).values()), "recordatorio")
        topadas = enviadas.filtered(lambda c: c.recordatorios >= TOPE_RECORDATORIOS)
        if topadas:
            topadas.write({"detenida": True})
            lineas = "\n".join(f"• {html.escape(c.participante_id.name)}: {html.escape(c.suscripcion_id.name)} "
                               f"({nombre_mes(c.mes)}, {c.importe:.2f} €)" for c in topadas)
            self.env["conectores.telegram"].con_bot("economia").enviar(
                f"🛑 <b>Cuotas: {TOPE_RECORDATORIOS} recordatorios sin pagar</b>. Paro los WhatsApps de:\n{lineas}\n"
                "Habla con ellos tú; «Reanudar» en Odoo vuelve a empezar.",
                [[(f"✅ {c.participante_id.name} pagó", f"cu:p:{c.id}")] for c in topadas[:10]])
        return enviadas

    @api.model
    def _cron_diario(self):
        hoy = fields.Date.context_today(self)
        self._generar(hoy)
        self._recordar(hoy)
        pendientes = self.search([("estado", "=", "pendiente")])
        if pendientes:
            lineas = "\n".join(f"• {html.escape(c.participante_id.name)} · {html.escape(c.suscripcion_id.name)} · "
                               f"{c.importe:.2f} € · {c.recordatorios} recordatorios" + (" · 🛑 parado" if c.detenida else "")
                               for c in pendientes[:30])
            self.env["conectores.telegram"].con_bot("economia").enviar(
                f"💸 <b>Cuotas pendientes ({len(pendientes)})</b>\n{lineas}", [
                    [(f"✅ {c.participante_id.name} ({c.suscripcion_id.name})", f"cu:p:{c.id}")]
                    for c in pendientes[:10]], silencioso=True)


class Envio(models.Model):
    _name = "cuota.envio"
    _description = "WhatsApp enviado"
    _order = "fecha desc, id desc"

    cuota_id = fields.Many2one("cuota.mensual", required=True, ondelete="cascade", index=True)
    fecha = fields.Datetime(default=fields.Datetime.now, required=True)
    tipo = fields.Selection([("primer_aviso", "Primer aviso"), ("recordatorio", "Recordatorio")], required=True)
    texto = fields.Text()
    resultado = fields.Selection([("enviado", "Entregado a n8n"), ("error", "Error")], required=True)
