"""Ayudas para las páginas web privadas de los módulos de automatización (/coche, /radar, /cuotas…).

Cada página solo existe para quien tiene el grupo de su módulo: a los demás (internos sin el grupo, portal, sin
sesión) se les responde 404, igual que a una dirección inventada (como en rutifuerta y solicitudes_ig).

Todo se gestiona desde el sitio web (norma del usuario): altas, ediciones y borrados van por formularios POST (con
CSRF, lo comprueba Odoo en las rutas `website=True`) que vuelven a la página con un aviso (patrón POST → GET)."""
import base64
import html
from urllib.parse import quote, urlencode

import psycopg2
from markupsafe import Markup
from werkzeug.exceptions import NotFound

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request


def exigir(grupo):
    """404 si el usuario no tiene el grupo (xmlid). Devuelve el env del usuario."""
    user = request.env.user
    if user._is_public() or not user.has_group(grupo):
        raise NotFound()
    return request.env


def registro(env, modelo, ident):
    """El registro `ident` de `modelo` (404 si no existe o no se puede leer)."""
    try:
        rec = env[modelo].browse(int(ident or 0)).exists()
    except (TypeError, ValueError):
        rec = None
    if not rec:
        raise NotFound()
    return rec


# ── Formato español ──
def numero(valor, decimales=2):
    """1234.5 → «1.234,50»."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def euros(valor, decimales=2):
    return f"{numero(valor, decimales)} €"


def fecha(valor, hora=False):
    """Fecha (o fecha y hora en la zona del usuario) en formato español."""
    if not valor:
        return ""
    if hora:
        return fields.Datetime.context_timestamp(request.env.user, valor).strftime("%d/%m/%Y %H:%M")
    return valor.strftime("%d/%m/%Y")


def decimal_campo(valor, decimales=2):
    """Valor para un <input> de texto decimal: 45.3 → «45,3»; 0 → «»."""
    if not valor:
        return ""
    return f"{valor:.{decimales}f}".rstrip("0").rstrip(".").replace(".", ",")


# ── Lectura de formularios ──
def leer_numero(texto):
    """«45,3», «1.234,5» o «45.3» → float; vacío → 0. ValueError si no es un número."""
    texto = str(texto or "").strip().replace(" ", "").replace("€", "")
    # Un punto solo es decimal («1.459» €/litro), no separador de miles
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto) if texto else 0.0
    except ValueError:
        raise ValueError(f"«{texto}» no es un número") from None


def leer_entero(texto):
    return int(round(leer_numero(texto)))


def leer_fecha(texto):
    """«2026-12-09» (input date) → date; vacío → False."""
    texto = str(texto or "").strip()
    if not texto:
        return False
    try:
        return fields.Date.to_date(texto)
    except ValueError:
        raise ValueError(f"«{texto}» no es una fecha") from None


def leer_texto(texto, largo=200):
    return str(texto or "").strip()[:largo]


def leer_opcion(texto, opciones, defecto=None):
    """Valor de un <select> que tiene que estar entre `opciones` (lista de (clave, nombre) o claves)."""
    claves = [o[0] if isinstance(o, (list, tuple)) else o for o in opciones]
    if texto in claves:
        return texto
    if defecto is not None:
        return defecto
    raise ValueError("opción no válida")


def leer_archivo(archivo):
    """FileStorage de un <input type=file> → (base64 en str, nombre) o (None, None) si no se subió nada. (Un campo
    Binary de Odoo 20 acepta str base64 o BinaryValue, no bytes.)"""
    if not archivo or not getattr(archivo, "filename", None):
        return None, None
    contenido = archivo.read()
    if not contenido:
        return None, None
    return base64.b64encode(contenido).decode(), archivo.filename[:200]


# ── Respuestas ──
def volver(url, aviso=None):
    """Redirección tras un POST (patrón POST → GET) con un aviso opcional que muestra la plantilla común."""
    if aviso:
        url += ("&" if "?" in url else "?") + "aviso=" + quote(aviso)
    return request.redirect(url)


def mensaje_error(e):
    if isinstance(e, psycopg2.IntegrityError):
        return "ya existe uno igual o falta un dato obligatorio"
    return str(e.args[0] if e.args else e)


def intentar(url, funcion, aviso="Guardado"):
    """Ejecuta `funcion()` (alta, edición, borrado…) en un savepoint y vuelve a `url` con `aviso` (texto o función
    del resultado). Si los datos no valen, no se guarda nada y vuelve con el motivo."""
    env = request.env
    try:
        with env.cr.savepoint():
            res = funcion()
            env.flush_all()
    except (ValueError, UserError, ValidationError, AccessError, psycopg2.IntegrityError) as e:
        env.invalidate_all()
        return volver(url, f"No se ha guardado: {mensaje_error(e)}")
    return volver(url, aviso(res) if callable(aviso) else aviso)


def grafico(puntos, unidad="", decimales=2):
    """Gráfico de línea sencillo en SVG (sin JS) para `puntos` = [(fecha, valor)] en orden. Markup o «»."""
    puntos = [(f, v) for f, v in puntos if v]
    if len(puntos) < 2:
        return ""
    ancho, alto, margen = 600, 180, 24
    valores = [v for _f, v in puntos]
    minimo, maximo = min(valores), max(valores)
    rango = (maximo - minimo) or 1.0
    paso = (ancho - 2 * margen) / (len(puntos) - 1)
    coords = [(margen + i * paso, alto - margen - (v - minimo) / rango * (alto - 2 * margen))
              for i, (_f, v) in enumerate(puntos)]
    linea = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    circulos = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5"><title>{html.escape(fecha(f))}: '
        f'{numero(v, decimales)} {html.escape(unidad)}</title></circle>'
        for (x, y), (f, v) in zip(coords, puntos))
    etiqueta = lambda v: html.escape(f"{numero(v, decimales)} {unidad}".strip())  # noqa: E731
    return Markup(
        f'<figure class="cx-grafico"><svg viewBox="0 0 {ancho} {alto}" role="img" '
        f'aria-label="Evolución de {etiqueta(valores[0])} a {etiqueta(valores[-1])}">'
        f'<line x1="{margen}" y1="{alto - margen}" x2="{ancho - margen}" y2="{alto - margen}" class="cx-eje"/>'
        f'<polyline points="{linea}"/>{circulos}'
        f'<text x="{margen}" y="14">máx. {etiqueta(maximo)}</text>'
        f'<text x="{ancho - margen}" y="14" text-anchor="end">mín. {etiqueta(minimo)}</text>'
        f'<text x="{margen}" y="{alto - 4}">{html.escape(fecha(puntos[0][0]))}</text>'
        f'<text x="{ancho - margen}" y="{alto - 4}" text-anchor="end">{html.escape(fecha(puntos[-1][0]))}</text>'
        f'</svg></figure>')


# ── Paginador ──
POR_PAGINA = 20


def direccion(ruta, params, claves):
    """`ruta` con los parámetros de `claves` que traiga la petición: la propia página, para volver a ella tras un POST."""
    elegidos = {c: params[c] for c in claves if params.get(c)}
    return f"{ruta}?{urlencode(elegidos)}" if elegidos else ruta


def paginar(ruta, total, params, parametro="pagina", conservar=(), ancla="", por_pagina=POR_PAGINA):
    """Datos de un listado por páginas para `conectores.web_paginador`; `offset` y `limit` son para el search().
    `params`: los de la petición; `conservar`: los que siguen en los enlaces (orden, la página de otro listado…);
    `ancla`: id del bloque, para caer en él al cambiar de página. Una página que no existe lleva a la más cercana
    (p. ej. al quitar lo último que quedaba en la última)."""
    paginas = max(1, -(-total // por_pagina))
    texto = str(params.get(parametro) or "")
    pagina = int(texto) if texto.isascii() and texto.isdigit() and len(texto) < 10 else 1
    pagina = min(max(pagina, 1), paginas)

    def url(n):
        otros = {c: params[c] for c in conservar if params.get(c)}
        return f"{ruta}?{urlencode({**otros, parametro: n})}" + (f"#{ancla}" if ancla else "")

    # 1 … 4 [5] 6 … 12; None es el hueco
    visibles = sorted({1, paginas, *range(max(1, pagina - 1), min(paginas, pagina + 1) + 1)})
    numeros = []
    for n in visibles:
        if numeros and n - numeros[-1][0] > 1:
            numeros.append((n, None))
        numeros.append((n, url(n)))
    offset = (pagina - 1) * por_pagina
    return {"pagina": pagina, "paginas": paginas, "total": total, "offset": offset, "limit": por_pagina,
            "desde": offset + 1 if total else 0, "hasta": min(offset + por_pagina, total), "numeros": numeros,
            "anterior": url(pagina - 1) if pagina > 1 else None, "siguiente": url(pagina + 1) if pagina < paginas else None,
            "elegida": bool(params.get(parametro))}


def secciones_visibles(secciones, actual=None):
    """Las partes de la app sin las que el usuario se haya ocultado en «Personalizar menú» (inicio_web, si está). La
    actual sale siempre; si las ha ocultado todas, salen todas (la app no puede quedarse sin entrada)."""
    user = request.env.user
    ocultas = user.ini_menu_ocultos() if hasattr(user, "ini_menu_ocultos") else set()
    return [s for s in secciones if s[0] == actual or s[0] not in ocultas] or secciones


def valores(**kw):
    """Valores comunes para las plantillas: los formateadores y el aviso de la redirección."""
    if kw.get("secciones"):
        kw["secciones"] = secciones_visibles(kw["secciones"], kw.get("seccion"))
    return {"numero": numero, "euros": euros, "fecha": fecha, "decimal_campo": decimal_campo,
            "aviso": (request.params.get("aviso") or "")[:300],
            "es_admin": request.env.user.has_group("base.group_system"), **kw}
