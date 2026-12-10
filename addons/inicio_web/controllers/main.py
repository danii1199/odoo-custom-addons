"""Menú del sitio a gusto de cada usuario: página /mi-menu (enlazada desde el desplegable del perfil, para internos y
portal) y el formulario de la portada; los dos guardan en /inicio/menu. Y los apartados (SECCIONES): /personal (solo
con su grupo) y /juegos (para todos)."""
from odoo import http
from odoo.http import request

from ..models.website import SECCIONES, secciones_de


class InicioWeb(http.Controller):

    @http.route(["/personal", "/juegos"], type="http", auth="public", methods=["GET"], website=True)
    def seccion(self, **kw):
        """Como la portada, pero solo con las apps del apartado. Si el usuario no lo ve, 404: para él no existe."""
        clave = request.httprequest.path.strip("/")
        if SECCIONES[clave] not in secciones_de(request.env.user):
            raise request.not_found()
        return request.render("inicio_web.seccion", {"ini_seccion": clave})

    @http.route("/mi-menu", type="http", auth="user", methods=["GET"], website=True)
    def mi_menu(self, **kw):
        return request.render("inicio_web.mi_menu", {
            "entradas": request.env.website.inicio_menu(), "guardado": kw.get("guardado")})

    @http.route("/inicio/menu", type="http", auth="user", methods=["POST"], website=True)
    def guardar_menu(self, **post):
        # Solo URLs de entradas que el usuario puede ver; las que ahora no salen en el formulario se quedan como estaban
        posibles = request.env.website.inicio_menu_urls()
        visibles = set(request.httprequest.form.getlist("visible"))
        ocultos = request.env.user.ini_menu_ocultos() - posibles | posibles - visibles
        request.env.user.sudo().ini_menu_oculto = " ".join(sorted(ocultos))
        if post.get("volver") == "mi-menu":
            return request.redirect("/mi-menu?guardado=1")
        return request.redirect("/")
