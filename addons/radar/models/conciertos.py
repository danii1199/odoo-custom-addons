import html
import logging
import re
import unicodedata
from datetime import datetime, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.conectores.models.conectores import deshacer, guardar

_log = logging.getLogger(__name__)

PLATAFORMAS = [("ticketmaster", "Ticketmaster (API oficial)"), ("entradas", "Entradas.com"), ("seetickets", "See Tickets"),
               ("dice", "Dice"), ("wegow", "Wegow"), ("laganzua", "La Ganzúa (agenda)"),
               ("personalizada", "URL personalizada")]
# Rechazan los navegadores automatizados (403 / reto antibots) y no se intenta saltar: no se pueden activar.
BLOQUEADAS = ("entradas", "seetickets", "dice")
# Agendas: publican las fechas, pero no si quedan entradas. El worker las lee como «personalizada».
AGENDAS = {"laganzua": "https://www.laganzua.net/conciertos/entradas-{artista_url}"}
ESTADOS = [("proxima", "Próxima salida"), ("en_venta", "En venta"), ("agotado", "Agotado"),
           ("vigilando_reventa", "Vigilando reventa"), ("reventa", "Reventa / entradas liberadas"),
           ("cancelado", "Cancelado"), ("desconocido", "Sin datos")]
ICONO = {"proxima": "⏳", "en_venta": "🟢", "agotado": "🔴", "vigilando_reventa": "👀", "reventa": "🎟️",
         "cancelado": "⚫", "desconocido": "❔"}


def para_url(texto):
    """«Rosalía y Amigos» → «rosalia-y-amigos»."""
    sin_tildes = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes).strip("-")


def a_fecha(texto):
    """'2027-05-01', '2027-05-01T21:00:00Z', '2027-05-01T21:00:00+02:00' → datetime UTC sin zona (o False)."""
    if not texto:
        return False
    t = str(texto).replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d"):
        try:
            d = datetime.fromisoformat(t) if fmt is None else datetime.strptime(t[:10], fmt)
        except ValueError:
            continue
        if d.tzinfo:
            d = (d - d.utcoffset()).replace(tzinfo=None)
        return d
    return False


class Artista(models.Model):
    _name = "radar.artista"
    _description = "Artista seguido"
    _order = "name"

    name = fields.Char("Artista", required=True)
    ciudad = fields.Char(default="Madrid", required=True)
    activo = fields.Boolean(default=True)
    notas = fields.Char()
    evento_ids = fields.One2many("radar.evento", "artista_id", "Eventos")
    evento_count = fields.Integer(compute="_compute_evento_count")
    ultima_busqueda = fields.Datetime(readonly=True)

    def _compute_evento_count(self):
        for a in self:
            a.evento_count = len(a.evento_ids.filtered(lambda e: not e.descartado))

    def action_buscar(self):
        self.env["radar.evento"]._descubrir(self, self.env["radar.fuente"].search([("activa", "=", True)]))
        return True

    def action_ver_eventos(self):
        return {"type": "ir.actions.act_window", "name": self.name, "res_model": "radar.evento",
                "view_mode": "list,form", "domain": [("artista_id", "=", self.id)]}


class Fuente(models.Model):
    _name = "radar.fuente"
    _description = "Fuente o ticketera"
    _order = "sequence, name"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    plataforma = fields.Selection(PLATAFORMAS, required=True)
    url_busqueda = fields.Char("URL de búsqueda", help="Con {artista} o {artista_url} (en minúsculas y con guiones) y, opcional, {ciudad}. "
                                                        "Vacío = la del conector")
    patron_enlace = fields.Char("Patrón de fichas", help="Expresión regular de los enlaces a fichas de evento a visitar "
                                                         "si la búsqueda no trae los datos")
    activa = fields.Boolean(default=True)
    ultima_revision = fields.Datetime(readonly=True)
    ultimo_error = fields.Char(readonly=True)
    notas = fields.Text()

    def bloqueada(self):
        """Con una URL propia sí se intenta: el bloqueo es el de la búsqueda de la ticketera."""
        self.ensure_one()
        return self.plataforma in BLOQUEADAS and not self.url_busqueda

    def falta_clave(self):
        self.ensure_one()
        return "TICKETMASTER_API_KEY" in (self.ultimo_error or "")

    def _peticion(self, artista):
        """Datos de /entradas/buscar para un artista."""
        self.ensure_one()
        agenda = AGENDAS.get(self.plataforma)
        url = self.url_busqueda or agenda
        return {"plataforma": "personalizada" if agenda else self.plataforma, "artista": artista.name, "ciudad": artista.ciudad,
                "url_busqueda": url.replace("{artista_url}", para_url(artista.name)) if url else None,
                "patron_enlace": self.patron_enlace or None}


class Evento(models.Model):
    _name = "radar.evento"
    _description = "Evento detectado"
    _order = "fecha asc, id desc"

    name = fields.Char("Evento", required=True)
    artista_id = fields.Many2one("radar.artista", required=True, ondelete="cascade", index=True)
    fuente_id = fields.Many2one("radar.fuente", required=True, ondelete="cascade")
    plataforma = fields.Selection(related="fuente_id.plataforma", store=True)
    id_externo = fields.Char("ID en la plataforma", required=True)
    fecha = fields.Datetime()
    recinto = fields.Char()
    ciudad = fields.Char()
    url = fields.Char("Enlace directo")
    estado = fields.Selection(ESTADOS, default="desconocido", required=True)
    precio_desde = fields.Float("Desde (€)")
    venta_inicio = fields.Datetime("Abre la venta")
    vigilar = fields.Boolean()
    descartado = fields.Boolean()
    aviso_previo = fields.Boolean("Aviso de apertura enviado", readonly=True)
    ultima_revision = fields.Datetime(readonly=True)
    ultimo_error = fields.Char(readonly=True)
    historial = fields.Text(readonly=True)

    _unico = models.Constraint("UNIQUE (fuente_id, id_externo)", "Ese evento ya está guardado")

    def vigilable(self):
        """Falso si sale de una agenda: no se puede saber si quedan entradas."""
        self.ensure_one()
        return self.plataforma not in AGENDAS

    def _texto(self, cabecera):
        e = self
        fecha = fields.Datetime.context_timestamp(self, e.fecha).strftime("%d/%m/%Y %H:%M") if e.fecha else "fecha por confirmar"
        return (f"{cabecera}\n<b>{html.escape(e.name)}</b>\n📅 {fecha}"
                + (f" · 📍 {html.escape(e.recinto)}" if e.recinto else "")
                + (f"\n{ICONO[e.estado]} {dict(ESTADOS)[e.estado]} · " if e.vigilable() else "\n🗓 ") + html.escape(e.fuente_id.name)
                + (f" · desde {e.precio_desde:.2f} €" if e.precio_desde else "")
                + (f"\n🛒 Venta: {fields.Datetime.context_timestamp(self, e.venta_inicio).strftime('%d/%m/%Y %H:%M')}"
                   if e.venta_inicio and e.estado == "proxima" else ""))

    def _anotar(self, linea):
        ahora = fields.Datetime.context_timestamp(self, fields.Datetime.now()).strftime("%d/%m %H:%M")
        self.historial = f"{ahora} {linea}\n{self.historial or ''}"[:4000]

    # ── Descubrir: artistas × fuentes ──
    @api.model
    def _descubrir(self, artistas, fuentes):
        worker = self.env["conectores.worker"]
        nuevos = self.browse()
        for fuente in fuentes:
            if fuente.bloqueada():
                continue
            errores = []
            for artista in artistas:
                try:
                    res = worker.llamar("/entradas/buscar", fuente._peticion(artista))
                except UserError as e:
                    errores.append(str(e))
                    continue
                for ev in res.get("eventos", []):
                    if not ev.get("id"):
                        continue
                    existe = self.search([("fuente_id", "=", fuente.id), ("id_externo", "=", str(ev["id"]))], limit=1)
                    vals = {"name": ev.get("nombre") or artista.name, "fecha": a_fecha(ev.get("fecha")),
                            "recinto": ev.get("recinto"), "ciudad": ev.get("ciudad"), "url": ev.get("url"),
                            "precio_desde": ev.get("precio_desde") or 0.0, "venta_inicio": a_fecha(ev.get("venta_inicio"))}
                    if existe:
                        existe.write({k: v for k, v in vals.items() if v})
                    elif vals["fecha"] and self.search_count([
                            ("fuente_id", "=", fuente.id), ("artista_id", "=", artista.id), ("fecha", "=", vals["fecha"])], limit=1):
                        continue   # las agendas repiten a veces el mismo concierto con otro enlace
                    else:
                        nuevos |= self.create({**vals, "artista_id": artista.id, "fuente_id": fuente.id,
                                               "id_externo": str(ev["id"]), "estado": ev.get("estado") or "desconocido"})
                artista.ultima_busqueda = fields.Datetime.now()
            fuente.write({"ultima_revision": fields.Datetime.now(), "ultimo_error": "; ".join(sorted(set(errores)))[:250] or False})
        for e in nuevos:
            e._anotar(f"Detectado ({dict(ESTADOS)[e.estado]})")
            e.env["conectores.telegram"].con_bot("radar").enviar(e._texto(f"🎤 <b>Nueva fecha de {html.escape(e.artista_id.name)}</b>"), [
                [("👀 Vigilar", f"rc:v:{e.id}")] * e.vigilable() + [("🙈 Ignorar", f"rc:i:{e.id}")],
                [("Abrir", e.url)] if e.url else []])
        return nuevos

    @api.model
    def _cron_descubrir(self):
        artistas = self.env["radar.artista"].search([("activo", "=", True)])
        for fuente in self.env["radar.fuente"].search([("activa", "=", True)]):
            try:
                self._descubrir(artistas, fuente)
                guardar(self.env)
            except Exception:  # noqa: BLE001
                _log.exception("Radar: error en la fuente %s", fuente.name)
                deshacer(self.env)

    # ── Vigilar los marcados ──
    def marcar_vigilar(self, vigilar=True):
        for e in self:
            vals = {"vigilar": vigilar, "descartado": not vigilar and e.descartado}
            if vigilar and e.estado == "agotado":
                vals["estado"] = "vigilando_reventa"
            e.write(vals)
            e._anotar("Vigilando" if vigilar else "Sin vigilar")

    def comprobar(self):
        worker = self.env["conectores.worker"]
        ahora = fields.Datetime.now()
        for e in self:
            # Aviso 30 minutos antes de que abra la venta
            if e.venta_inicio and not e.aviso_previo and ahora <= e.venta_inicio <= ahora + timedelta(minutes=30):
                e.env["conectores.telegram"].con_bot("radar").enviar(e._texto("⏰ <b>¡La venta abre en menos de 30 minutos!</b>"),
                                                    [[("Ir a la venta", e.url)]] if e.url else None)
                e.aviso_previo = True
            try:
                r = worker.llamar("/entradas/estado", {"url": e.url, "plataforma": e.plataforma, "id_externo": e.id_externo})
            except UserError as err:
                e.write({"ultima_revision": ahora, "ultimo_error": str(err)[:250]})
                continue
            nuevo = r.get("estado") or "desconocido"
            vals = {"ultima_revision": ahora, "ultimo_error": False}
            if r.get("venta_inicio"):
                vals["venta_inicio"] = a_fecha(r["venta_inicio"])
            antes = e.estado
            destino, aviso = e._transicion(antes, nuevo)
            if destino != antes:
                vals["estado"] = destino
            e.write(vals)
            if destino != antes:
                e._anotar(f"{dict(ESTADOS)[antes]} → {dict(ESTADOS)[destino]}")
            if aviso:
                e.env["conectores.telegram"].con_bot("radar").enviar(e._texto(aviso), [[("🎟️ Ir a comprar", e.url)]] if e.url else None)

    @api.model
    def _transicion(self, antes, nuevo):
        """Estado nuevo según lo que ve el worker y aviso a mandar (o None). Un evento agotado y vigilado pasa a
        «vigilando reventa»; si después aparecen entradas, es que se liberaron o hay reventa oficial."""
        if nuevo == "desconocido" or nuevo == antes:
            return antes, None
        if nuevo == "cancelado":
            return "cancelado", "⚫ <b>Evento cancelado</b>"
        if nuevo == "agotado":
            if antes == "vigilando_reventa":
                return antes, None
            return "vigilando_reventa", "🔴 <b>Agotado</b>: sigo vigilando por si liberan entradas o sale la reventa oficial"
        if nuevo in ("en_venta", "reventa"):
            if antes in ("agotado", "vigilando_reventa", "reventa"):
                return "reventa", "🎟️ <b>¡Hay entradas otra vez!</b> (liberadas o reventa oficial)"
            if nuevo == "reventa":
                return "reventa", "🎟️ <b>Reventa oficial disponible</b>"
            return "en_venta", "🟢 <b>¡Ya están a la venta!</b>"
        if nuevo == "proxima":
            return "proxima", None
        return antes, None

    @api.model
    def _cron_vigilar(self):
        ahora = fields.Datetime.now()
        for e in self.search([("vigilar", "=", True), ("estado", "!=", "cancelado"), "|", ("fecha", "=", False),
                              ("fecha", ">=", ahora)]):
            try:
                e.comprobar()
                guardar(self.env)
            except Exception:  # noqa: BLE001
                _log.exception("Radar: error vigilando %s", e.name)
                deshacer(self.env)

    def action_vigilar(self):
        self.marcar_vigilar(True)

    def action_dejar(self):
        self.marcar_vigilar(False)

    def action_comprobar(self):
        self.comprobar()
        return True
