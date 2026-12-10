"""Mapas de la cola normal desde OverFast API (`/maps`, en español), para «En partida».

Solo los de uso «standard» y de los modos de partida rápida y competitiva (models/map.py: MODES); los de arcade,
Stadium o el campo de tiro no se guardan. Por `key`: se crean los nuevos y se actualizan nombre, modo, ubicación y
captura (si OverFast no la tiene, la de la página del mapa en la wiki de Weird Gloop, enlazada como los
cosméticos); nunca se borran (uno que sale de la rotación se queda: se archiva a mano si estorba). Un mapa nuevo es una
novedad («Mapa nuevo»), salvo en la primera carga. Al crearlo se le ponen sus rasgos (services/partida.py)."""
import logging

import requests

from odoo import fields

from ..models.map import MODES
from . import partida, wiki
from .importer import LOCALE, OVERFAST, USER_AGENT

_logger = logging.getLogger(__name__)


def descargar():
    """[{key, name, mode, location, screenshot_url}] de los mapas que interesan. Si OverFast no tiene la captura de
    un mapa (los más nuevos: Grímsvötn, Neon Junction), la imagen de su página en la wiki."""
    http = requests.Session()
    http.headers["User-Agent"] = USER_AGENT
    r = http.get(f"{OVERFAST}/maps", params={"locale": LOCALE}, timeout=30)
    r.raise_for_status()
    mapas = filtrar(r.json())
    try:
        nombres_en = {m["key"]: m["name"] for m in http.get(f"{OVERFAST}/maps", timeout=30).json()}
        faltan = [m for m in mapas if not _existe(http, m["screenshot_url"])]
        if faltan:
            imagenes = imagenes_wiki(wiki.nueva_sesion(), [nombres_en.get(m["key"], m["name"]) for m in faltan])
            for m in faltan:
                m["screenshot_url"] = imagenes.get(nombres_en.get(m["key"], m["name"])) or m["screenshot_url"]
    except requests.RequestException as e:  # sin la wiki, se quedan las de OverFast
        _logger.warning("Overwatch: imágenes de mapas de la wiki: %s", e)
    return mapas


def _existe(http, url):
    if not url:
        return False
    try:
        return http.head(url, timeout=15, allow_redirects=True).status_code == 200
    except requests.RequestException:
        return True  # sin saberlo, mejor no cambiarla


def imagenes_wiki(session, nombres):
    """{nombre: URL} de la imagen principal de la página de cada mapa en la wiki (prop=pageimages)."""
    res = {}
    for i in range(0, len(nombres), 50):
        datos = wiki._api(session, action="query", redirects=1, prop="pageimages", piprop="original",
                          titles="|".join(nombres[i:i + 50]))
        q = datos.get("query", {})
        alias = {d["to"]: d["from"] for d in q.get("redirects", []) + q.get("normalized", [])}
        for page in q.get("pages", []):
            url = (page.get("original") or {}).get("source")
            if url:
                titulo = page["title"]
                res[alias.get(titulo, titulo)] = url
    return res


def filtrar(lista):
    modos = dict(MODES)
    res = []
    for m in lista:
        if "standard" not in (m.get("uses") or []):
            continue
        mode = next((g for g in m.get("gamemodes") or [] if g in modos), None)
        if mode and m.get("key") and m.get("name"):
            res.append({"key": m["key"], "name": m["name"], "mode": mode, "location": m.get("location") or "",
                        "screenshot_url": m.get("screenshot") or ""})
    return res


def guardar(env, mapas, batch=None):
    """Crea o actualiza los mapas. Devuelve {"new": n, "updated": n}."""
    Map = env["ow.map"].with_context(active_test=False)
    batch = batch or fields.Datetime.to_string(fields.Datetime.now())
    primera = not Map.search_count([])
    existentes = {m.key: m for m in Map.search([])}
    nombres = dict(MODES)
    res = {"new": 0, "updated": 0}
    for d in mapas:
        m = existentes.get(d["key"])
        if m:
            cambios = {k: v for k, v in d.items() if k != "key" and (m[k] or "") != v}
            if cambios:
                m.write(cambios)
                res["updated"] += 1
            continue
        m = Map.create(d)
        res["new"] += 1
        if not primera:
            env["ow.change"].create({"batch": batch, "kind": "map_new", "what": f"Mapa nuevo: {m.name}",
                                     "new_value": nombres[m.mode]})
    partida.sembrar(env)
    return res


def importar(env, batch=None):
    return guardar(env, descargar(), batch)


def actualizar(env, batch, errores):
    """Para el botón, la búsqueda diaria y el asistente: mapas de internet y datos de partida de los héroes nuevos.
    Un fallo de OverFast se apunta en `errores` sin tirar lo demás (y los héroes nuevos reciben sus datos igual)."""
    try:
        with env.cr.savepoint():
            return importar(env, batch)
    except Exception as e:  # noqa: BLE001
        errores.append(f"mapas: {e}")
        partida.sembrar(env)
