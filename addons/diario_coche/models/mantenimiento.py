import html
import logging
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

_log = logging.getLogger(__name__)
AVISO_DIAS = 30
AVISO_KM = 1000


class TipoMantenimiento(models.Model):
    _name = "coche.mantenimiento.tipo"
    _description = "Tipo de mantenimiento"
    _order = "sequence, name"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    intervalo_km = fields.Integer("Cada (km)", help="0 = solo por fecha (seguro, ITV)")
    intervalo_meses = fields.Integer("Cada (meses)", help="0 = solo por kilómetros")
    icono = fields.Char(default="🔧")


class Mantenimiento(models.Model):
    """Historial: cada cambio, revisión, seguro o ITV hecho. El último de cada tipo («vigente») marca el próximo
    vencimiento (fecha y/o km), que se calcula con el intervalo del tipo y se puede corregir a mano."""
    _name = "coche.mantenimiento"
    _description = "Mantenimiento del coche"
    _order = "fecha desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    vehiculo_id = fields.Many2one("coche.vehiculo", required=True, ondelete="cascade", index=True,
                                  default=lambda self: self.env["coche.vehiculo"].search([], limit=1))
    tipo_id = fields.Many2one("coche.mantenimiento.tipo", "Tipo", required=True)
    fecha = fields.Date("Hecho el", required=True, default=fields.Date.context_today)
    km = fields.Integer("Km")
    importe = fields.Float()
    taller = fields.Char("Taller / compañía")
    notas = fields.Text()
    adjunto = fields.Binary("Factura o póliza", attachment=True)
    adjunto_nombre = fields.Char()
    proxima_fecha = fields.Date("Próxima (fecha)", compute="_compute_proximo", store=True, readonly=False)
    proximo_km = fields.Integer("Próxima (km)", compute="_compute_proximo", store=True, readonly=False)
    vigente = fields.Boolean(compute="_compute_vigente", store=True, help="El último registro de su tipo")
    dias_restantes = fields.Integer(compute="_compute_restante")
    km_restantes = fields.Integer(compute="_compute_restante")
    estado_aviso = fields.Selection([("ok", "Al día"), ("proximo", "Próximo"), ("vencido", "Vencido")],
                                    compute="_compute_restante")
    resumen_proximo = fields.Char(compute="_compute_restante")
    aviso_proximo = fields.Boolean("Aviso de próximo enviado", readonly=True)
    aviso_vencido = fields.Boolean("Aviso de vencido enviado", readonly=True)

    @api.depends("tipo_id", "fecha")
    def _compute_name(self):
        for m in self:
            m.name = f"{m.tipo_id.name or ''} · {m.fecha or ''}"

    @api.depends("tipo_id", "tipo_id.intervalo_km", "tipo_id.intervalo_meses", "fecha", "km")
    def _compute_proximo(self):
        for m in self:
            t = m.tipo_id
            m.proxima_fecha = m.fecha + relativedelta(months=t.intervalo_meses) if m.fecha and t.intervalo_meses else False
            m.proximo_km = m.km + t.intervalo_km if m.km and t.intervalo_km else 0

    @api.depends("vehiculo_id", "tipo_id", "fecha", "vehiculo_id.mantenimiento_ids",
                 "vehiculo_id.mantenimiento_ids.fecha", "vehiculo_id.mantenimiento_ids.tipo_id")
    def _compute_vigente(self):
        for m in self:
            ultimo = self.search([("vehiculo_id", "=", m.vehiculo_id.id), ("tipo_id", "=", m.tipo_id.id)],
                                 order="fecha desc, id desc", limit=1) if m.id else m
            m.vigente = ultimo == m

    @api.depends("proxima_fecha", "proximo_km", "vehiculo_id.km_actuales")
    def _compute_restante(self):
        hoy = fields.Date.context_today(self)
        for m in self:
            m.dias_restantes = (m.proxima_fecha - hoy).days if m.proxima_fecha else 0
            m.km_restantes = m.proximo_km - m.vehiculo_id.km_actuales if m.proximo_km else 0
            vencido = (m.proxima_fecha and m.dias_restantes <= 0) or (m.proximo_km and m.km_restantes <= 0)
            proximo = (m.proxima_fecha and m.dias_restantes <= AVISO_DIAS) or (m.proximo_km and m.km_restantes <= AVISO_KM)
            m.estado_aviso = "vencido" if vencido else "proximo" if proximo else "ok"
            partes = []
            if m.proxima_fecha:
                partes.append(f"{m.proxima_fecha.strftime('%d/%m/%Y')} ({m.dias_restantes} días)")
            if m.proximo_km:
                partes.append(f"{m.proximo_km:,} km (faltan {m.km_restantes:,})".replace(",", "."))
            m.resumen_proximo = " o ".join(partes) or "sin próxima fecha ni km"

    def write(self, vals):
        """Cambiar fecha, km, tipo o próximos rearma los avisos (solo si de verdad cambian: la web reenvía todo)."""
        claves = {"proxima_fecha", "proximo_km", "fecha", "km", "tipo_id"} & set(vals)
        if claves:
            antes = {m.id: {k: m[k] for k in claves | {"proxima_fecha", "proximo_km"}} for m in self}
        res = super().write(vals)
        if claves:
            cambiados = self.filtered(lambda m: any(m[k] != v for k, v in antes[m.id].items()))
            if cambiados:
                super(Mantenimiento, cambiados).write({"aviso_proximo": False, "aviso_vencido": False})
        return res

    def _aviso(self, vencido):
        m = self
        icono = "🔴" if vencido else "⚠️"
        estado = "vencido" if vencido else "se acerca"
        texto = (f"{icono} <b>{html.escape(m.vehiculo_id.name)}: {html.escape(m.tipo_id.name)} {estado}</b>\n"
                 f"Próximo: {html.escape(m.resumen_proximo)}\n"
                 f"Último: {m.fecha.strftime('%d/%m/%Y')}" + (f" a {m.km:,} km".replace(",", ".") if m.km else "")
                 + (f" · {html.escape(m.taller)}" if m.taller else ""))
        botones = [[("✅ Hecho hoy", f"co:hecho:{m.id}"), ("⏰ +7 días", f"co:pospon:{m.id}")]]
        return self.env["conectores.telegram"].con_bot("coche").enviar(texto, botones)

    @api.model
    def _cron_avisos(self):
        for m in self.search([("vigente", "=", True), ("vehiculo_id.active", "=", True)]):
            if m.estado_aviso == "vencido" and not m.aviso_vencido:
                if m._aviso(True):
                    super(Mantenimiento, m).write({"aviso_vencido": True, "aviso_proximo": True})
            elif m.estado_aviso == "proximo" and not m.aviso_proximo:
                if m._aviso(False):
                    super(Mantenimiento, m).write({"aviso_proximo": True})

    def hecho_hoy(self):
        """Registra el mantenimiento hecho hoy con los km actuales (botón de Telegram)."""
        self.ensure_one()
        return self.create({"vehiculo_id": self.vehiculo_id.id, "tipo_id": self.tipo_id.id,
                            "fecha": fields.Date.context_today(self), "km": self.vehiculo_id.km_actuales,
                            "taller": self.taller})

    def posponer(self, dias=7):
        self.ensure_one()
        if self.proxima_fecha:
            self.proxima_fecha = max(self.proxima_fecha, fields.Date.context_today(self)) + timedelta(days=dias)
        if self.proximo_km:
            self.proximo_km = max(self.proximo_km, self.vehiculo_id.km_actuales) + 300
