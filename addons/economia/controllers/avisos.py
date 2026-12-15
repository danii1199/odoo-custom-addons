"""Economía → Avisos (/economia/avisos) y la dirección a la que el móvil manda las notificaciones de los bancos.

`POST /economia/aviso-movil`: sin sesión, con el token del móvil (`Authorization: Bearer` o `X-Token`). Solo responde en la
red privada (inicio_web, red_privada: desde internet, 503 para que el móvil reintente). Entiende el JSON de Message487
(source, source_name, title, text, occurred_at, event_id) y un JSON o formulario simple (paquete, app, titulo, texto)."""
import json

from odoo import http
from odoo.http import request

from odoo.addons.conectores.controllers.web import exigir, intentar, leer_entero, leer_numero, leer_opcion, leer_texto, registro, volver

from ..models.avisos import ACCIONES
from .economia import GRUPO, valores_economia

URL = "/economia/avisos"
RUTA_MOVIL = "/economia/aviso-movil"
MAXIMO = 2 * 1024 * 1024   # puede traer imágenes: se ignoran


class AvisosWeb(http.Controller):

    @http.route(RUTA_MOVIL, type="http", auth="public", methods=["POST"], csrf=False, save_session=False)
    def aviso_movil(self, **post):
        Aviso = request.env["economia.aviso"].sudo()
        cabeceras = request.httprequest.headers
        token = cabeceras.get("X-Token") or cabeceras.get("Authorization", "").removeprefix("Bearer ").strip()
        if not Aviso.token_valido(token):
            return request.make_json_response({"status": "denied"}, status=403)
        if (request.httprequest.content_length or 0) > MAXIMO:
            return request.make_json_response({"status": "too large"}, status=413)
        datos = post
        if "json" in (request.httprequest.content_type or ""):
            try:
                datos = json.loads(request.httprequest.get_data() or b"{}")
            except ValueError:
                datos = None
            if not isinstance(datos, dict):
                return request.make_json_response({"status": "bad request"}, status=400)
        ident = datos.get("event_id")
        if datos.get("message_type", "notification") == "notification":   # ni las pruebas ni los SMS
            Aviso._recibir({"paquete": datos.get("source") or datos.get("paquete"), "app": datos.get("source_name") or datos.get("app"),
                            "titulo": datos.get("title") or datos.get("titulo"), "texto": datos.get("text") or datos.get("texto"),
                            "cuando": datos.get("occurred_at"), "ident": ident})
        return request.make_json_response({"status": "accepted", "event_id": ident})

    def _pagina(self, env, token=None):
        base = (env["ir.config_parameter"].sudo().get_str("web.base.url") or request.httprequest.url_root).rstrip("/")
        Aviso = env["economia.aviso"]
        r = request.render("economia.web_avisos", valores_economia(
            URL, lista=Aviso.search([]), apps=env["economia.app"].search([]), reglas=env["economia.aviso.regla"].search([]),
            cuentas=env["economia.cuenta"].search([("activa", "=", True), ("modo", "!=", "manual")]), acciones=ACCIONES,
            token=token, con_token=bool(env["ir.config_parameter"].sudo().get_str("economia.avisos_huella")),
            url_movil=base + RUTA_MOVIL, resumen_noche=Aviso.resumen_activo(),
            bot_propio=env["conectores.telegram"].sudo().bot_propio("economia")))
        r.headers["Cache-Control"] = "no-store"
        return r

    @http.route(URL, type="http", auth="public", methods=["GET"], website=True)
    def avisos(self, **kw):
        return self._pagina(exigir(GRUPO))

    @http.route(URL + "/token", type="http", auth="public", methods=["POST"], website=True)
    def token(self, **post):
        """Token nuevo: se enseña en esta respuesta y nunca más (no va en ninguna URL)."""
        env = exigir(GRUPO)
        return self._pagina(env, env["economia.aviso"].nuevo_token())

    @http.route(URL + "/resumen", type="http", auth="public", methods=["POST"], website=True)
    def resumen_noche(self, **post):
        env = exigir(GRUPO)
        activo = post.get("resumen_noche") == "1"
        env["ir.config_parameter"].sudo().set_str("economia.resumen_noche", "1" if activo else "0")
        return volver(URL, f"Resumen de la noche {'activado' if activo else 'desactivado'}")

    @http.route("/economia/aviso/<int:ident>", type="http", auth="public", methods=["POST"], website=True)
    def resolver(self, ident, **post):
        env = exigir(GRUPO)
        a = registro(env, "economia.aviso", ident)

        def guardar():
            accion = leer_opcion(post.get("accion"), ACCIONES)
            regla = leer_texto(post.get("regla"), 80)
            mov = a.resolver(accion, abs(leer_numero(post.get("importe"))), leer_texto(post.get("concepto"), 300))
            if regla:
                env["economia.aviso.regla"].create({"texto": regla, "accion": accion})
            return mov
        return intentar(URL, guardar, lambda m: (f"Apuntado: {m.concepto}" if m else "Aviso ignorado")
                        + (" · lo recordaré" if leer_texto(post.get("regla")) else ""))

    @http.route("/economia/app/<int:ident>", type="http", auth="public", methods=["POST"], website=True)
    def app(self, ident, **post):
        env = exigir(GRUPO)
        app = registro(env, "economia.app", ident)

        def guardar():
            destino = post.get("cuenta_id") or ""
            if destino == "ignorar":
                env["economia.aviso"].search([("app_id", "=", app.id)]).unlink()
                app.write({"estado": "ignorada", "cuenta_id": False})
            elif destino:
                app.write({"estado": "activa", "cuenta_id": registro(env, "economia.cuenta", leer_entero(destino)).id})
            else:
                app.write({"estado": "nueva", "cuenta_id": False})
            return app
        return intentar(URL, guardar, lambda r: f"{r.name}: " + (f"sus avisos van a {r.cuenta_id.name}" if r.cuenta_id else
                                                                "ignorada" if r.estado == "ignorada" else "sin cuenta"))

    @http.route("/economia/aviso/regla/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def regla_borrar(self, ident, **post):
        env = exigir(GRUPO)
        r = registro(env, "economia.aviso.regla", ident)
        texto = r.texto
        return intentar(URL, r.unlink, f"Regla borrada: «{texto}»")
