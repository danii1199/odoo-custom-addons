"""Datos de la portada (website.inicio_datos(), lo llama la plantilla inicio_web.portada).

No depende de los otros módulos: cada tarjeta mira si su modelo existe y si el usuario tiene el grupo. Las consultas
van con sudo pero siempre filtradas al usuario actual (sus entrenos, sus grupos de gastos, sus favoritos) o sobre
catálogos que ya son públicos para él."""
import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from odoo import fields, models

from .red_privada import oculto_fuera

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]

# Apartados del sitio: una entrada del menú que abre una página como la portada con solo sus apps. A quien ve el
# apartado, sus apps no le salen sueltas ni en el menú del sitio (website_menu.py) ni en la portada (las sustituye una
# tarjeta del apartado). `grupo` None = para todos, también sin sesión. Para mover otra app, añade su URL a `apps`.
SECCIONES = {
    # Solo Dani (2026-12-09): apps de uso propio
    "personal": {"titulo": "Personal", "url": "/personal", "marca": "★", "grupo": "inicio_web.group_personal",
                 "apps": ("/rutifuerta", "/coche", "/solicitudes-ig", "/economia"), "extra": "Solo lo ves tú"},
    # Para todos (2026-12-09): las webs de juegos, que son públicas
    "juegos": {"titulo": "Juegos", "url": "/juegos", "marca": "🎮", "grupo": None,
               "apps": ("/dbd", "/overwatch"), "extra": ""},
}


def secciones_de(user):
    """Apartados que ve `user`, en orden."""
    return [s for s in SECCIONES.values()
            if not s["grupo"] or (not user._is_public() and user.has_group(s["grupo"]))]


def apps_en_secciones(user):
    """URLs de las apps que a `user` le van dentro de un apartado (y no sueltas)."""
    return {url for s in secciones_de(user) for url in s["apps"]}


def saludo(hora):
    if 6 <= hora < 13:
        return "Buenos días"
    if 13 <= hora < 21:
        return "Buenas tardes"
    return "Buenas noches"


def numero(valor, decimales=2):
    return f"{valor:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def euros(valor):
    return f"{numero(abs(valor))} €"


class Website(models.Model):
    _inherit = "website"

    def inicio_menu(self):
        """Lo que el usuario puede ocultarse, en árbol: entradas del menú del sitio que puede ver (sin la portada) y, en
        `hijas`, lo de dentro: las de un desplegable, las apps de un apartado (SECCIONES) y las partes de una app
        (`partes_de_apps`, de conectores). Cada una: url, nombre, oculto, hijas. Lo que no puede ver por permisos no sale
        (el acceso de website.menu ya filtra por grupos), ni lo personal fuera de la red privada."""
        user = self.env.user
        ocultos, apartados = user.ini_menu_ocultos(), {s["url"]: s["apps"] for s in secciones_de(user)}
        partes = self.partes_de_apps() if hasattr(self, "partes_de_apps") else {}
        menus = self.menu_id.child_id
        por_url = {m.url: m for m in menus}

        def entrada(url, nombre, hijas=()):
            hijas = list(hijas) + [entrada(u, n) for u, n in partes.get(url, ())]
            return {"url": url, "nombre": nombre, "oculto": url in ocultos, "hijas": hijas}

        def sirve(menu):
            return menu.url and menu.url not in ("/", "#") and (menu.is_visible or menu.url in ocultos) \
                and not oculto_fuera(menu.url)

        entradas = []
        for menu in menus:
            if menu.child_id:   # desplegable: él no se oculta, solo lo de dentro
                hijas = [entrada(m.url, m.name) for m in menu.child_id if sirve(m)]
                if hijas:
                    entradas.append({"url": False, "nombre": menu.name, "oculto": False, "hijas": hijas})
            elif sirve(menu) and menu.url not in apps_en_secciones(user):
                dentro = [por_url[u] for u in apartados.get(menu.url, ()) if u in por_url and not oculto_fuera(u)]
                entradas.append(entrada(menu.url, menu.name, [entrada(m.url, m.name) for m in dentro]))
        return entradas

    def inicio_menu_urls(self, entradas=None):
        """URLs de todo el árbol de `inicio_menu`."""
        urls = set()
        for e in self.inicio_menu() if entradas is None else entradas:
            urls |= {e["url"]} - {False} | self.inicio_menu_urls(e["hijas"])
        return urls

    def _inicio_automatizacion(self, user, hoy):
        """Tarjetas de los módulos de automatización (datos compartidos entre quienes tienen su grupo)."""
        env = self.env
        tarjetas = []

        def puede(modelo, grupo):
            return modelo in env and user.has_group(grupo)

        if puede("coche.vehiculo", "diario_coche.group_user"):
            vehiculo = env["coche.vehiculo"].sudo().search([], limit=1)
            proximos = vehiculo.mantenimiento_ids.filtered(lambda m: m.vigente and (m.proxima_fecha or m.proximo_km))
            urgente = proximos.sorted(lambda m: ({"vencido": 0, "proximo": 1}.get(m.estado_aviso, 2),
                                                  m.dias_restantes if m.proxima_fecha else 99999))[:1]
            ultimo = vehiculo.repostaje_ids.filtered("consumo").sorted("km", reverse=True)[:1]
            if not vehiculo:
                dato, tono = "Sin coche todavía", ""
            elif urgente:
                dato = f"{urgente.tipo_id.name}: {urgente.resumen_proximo}"
                tono = {"vencido": "rojo", "proximo": "ambar"}.get(urgente.estado_aviso, "")
            else:
                dato, tono = "Sin mantenimientos pendientes", ""
            tarjetas.append({
                "clave": "coche", "titulo": "Coche", "url": "/coche", "marca": "⛽", "dato": dato, "tono": tono,
                "extra": f"Último consumo: {numero(ultimo.consumo)} L/100 km" if ultimo else "",
            })

        if puede("precio.producto", "radar.group_user"):
            # Radar: una tarjeta para sus tres partes (precios, segunda mano y conciertos)
            Producto = env["precio.producto"].sudo()
            bajadas = len(Producto.bajadas_hoy())
            objetivo = len(Producto.search([("activo", "=", True)]).filtered("en_objetivo"))
            sin_ver = env["segunda.articulo"].sudo().search_count([("cumple", "=", True), ("visto", "=", False)])
            ahora = fields.Datetime.now()
            eventos = env["radar.evento"].sudo().search([
                ("descartado", "=", False), ("estado", "!=", "cancelado"), ("fecha", ">=", ahora)], order="fecha asc")
            vigilados = eventos.filtered("vigilar")
            prox = (vigilados or eventos)[:1]
            partes = []
            if bajadas:
                partes.append(f"{bajadas} {'bajada' if bajadas == 1 else 'bajadas'} de precio hoy")
            if objetivo:
                partes.append(f"{objetivo} en objetivo")
            if sin_ver:
                partes.append(f"{sin_ver} {'artículo nuevo' if sin_ver == 1 else 'artículos nuevos'}")
            if vigilados:
                partes.append(f"{len(vigilados)} {'concierto vigilado' if len(vigilados) == 1 else 'conciertos vigilados'}")
            tarjetas.append({
                "clave": "radar", "titulo": "Radar", "url": "/radar", "marca": "📡",
                "dato": " · ".join(partes) or "Nada nuevo en precios, segunda mano ni conciertos",
                "tono": "verde" if bajadas or objetivo or sin_ver else "",
                "extra": f"Próximo concierto: {prox.artista_id.name}, "
                         f"{prox.fecha.replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo(user.tz or 'Europe/Madrid')).strftime('%d/%m')}"
                if prox else "",
            })

        if puede("economia.cuenta", "economia.group_user"):
            # Economía: lo que tienes (suma de las cuentas), gastos del mes y lo que te deben de las cuotas
            cuentas = env["economia.cuenta"].sudo().search([("activa", "=", True), ("incluir", "=", True)])
            inicio = hoy.replace(day=1)
            mes = env["economia.movimiento"].sudo().resumen(inicio, inicio + relativedelta(months=1))
            pendientes = env["cuota.mensual"].sudo().search([("estado", "=", "pendiente")])
            partes = []
            if cuentas:
                partes.append(f"{'-' if sum(cuentas.mapped('saldo')) < 0 else ''}{euros(sum(cuentas.mapped('saldo')))}")
            if mes["gastos"]:
                partes.append(f"{euros(mes['gastos'])} gastado este mes")
            caducan = env["economia.conexion"].sudo().search([("estado", "in", ("caducada", "error"))])
            tarjetas.append({
                "clave": "economia", "titulo": "Economía", "url": "/economia", "marca": "💶",
                "dato": " · ".join(partes) or "Conecta tus bancos o apunta tus cuentas",
                "tono": "rojo" if caducan else ("ambar" if pendientes else ""),
                "extra": (f"Renovar permiso: {', '.join(caducan.mapped('name'))}" if caducan else
                          f"Te deben {euros(sum(pendientes.mapped('importe')))} de cuotas" if pendientes else ""),
            })
        return tarjetas

    def inicio_datos(self, seccion=False):
        """Datos del panel. Con `seccion` (clave de SECCIONES), los de su página: solo las tarjetas de sus apps."""
        env = self.env
        user = env.user
        publico = user._is_public()
        ahora = datetime.now(ZoneInfo(user.tz or "Europe/Madrid"))
        hoy = ahora.date()
        dia = random.Random(hoy.toordinal())  # lo mismo durante todo el día
        tarjetas = []

        if "fuerta.history" in env and not publico and user.has_group("rutifuerta.group_fuerta_user"):
            lunes = hoy - timedelta(days=hoy.weekday())
            hechos = set(env["fuerta.history"].sudo().search(
                [("user_id", "=", user.id), ("done_on", ">=", lunes), ("done_on", "<=", hoy)]).mapped("done_on"))
            semana = [{"letra": "LMXJVSD"[i], "hecho": (lunes + timedelta(days=i)) in hechos,
                       "hoy": i == hoy.weekday()} for i in range(7)]
            n = len(hechos)
            tarjetas.append({
                "clave": "fuerta", "titulo": "Rutifuerta", "url": "/rutifuerta", "marca": "RF",
                "dato": "Hoy ya has entrenado" if hoy in hechos else (
                    f"{n} {'día' if n == 1 else 'días'} esta semana" if n else "La semana está por estrenar"),
                "semana": semana,
            })

        if "ig.solicitud" in env and not publico and user.has_group("solicitudes_ig.group_ig_user"):
            Solicitud = env["ig.solicitud"].sudo()
            pendientes = Solicitud.search_count([("user_id", "=", user.id), ("state", "in", ("pendiente", "abierta"))])
            abiertas = Solicitud.search_count([("user_id", "=", user.id), ("state", "=", "abierta")])
            tarjetas.append({
                "clave": "ig", "titulo": "Solicitudes IG", "url": "/solicitudes-ig", "marca": "IG",
                "dato": f"{pendientes} {'solicitud pendiente' if pendientes == 1 else 'solicitudes pendientes'}"
                if pendientes else "Ninguna solicitud pendiente",
                "tono": "ambar" if pendientes else "verde",
                "extra": f"{abiertas} {'abierta' if abiertas == 1 else 'abiertas'} sin confirmar" if abiertas else "",
            })

        if "dbd.killer" in env:
            sup = env["dbd.survivor"].sudo().search_count([])
            ase = env["dbd.killer"].sudo().search_count([])
            perks = env["dbd.perk"].sudo().search_count([])
            tarjetas.append({
                "clave": "dbd", "titulo": "Dead by Daylight", "url": "/dbd", "marca": "DbD",
                "dato": f"{sup} supervivientes · {ase} asesinos · {perks} perks",
                "extra": "Una build aleatoria por si no sabes qué jugar", "extra_url": "/dbd/aleatoria",
            })

        if "ow.hero" in env:  # la web de Overwatch es pública; favoritos solo con su grupo
            heroes = env["ow.hero"].sudo().search([])
            favs = env["ow.hero"]
            if not publico and user.has_group("overwatch.group_ow_user"):
                favs = env["ow.pref"].sudo().search([("user_id", "=", user.id)], limit=1).favorite_ids
            bolsa = favs or heroes
            heroe = dia.choice(bolsa) if bolsa else None
            tarjetas.append({
                "clave": "ow", "titulo": "Overwatch", "url": "/overwatch", "marca": "OW",
                "dato": f"{len(heroes)} héroes" + (f" · {len(favs)} favoritos" if favs else ""),
                "fondo": heroe.background_url if heroe else "",
                "extra": f"Héroe del día: {heroe.name}" if heroe else "",
                "extra_url": f"/overwatch/heroe/{heroe.key}" if heroe else "",
            })

        if "gastos.miembro" in env and not publico and user.has_group("apachas.group_gastos_web"):
            miembros = env["gastos.miembro"].sudo().search(
                [("user_id", "=", user.id), ("grupo_id.active", "=", True)])
            saldo = round(sum(miembros.mapped("saldo")), 2)
            grupos = len(miembros.grupo_id)
            if not grupos:
                dato, tono = "Aún no estás en ningún grupo", ""
            elif saldo > 0:
                dato, tono = f"Te deben {euros(saldo)}", "verde"
            elif saldo < 0:
                dato, tono = f"Debes {euros(saldo)}", "rojo"
            else:
                dato, tono = "Todo en paz, nadie debe nada", ""
            tarjetas.append({
                "clave": "gastos", "titulo": "Apachas", "url": "/apachas", "marca": "€",
                "dato": dato, "tono": tono,
                "extra": f"{grupos} {'grupo' if grupos == 1 else 'grupos'}" if grupos else "",
            })

        if not publico:
            tarjetas += self._inicio_automatizacion(user, hoy)

        # Lo que el usuario se ha ocultado del menú tampoco sale como tarjeta
        ocultos = set() if publico else user.ini_menu_ocultos()
        tarjetas = [t for t in tarjetas if t["url"] not in ocultos]

        # Apartados: sus apps van en su página y en la portada las sustituye una tarjeta por apartado
        if seccion:
            tarjetas = [t for t in tarjetas if t["url"] in SECCIONES[seccion]["apps"]]
        else:
            resumen = []
            for s in (s for s in secciones_de(user) if s["url"] not in ocultos):
                dentro = [t for t in tarjetas if t["url"] in s["apps"]]
                resumen.append({"clave": s["url"].strip("/"), "titulo": s["titulo"], "url": s["url"],
                                "marca": s["marca"], "extra": s["extra"],
                                "dato": " · ".join(t["titulo"] for t in dentro) or "Nada por aquí todavía"})
            sueltas = apps_en_secciones(user)
            tarjetas = resumen + [t for t in tarjetas if t["url"] not in sueltas]
        # Fuera de la red privada (internet), lo personal no existe: ni su tarjeta (red_privada.py)
        tarjetas = [t for t in tarjetas if not oculto_fuera(t["url"])]

        return {
            "publico": publico,
            "seccion": SECCIONES[seccion]["titulo"] if seccion else "",
            "saludo": saludo(ahora.hour),
            "nombre": "" if publico else (user.name or "").split(" ")[0],
            "hora": ahora.strftime("%H:%M"),
            "fecha": f"{DIAS[hoy.weekday()].capitalize()}, {hoy.day} de {MESES[hoy.month - 1]}",
            "tarjetas": tarjetas,
            "menu": [] if publico or seccion else self.inicio_menu(),
        }
