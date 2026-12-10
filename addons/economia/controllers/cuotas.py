"""Economía → Cuotas (/economia/cuotas): lo que te deben de las suscripciones compartidas. Solo con el grupo del módulo (404 al resto).

- /economia/cuotas[?mes=AAAA-MM]: cuotas del mes por suscripción, marcar pagado y deshacerlo, reanudar recordatorios,
  generar a mano las cuotas del mes que falten y lo pendiente de meses anteriores.
- /economia/cuotas/suscripciones: suscripciones (importe, día de cobro, Bizum) con sus participantes (nombre, teléfono, cuota).
- /economia/cuotas/plantillas: textos de WhatsApp. /economia/cuotas/envios: historial de lo mandado.
- El máximo de envíos al día está en /ajustes-automatizacion (solo administradores)."""
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import fields, http
from odoo.http import request

from odoo.addons.conectores.controllers.ajustes import URL as URL_AJUSTES, exigir_ajustes
from odoo.addons.conectores.controllers.web import (
    exigir, intentar, leer_entero, leer_numero, leer_opcion, leer_texto, registro, volver)

from ..models.cuotas import PARAM_MAX_DIA, nombre_mes
from .economia import GRUPO, valores_economia

PESTANAS = [("/economia/cuotas", "Cuotas"), ("/economia/cuotas/suscripciones", "Suscripciones"), ("/economia/cuotas/plantillas", "Mensajes"),
            ("/economia/cuotas/envios", "Envíos")]
TIPOS = [("primer_aviso", "Primer aviso"), ("recordatorio", "Recordatorio")]


def _destino(post, defecto="/economia/cuotas"):
    url = post.get("volver") or ""
    return url if url.startswith("/economia/cuotas") and "//" not in url else defecto


def _render(plantilla, actual, **kw):
    return request.render(plantilla, valores_economia("/economia/cuotas", pestanas=PESTANAS, actual=actual,
                                                      nombre_mes=nombre_mes, **kw))


def _mes(texto, hoy):
    try:
        anio, mes = (int(x) for x in str(texto).split("-")[:2])
        return date(anio, mes, 1)
    except (TypeError, ValueError):
        return hoy.replace(day=1)


class CuotasWeb(http.Controller):

    # ── Cuotas del mes ──
    @http.route("/economia/cuotas", type="http", auth="public", methods=["GET"], website=True)
    def cuotas(self, **kw):
        env = exigir(GRUPO)
        Cuota = env["cuota.mensual"]
        hoy = fields.Date.context_today(Cuota)
        mes = _mes(kw.get("mes"), hoy)
        del_mes = Cuota.search([("mes", "=", mes)])
        grupos = [(s, del_mes.filtered(lambda c, s=s: c.suscripcion_id == s).sorted(lambda c: (c.estado, c.participante_id.name)))
                  for s in del_mes.suscripcion_id.sorted("name")]
        pendientes = del_mes.filtered(lambda c: c.estado == "pendiente")
        actual = f"/economia/cuotas?mes={mes:%Y-%m}" if mes != hoy.replace(day=1) else "/economia/cuotas"
        return _render("economia.web_cuotas", actual,
                       mes=nombre_mes(mes), es_mes_actual=mes == hoy.replace(day=1), grupos=grupos, pendientes=pendientes,
                       anterior=f"{mes - relativedelta(months=1):%Y-%m}", siguiente=f"{mes + relativedelta(months=1):%Y-%m}",
                       atrasadas=Cuota.search([("mes", "<", mes), ("estado", "=", "pendiente")], order="mes asc"),
                       sin_generar=env["cuota.suscripcion"].search([("activa", "=", True),
                                                                    ("id", "not in", del_mes.suscripcion_id.ids)]))

    @http.route("/economia/cuotas/<int:ident>/pagado", type="http", auth="public", methods=["POST"], website=True)
    def pagado(self, ident, **post):
        env = exigir(GRUPO)
        cuota = env["cuota.mensual"].browse(ident).exists()
        if not cuota:
            return volver("/economia/cuotas", "Esa cuota ya no existe")
        cuota.action_marcar_pagado()
        return volver(_destino(post), f"Pagado: {cuota.participante_id.name} · {cuota.suscripcion_id.name}")

    @http.route("/economia/cuotas/<int:ident>/pendiente", type="http", auth="public", methods=["POST"], website=True)
    def pendiente(self, ident, **post):
        env = exigir(GRUPO)
        cuota = registro(env, "cuota.mensual", ident)
        cuota.action_marcar_pendiente()
        return volver(_destino(post), f"Vuelve a estar pendiente: {cuota.participante_id.name} · {cuota.suscripcion_id.name}")

    @http.route("/economia/cuotas/<int:ident>/reanudar", type="http", auth="public", methods=["POST"], website=True)
    def reanudar(self, ident, **post):
        env = exigir(GRUPO)
        cuota = registro(env, "cuota.mensual", ident)
        cuota.action_reanudar()
        return volver(_destino(post), f"Recordatorios reanudados: {cuota.participante_id.name}")

    @http.route("/economia/cuotas/suscripcion/<int:ident>/generar", type="http", auth="public", methods=["POST"], website=True)
    def generar(self, ident, **post):
        env = exigir(GRUPO)
        s = registro(env, "cuota.suscripcion", ident)
        mes = fields.Date.context_today(s).replace(day=1)
        antes = env["cuota.mensual"].search_count([("suscripcion_id", "=", s.id), ("mes", "=", mes)])
        return intentar(_destino(post), s.action_generar_mes, lambda _r: "%s: %s cuotas nuevas de %s (con su primer aviso)" % (
            s.name, env["cuota.mensual"].search_count([("suscripcion_id", "=", s.id), ("mes", "=", mes)]) - antes,
            nombre_mes(mes)))

    # ── Suscripciones y participantes ──
    @http.route("/economia/cuotas/suscripciones", type="http", auth="public", methods=["GET"], website=True)
    def suscripciones(self, **kw):
        env = exigir(GRUPO)
        return _render("economia.web_suscripciones", "/economia/cuotas/suscripciones",
                       lista=env["cuota.suscripcion"].search([]))

    @http.route(["/economia/cuotas/suscripcion/nueva", "/economia/cuotas/suscripcion/<int:ident>"], type="http", auth="public",
                methods=["POST"], website=True)
    def suscripcion(self, ident=None, **post):
        env = exigir(GRUPO)
        s = registro(env, "cuota.suscripcion", ident) if ident else None

        def guardar():
            nombre = leer_texto(post.get("name"), 100)
            if not nombre:
                raise ValueError("pon el nombre del servicio")
            vals = {"name": nombre, "importe_total": leer_numero(post.get("importe_total")),
                    "dia_cobro": leer_entero(post.get("dia_cobro") or 5),
                    "datos_bizum": leer_texto(post.get("datos_bizum"), 200),
                    "notas": leer_texto(post.get("notas"), 2000)}
            if not vals["datos_bizum"]:
                raise ValueError("pon los datos para el Bizum (p. ej. «al 600 000 000»)")
            if s:
                s.write({**vals, "activa": post.get("activa") == "1"})
                return s
            return env["cuota.suscripcion"].create(vals)
        return intentar("/economia/cuotas/suscripciones", guardar, lambda r: f"Suscripción guardada: {r.name}")

    @http.route("/economia/cuotas/suscripcion/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def suscripcion_borrar(self, ident, **post):
        env = exigir(GRUPO)
        s = registro(env, "cuota.suscripcion", ident)
        if s.cuota_ids:
            return volver("/economia/cuotas/suscripciones", f"{s.name} tiene cuotas con historial: desactívala en vez de borrarla")
        nombre = s.name
        return intentar("/economia/cuotas/suscripciones", s.unlink, f"Suscripción borrada: {nombre}")

    @http.route(["/economia/cuotas/suscripcion/<int:suscripcion>/participante", "/economia/cuotas/participante/<int:ident>"],
                type="http", auth="public", methods=["POST"], website=True)
    def participante(self, suscripcion=None, ident=None, **post):
        env = exigir(GRUPO)
        p = registro(env, "cuota.participante", ident) if ident else None
        s = p.suscripcion_id if p else registro(env, "cuota.suscripcion", suscripcion)

        def guardar():
            nombre = leer_texto(post.get("name"), 100)
            if not nombre:
                raise ValueError("pon el nombre")
            vals = {"name": nombre, "telefono": leer_texto(post.get("telefono"), 30),
                    "importe": leer_numero(post.get("importe"))}
            if vals["importe"] <= 0:
                raise ValueError("la cuota tiene que ser mayor que cero")
            if p:
                p.write({**vals, "activo": post.get("activo") == "1"})
                return p
            return env["cuota.participante"].create({**vals, "suscripcion_id": s.id})
        return intentar("/economia/cuotas/suscripciones", guardar, lambda r: f"Participante guardado: {r.name} ({s.name})")

    @http.route("/economia/cuotas/participante/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def participante_borrar(self, ident, **post):
        env = exigir(GRUPO)
        p = registro(env, "cuota.participante", ident)
        if env["cuota.mensual"].search_count([("participante_id", "=", p.id)]):
            return volver("/economia/cuotas/suscripciones", f"{p.name} tiene cuotas con historial: desactívalo en vez de borrarlo")
        nombre = p.name
        return intentar("/economia/cuotas/suscripciones", p.unlink, f"Participante borrado: {nombre}")

    # ── Plantillas ──
    @http.route("/economia/cuotas/plantillas", type="http", auth="public", methods=["GET"], website=True)
    def plantillas(self, **kw):
        env = exigir(GRUPO)
        return _render("economia.web_plantillas", "/economia/cuotas/plantillas", tipos=TIPOS,
                       lista=env["cuota.plantilla"].with_context(active_test=False).search([]))

    @http.route(["/economia/cuotas/plantilla/nueva", "/economia/cuotas/plantilla/<int:ident>"], type="http", auth="public",
                methods=["POST"], website=True)
    def plantilla(self, ident=None, **post):
        env = exigir(GRUPO)
        p = registro(env, "cuota.plantilla", ident) if ident else None

        def guardar():
            vals = {"name": leer_texto(post.get("name"), 100), "tipo": leer_opcion(post.get("tipo"), TIPOS),
                    "texto": leer_texto(post.get("texto"), 1000)}
            if not vals["name"] or not vals["texto"]:
                raise ValueError("pon el nombre y el texto")
            if p:
                p.write({**vals, "activa": post.get("activa") == "1"})
                return p
            return env["cuota.plantilla"].create(vals)
        return intentar("/economia/cuotas/plantillas", guardar, lambda r: f"Mensaje guardado: {r.name}")

    @http.route("/economia/cuotas/plantilla/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def plantilla_borrar(self, ident, **post):
        env = exigir(GRUPO)
        p = registro(env, "cuota.plantilla", ident)
        nombre = p.name
        return intentar("/economia/cuotas/plantillas", p.unlink, f"Mensaje borrado: {nombre}")

    # ── Envíos ──
    @http.route("/economia/cuotas/envios", type="http", auth="public", methods=["GET"], website=True)
    def envios(self, **kw):
        env = exigir(GRUPO)
        return _render("economia.web_envios", "/economia/cuotas/envios",
                       lista=env["cuota.envio"].search([], limit=150), tipos=dict(TIPOS),
                       maximo=env["ir.config_parameter"].sudo().get_str(PARAM_MAX_DIA, "15"))

    # ── Ajustes (en /ajustes-automatizacion, solo administradores) ──
    @http.route(URL_AJUSTES + "/cuotas", type="http", auth="public", methods=["POST"], website=True)
    def ajustes(self, **post):
        env = exigir_ajustes()
        try:
            maximo = leer_entero(post.get("max_envios_dia"))
        except ValueError:
            maximo = -1
        if not 1 <= maximo <= 200:
            return volver(URL_AJUSTES, "No se ha guardado: el máximo de WhatsApps al día va de 1 a 200")
        env["ir.config_parameter"].sudo().set_str(PARAM_MAX_DIA, str(maximo))
        return volver(URL_AJUSTES, f"Cuotas: máximo {maximo} WhatsApps al día")
