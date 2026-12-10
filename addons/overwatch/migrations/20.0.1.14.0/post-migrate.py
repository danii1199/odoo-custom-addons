"""«En partida» con pesos (pedido del usuario, 2026-12-04):
- Los rasgos de cada mapa pasan de una lista (tabla ow_map_ow_trait_rel, que se queda sin usar) a `ow.map.trait` con
  peso: 3, 2 y 1 según su orden en services/partida.py (MAPAS); un rasgo puesto a mano que no esté allí, peso 2.
- Counters y rasgos de los héroes recientes (deducidos de sus habilidades) y el lado que faltaba a varios clásicos:
  `partida.completar` solo añade."""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo.addons.overwatch.services import partida
    env = api.Environment(cr, SUPERUSER_ID, {})
    cr.execute("SELECT to_regclass('ow_map_ow_trait_rel')")
    antes = {}
    if cr.fetchone()[0]:
        cr.execute("SELECT ow_map_id, ow_trait_id FROM ow_map_ow_trait_rel")
        for map_id, trait_id in cr.fetchall():
            antes.setdefault(map_id, []).append(trait_id)
    n = 0
    for m in env["ow.map"].with_context(active_test=False).browse(list(antes)).exists():
        if m.trait_line_ids:
            continue
        orden = partida.MAPAS.get(m.key, [])
        traits = env["ow.trait"].browse(antes[m.id])
        m.write({"trait_line_ids": [(0, 0, {
            "trait_id": t.id,
            "weight": partida.PESOS[min(orden.index(t.key), len(partida.PESOS) - 1)] if t.key in orden else 2,
        }) for t in traits]})
        n += 1
    partida.completar(env)
    _logger.info("Overwatch: En partida: rasgos con peso en %s mapas; counters completados", n)
