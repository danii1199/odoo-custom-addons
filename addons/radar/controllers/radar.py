"""Radar: una sola app con tres partes (Precios, Segunda mano y Conciertos), cada una con su controlador. Aquí lo
común: el grupo, las secciones (pestañas de la app que pinta conectores.web_pagina), /radar y las redirecciones de
las direcciones de cuando eran tres módulos (/precios, /segunda-mano, /conciertos: enlaces guardados en el móvil)."""
from odoo import http
from odoo.http import request

from odoo.addons.conectores.controllers.web import exigir, secciones_visibles, valores

from ..models.website import SECCIONES

GRUPO = "radar.group_user"


def valores_radar(seccion, **kw):
    """valores() de conectores con las secciones de la app y la actual."""
    return valores(secciones=SECCIONES, seccion=seccion, **kw)


class RadarWeb(http.Controller):

    @http.route("/radar", type="http", auth="public", methods=["GET"], website=True)
    def radar(self, **kw):
        exigir(GRUPO)
        return request.redirect(secciones_visibles(SECCIONES)[0][0])

    @http.route(["/precios", "/precios/<path:resto>", "/segunda-mano", "/segunda-mano/<path:resto>",
                 "/conciertos", "/conciertos/<path:resto>"], type="http", auth="public", methods=["GET"], website=True)
    def antiguas(self, resto=None, **kw):
        exigir(GRUPO)
        destino = "/radar" + request.httprequest.path
        if request.httprequest.query_string:
            destino += "?" + request.httprequest.query_string.decode()
        return request.redirect(destino, code=301)
