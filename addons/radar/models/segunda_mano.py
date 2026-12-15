import html
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.addons.conectores.models.conectores import deshacer, guardar

_log = logging.getLogger(__name__)

PLATAFORMAS = [("wallapop", "Wallapop"), ("vinted", "Vinted"), ("ambas", "Wallapop y Vinted")]
ESTADOS = [("cualquiera", "Cualquiera"), ("nuevo", "Nuevo"), ("como_nuevo", "Como nuevo / muy bueno"),
           ("bueno", "Bueno"), ("aceptable", "Aceptable")]
ORDEN_ESTADO = {"nuevo": 4, "como_nuevo": 3, "bueno": 2, "aceptable": 1}
FRECUENCIAS = [("15", "Cada 15 minutos"), ("30", "Cada 30 minutos"), ("60", "Cada hora"), ("180", "Cada 3 horas"),
               ("720", "Cada 12 horas"), ("1440", "Una vez al día")]
LIMITES = [("40", "40"), ("60", "60"), ("80", "80"), ("100", "100 (máximo)")]   # el worker no admite más de 100


def normalizar(texto):
    import unicodedata
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return " ".join(texto.lower().split())


class Busqueda(models.Model):
    _name = "segunda.busqueda"
    _description = "Búsqueda guardada de segunda mano"
    _order = "activa desc, name"

    name = fields.Char("Palabras clave", required=True, help="Lo que se escribe en el buscador de la plataforma")
    plataforma = fields.Selection(PLATAFORMAS, required=True, default="ambas")
    precio_min = fields.Float("Precio mínimo")
    precio_max = fields.Float("Precio máximo")
    estado = fields.Selection(ESTADOS, "Estado mínimo", required=True, default="cualquiera",
                              help="Se pide a la plataforma y se comprueba en cada artículo (si lo indica)")
    frecuencia = fields.Selection(FRECUENCIAS, "Revisar", required=True, default="30")
    limite = fields.Selection(LIMITES, "Resultados por plataforma", required=True, default="40",
                              help="Cuántos artículos se piden a cada plataforma en cada revisión")
    todas_palabras = fields.Boolean("Todas las palabras en el título", default=True,
                                    help="Las plataformas devuelven resultados parecidos; con esto solo avisa si el "
                                         "título contiene todas las palabras clave")
    excluir = fields.Char("Excluir palabras", help="Separadas por comas: «roto, piezas, caja vacía»")
    incluir_reservados = fields.Boolean("Avisar de reservados")
    activa = fields.Boolean(default=True)
    avisar = fields.Boolean("Avisar por Telegram", default=True)
    ultima_revision = fields.Datetime(readonly=True)
    proxima_revision = fields.Datetime(readonly=True, default=fields.Datetime.now)
    ultimo_error = fields.Char(readonly=True)
    articulo_ids = fields.One2many("segunda.articulo", "busqueda_id", "Artículos")
    articulo_count = fields.Integer("Artículos", compute="_compute_articulo_count")
    nuevos_count = fields.Integer("Sin ver", compute="_compute_articulo_count")

    @api.depends("articulo_ids.visto")
    def _compute_articulo_count(self):
        for b in self:
            b.articulo_count = len(b.articulo_ids)
            b.nuevos_count = len(b.articulo_ids.filtered(lambda a: not a.visto and a.cumple))

    @api.constrains("precio_min", "precio_max")
    def _check_precios(self):
        for b in self:
            if b.precio_max and b.precio_min > b.precio_max:
                raise UserError("El precio mínimo no puede ser mayor que el máximo")

    # ── Filtro completo ──
    def cumple(self, art):
        """¿El artículo (dict del worker) cumple todo el filtro? Devuelve (bool, motivo)."""
        self.ensure_one()
        precio = art.get("precio")
        if precio is not None:
            if self.precio_min and precio < self.precio_min:
                return False, "precio por debajo"
            if self.precio_max and precio > self.precio_max:
                return False, "precio por encima"
        if self.estado != "cualquiera" and art.get("estado"):
            if ORDEN_ESTADO.get(art["estado"], 0) < ORDEN_ESTADO[self.estado]:
                return False, "estado peor"
        titulo = normalizar(f"{art.get('titulo')} {art.get('descripcion') if not self.todas_palabras else ''}")
        if self.todas_palabras and not all(p in titulo for p in normalizar(self.name).split()):
            return False, "faltan palabras"
        texto = normalizar(f"{art.get('titulo')} {art.get('descripcion')}")
        for palabra in [normalizar(x) for x in (self.excluir or "").split(",") if x.strip()]:
            if palabra in texto:
                return False, f"contiene «{palabra}»"
        if art.get("reservado") and not self.incluir_reservados:
            return False, "reservado"
        return True, ""

    # ── Revisión ──
    def _plataformas(self):
        return ["wallapop", "vinted"] if self.plataforma == "ambas" else [self.plataforma]

    def revisar(self, avisar=True):
        Articulo = self.env["segunda.articulo"]
        worker = self.env["conectores.worker"]
        for b in self:
            primera = not b.articulo_ids   # la primera vez solo se guarda lo que hay: no se avisa de 40 artículos
            nuevos, errores = Articulo, []
            for plat in b._plataformas():
                try:
                    res = worker.llamar(f"/{plat}/buscar", {
                        "texto": b.name, "precio_min": b.precio_min or None, "precio_max": b.precio_max or None,
                        "estado": b.estado, "limite": int(b.limite)})
                except UserError as e:
                    errores.append(f"{plat}: {e}")
                    continue
                existentes = set(Articulo.search([("busqueda_id", "=", b.id), ("plataforma", "=", plat)])
                                 .mapped("id_externo"))
                articulos = res.get("articulos", [])
                ultimo_conocido = max((i for i, art in enumerate(articulos) if art.get("id") in existentes), default=-1)
                for puesto, art in enumerate(articulos):
                    # Más allá de los 40 de siempre y detrás de todo lo conocido: sale por haber ampliado el límite, no
                    # por ser nuevo. Se guarda sin avisar, como en la primera revisión.
                    ya_estaba = primera or (puesto >= int(LIMITES[0][0]) and puesto > ultimo_conocido)
                    if not art.get("id") or art["id"] in existentes:
                        continue
                    existentes.add(art["id"])
                    ok, motivo = b.cumple(art)
                    creado = Articulo.create({
                        "busqueda_id": b.id, "plataforma": plat, "id_externo": art["id"],
                        "name": (art.get("titulo") or "")[:250], "precio": art.get("precio") or 0.0,
                        "estado": art.get("estado") or False, "estado_texto": art.get("estado_texto") or "",
                        "url": art.get("url"), "imagen_url": art.get("imagen"),
                        "descripcion": art.get("descripcion"), "ubicacion": art.get("ubicacion"),
                        "cumple": ok, "motivo_descartado": motivo, "visto": ya_estaba})
                    if not ya_estaba:
                        nuevos |= creado
            ahora = fields.Datetime.now()
            b.write({"ultima_revision": ahora, "ultimo_error": "; ".join(errores)[:250] or False,
                     "proxima_revision": ahora + timedelta(minutes=int(b.frecuencia))})
            if avisar and b.avisar:
                for a in nuevos.filtered("cumple"):
                    a._avisar()
        return True

    def action_revisar(self):
        self.revisar()
        return True

    def action_ver_articulos(self):
        return {"type": "ir.actions.act_window", "name": self.name, "res_model": "segunda.articulo",
                "view_mode": "list,kanban,form", "domain": [("busqueda_id", "=", self.id)],
                "context": {"search_default_cumple": 1}}

    @api.model
    def _cron_revisar(self):
        pendientes = self.search([("activa", "=", True), ("proxima_revision", "<=", fields.Datetime.now())])
        for b in pendientes:
            try:
                b.revisar()
                guardar(self.env)   # lo encontrado y avisado no se pierde si falla la siguiente
            except Exception:  # noqa: BLE001 (una búsqueda rota no para las demás)
                _log.exception("Error revisando la búsqueda %s", b.name)
                deshacer(self.env)


class Articulo(models.Model):
    _name = "segunda.articulo"
    _description = "Artículo encontrado"
    _order = "create_date desc, id desc"

    busqueda_id = fields.Many2one("segunda.busqueda", required=True, ondelete="cascade", index=True)
    plataforma = fields.Selection([("wallapop", "Wallapop"), ("vinted", "Vinted")], required=True)
    id_externo = fields.Char("ID en la plataforma", required=True)
    name = fields.Char("Título", required=True)
    precio = fields.Float()
    estado = fields.Selection(ESTADOS[1:])
    estado_texto = fields.Char("Estado (plataforma)")
    url = fields.Char("Enlace")
    imagen_url = fields.Char("Foto")
    descripcion = fields.Text()
    ubicacion = fields.Char()
    cumple = fields.Boolean("Cumple el filtro", help="Si no, se guardó solo para no volver a evaluarlo")
    motivo_descartado = fields.Char("Descartado por")
    visto = fields.Boolean()
    avisado = fields.Boolean(readonly=True)

    _unico = models.Constraint("UNIQUE (busqueda_id, plataforma, id_externo)",
                               "Ese artículo ya está guardado en esta búsqueda")

    def _avisar(self):
        tg = self.env["conectores.telegram"].con_bot("radar")
        for a in self:
            plat = dict(self._fields["plataforma"].selection)[a.plataforma]
            texto = (f"🛍️ <b>{html.escape(a.name)}</b>\n💶 <b>{a.precio:.2f} €</b> · {plat}"
                     + (f" · {html.escape(a.estado_texto or dict(ESTADOS)[a.estado])}" if a.estado or a.estado_texto else "")
                     + (f" · 📍 {html.escape(a.ubicacion)}" if a.ubicacion else "")
                     + f"\n🔎 {html.escape(a.busqueda_id.name)}")
            botones = [[("Abrir en " + plat, a.url)]] if a.url else None
            if a.imagen_url:
                tg.enviar_foto(a.imagen_url, texto, botones)
            else:
                tg.enviar(texto, botones)
            a.avisado = True

    def action_marcar_visto(self):
        self.write({"visto": True})

    def action_abrir(self):
        self.visto = True
        return {"type": "ir.actions.act_url", "url": self.url, "target": "new"}
