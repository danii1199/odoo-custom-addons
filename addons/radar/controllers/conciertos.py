"""Web /radar/conciertos: eventos de los artistas seguidos con su estado (vigilar, dejar de vigilar, ignorar y recuperar),
artistas (alta, edición, activar/pausar, buscar ya y baja) y fuentes (activar/desactivar, con la nota de por qué
algunas están bloqueadas). Solo con el grupo de Radar (404 al resto)."""
from odoo import fields, http
from odoo.http import request

from odoo.addons.conectores.controllers.web import (
    direccion, exigir, intentar, leer_texto, paginar, registro, volver)

from ..models.conciertos import ESTADOS, ICONO, PLATAFORMAS
from .radar import GRUPO, valores_radar

PESTANAS = [("/radar/conciertos", "Eventos"), ("/radar/conciertos/artistas", "Artistas"),
            ("/radar/conciertos/fuentes", "Fuentes")]


def proximos(env):
    return env["radar.evento"].search([("descartado", "=", False), ("estado", "!=", "cancelado"),
                                       "|", ("fecha", "=", False), ("fecha", ">=", fields.Datetime.now())])


def _destino(post, defecto="/radar/conciertos"):
    url = post.get("volver") or ""
    return url if url.startswith("/radar/conciertos") and "//" not in url else defecto


def _render(plantilla, actual, **kw):
    return request.render(plantilla, valores_radar(
        "/radar/conciertos", pestanas=PESTANAS, actual=actual, estados=dict(ESTADOS), iconos=ICONO,
        plataformas=dict(PLATAFORMAS), **kw))


class ConciertosWeb(http.Controller):

    # ── Eventos ──
    @http.route("/radar/conciertos", type="http", auth="public", methods=["GET"], website=True)
    def conciertos(self, **kw):
        env = exigir(GRUPO)
        ruta, eventos = "/radar/conciertos", proximos(env)
        otros, ignorados = eventos.filtered(lambda e: not e.vigilar), [("descartado", "=", True)]
        pag = paginar(ruta, len(otros), kw, conservar=["ignorados"], ancla="eventos")
        pag_ign = paginar(ruta, env["radar.evento"].search_count(ignorados), kw, "ignorados", ["pagina"], "ignorados")
        return _render("radar.web_conciertos", "/radar/conciertos",
                       vigilados=eventos.filtered("vigilar"), otros=otros[pag["offset"]:pag["hasta"]], pag=pag,
                       ignorados=env["radar.evento"].search(ignorados, offset=pag_ign["offset"], limit=pag_ign["limit"]),
                       pag_ign=pag_ign, aqui=direccion(ruta, kw, ["pagina", "ignorados"]),
                       artistas=env["radar.artista"].search_count([("activo", "=", True)]))

    @http.route("/radar/conciertos/evento/<int:ident>/vigilar", type="http", auth="public", methods=["POST"], website=True)
    def vigilar(self, ident, **post):
        env = exigir(GRUPO)
        evento = env["radar.evento"].browse(ident).exists()
        if not evento:
            return volver("/radar/conciertos", "Ese evento ya no existe")
        si = post.get("vigilar") == "1"
        evento.marcar_vigilar(si)
        return volver(_destino(post), f"{'Vigilando' if si else 'Ya no vigilo'}: {evento.name}")

    @http.route("/radar/conciertos/evento/<int:ident>/ignorar", type="http", auth="public", methods=["POST"], website=True)
    def ignorar(self, ident, **post):
        env = exigir(GRUPO)
        evento = registro(env, "radar.evento", ident)
        ignorar = post.get("ignorar") != "0"
        evento.write({"descartado": ignorar, "vigilar": False})
        return volver(_destino(post), f"{'Ignorado' if ignorar else 'Recuperado'}: {evento.name}")

    # ── Artistas ──
    @http.route("/radar/conciertos/artistas", type="http", auth="public", methods=["GET"], website=True)
    def artistas(self, **kw):
        env = exigir(GRUPO)
        return _render("radar.web_conciertos_artistas", "/radar/conciertos/artistas",
                       lista=env["radar.artista"].search([], order="activo desc, name"))

    @http.route(["/radar/conciertos/artista/nuevo", "/radar/conciertos/artista/<int:ident>"], type="http", auth="public",
                methods=["POST"], website=True)
    def artista(self, ident=None, **post):
        env = exigir(GRUPO)
        artista = registro(env, "radar.artista", ident) if ident else None

        def guardar():
            nombre = leer_texto(post.get("name"), 100)
            if not nombre:
                raise ValueError("pon el nombre del artista")
            vals = {"name": nombre, "ciudad": leer_texto(post.get("ciudad"), 60) or "Madrid",
                    "notas": leer_texto(post.get("notas"), 200)}
            if artista:
                artista.write({**vals, "activo": post.get("activo") == "1"})
                return artista
            return env["radar.artista"].create(vals)
        return intentar("/radar/conciertos/artistas", guardar,
                        lambda a: f"Siguiendo a {a.name}" if not artista else f"Guardado: {a.name}")

    @http.route("/radar/conciertos/artista/<int:ident>/activar", type="http", auth="public", methods=["POST"], website=True)
    def artista_activar(self, ident, **post):
        env = exigir(GRUPO)
        artista = registro(env, "radar.artista", ident)
        artista.activo = post.get("activo") == "1"
        return volver("/radar/conciertos/artistas", f"{'Siguiendo' if artista.activo else 'En pausa'}: {artista.name}")

    @http.route("/radar/conciertos/artista/<int:ident>/buscar", type="http", auth="public", methods=["POST"], website=True)
    def artista_buscar(self, ident, **post):
        env = exigir(GRUPO)
        artista = registro(env, "radar.artista", ident)
        fuentes = env["radar.fuente"].search([("activa", "=", True)])
        nuevos = env["radar.evento"]._descubrir(artista, fuentes)   # errores de cada fuente: en la fuente
        errores = fuentes.filtered(lambda f: f.ultimo_error and not f.falta_clave() and not f.bloqueada())
        aviso = f"{artista.name}: {len(nuevos)} fechas nuevas"
        if errores:
            aviso += " · con errores en " + ", ".join(errores.mapped("name")) + " (mira «Fuentes»)"
        return volver("/radar/conciertos/artistas", aviso)

    @http.route("/radar/conciertos/artista/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def artista_borrar(self, ident, **post):
        env = exigir(GRUPO)
        artista = registro(env, "radar.artista", ident)
        nombre = artista.name
        return intentar("/radar/conciertos/artistas", artista.unlink, f"Ya no sigues a {nombre} (y se borran sus eventos)")

    # ── Fuentes ──
    @http.route("/radar/conciertos/fuentes", type="http", auth="public", methods=["GET"], website=True)
    def fuentes(self, **kw):
        env = exigir(GRUPO)
        return _render("radar.web_conciertos_fuentes", "/radar/conciertos/fuentes", lista=env["radar.fuente"].search([]))

    @http.route("/radar/conciertos/fuente/<int:ident>/activar", type="http", auth="public", methods=["POST"], website=True)
    def fuente_activar(self, ident, **post):
        env = exigir(GRUPO)
        fuente = registro(env, "radar.fuente", ident)
        if post.get("activa") == "1" and fuente.bloqueada():
            return volver("/radar/conciertos/fuentes", f"{fuente.name} no deja que la lea un programa: no se puede activar")
        fuente.activa = post.get("activa") == "1"
        return volver("/radar/conciertos/fuentes", f"{fuente.name}: {'activada' if fuente.activa else 'desactivada'}")
