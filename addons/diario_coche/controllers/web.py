"""Web /coche: todo el diario del coche desde el sitio web (pensado para el móvil). Solo con el grupo del módulo
(404 para los demás).

- /coche: cifras, próximos mantenimientos con «Hecho hoy», repostaje rápido y gráfico de consumo.
- /coche/repostajes: histórico con edición y borrado.
- /coche/mantenimiento: lo vigente, historial (alta, edición, hecho, borrado) y tipos con sus intervalos.
- /coche/vehiculos: alta y edición de vehículos.
Con varios coches, `?v=<id>` elige cuál (si no, el primero)."""
from odoo import fields, http
from odoo.http import request

from odoo.addons.conectores.controllers.web import (
    exigir, grafico, intentar, leer_archivo, leer_entero, leer_fecha, leer_numero, leer_opcion, leer_texto, registro,
    valores, volver)

from ..models.repostaje import completar

GRUPO = "diario_coche.group_user"
COMBUSTIBLES = [("hibrido", "Híbrido (gasolina)"), ("gasolina", "Gasolina"), ("diesel", "Diésel"),
                ("electrico", "Eléctrico")]


def _destino(post, defecto="/coche"):
    """URL a la que volver tras un POST (solo dentro de /coche)."""
    url = post.get("volver") or ""
    return url if url.startswith("/coche") and "//" not in url else defecto


def _vehiculo(env, kw):
    Vehiculo = env["coche.vehiculo"]
    if kw.get("v"):
        v = Vehiculo.browse(int(kw["v"]) if str(kw["v"]).isdigit() else 0).exists()
        if v:
            return v
    return Vehiculo.search([], limit=1)


def _render(plantilla, actual, vehiculo, **kw):
    env = request.env
    sufijo = f"?v={vehiculo.id}" if vehiculo and env["coche.vehiculo"].search_count([]) > 1 else ""
    pestanas = [(f"/coche{sufijo}", "Resumen"), (f"/coche/repostajes{sufijo}", "Repostajes"),
                (f"/coche/mantenimiento{sufijo}", "Mantenimiento"), (f"/coche/vehiculos{sufijo}", "Vehículos")]
    return request.render(plantilla, valores(
        vehiculo=vehiculo, vehiculos=env["coche.vehiculo"].search([]), pestanas=pestanas,
        actual=pestanas[actual][0], sufijo=sufijo, hoy=fields.Date.context_today(env["coche.vehiculo"]),
        combustibles=COMBUSTIBLES, **kw))


def _grafico_consumo(vehiculo):
    return grafico([(r.fecha, r.consumo) for r in vehiculo.repostaje_ids.sorted("km") if r.consumo], "L/100 km")


def _vals_repostaje(post):
    vals = {"km": leer_entero(post.get("km")), "litros": leer_numero(post.get("litros")),
            "importe": leer_numero(post.get("importe")), "precio_litro": leer_numero(post.get("precio_litro")),
            "lleno": bool(post.get("lleno")), "gasolinera": leer_texto(post.get("gasolinera"), 100)}
    if post.get("fecha"):
        vals["fecha"] = leer_fecha(post["fecha"])
    if vals["litros"] and vals["importe"]:
        vals["precio_litro"] = round(vals["importe"] / vals["litros"], 3)
    return completar(vals)


def _vals_mantenimiento(env, post, actual=None):
    tipo = env["coche.mantenimiento.tipo"].browse(leer_entero(post.get("tipo_id"))).exists()
    if not tipo:
        raise ValueError("elige el tipo de mantenimiento")
    vals = {"tipo_id": tipo.id, "fecha": leer_fecha(post.get("fecha")) or fields.Date.context_today(tipo),
            "km": leer_entero(post.get("km")), "importe": leer_numero(post.get("importe")),
            "taller": leer_texto(post.get("taller"), 100), "notas": leer_texto(post.get("notas"), 2000)}
    datos, nombre = leer_archivo(post.get("adjunto"))
    if datos:
        vals.update(adjunto=datos, adjunto_nombre=nombre)
    if actual is not None:
        # Los próximos se calculan solos: si cambian tipo, fecha o km y no se han tocado, se recalculan; si no, se
        # guarda lo del formulario (así no se pierde una corrección a mano anterior)
        proxima, proximo_km = leer_fecha(post.get("proxima_fecha")), leer_entero(post.get("proximo_km"))
        cambia_base = vals["tipo_id"] != actual.tipo_id.id or vals["fecha"] != actual.fecha or vals["km"] != actual.km
        if proxima != actual.proxima_fecha or not cambia_base:
            vals["proxima_fecha"] = proxima
        if proximo_km != actual.proximo_km or not cambia_base:
            vals["proximo_km"] = proximo_km
    return vals


class CocheWeb(http.Controller):

    # ── Páginas ──
    @http.route("/coche", type="http", auth="public", methods=["GET"], website=True)
    def coche(self, **kw):
        env = exigir(GRUPO)
        vehiculo = _vehiculo(env, kw)
        repostajes = vehiculo.repostaje_ids.sorted("km", reverse=True)
        ultimo_tramo = repostajes.filtered(lambda r: r.consumo)[:1]
        mantenimientos = vehiculo.mantenimiento_ids.filtered("vigente").filtered(
            lambda m: m.proxima_fecha or m.proximo_km).sorted(
            lambda m: ({"vencido": 0, "proximo": 1}.get(m.estado_aviso, 2),
                       m.dias_restantes if m.proxima_fecha else 99999))
        return _render("diario_coche.web_coche", 0, vehiculo, ultimo_tramo=ultimo_tramo, repostajes=repostajes[:5],
                       mantenimientos=mantenimientos, grafico=_grafico_consumo(vehiculo))

    @http.route("/coche/repostajes", type="http", auth="public", methods=["GET"], website=True)
    def repostajes(self, **kw):
        env = exigir(GRUPO)
        vehiculo = _vehiculo(env, kw)
        return _render("diario_coche.web_repostajes", 1, vehiculo,
                       repostajes=vehiculo.repostaje_ids.sorted("km", reverse=True),
                       grafico=_grafico_consumo(vehiculo))

    @http.route("/coche/mantenimiento", type="http", auth="public", methods=["GET"], website=True)
    def mantenimiento(self, **kw):
        env = exigir(GRUPO)
        vehiculo = _vehiculo(env, kw)
        historial = vehiculo.mantenimiento_ids.sorted(lambda m: (m.fecha, m.id), reverse=True)
        return _render("diario_coche.web_mantenimiento", 2, vehiculo, historial=historial,
                       vigentes=historial.filtered("vigente").sorted(
                           lambda m: ({"vencido": 0, "proximo": 1}.get(m.estado_aviso, 2), m.tipo_id.sequence)),
                       tipos=env["coche.mantenimiento.tipo"].search([]))

    @http.route("/coche/vehiculos", type="http", auth="public", methods=["GET"], website=True)
    def vehiculos(self, **kw):
        env = exigir(GRUPO)
        return _render("diario_coche.web_vehiculos", 3, _vehiculo(env, kw),
                       archivados=env["coche.vehiculo"].with_context(active_test=False).search([("active", "=", False)]))

    # ── Repostajes ──
    @http.route("/coche/repostaje", type="http", auth="public", methods=["POST"], website=True)
    def repostaje(self, **post):
        env = exigir(GRUPO)
        destino = _destino(post)
        vehiculo = env["coche.vehiculo"].browse(leer_entero(post.get("vehiculo_id") or 0)).exists()
        if not vehiculo:
            return volver("/coche/vehiculos", "No hay ningún coche: créalo antes aquí")

        def crear():
            return env["coche.repostaje"].create({**_vals_repostaje(post), "vehiculo_id": vehiculo.id})

        def aviso(r):
            texto = f"Repostaje guardado: {r.litros:.2f} L, {r.importe:.2f} €".replace(".", ",")
            if r.consumo:
                texto += f" · {r.consumo:.2f} L/100 km".replace(".", ",")
            return texto
        return intentar(destino, crear, aviso)

    @http.route("/coche/repostaje/<int:ident>", type="http", auth="public", methods=["POST"], website=True)
    def repostaje_editar(self, ident, **post):
        env = exigir(GRUPO)
        r = registro(env, "coche.repostaje", ident)
        return intentar(_destino(post, "/coche/repostajes"), lambda: r.write(_vals_repostaje(post)),
                        "Repostaje actualizado")

    @http.route("/coche/repostaje/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def repostaje_borrar(self, ident, **post):
        env = exigir(GRUPO)
        r = registro(env, "coche.repostaje", ident)
        return intentar(_destino(post, "/coche/repostajes"), r.unlink, "Repostaje borrado")

    # ── Mantenimientos ──
    @http.route("/coche/mantenimiento/nuevo", type="http", auth="public", methods=["POST"], website=True)
    def mantenimiento_nuevo(self, **post):
        env = exigir(GRUPO)
        vehiculo = env["coche.vehiculo"].browse(leer_entero(post.get("vehiculo_id") or 0)).exists()
        if not vehiculo:
            return volver("/coche/vehiculos", "No hay ningún coche: créalo antes aquí")
        return intentar(_destino(post, "/coche/mantenimiento"), lambda: env["coche.mantenimiento"].create(
            {**_vals_mantenimiento(env, post), "vehiculo_id": vehiculo.id}),
            lambda m: f"Apuntado: {m.tipo_id.name}. Próximo: {m.resumen_proximo}")

    @http.route("/coche/mantenimiento/<int:ident>", type="http", auth="public", methods=["POST"], website=True)
    def mantenimiento_editar(self, ident, **post):
        env = exigir(GRUPO)
        m = registro(env, "coche.mantenimiento", ident)
        return intentar(_destino(post, "/coche/mantenimiento"), lambda: m.write(_vals_mantenimiento(env, post, m)),
                        "Mantenimiento actualizado")

    @http.route("/coche/mantenimiento/<int:ident>/hecho", type="http", auth="public", methods=["POST"], website=True)
    def hecho(self, ident, **post):
        env = exigir(GRUPO)
        m = env["coche.mantenimiento"].browse(ident).exists()
        if not m:
            return volver(_destino(post), "Ese mantenimiento ya no existe")
        nuevo = m.hecho_hoy()
        return volver(_destino(post), f"Apuntado: {nuevo.tipo_id.name} hoy. Próximo: {nuevo.resumen_proximo}")

    @http.route("/coche/mantenimiento/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def mantenimiento_borrar(self, ident, **post):
        env = exigir(GRUPO)
        m = registro(env, "coche.mantenimiento", ident)
        return intentar(_destino(post, "/coche/mantenimiento"), m.unlink, "Mantenimiento borrado")

    # ── Tipos de mantenimiento ──
    @http.route(["/coche/tipo", "/coche/tipo/<int:ident>"], type="http", auth="public", methods=["POST"],
                website=True)
    def tipo(self, ident=None, **post):
        env = exigir(GRUPO)
        Tipo = env["coche.mantenimiento.tipo"]
        tipo = registro(env, "coche.mantenimiento.tipo", ident) if ident else None

        def guardar():
            nombre = leer_texto(post.get("name"), 100)
            if not nombre:
                raise ValueError("ponle un nombre")
            vals = {"name": nombre, "icono": leer_texto(post.get("icono"), 8) or "🔧",
                    "intervalo_km": leer_entero(post.get("intervalo_km")),
                    "intervalo_meses": leer_entero(post.get("intervalo_meses"))}
            if vals["intervalo_km"] < 0 or vals["intervalo_meses"] < 0:
                raise ValueError("los intervalos no pueden ser negativos")
            if tipo:
                tipo.write(vals)   # los mantenimientos de ese tipo recalculan su próximo vencimiento
                return tipo
            return Tipo.create(vals)
        return intentar(_destino(post, "/coche/mantenimiento"), guardar, lambda t: f"Tipo guardado: {t.name}")

    @http.route("/coche/tipo/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def tipo_borrar(self, ident, **post):
        env = exigir(GRUPO)
        tipo = registro(env, "coche.mantenimiento.tipo", ident)
        if env["coche.mantenimiento"].search_count([("tipo_id", "=", tipo.id)]):
            return volver(_destino(post, "/coche/mantenimiento"),
                          f"«{tipo.name}» tiene mantenimientos apuntados: bórralos antes")
        return intentar(_destino(post, "/coche/mantenimiento"), tipo.unlink, "Tipo borrado")

    # ── Vehículos ──
    @http.route(["/coche/vehiculo", "/coche/vehiculo/<int:ident>"], type="http", auth="public", methods=["POST"],
                website=True)
    def vehiculo(self, ident=None, **post):
        env = exigir(GRUPO)
        Vehiculo = env["coche.vehiculo"].with_context(active_test=False)
        vehiculo = registro(Vehiculo.env, "coche.vehiculo", ident) if ident else None

        def guardar():
            nombre = leer_texto(post.get("name"), 100)
            if not nombre:
                raise ValueError("ponle un nombre")
            vals = {"name": nombre, "marca": leer_texto(post.get("marca"), 60),
                    "modelo": leer_texto(post.get("modelo"), 60), "anio": leer_entero(post.get("anio")),
                    "matricula": leer_texto(post.get("matricula"), 20).upper(),
                    "fecha_matriculacion": leer_fecha(post.get("fecha_matriculacion")),
                    "combustible": leer_opcion(post.get("combustible"), COMBUSTIBLES, "gasolina"),
                    "km_manual": leer_entero(post.get("km_manual")), "active": post.get("active") == "1"}
            if vehiculo:
                vehiculo.write(vals)
                return vehiculo
            return Vehiculo.create({**vals, "active": True})
        return intentar(_destino(post, "/coche/vehiculos"), guardar, lambda v: f"Vehículo guardado: {v.name}")
