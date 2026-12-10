"""Economía → Cuentas (/economia/cuentas[?banco=…]): saldo de cada cuenta agrupado por banco (subtotal de cada uno y
total), permisos con los bancos (Enable Banking: solo lectura), extractos y cuentas a mano.

- Conectar un banco: POST /economia/banco/conectar → el banco (su web o app) pide el permiso → vuelve a
  /economia/banco/vuelta?code&state con el código → se crea la sesión, se dan de alta sus cuentas y se sincronizan.
- Extracto: archivo del banco (Excel, CSV o Norma 43) a una cuenta; no repite lo que ya estaba."""
from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.conectores.controllers.web import (
    exigir, intentar, leer_numero, leer_opcion, leer_texto, registro, volver)

from ..models.cuentas import MODOS, TIPOS_CUENTA
from .economia import GRUPO, leer_banco, pestanas_banco, valores_economia

URL = "/economia/cuentas"
TAMANO_MAXIMO = 10 * 1024 * 1024


def url_vuelta(env):
    base = (env["ir.config_parameter"].sudo().get_str("web.base.url") or request.httprequest.url_root).rstrip("/")
    return base + "/economia/banco/vuelta"


class CuentasWeb(http.Controller):

    @http.route(URL, type="http", auth="public", methods=["GET"], website=True)
    def cuentas(self, **kw):
        env = exigir(GRUPO)
        banco = leer_banco(env, kw.get("banco"))
        pestanas, actual = pestanas_banco(env, URL, banco)
        Cuenta = env["economia.cuenta"].with_context(active_test=False)
        todas = Cuenta.search([("banco", "=", banco)] if banco else [])
        grupos = []
        for b in sorted(set(todas.mapped("banco"))):
            del_banco = todas.filtered(lambda c, b=b: c.banco == b)
            grupos.append((b, del_banco, sum(del_banco.filtered(lambda c: c.activa and c.incluir).mapped("saldo"))))
        conexiones = env["economia.conexion"].search([("name", "=", banco)] if banco else [])
        return request.render("economia.web_cuentas", valores_economia(
            URL, pestanas=pestanas, actual=actual, banco=banco, grupos=grupos,
            total=sum(todas.filtered(lambda c: c.activa and c.incluir).mapped("saldo")),
            conexiones=conexiones, configurado=env["economia.banco"].configurado(),
            conectables=env["economia.conexion"].bancos_conocidos(),
            estados=dict(env["economia.conexion"]._fields["estado"].selection), tipos=TIPOS_CUENTA, modos=dict(MODOS), url_vuelta=url_vuelta(env),
            bancos=env["economia.cuenta"].bancos()))

    # ── Permisos con los bancos (Enable Banking) ──
    @http.route("/economia/banco/conectar", type="http", auth="public", methods=["POST"], website=True)
    def conectar(self, **post):
        env = exigir(GRUPO)
        nombre = leer_texto(post.get("banco"), 80)
        if not nombre:
            return volver(URL, "Elige el banco")
        if not env["economia.banco"].configurado():
            return volver(URL, "Falta configurar Enable Banking en el servidor (ver Ajustes)")
        Conexion = env["economia.conexion"]
        conexion = Conexion.search([("name", "=", nombre)], limit=1) or Conexion.create({"name": nombre})
        try:
            destino = conexion.iniciar(url_vuelta(env))
        except UserError as e:
            conexion.marcar_error(str(e.args[0] if e.args else e))
            return volver(URL, f"{nombre}: no se ha podido empezar ({e.args[0] if e.args else e})")
        return request.redirect(destino, local=False)

    @http.route("/economia/banco/vuelta", type="http", auth="public", methods=["GET"], website=True)
    def vuelta(self, **kw):
        env = exigir(GRUPO)
        estado = kw.get("state") or ""
        conexion = env["economia.conexion"].search([("token_estado", "=", estado)], limit=1) if estado else None
        if not conexion:
            return volver(URL, "Esa vuelta del banco no corresponde a ningún permiso pedido (vuelve a conectar)")
        if kw.get("error") or not kw.get("code"):
            conexion.write({"token_estado": False})
            conexion.marcar_error(kw.get("error_description") or kw.get("error") or "sin código")
            return volver(URL, f"{conexion.name}: el banco no ha dado el permiso ({kw.get('error') or 'cancelado'})")
        try:
            cuentas = conexion.completar(kw["code"])
        except UserError as e:
            conexion.marcar_error(str(e.args[0] if e.args else e))
            return volver(URL, f"{conexion.name}: no se ha podido completar ({e.args[0] if e.args else e})")
        nuevos = cuentas.sincronizar()
        return volver(URL, f"{conexion.name} conectado: {len(cuentas)} cuentas, {len(nuevos)} movimientos traídos")

    @http.route("/economia/conexion/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def conexion_borrar(self, ident, **post):
        env = exigir(GRUPO)
        conexion = registro(env, "economia.conexion", ident)
        nombre = conexion.name

        def quitar():
            if conexion.session_id:
                try:
                    env["economia.banco"].cerrar_sesion(conexion.session_id)
                except UserError:
                    pass
            # Las cuentas y sus movimientos se quedan: siguen con extractos
            conexion.with_context(active_test=False).cuenta_ids.write({"modo": "extracto", "uid": False})
            conexion.unlink()
        return intentar(URL, quitar, f"{nombre}: permiso retirado (las cuentas y sus movimientos se quedan)")

    @http.route(["/economia/sincronizar", "/economia/cuenta/<int:ident>/sincronizar"], type="http", auth="public",
                methods=["POST"], website=True)
    def sincronizar(self, ident=None, **post):
        env = exigir(GRUPO)
        Cuenta = env["economia.cuenta"]
        cuentas = registro(env, "economia.cuenta", ident) if ident else Cuenta.search([("modo", "=", "api")])
        if not cuentas:
            return volver(URL, "No hay cuentas conectadas al banco")
        nuevos = cuentas.sincronizar()
        errores = cuentas.filtered("ultimo_error")
        texto = f"Sincronizado: {len(nuevos)} movimientos nuevos"
        if errores:
            texto += " · con error: " + ", ".join(f"{c.name} ({c.ultimo_error})" for c in errores)
        return volver(URL, texto)

    # ── Cuentas ──
    @http.route(["/economia/cuenta/nueva", "/economia/cuenta/<int:ident>"], type="http", auth="public",
                methods=["POST"], website=True)
    def cuenta(self, ident=None, **post):
        env = exigir(GRUPO)
        c = registro(env, "economia.cuenta", ident) if ident else None

        def guardar():
            nombre = leer_texto(post.get("name"), 100)
            if not nombre:
                raise ValueError("pon el nombre de la cuenta")
            vals = {"name": nombre, "tipo": leer_opcion(post.get("tipo"), TIPOS_CUENTA, "corriente"),
                    "incluir": post.get("incluir") == "1"}
            if not c or c.modo != "api":
                vals["banco"] = leer_texto(post.get("banco"), 80) or "Efectivo"
                vals["iban"] = leer_texto(post.get("iban"), 40).replace(" ", "").upper() or False
            if c:
                vals["activa"] = post.get("activa") == "1"
                c.write(vals)
                cuenta = c
            else:
                vals["modo"] = "extracto" if post.get("modo") == "extracto" else "manual"
                cuenta = env["economia.cuenta"].create(vals)
            texto_saldo = (post.get("saldo") or "").strip()
            if texto_saldo and cuenta.modo != "api":
                saldo = leer_numero(texto_saldo)
                if not c or abs(saldo - c.saldo) > 0.004:
                    cuenta.poner_saldo(saldo)
            return cuenta
        return intentar(URL, guardar, lambda r: f"Cuenta guardada: {r.name}")

    @http.route("/economia/cuenta/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def cuenta_borrar(self, ident, **post):
        env = exigir(GRUPO)
        c = registro(env, "economia.cuenta", ident)
        if c.modo == "api":
            return volver(URL, f"{c.name} viene del banco: retira el permiso o desactívala")
        nombre, n = c.name, len(c.movimiento_ids)
        return intentar(URL, c.unlink, f"Cuenta borrada: {nombre} (con sus {n} movimientos)")

    @http.route("/economia/cuenta/<int:ident>/extracto", type="http", auth="public", methods=["POST"], website=True)
    def extracto(self, ident, archivo=None, **post):
        env = exigir(GRUPO)
        c = registro(env, "economia.cuenta", ident)
        if not archivo or not getattr(archivo, "filename", None):
            return volver(URL, "Elige el archivo del extracto")
        contenido = archivo.read(TAMANO_MAXIMO + 1)
        if len(contenido) > TAMANO_MAXIMO:
            return volver(URL, "El archivo es demasiado grande (máximo 10 MB)")

        def importar():
            return c.importar_extracto(archivo.filename.lower(), contenido)
        return intentar(URL, importar, lambda r: f"{c.name}: {r['leidos']} movimientos leídos, {r['nuevos']} nuevos"
                        + (" · saldo actualizado" if r["saldo"] is not None and c.modo != "api" else ""))
