from odoo import api, fields, models


class Vehiculo(models.Model):
    _name = "coche.vehiculo"
    _description = "Vehículo"

    name = fields.Char("Nombre", required=True)
    marca = fields.Char()
    modelo = fields.Char()
    anio = fields.Integer("Año")
    matricula = fields.Char("Matrícula")
    fecha_matriculacion = fields.Date("Matriculación", help="La primera ITV es a los 4 años")
    combustible = fields.Selection([("hibrido", "Híbrido (gasolina)"), ("gasolina", "Gasolina"), ("diesel", "Diésel"),
                                    ("electrico", "Eléctrico")], default="hibrido")
    km_manual = fields.Integer("Km (a mano)", help="Si lo actualizas a mano; los repostajes y mantenimientos también cuentan")
    km_actuales = fields.Integer("Km actuales", compute="_compute_km", store=True)
    active = fields.Boolean(default=True)
    repostaje_ids = fields.One2many("coche.repostaje", "vehiculo_id", "Repostajes")
    mantenimiento_ids = fields.One2many("coche.mantenimiento", "vehiculo_id", "Mantenimientos")
    consumo_medio = fields.Float("Consumo medio (L/100 km)", compute="_compute_estadisticas", digits=(5, 2))
    coste_km_medio = fields.Float("Coste por km (€)", compute="_compute_estadisticas", digits=(6, 3))
    gasto_combustible = fields.Float("Gasto en combustible", compute="_compute_estadisticas")
    gasto_mantenimiento = fields.Float("Gasto en mantenimiento", compute="_compute_estadisticas")
    repostaje_count = fields.Integer(compute="_compute_estadisticas")
    vencimientos = fields.Html(compute="_compute_vencimientos", sanitize=False)

    @api.depends("km_manual", "repostaje_ids.km", "mantenimiento_ids.km")
    def _compute_km(self):
        for v in self:
            v.km_actuales = max([v.km_manual or 0] + v.repostaje_ids.mapped("km") + v.mantenimiento_ids.mapped("km"))

    @api.depends("repostaje_ids.consumo", "repostaje_ids.importe", "mantenimiento_ids.importe")
    def _compute_estadisticas(self):
        for v in self:
            tramos = v.repostaje_ids.filtered(lambda r: r.km_recorridos > 0)
            km = sum(tramos.mapped("km_recorridos"))
            v.consumo_medio = sum(tramos.mapped("litros_tramo")) / km * 100 if km else 0.0
            v.coste_km_medio = sum(tramos.mapped("importe_tramo")) / km if km else 0.0
            v.gasto_combustible = sum(v.repostaje_ids.mapped("importe"))
            v.gasto_mantenimiento = sum(v.mantenimiento_ids.mapped("importe"))
            v.repostaje_count = len(v.repostaje_ids)

    def _compute_vencimientos(self):
        for v in self:
            filas = []
            for m in v.mantenimiento_ids.filtered("vigente").sorted(lambda m: m.dias_restantes if m.proxima_fecha else 99999):
                color = {"vencido": "danger", "proximo": "warning"}.get(m.estado_aviso, "success")
                filas.append(f'<li><span class="badge text-bg-{color}">{m.tipo_id.name}</span> {m.resumen_proximo}</li>')
            v.vencimientos = "<ul class='list-unstyled'>" + "".join(filas) + "</ul>" if filas else "<p class='text-muted'>Sin mantenimientos registrados</p>"

    def action_repostar(self):
        return {"type": "ir.actions.act_window", "res_model": "coche.repostaje", "view_mode": "form", "target": "new",
                "context": {"default_vehiculo_id": self.id}}
