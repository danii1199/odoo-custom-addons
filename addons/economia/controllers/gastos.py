"""Economía → Movimientos, Recibos y Presupuesto.

- /economia/movimientos[?banco&mes&categoria&q]: gastos e ingresos del mes (del banco, de extractos y a mano).
  Apuntar un gasto o un ingreso a mano (efectivo, un dinero que te dan…), cambiar la categoría (y crear la regla
  para que los siguientes se clasifiquen solos) y notas.
- /economia/recibos: mis recibos y suscripciones (lo que me cobran a mí), coste al mes y al año.
- /economia/presupuesto[?mes]: categorías con su presupuesto mensual y lo gastado; categorías y reglas."""
from dateutil.relativedelta import relativedelta

from odoo import fields, http
from odoo.http import request

from odoo.addons.conectores.controllers.web import (
    exigir, intentar, leer_entero, leer_fecha, leer_numero, leer_opcion, leer_texto, registro, volver)

from ..models.movimientos import TIPOS_CATEGORIA, mes_de, primer_dia
from ..models.recibos import PERIODOS
from .economia import GRUPO, destino_seguro, leer_banco, pestanas_banco, url_con, valores_economia

URL_MOV = "/economia/movimientos"
URL_REC = "/economia/recibos"
URL_PRE = "/economia/presupuesto"
LIMITE = 400
SENTIDOS = [("todos", "Gastos e ingresos"), ("gasto", "Solo gastos"), ("ingreso", "Solo ingresos")]


def _categoria(env, texto, tipo=None):
    if not texto:
        return env["economia.categoria"]
    cat = registro(env, "economia.categoria", leer_entero(texto))
    if tipo and cat.tipo not in (tipo, "traspaso"):
        raise ValueError(f"«{cat.name}» no es una categoría de {'gasto' if tipo == 'gasto' else 'ingreso'}")
    return cat


class GastosWeb(http.Controller):

    # ── Movimientos ──
    @http.route(URL_MOV, type="http", auth="public", methods=["GET"], website=True)
    def movimientos(self, **kw):
        env = exigir(GRUPO)
        Mov = env["economia.movimiento"]
        hoy = fields.Date.context_today(Mov)
        banco = leer_banco(env, kw.get("banco"))
        mes = primer_dia(kw.get("mes"), hoy)
        texto_mes = f"{mes:%Y-%m}" if mes != hoy.replace(day=1) else None
        filtro_cat = kw.get("categoria") or ""
        q = leer_texto(kw.get("q"), 80)
        desde, hasta = mes_de(mes)
        dominio = [("fecha", ">=", desde), ("fecha", "<", hasta)]
        if banco:
            dominio.append(("banco", "=", banco))
        if filtro_cat == "sin":
            dominio.append(("categoria_id", "=", False))
        elif filtro_cat.isdigit():
            dominio.append(("categoria_id", "=", int(filtro_cat)))
        if q:
            dominio += ["|", ("concepto", "ilike", q), ("contraparte", "ilike", q)]
        lista = Mov.search(dominio, limit=LIMITE)
        pestanas, actual = pestanas_banco(env, URL_MOV, banco, mes=texto_mes, categoria=filtro_cat or None, q=q)
        return request.render("economia.web_movimientos", valores_economia(
            URL_MOV, pestanas=pestanas, actual=actual, banco=banco, lista=lista, limite=LIMITE, q=q,
            filtro_cat=filtro_cat, mes=mes, es_mes_actual=not texto_mes, resumen=Mov.resumen(desde, hasta, banco),
            anterior=url_con(URL_MOV, banco=banco, mes=f"{mes - relativedelta(months=1):%Y-%m}"),
            siguiente=url_con(URL_MOV, banco=banco, mes=f"{mes + relativedelta(months=1):%Y-%m}"),
            este_mes=url_con(URL_MOV, banco=banco),
            categorias=env["economia.categoria"].search([("activa", "=", True)]),
            cuentas=env["economia.cuenta"].search([("activa", "=", True)]), hoy=hoy))

    @http.route("/economia/movimiento/nuevo", type="http", auth="public", methods=["POST"], website=True)
    def movimiento_nuevo(self, **post):
        env = exigir(GRUPO)
        volver_a = destino_seguro(post.get("volver"), URL_MOV)

        def guardar():
            tipo = leer_opcion(post.get("tipo"), ["gasto", "ingreso"], "gasto")
            importe = abs(leer_numero(post.get("importe")))
            if not importe:
                raise ValueError("pon el importe")
            concepto = leer_texto(post.get("concepto"), 300)
            if not concepto:
                raise ValueError("pon un concepto (p. ej. «Comida con amigos» o «Ayuda con un recado»)")
            cuenta = registro(env, "economia.cuenta", leer_entero(post["cuenta_id"])) if post.get("cuenta_id") else None
            return env["economia.movimiento"].create({
                "importe": -importe if tipo == "gasto" else importe, "concepto": concepto, "origen": "manual",
                "fecha": leer_fecha(post.get("fecha")) or fields.Date.context_today(env.user),
                "categoria_id": _categoria(env, post.get("categoria_id"), tipo).id or False,
                "cuenta_id": cuenta.id if cuenta else False, "nota": leer_texto(post.get("nota"), 300) or False})
        return intentar(volver_a, guardar, lambda m: ("Gasto" if m.importe < 0 else "Ingreso") + f" apuntado: {m.concepto}")

    @http.route("/economia/movimiento/<int:ident>", type="http", auth="public", methods=["POST"], website=True)
    def movimiento(self, ident, **post):
        env = exigir(GRUPO)
        m = registro(env, "economia.movimiento", ident)
        volver_a = destino_seguro(post.get("volver"), URL_MOV)

        def guardar():
            cat = _categoria(env, post.get("categoria_id"))
            vals = {"categoria_id": cat.id or False, "nota": leer_texto(post.get("nota"), 300) or False}
            if m.origen in ("manual", "aviso"):
                importe = abs(leer_numero(post.get("importe")))
                if not importe:
                    raise ValueError("pon el importe")
                vals.update(importe=-importe if m.importe < 0 else importe,
                            concepto=leer_texto(post.get("concepto"), 300) or m.concepto,
                            fecha=leer_fecha(post.get("fecha")) or m.fecha)
            m.write(vals)
            regla = leer_texto(post.get("regla"), 80)
            if regla and cat:
                env["economia.regla"].create({"texto": regla, "categoria_id": cat.id, "sequence": 5})
                # La regla nueva clasifica también lo que estaba sin categoría
                env["economia.regla"].clasificar(env["economia.movimiento"].search([("categoria_id", "=", False)]))
            return m
        return intentar(volver_a, guardar, lambda r: f"Guardado: {r.concepto}"
                        + (" · regla creada" if post.get("regla") and post.get("categoria_id") else ""))

    @http.route("/economia/movimiento/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def movimiento_borrar(self, ident, **post):
        env = exigir(GRUPO)
        m = registro(env, "economia.movimiento", ident)
        volver_a = destino_seguro(post.get("volver"), URL_MOV)
        if m.origen == "banco":
            return volver(volver_a, "Los movimientos que trae el banco no se borran (volverían a llegar)")
        concepto = m.concepto
        return intentar(volver_a, m.unlink, f"Borrado: {concepto}")

    # ── Recibos ──
    @http.route(URL_REC, type="http", auth="public", methods=["GET"], website=True)
    def recibos(self, **kw):
        env = exigir(GRUPO)
        lista = env["economia.recibo"].with_context(active_test=False).search([])
        activos = lista.filtered("activo")
        return request.render("economia.web_recibos", valores_economia(
            URL_REC, lista=lista, periodos=PERIODOS, nombres_periodo=dict(PERIODOS),
            mensual=sum(activos.mapped("mensual")), anual=sum(activos.mapped("anual")),
            categorias=env["economia.categoria"].search([("tipo", "=", "gasto"), ("activa", "=", True)]),
            cuentas=env["economia.cuenta"].search([("activa", "=", True)]),
            hoy=fields.Date.context_today(env.user)))

    @http.route(["/economia/recibo/nuevo", "/economia/recibo/<int:ident>"], type="http", auth="public",
                methods=["POST"], website=True)
    def recibo(self, ident=None, **post):
        env = exigir(GRUPO)
        r = registro(env, "economia.recibo", ident) if ident else None

        def guardar():
            nombre = leer_texto(post.get("name"), 100)
            if not nombre:
                raise ValueError("pon el nombre (p. ej. Netflix, Gimnasio, Seguro del coche)")
            importe = abs(leer_numero(post.get("importe")))
            if not importe:
                raise ValueError("pon el importe")
            vals = {"name": nombre, "importe": importe, "periodo": leer_opcion(post.get("periodo"), PERIODOS, "1"),
                    "proxima_fecha": leer_fecha(post.get("proxima_fecha")) or fields.Date.context_today(env.user),
                    "categoria_id": _categoria(env, post.get("categoria_id"), "gasto").id or False,
                    "cuenta_id": registro(env, "economia.cuenta", leer_entero(post["cuenta_id"])).id
                    if post.get("cuenta_id") else False,
                    "patron": leer_texto(post.get("patron"), 80) or False,
                    "aviso_dias": max(0, min(leer_entero(post.get("aviso_dias") or 2), 30)),
                    "nota": leer_texto(post.get("nota"), 300) or False}
            if r:
                r.write({**vals, "activo": post.get("activo") == "1"})
                return r
            recibo = env["economia.recibo"].create(vals)
            # Por si el cargo ya llegó del banco
            env["economia.recibo"]._reconocer(env["economia.movimiento"].search(
                [("recibo_id", "=", False), ("importe", "<", 0), ("fecha", ">=", vals["proxima_fecha"] - relativedelta(days=7))]))
            return recibo
        return intentar(URL_REC, guardar, lambda x: f"Recibo guardado: {x.name}")

    @http.route("/economia/recibo/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def recibo_borrar(self, ident, **post):
        env = exigir(GRUPO)
        r = registro(env, "economia.recibo", ident)
        nombre = r.name
        return intentar(URL_REC, r.unlink, f"Recibo borrado: {nombre}")

    # ── Presupuesto, categorías y reglas ──
    @http.route(URL_PRE, type="http", auth="public", methods=["GET"], website=True)
    def presupuesto(self, **kw):
        env = exigir(GRUPO)
        hoy = fields.Date.context_today(env.user)
        mes = primer_dia(kw.get("mes"), hoy)
        desde, hasta = mes_de(mes)
        Cat = env["economia.categoria"].with_context(active_test=False)
        categorias = Cat.search([])
        gastado = categorias.filtered(lambda c: c.tipo == "gasto").gastado(desde, hasta)
        ingresado = dict(env["economia.movimiento"].por_categoria(desde, hasta, tipo="ingreso"))
        con_presupuesto = [c for c in categorias if c.tipo == "gasto" and c.presupuesto]
        return request.render("economia.web_presupuesto", valores_economia(
            URL_PRE, categorias=categorias, gastado=gastado, ingresado=ingresado, mes=mes,
            es_mes_actual=mes == hoy.replace(day=1), tipos=TIPOS_CATEGORIA, sentidos=SENTIDOS,
            total_presupuesto=sum(c.presupuesto for c in con_presupuesto),
            total_gastado=sum(gastado.get(c, 0) for c in con_presupuesto),
            anterior=f"{mes - relativedelta(months=1):%Y-%m}", siguiente=f"{mes + relativedelta(months=1):%Y-%m}",
            reglas=env["economia.regla"].search([])))

    @http.route(["/economia/categoria/nueva", "/economia/categoria/<int:ident>"], type="http", auth="public",
                methods=["POST"], website=True)
    def categoria(self, ident=None, **post):
        env = exigir(GRUPO)
        c = registro(env, "economia.categoria", ident) if ident else None

        def guardar():
            nombre = leer_texto(post.get("name"), 60)
            if not nombre:
                raise ValueError("pon el nombre")
            texto = (post.get("presupuesto") or "").strip()
            vals = {"name": nombre, "icono": leer_texto(post.get("icono"), 8) or "•",
                    "presupuesto": abs(leer_numero(texto)) if texto else 0.0}
            if c:
                vals["activa"] = post.get("activa") == "1"
                if vals["presupuesto"] != c.presupuesto:
                    vals["avisado_mes"] = False
                c.write(vals)
                return c
            vals["tipo"] = leer_opcion(post.get("tipo"), TIPOS_CATEGORIA, "gasto")
            return env["economia.categoria"].create(vals)
        return intentar(URL_PRE, guardar, lambda r: f"Categoría guardada: {r.name}")

    @http.route("/economia/categoria/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def categoria_borrar(self, ident, **post):
        env = exigir(GRUPO)
        c = registro(env, "economia.categoria", ident)
        if env["economia.movimiento"].search_count([("categoria_id", "=", c.id)]):
            return volver(URL_PRE, f"«{c.name}» tiene movimientos: desactívala en vez de borrarla")
        nombre = c.name
        return intentar(URL_PRE, c.unlink, f"Categoría borrada: {nombre}")

    @http.route("/economia/regla/nueva", type="http", auth="public", methods=["POST"], website=True)
    def regla(self, **post):
        env = exigir(GRUPO)

        def guardar():
            texto = leer_texto(post.get("texto"), 80)
            if not texto:
                raise ValueError("pon el texto que tiene que contener el concepto")
            regla = env["economia.regla"].create({
                "texto": texto, "categoria_id": registro(env, "economia.categoria", leer_entero(post.get("categoria_id"))).id,
                "sentido": leer_opcion(post.get("sentido"), SENTIDOS, "todos"), "sequence": 5})
            env["economia.regla"].clasificar(env["economia.movimiento"].search([("categoria_id", "=", False)]))
            return regla
        return intentar(URL_PRE, guardar, lambda r: f"Regla creada: «{r.texto}» → {r.categoria_id.name}")

    @http.route("/economia/regla/<int:ident>/borrar", type="http", auth="public", methods=["POST"], website=True)
    def regla_borrar(self, ident, **post):
        env = exigir(GRUPO)
        r = registro(env, "economia.regla", ident)
        texto = r.texto
        return intentar(URL_PRE, r.unlink, f"Regla borrada: «{texto}»")
