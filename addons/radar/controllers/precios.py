"""Web /radar/precios: productos vigilados (alta pegando la URL, precio objetivo, frecuencia, pausar/activar, revisar ya y
borrar) y el histórico de cada uno con su gráfico en /radar/precios/<id>. Solo con el grupo de Radar (404 al resto)."""
from odoo import http
from odoo.http import request

from odoo.addons.conectores.controllers.web import (
    direccion, exigir, grafico, intentar, leer_numero, leer_opcion, leer_texto, paginar, registro, volver)

from .radar import GRUPO, valores_radar


def _destino(post, defecto="/radar/precios"):
    url = post.get("volver") or ""
    return url if url.startswith("/radar/precios") and "//" not in url else defecto


def _vals(post):
    url = leer_texto(post.get("url"), 2000)
    if not url.startswith(("https://", "http://")):
        raise ValueError("pega la dirección completa del producto (https://…)")
    objetivo = leer_numero(post.get("precio_objetivo"))
    if objetivo <= 0:
        raise ValueError("el precio objetivo tiene que ser mayor que cero")
    Producto = request.env["precio.producto"]
    return {"url": url, "name": leer_texto(post.get("name"), 200) or False, "precio_objetivo": objetivo,
            "frecuencia": leer_opcion(post.get("frecuencia"), Producto._fields["frecuencia"].selection, "3")}


class PreciosWeb(http.Controller):

    @http.route("/radar/precios", type="http", auth="public", methods=["GET"], website=True)
    def precios(self, **kw):
        env = exigir(GRUPO)
        Producto = env["precio.producto"]
        productos = Producto.search([("activo", "=", True)])
        # Primero los que ya están en el objetivo, luego por lo cerca que están de él
        productos = productos.sorted(lambda p: (not p.en_objetivo, not p.precio_actual,
                                                p.precio_actual / p.precio_objetivo if p.precio_objetivo else 99))
        ruta, pausados = "/radar/precios", Producto.search([("activo", "=", False)])
        pag = paginar(ruta, len(productos), kw, conservar=["pausados"], ancla="productos")
        pag_pau = paginar(ruta, len(pausados), kw, "pausados", ["pagina"], "pausados")
        return request.render("radar.web_precios", valores_radar(
            ruta, aqui=direccion(ruta, kw, ["pagina", "pausados"]), pag=pag, pag_pau=pag_pau,
            productos=productos, bajadas=Producto.bajadas_hoy(), pausados=pausados,
            frecuencias=Producto._fields["frecuencia"].selection))

    @http.route("/radar/precios/<int:ident>", type="http", auth="public", methods=["GET"], website=True)
    def producto(self, ident, **kw):
        env = exigir(GRUPO)
        p = registro(env, "precio.producto", ident)
        historico = p.historico_ids.sorted("fecha")
        return request.render("radar.web_precios_producto", valores_radar(
            "/radar/precios",
            p=p, historico=historico.sorted("fecha", reverse=True),
            grafico=grafico([(h.fecha, h.precio_min) for h in historico], "€"),
            frecuencias=env["precio.producto"]._fields["frecuencia"].selection))

    @http.route(["/radar/precios/nuevo", "/radar/precios/<int:ident>/editar"], type="http", auth="public", methods=["POST"],
                website=True)
    def guardar(self, ident=None, **post):
        env = exigir(GRUPO)
        p = registro(env, "precio.producto", ident) if ident else None
        Producto = env["precio.producto"]

        def guardar():
            vals = _vals(post)
            repetido = Producto.with_context(active_test=False).search([("url", "=", vals["url"])], limit=1)
            if repetido and repetido != p:
                raise ValueError(f"ese producto ya está vigilado ({repetido.name or repetido.url})")
            if p:
                p.write(vals)
                return p
            return Producto.create(vals)
        return intentar(_destino(post), guardar, lambda r: f"Guardado: {r.name or r.url}"
                        + ("" if p else ". Se mirará el precio en la próxima pasada (o pulsa «Revisar ya»)."))

    @http.route("/radar/precios/<int:ident>/activar", type="http", auth="public", methods=["POST"], website=True)
    def activar(self, ident, **post):
        env = exigir(GRUPO)
        p = registro(env, "precio.producto", ident)
        activo = post.get("activo") == "1"
        p.activo = activo
        return volver(_destino(post), f"{'Vigilando otra vez' if activo else 'En pausa'}: {p.name or p.url}")

    @http.route("/radar/precios/<int:ident>/revisar", type="http", auth="public", methods=["POST"], website=True)
    def revisar(self, ident, **post):
        env = exigir(GRUPO)
        p = registro(env, "precio.producto", ident)
        p.revisar()   # los errores del worker quedan en «último error», no rompen la página
        if p.ultimo_error:
            return volver(_destino(post), f"No se pudo leer el precio: {p.ultimo_error}")
        return volver(_destino(post), f"{p.name}: {p.precio_actual:.2f} €".replace(".", ","))

    @http.route("/radar/precios/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def borrar(self, ident, **post):
        env = exigir(GRUPO)
        p = registro(env, "precio.producto", ident)
        nombre = p.name or p.url
        return intentar("/radar/precios", p.unlink, f"Borrado: {nombre}")
