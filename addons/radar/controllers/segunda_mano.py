"""Web /radar/segunda-mano: últimos artículos que cumplen el filtro, búsquedas guardadas (alta, edición, activar/pausar,
revisar ya y borrado) y los artículos de cada búsqueda, también los descartados con el motivo. Solo con el grupo.
Abrir un artículo desde aquí lo marca como visto."""
from odoo import http
from odoo.http import request

from odoo.addons.conectores.controllers.web import (
    direccion, exigir, intentar, leer_numero, leer_opcion, leer_texto, paginar, registro, volver)

from ..models.segunda_mano import ESTADOS, FRECUENCIAS, LIMITES, PLATAFORMAS
from .radar import GRUPO, valores_radar

PESTANAS = [("/radar/segunda-mano", "Artículos"), ("/radar/segunda-mano/busquedas", "Búsquedas")]
_RECIENTES = "create_date desc, id desc"
# clave → (nombre, order). Odoo ordena un Selection como está declarado: ESTADOS va de mejor a peor.
ORDENES = {"recientes": ("Más recientes", _RECIENTES),
           "antiguos": ("Más antiguos", "create_date, id"),
           "precio": ("Precio: de menor a mayor", f"precio, {_RECIENTES}"),
           "precio_desc": ("Precio: de mayor a menor", f"precio desc, {_RECIENTES}"),
           "estado": ("Mejor estado", f"estado nulls last, {_RECIENTES}")}


def _destino(post, defecto="/radar/segunda-mano"):
    url = post.get("volver") or ""
    return url if url.startswith("/radar/segunda-mano") and "//" not in url else defecto


def _listado(ruta, params):
    """Orden elegido en la dirección (?orden=…): (order, valores para la plantilla). `aqui` es la propia página, con su
    orden y su número de página, para volver a ella tras cada acción."""
    orden = leer_opcion(params.get("orden"), list(ORDENES), "recientes")
    return ORDENES[orden][1], {
        "orden": orden, "ordenes": [(clave, nombre) for clave, (nombre, _order) in ORDENES.items()],
        "aqui": direccion(ruta, params, ["orden", "pagina", "descartados"])}


def _render(plantilla, actual, **kw):
    return request.render(plantilla, valores_radar(
        "/radar/segunda-mano",
        pestanas=PESTANAS, actual=actual, plataformas=PLATAFORMAS, estados=ESTADOS, frecuencias=FRECUENCIAS,
        limites=LIMITES, nombre_plataforma={"wallapop": "Wallapop", "vinted": "Vinted"}, **kw))


def _vals(post):
    nombre = leer_texto(post.get("name"), 200)
    if not nombre:
        raise ValueError("escribe qué buscas")
    precio_min, precio_max = leer_numero(post.get("precio_min")), leer_numero(post.get("precio_max"))
    if precio_min < 0 or precio_max < 0:
        raise ValueError("los precios no pueden ser negativos")
    return {"name": nombre, "plataforma": leer_opcion(post.get("plataforma"), PLATAFORMAS, "ambas"),
            "precio_min": precio_min, "precio_max": precio_max,
            "estado": leer_opcion(post.get("estado"), ESTADOS, "cualquiera"),
            "frecuencia": leer_opcion(post.get("frecuencia"), FRECUENCIAS, "30"),
            "limite": leer_opcion(post.get("limite"), LIMITES, "40"),
            "excluir": leer_texto(post.get("excluir"), 300),
            "todas_palabras": post.get("todas_palabras") == "1",
            "incluir_reservados": post.get("incluir_reservados") == "1",
            "avisar": post.get("avisar") == "1", "activa": post.get("activa") == "1"}


class SegundaManoWeb(http.Controller):

    @http.route("/radar/segunda-mano", type="http", auth="public", methods=["GET"], website=True)
    def segunda_mano(self, **kw):
        env = exigir(GRUPO)
        Articulo, dominio = env["segunda.articulo"], [("cumple", "=", True)]
        order, listado = _listado("/radar/segunda-mano", kw)
        pag = paginar("/radar/segunda-mano", Articulo.search_count(dominio), kw, conservar=["orden"], ancla="articulos")
        return _render("radar.web_segunda_mano", "/radar/segunda-mano",
                       articulos=Articulo.search(dominio, order=order, offset=pag["offset"], limit=pag["limit"]), pag=pag,
                       sin_ver=Articulo.search_count(dominio + [("visto", "=", False)]),
                       busquedas=env["segunda.busqueda"].search([("activa", "=", True)]), **listado)

    @http.route("/radar/segunda-mano/busquedas", type="http", auth="public", methods=["GET"], website=True)
    def busquedas(self, **kw):
        env = exigir(GRUPO)
        return _render("radar.web_segunda_busquedas", "/radar/segunda-mano/busquedas",
                       busquedas=env["segunda.busqueda"].search([]))

    @http.route("/radar/segunda-mano/busqueda/<int:ident>", type="http", auth="public", methods=["GET"], website=True)
    def busqueda(self, ident, **kw):
        env = exigir(GRUPO)
        b = registro(env, "segunda.busqueda", ident)
        ruta = f"/radar/segunda-mano/busqueda/{b.id}"
        order, listado = _listado(ruta, kw)
        Articulo = env["segunda.articulo"]
        si, no = ([("busqueda_id", "=", b.id), ("cumple", "=", cumple)] for cumple in (True, False))
        # Dos listados en la misma página, cada uno con su paginador
        pag = paginar(ruta, Articulo.search_count(si), kw, conservar=["orden", "descartados"], ancla="articulos")
        pag_no = paginar(ruta, Articulo.search_count(no), kw, "descartados", ["orden", "pagina"], "descartados")
        return _render("radar.web_segunda_busqueda", ruta, b=b, pag=pag, pag_no=pag_no,
                       cumplen=Articulo.search(si, order=order, offset=pag["offset"], limit=pag["limit"]),
                       descartados=Articulo.search(no, order=order, offset=pag_no["offset"], limit=pag_no["limit"]),
                       **listado)

    # ── Búsquedas ──
    @http.route(["/radar/segunda-mano/busqueda/nueva", "/radar/segunda-mano/busqueda/<int:ident>/editar"], type="http",
                auth="public", methods=["POST"], website=True)
    def guardar(self, ident=None, **post):
        env = exigir(GRUPO)
        b = registro(env, "segunda.busqueda", ident) if ident else None

        def guardar():
            if b:
                b.write(_vals(post))
                return b
            return env["segunda.busqueda"].create(_vals(post))
        return intentar(_destino(post, "/radar/segunda-mano/busquedas"), guardar, lambda r: f"Búsqueda guardada: {r.name}")

    @http.route("/radar/segunda-mano/busqueda/<int:ident>/activar", type="http", auth="public", methods=["POST"],
                website=True)
    def activar(self, ident, **post):
        env = exigir(GRUPO)
        b = registro(env, "segunda.busqueda", ident)
        b.activa = post.get("activa") == "1"
        return volver(_destino(post, "/radar/segunda-mano/busquedas"),
                      f"{'Activa' if b.activa else 'En pausa'}: {b.name}")

    @http.route("/radar/segunda-mano/busqueda/<int:ident>/revisar", type="http", auth="public", methods=["POST"],
                website=True)
    def revisar(self, ident, **post):
        env = exigir(GRUPO)
        b = registro(env, "segunda.busqueda", ident)
        antes = len(b.articulo_ids)
        b.revisar()   # los fallos del worker quedan en «último error»
        nuevos = len(b.articulo_ids) - antes
        if b.ultimo_error:
            return volver(_destino(post), f"Revisada con errores: {b.ultimo_error}")
        return volver(_destino(post), f"Revisada: {nuevos} artículos nuevos")

    @http.route("/radar/segunda-mano/busqueda/<int:ident>/borrar", type="http", auth="public", methods=["POST"],
                website=True)
    def borrar(self, ident, **post):
        env = exigir(GRUPO)
        b = registro(env, "segunda.busqueda", ident)
        nombre = b.name
        return intentar("/radar/segunda-mano/busquedas", b.unlink, f"Búsqueda borrada: {nombre}")

    # ── Artículos ──
    @http.route("/radar/segunda-mano/abrir/<int:ident>", type="http", auth="public", methods=["GET"], website=True)
    def abrir(self, ident, **kw):
        env = exigir(GRUPO)
        art = env["segunda.articulo"].browse(ident).exists()
        if not art or not (art.url or "").startswith(("https://", "http://")):
            return volver("/radar/segunda-mano", "Ese artículo ya no está o no tiene enlace")
        art.visto = True
        return request.redirect(art.url, local=False)

    @http.route("/radar/segunda-mano/vistos", type="http", auth="public", methods=["POST"], website=True)
    def vistos(self, **post):
        env = exigir(GRUPO)
        dominio = [("cumple", "=", True), ("visto", "=", False)]
        if post.get("busqueda_id"):
            dominio.append(("busqueda_id", "=", int(post["busqueda_id"])))
        nuevos = env["segunda.articulo"].search(dominio)
        nuevos.write({"visto": True})
        return volver(_destino(post), f"{len(nuevos)} marcados como vistos")

    @http.route("/radar/segunda-mano/articulo/<int:ident>/borrar", type="http", auth="public", methods=["POST"],
                website=True)
    def borrar_articulo(self, ident, **post):
        env = exigir(GRUPO)
        art = registro(env, "segunda.articulo", ident)
        # No se borra de verdad: si no, la siguiente revisión lo volvería a traer como nuevo. Se descarta.
        art.write({"cumple": False, "visto": True, "motivo_descartado": "quitado a mano"})
        return volver(_destino(post), f"Quitado: {art.name}")
