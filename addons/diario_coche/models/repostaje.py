from odoo import api, fields, models
from odoo.exceptions import ValidationError


def completar(vals):
    """Con dos de litros / importe / precio por litro se calcula el tercero."""
    litros, importe, precio = vals.get("litros"), vals.get("importe"), vals.get("precio_litro")
    if litros and importe and not precio:
        vals["precio_litro"] = round(importe / litros, 3)
    elif litros and precio and not importe:
        vals["importe"] = round(litros * precio, 2)
    elif importe and precio and not litros:
        vals["litros"] = round(importe / precio, 2)
    return vals


class Repostaje(models.Model):
    """Consumo real «de lleno a lleno»: al llenar el depósito, los litros echados desde el lleno anterior (este
    incluido) entre los km recorridos desde entonces. Los repostajes parciales suman litros al siguiente lleno."""
    _name = "coche.repostaje"
    _description = "Repostaje"
    _order = "km desc"

    vehiculo_id = fields.Many2one("coche.vehiculo", required=True, ondelete="cascade", index=True,
                                  default=lambda self: self.env["coche.vehiculo"].search([], limit=1))
    fecha = fields.Date(required=True, default=fields.Date.context_today)
    km = fields.Integer("Km del cuentakilómetros", required=True)
    litros = fields.Float(digits=(6, 2))
    importe = fields.Float("Importe total")
    precio_litro = fields.Float("Precio/litro", digits=(5, 3), aggregator="avg")
    lleno = fields.Boolean("Depósito lleno", default=True, help="Sin lleno no se puede calcular el consumo de ese tramo")
    gasolinera = fields.Char()
    km_recorridos = fields.Integer("Km del tramo", readonly=True)
    litros_tramo = fields.Float(readonly=True, digits=(6, 2))
    importe_tramo = fields.Float(readonly=True)
    consumo = fields.Float("L/100 km", readonly=True, digits=(5, 2), aggregator="avg")
    coste_km = fields.Float("€/km", readonly=True, digits=(6, 3), aggregator="avg")

    @api.onchange("litros", "importe", "precio_litro")
    def _onchange_completar(self):
        vals = completar({"litros": self.litros, "importe": self.importe, "precio_litro": self.precio_litro})
        for k, v in vals.items():
            if v and not self[k]:
                self[k] = v

    @api.constrains("litros", "importe", "km")
    def _check(self):
        for r in self:
            if r.litros <= 0 or r.importe <= 0 or r.km <= 0:
                raise ValidationError("Km, litros e importe tienen que ser mayores que cero "
                                      "(con dos de litros / importe / precio basta)")

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create([completar(dict(v)) for v in vals_list])
        recs.vehiculo_id._recalcular_consumos()
        return recs

    def write(self, vals):
        res = super().write(vals)
        if {"litros", "importe", "precio_litro"} & set(vals):
            for r in self:
                if "precio_litro" not in vals and r.litros:
                    super(Repostaje, r).write({"precio_litro": round(r.importe / r.litros, 3)})
                elif "importe" not in vals and r.precio_litro:
                    super(Repostaje, r).write({"importe": round(r.litros * r.precio_litro, 2)})
        if {"km", "litros", "importe", "lleno", "vehiculo_id", "precio_litro"} & set(vals):
            self.vehiculo_id._recalcular_consumos()
        return res

    def unlink(self):
        vehiculos = self.vehiculo_id
        res = super().unlink()
        vehiculos._recalcular_consumos()
        return res


class VehiculoConsumo(models.Model):
    _inherit = "coche.vehiculo"

    def _recalcular_consumos(self):
        for v in self:
            litros = importe = 0.0
            anterior_lleno = None
            for r in v.repostaje_ids.sorted("km"):
                litros += r.litros
                importe += r.importe
                vals = {"km_recorridos": 0, "litros_tramo": 0.0, "importe_tramo": 0.0, "consumo": 0.0, "coste_km": 0.0}
                if r.lleno:
                    if anterior_lleno is not None and r.km > anterior_lleno.km:
                        km = r.km - anterior_lleno.km
                        vals = {"km_recorridos": km, "litros_tramo": litros, "importe_tramo": importe,
                                "consumo": round(litros / km * 100, 2), "coste_km": round(importe / km, 3)}
                    anterior_lleno = r
                    litros = importe = 0.0
                cambios = {k: x for k, x in vals.items() if r[k] != x}
                if cambios:
                    super(Repostaje, r).write(cambios)
