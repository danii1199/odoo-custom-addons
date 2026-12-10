"""Mapas y rasgos para «En partida» (/overwatch/partida).

- `ow.map`: mapas de la cola normal (escolta, híbrido, control, avance y punto crítico), de OverFast API
  (services/mapas.py). `key` es su clave en OverFast («kings-row»). La captura se enlaza, no se descarga.
- `ow.trait`: rasgos de un mapa («líneas de visión largas», «pasillos y cuellos de botella»…). Un héroe es bueno en un
  mapa si comparte algún rasgo con él; cada rasgo pesa en el mapa de 1 a 3 (`ow.map.trait`) y la suma de los que
  comparte ordena la lista. Así se edita poco (un rasgo por mapa y
  por héroe) en vez de una lista de héroes por cada mapa.
Los datos de partida (rasgos y counters) los siembra services/partida.py una sola vez por mapa o héroe
(`partida_seeded`): lo que se cambie a mano en el backend no se pisa."""
from odoo import api, fields, models

MODES = [("escort", "Escolta"), ("hybrid", "Híbrido"), ("control", "Control"), ("push", "Avance"),
         ("flashpoint", "Punto crítico")]


class OwTrait(models.Model):
    _name = "ow.trait"
    _description = "Rasgo de mapa (Overwatch)"
    _order = "sequence, id"

    key = fields.Char("Clave", required=True, index=True)
    name = fields.Char("Nombre", required=True)
    short = fields.Char("Nombre corto", help="Para las etiquetas de las tarjetas de «En partida».")
    description = fields.Text("Qué significa")
    sequence = fields.Integer(default=10)

    _uniq_key = models.Constraint("UNIQUE (key)", "Ya hay un rasgo con esa clave.")


class OwMap(models.Model):
    _name = "ow.map"
    _description = "Mapa de Overwatch"
    _order = "mode_order, name"

    key = fields.Char("Clave", required=True, index=True, help="Clave en OverFast API (p. ej. «kings-row»).")
    name = fields.Char("Nombre", required=True)
    active = fields.Boolean(default=True)
    mode = fields.Selection(MODES, "Modo", required=True)
    mode_order = fields.Integer(compute="_compute_mode_order", store=True)
    location = fields.Char("Ubicación")
    screenshot_url = fields.Char("URL de la captura")
    trait_line_ids = fields.One2many("ow.map.trait", "map_id", "Rasgos y su peso",
                                     help="Los héroes con alguno de estos rasgos salen como recomendados en este mapa; "
                                          "su puntuación es la suma de los pesos de los rasgos que comparten.")
    trait_ids = fields.Many2many("ow.trait", string="Rasgos", compute="_compute_traits", search="_search_traits")
    traits_text = fields.Char("Rasgos (peso)", compute="_compute_traits")
    partida_seeded = fields.Boolean("Rasgos sembrados", help="Ya recibió los rasgos de partida.py: no se vuelven a poner.")

    _uniq_key = models.Constraint("UNIQUE (key)", "Ya hay un mapa con esa clave.")

    @api.depends("trait_line_ids.trait_id", "trait_line_ids.weight")
    def _compute_traits(self):
        for m in self:
            lineas = m.trait_line_ids.sorted(lambda l: (-l.weight, l.trait_id.sequence))
            m.trait_ids = lineas.trait_id
            m.traits_text = " · ".join(f"{l.trait_id.name} {l.weight}" for l in lineas) or False

    def _search_traits(self, operator, value):
        return [("trait_line_ids.trait_id", operator, value)]

    @api.depends("mode")
    def _compute_mode_order(self):
        orden = {k: i for i, (k, _n) in enumerate(MODES)}
        for m in self:
            m.mode_order = orden.get(m.mode, 9)


WEIGHTS = [(3, "3 · Clave"), (2, "2 · Importante"), (1, "1 · Secundario")]


class OwMapTrait(models.Model):
    """Rasgo de un mapa con su peso (3 = lo que más define el mapa). Desempata a los héroes recomendados."""
    _name = "ow.map.trait"
    _description = "Rasgo de un mapa con su peso"
    _order = "map_id, weight desc, id"

    map_id = fields.Many2one("ow.map", "Mapa", required=True, ondelete="cascade", index=True)
    trait_id = fields.Many2one("ow.trait", "Rasgo", required=True, ondelete="cascade")
    weight = fields.Integer("Peso", default=2, required=True, help="3 = clave en el mapa, 2 = importante, 1 = secundario.")

    _uniq = models.Constraint("UNIQUE (map_id, trait_id)", "Ese rasgo ya está en el mapa.")
    _weight = models.Constraint("CHECK (weight BETWEEN 1 AND 3)", "El peso va de 1 a 3.")
