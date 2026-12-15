"""Mis recibos y suscripciones (Netflix, gimnasio, seguros…): lo que me cobran a mí, con su periodicidad.

- Coste al mes y al año de todos (para ver cuánto se va en fijos).
- Aviso por Telegram `aviso_dias` antes del cobro.
- Si llega del banco un cargo cuyo concepto contiene `patron` (y el importe se parece), se enlaza al recibo y la
  próxima fecha avanza sola. Si pasan unos días sin verlo, avanza igual (por si se paga por otro sitio)."""
import html
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from odoo.addons.conectores.controllers.web import euros

from .importar import normalizar

PERIODOS = [("1", "Mensual"), ("2", "Bimestral"), ("3", "Trimestral"), ("6", "Semestral"), ("12", "Anual")]
MARGEN_IMPORTE = 0.25   # un cargo cuenta si su importe no se aleja más de un 25 % (las subidas de precio)
DIAS_ANTES = 7          # se reconoce un cargo hasta una semana antes de la fecha prevista
DIAS_GRACIA = 5         # sin cargo visto, la fecha avanza sola a los 5 días


class Recibo(models.Model):
    _name = "economia.recibo"
    _description = "Recibo o suscripción propia"
    _order = "activo desc, proxima_fecha, name"

    name = fields.Char("Recibo", required=True)
    importe = fields.Float(required=True)
    periodo = fields.Selection(PERIODOS, "Cada", default="1", required=True)
    proxima_fecha = fields.Date("Próximo cobro", required=True, default=fields.Date.context_today)
    categoria_id = fields.Many2one("economia.categoria", domain=[("tipo", "=", "gasto")], ondelete="set null",
                                   default=lambda self: self.env.ref("economia.categoria_suscripciones",
                                                                     raise_if_not_found=False))
    cuenta_id = fields.Many2one("economia.cuenta", "Se cobra en", ondelete="set null")
    patron = fields.Char("Texto del cargo", help="Lo que pone el banco en el concepto (p. ej. «NETFLIX»): así se "
                                                 "reconoce el cargo y la fecha avanza sola")
    aviso_dias = fields.Integer("Avisar días antes", default=2)
    avisado_para = fields.Date(readonly=True)
    ultimo_cargo = fields.Date(readonly=True)
    activo = fields.Boolean(default=True)
    nota = fields.Char()
    mensual = fields.Float("Al mes", compute="_compute_costes")
    anual = fields.Float("Al año", compute="_compute_costes")
    movimiento_ids = fields.One2many("economia.movimiento", "recibo_id", "Cargos")

    @api.depends("importe", "periodo")
    def _compute_costes(self):
        for r in self:
            meses = int(r.periodo or 1)
            r.mensual = r.importe / meses
            r.anual = r.importe * 12 / meses

    def _siguiente(self, desde):
        """Primera fecha de cobro posterior a `desde`."""
        self.ensure_one()
        f = self.proxima_fecha
        while f <= desde:
            f += relativedelta(months=int(self.periodo))
        return f

    @api.model
    def _reconocer(self, movimientos):
        recibos = self.search([("activo", "=", True), ("patron", "!=", False)])
        if not recibos:
            return
        for m in movimientos.filtered(lambda m: m.importe < 0 and not m.recibo_id).sorted("fecha"):
            texto = normalizar(f"{m.concepto} {m.contraparte or ''}")
            for r in recibos:
                if normalizar(r.patron) not in texto or m.fecha < r.proxima_fecha - timedelta(days=DIAS_ANTES):
                    continue
                if r.importe and abs(abs(m.importe) - r.importe) > r.importe * MARGEN_IMPORTE:
                    continue
                vals = {"recibo_id": r.id}
                if not m.categoria_id and r.categoria_id:
                    vals["categoria_id"] = r.categoria_id.id
                m.write(vals)
                # Un cargo que llega unos días antes de lo previsto cuenta para esa fecha: la siguiente es la de después
                r.write({"ultimo_cargo": m.fecha, "proxima_fecha": r._siguiente(max(m.fecha, r.proxima_fecha))})
                break

    @api.model
    def _avisar(self, hoy):
        """Aviso de los cobros que se acercan y avance de los que ya pasaron sin cargo visto."""
        for r in self.search([("activo", "=", True), ("proxima_fecha", "<", hoy - timedelta(days=DIAS_GRACIA))]):
            r.proxima_fecha = r._siguiente(hoy - timedelta(days=DIAS_GRACIA))
        for r in self.search([("activo", "=", True), ("proxima_fecha", ">=", hoy)]):
            if r.avisado_para == r.proxima_fecha or (r.proxima_fecha - hoy).days > r.aviso_dias:
                continue
            dias = (r.proxima_fecha - hoy).days
            cuando = "hoy" if dias == 0 else "mañana" if dias == 1 else f"en {dias} días"
            texto = (f"🔁 <b>{html.escape(r.name)}</b>: te cobran {euros(r.importe)} {cuando}"
                     + (f" en {html.escape(r.cuenta_id.name)}" if r.cuenta_id else "") + ".")
            if self.env["conectores.telegram"].con_bot("economia").enviar(texto):
                r.avisado_para = r.proxima_fecha
