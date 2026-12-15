import html
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.conectores.models.conectores import deshacer, guardar

_log = logging.getLogger(__name__)
DIAS_REFERENCIA = 30


def analizar(precio, previos):
    """¿Bajada real? `previos`: precios de los 30 días anteriores (sin hoy). Devuelve (real, texto).
    Real = por debajo del mínimo de esos días. Si antes hubo una subida fuerte, se dice para no engañarse."""
    if not precio:
        return False, ""
    if not previos:
        return False, "Sin histórico todavía: hacen falta unos días para saber si la bajada es real"
    minimo, maximo = min(previos), max(previos)
    subida = maximo > minimo * 1.10
    if precio < minimo:
        return True, f"✅ Mínimo real de {DIAS_REFERENCIA} días (antes, mínimo {minimo:.2f} €)"
    if precio == minimo:
        return False, f"🟰 Igual que el mínimo de {DIAS_REFERENCIA} días ({minimo:.2f} €)"
    texto = f"⚠️ No es un mínimo: en {DIAS_REFERENCIA} días estuvo a {minimo:.2f} €"
    if subida:
        texto += f" y subió hasta {maximo:.2f} € antes de «bajar»"
    return False, texto


class Producto(models.Model):
    _name = "precio.producto"
    _description = "Producto vigilado"
    _order = "activo desc, name"

    name = fields.Char("Producto", help="Si lo dejas vacío, se usa el título de la página")
    url = fields.Char("URL del producto", required=True)
    tienda = fields.Char(readonly=True)
    precio_objetivo = fields.Float("Precio objetivo", required=True)
    precio_actual = fields.Float(readonly=True)
    disponible = fields.Boolean(readonly=True)
    activo = fields.Boolean(default=True)
    frecuencia = fields.Selection([("1", "Cada hora"), ("3", "Cada 3 horas"), ("6", "Cada 6 horas"),
                                   ("12", "Cada 12 horas"), ("24", "Una vez al día")], default="3", required=True)
    ultima_revision = fields.Datetime(readonly=True)
    proxima_revision = fields.Datetime(readonly=True, default=fields.Datetime.now)
    ultimo_error = fields.Char(readonly=True)
    avisado = fields.Boolean("Aviso de objetivo enviado", readonly=True,
                             help="Se vuelve a avisar cuando el precio suba por encima del objetivo y vuelva a bajar")
    historico_ids = fields.One2many("precio.historico", "producto_id", "Histórico")
    precio_minimo = fields.Float("Mínimo histórico", compute="_compute_analisis")
    precio_maximo = fields.Float("Máximo histórico", compute="_compute_analisis")
    minimo_30d = fields.Float("Mínimo 30 días previos", compute="_compute_analisis")
    bajada_real = fields.Boolean(compute="_compute_analisis")
    analisis = fields.Char(compute="_compute_analisis")
    en_objetivo = fields.Boolean(compute="_compute_analisis")

    _url_unica = models.Constraint("UNIQUE (url)", "Ese producto ya está vigilado")

    def _previos(self):
        hoy = fields.Date.context_today(self)
        return self.historico_ids.filtered(
            lambda h: hoy - timedelta(days=DIAS_REFERENCIA) <= h.fecha < hoy).mapped("precio_min")

    @api.depends("precio_actual", "historico_ids.precio_min", "historico_ids.precio_max", "precio_objetivo")
    def _compute_analisis(self):
        for p in self:
            precios = p.historico_ids.mapped("precio_min")
            p.precio_minimo = min(precios) if precios else 0.0
            p.precio_maximo = max(p.historico_ids.mapped("precio_max")) if precios else 0.0
            previos = p._previos()
            p.minimo_30d = min(previos) if previos else 0.0
            p.bajada_real, p.analisis = analizar(p.precio_actual, previos)
            p.en_objetivo = bool(p.precio_actual) and p.precio_actual <= p.precio_objetivo

    def revisar(self):
        Historico = self.env["precio.historico"]
        for p in self:
            ahora = fields.Datetime.now()
            vals = {"ultima_revision": ahora, "proxima_revision": ahora + timedelta(hours=int(p.frecuencia))}
            try:
                r = self.env["conectores.worker"].llamar("/precio", {"url": p.url})
            except UserError as e:
                p.write({**vals, "ultimo_error": str(e)[:250]})
                continue
            if not r.get("precio"):
                p.write({**vals, "ultimo_error": "No se encontró el precio en la página", "disponible": False})
                continue
            precio = round(float(r["precio"]), 2)
            vals.update({"precio_actual": precio, "disponible": bool(r.get("disponible")), "ultimo_error": False,
                         "tienda": r.get("tienda")})
            if not p.name:
                vals["name"] = (r.get("titulo") or p.url)[:200]
            p.write(vals)
            Historico._apuntar(p, precio)
            if precio <= p.precio_objetivo and not p.avisado:
                p._avisar_objetivo()
            elif precio > p.precio_objetivo and p.avisado:
                p.avisado = False   # se rearma para la próxima bajada

    def _avisar_objetivo(self):
        self.ensure_one()
        self.invalidate_recordset(["minimo_30d", "analisis", "bajada_real"])
        texto = (f"💸 <b>{html.escape(self.name or self.url)}</b>\n"
                 f"Ahora <b>{self.precio_actual:.2f} €</b> (objetivo {self.precio_objetivo:.2f} €) en {html.escape(self.tienda or '')}"
                 + ("" if self.disponible else " · ⚠️ puede que no esté disponible")
                 + (f"\n{html.escape(self.analisis)}" if self.analisis else ""))
        if self.env["conectores.telegram"].con_bot("radar").enviar(texto, [[("Abrir en la tienda", self.url)]]):
            self.avisado = True
        self.env["conectores.n8n"].evento("precio_objetivo", {
            "producto": self.name, "url": self.url, "precio": self.precio_actual, "objetivo": self.precio_objetivo,
            "bajada_real": self.bajada_real, "analisis": self.analisis})

    def action_revisar(self):
        self.revisar()
        return True

    @api.model
    def bajadas_hoy(self):
        """Productos activos cuyo precio de hoy es más bajo que el último día anterior con histórico (web y portada).
        Devuelve {producto: precio anterior}."""
        hoy = fields.Date.context_today(self)
        Historico = self.env["precio.historico"]
        bajadas = {}
        for h in Historico.search([("fecha", "=", hoy), ("producto_id.activo", "=", True)]):
            antes = Historico.search([("producto_id", "=", h.producto_id.id), ("fecha", "<", hoy)], limit=1)
            if antes and h.precio < antes.precio:
                bajadas[h.producto_id] = antes.precio
        return bajadas

    @api.model
    def _cron_revisar(self):
        for p in self.search([("activo", "=", True), ("proxima_revision", "<=", fields.Datetime.now())]):
            try:
                p.revisar()
                guardar(self.env)
            except Exception:  # noqa: BLE001
                _log.exception("Error revisando el precio de %s", p.url)
                deshacer(self.env)


class Historico(models.Model):
    """Un registro por producto y día: último precio visto, y mínimo y máximo del día."""
    _name = "precio.historico"
    _description = "Histórico diario de precios"
    _order = "fecha desc"

    producto_id = fields.Many2one("precio.producto", required=True, ondelete="cascade", index=True)
    fecha = fields.Date(required=True)
    precio = fields.Float("Último precio del día", aggregator="avg")
    precio_min = fields.Float("Mínimo del día", aggregator="min")
    precio_max = fields.Float("Máximo del día", aggregator="max")

    _unico = models.Constraint("UNIQUE (producto_id, fecha)", "Ya hay histórico de ese día")

    @api.model
    def _apuntar(self, producto, precio):
        hoy = fields.Date.context_today(self)
        h = self.search([("producto_id", "=", producto.id), ("fecha", "=", hoy)], limit=1)
        if h:
            h.write({"precio": precio, "precio_min": min(h.precio_min, precio), "precio_max": max(h.precio_max, precio)})
        else:
            h = self.create({"producto_id": producto.id, "fecha": hoy, "precio": precio, "precio_min": precio,
                             "precio_max": precio})
        return h
