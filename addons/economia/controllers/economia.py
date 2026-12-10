"""Economía: una sola app (apartado Personal) con varias partes, cada una con su controlador. Aquí lo común: el grupo,
las secciones (pestañas de la app que pinta conectores.web_pagina), el selector de banco («Todos · un banco ·
otro…»: cada banco por separado o la suma), el Resumen, /economia, las redirecciones de /cuotas (cuando era el
módulo Cuotas compartidas) y el bloque de Enable Banking en /ajustes-automatizacion."""
from datetime import timedelta
from urllib.parse import urlencode

from dateutil.relativedelta import relativedelta

from odoo import fields, http
from odoo.http import request

from odoo.addons.conectores.controllers.ajustes import URL as URL_AJUSTES, exigir_ajustes
from odoo.addons.conectores.controllers.web import exigir, grafico, secciones_visibles, valores, volver

from ..models.cuotas import nombre_mes
from ..models.movimientos import mes_de
from ..models.website import SECCIONES

GRUPO = "economia.group_user"
ACENTO = "#2bb673"
DIAS_EVOLUCION = 120


def valores_economia(seccion, **kw):
    """valores() de conectores con las secciones de la app, la actual y lo común de Economía."""
    return valores(**{"secciones": SECCIONES, "seccion": seccion, "acento": ACENTO, "nombre_mes": nombre_mes, **kw})


def url_con(base, **params):
    params = {k: v for k, v in params.items() if v not in (None, False, "")}
    return base + ("?" + urlencode(params) if params else "")


def leer_banco(env, texto):
    """Banco del selector (?banco=…) si existe; None = todos."""
    return texto if texto and texto in env["economia.cuenta"].bancos() else None


def pestanas_banco(env, base, banco, **extra):
    """Selector «Todos · un banco · otro…» como pestañas: (pestañas, actual)."""
    pestanas = [(url_con(base, **extra), "Todos")]
    pestanas += [(url_con(base, banco=b, **extra), b) for b in env["economia.cuenta"].bancos()]
    return pestanas, url_con(base, banco=banco, **extra)


def destino_seguro(texto, defecto):
    texto = texto or ""
    return texto if texto.startswith("/economia/") and "//" not in texto else defecto


def evolucion(cuentas, hoy, dias=DIAS_EVOLUCION):
    """[(fecha, suma de saldos)] de los últimos `dias`: cada cuenta cuenta con su último saldo conocido ese día."""
    desde = hoy - timedelta(days=dias)
    Saldo = cuentas.env["economia.saldo"]
    ultimo = {}
    for c in cuentas:
        previo = Saldo.search([("cuenta_id", "=", c.id), ("fecha", "<", desde)], limit=1)
        if previo:
            ultimo[c.id] = previo.saldo
    por_dia = {}
    for s in Saldo.search([("cuenta_id", "in", cuentas.ids), ("fecha", ">=", desde)], order="fecha asc"):
        por_dia.setdefault(s.fecha, {})[s.cuenta_id.id] = s.saldo
    puntos = []
    for fecha in sorted(por_dia):
        ultimo.update(por_dia[fecha])
        puntos.append((fecha, round(sum(ultimo.values()), 2)))
    return puntos


class EconomiaWeb(http.Controller):

    @http.route("/economia", type="http", auth="public", methods=["GET"], website=True)
    def economia(self, **kw):
        exigir(GRUPO)
        return request.redirect(secciones_visibles(SECCIONES)[0][0])

    @http.route(["/cuotas", "/cuotas/<path:resto>"], type="http", auth="public", methods=["GET"], website=True)
    def antiguas(self, resto=None, **kw):
        exigir(GRUPO)
        destino = "/economia" + request.httprequest.path
        if request.httprequest.query_string:
            destino += "?" + request.httprequest.query_string.decode()
        return request.redirect(destino, code=301)

    @http.route("/economia/resumen", type="http", auth="public", methods=["GET"], website=True)
    def resumen(self, **kw):
        env = exigir(GRUPO)
        Mov = env["economia.movimiento"]
        hoy = fields.Date.context_today(Mov)
        banco = leer_banco(env, kw.get("banco"))
        pestanas, actual = pestanas_banco(env, "/economia/resumen", banco)
        dominio = [("activa", "=", True), ("incluir", "=", True)] + ([("banco", "=", banco)] if banco else [])
        cuentas = env["economia.cuenta"].search(dominio)
        por_banco = []
        if not banco:
            for b in env["economia.cuenta"].bancos():
                del_banco = cuentas.filtered(lambda c, b=b: c.banco == b)
                if del_banco:
                    por_banco.append((b, sum(del_banco.mapped("saldo")), url_con("/economia/resumen", banco=b)))
        desde, hasta = mes_de(hoy)
        categorias = env["economia.categoria"].search([("tipo", "=", "gasto")])
        gastado = categorias.gastado(desde, hasta, banco)
        filas = sorted(((c, g) for c, g in gastado.items() if g or c.presupuesto), key=lambda f: -f[1])
        sin_categoria = Mov.search_count([("fecha", ">=", desde), ("categoria_id", "=", False)]
                                         + ([("banco", "=", banco)] if banco else []))
        recibos = env["economia.recibo"].search([("activo", "=", True)])
        cuotas = env["cuota.mensual"].search([("estado", "=", "pendiente")]) if not banco else env["cuota.mensual"]
        meses = Mov.meses(6, hoy, banco)
        return request.render("economia.web_resumen", valores_economia(
            "/economia/resumen", pestanas=pestanas, actual=actual, banco=banco, cuentas=cuentas,
            patrimonio=sum(cuentas.mapped("saldo")), por_banco=por_banco, mes=Mov.resumen(desde, hasta, banco),
            nombre_mes_actual=nombre_mes(hoy), filas=filas, sin_categoria=sin_categoria,
            sin_categoria_url=url_con("/economia/movimientos", banco=banco, categoria="sin"),
            sin_cuentas=not env["economia.cuenta"].search_count([]),
            meses=meses, max_mes=max([max(m["ingresos"], m["gastos"]) for m in meses] + [1]),
            evolucion=grafico(evolucion(cuentas, hoy), "€"),
            proximos=recibos.filtered(lambda r: r.proxima_fecha <= hoy + relativedelta(days=31)).sorted("proxima_fecha"),
            fijos_mes=sum(recibos.mapped("mensual")),
            cuotas_pendientes=cuotas, cuotas_total=sum(cuotas.mapped("importe"))))

    # ── Ajustes (en /ajustes-automatizacion, solo administradores) ──
    @http.route(URL_AJUSTES + "/economia/probar", type="http", auth="public", methods=["POST"], website=True)
    def ajustes_probar(self, **post):
        env = exigir_ajustes()
        Banco = env["economia.banco"].sudo()
        if not Banco.configurado():
            return volver(URL_AJUSTES, "Economía: faltan ENABLE_BANKING_APP_ID y la clave privada en el despliegue")
        try:
            bancos = Banco.bancos()
        except Exception as e:  # noqa: BLE001 (se enseña el motivo)
            return volver(URL_AJUSTES, f"Economía: Enable Banking no responde bien ({e})")
        esperados = [b for b in env["economia.conexion"].sudo().bancos_conocidos() if b in bancos]
        return volver(URL_AJUSTES, f"Economía: conexión correcta, {len(bancos)} bancos de España"
                      + (f" (incluidos {', '.join(esperados)})" if esperados else ""))
