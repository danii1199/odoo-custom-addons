"""Avisos de las apps de los bancos: el móvil reenvía la notificación y aquí se convierte en movimiento.

- `leer_aviso(titulo, texto)`: función pura que decide qué es (gasto, ingreso, duda o nada). Ante la duda, duda.
- `economia.app`: cada app que ha mandado algo. Nueva = solo se apunta su nombre, **no lo que decía**; cuando el
  usuario le pone su cuenta, sus avisos empiezan a contar.
- `economia.aviso`: solo lo que hay que revisar. Al resolverlo se borra: los textos no se guardan.
- `economia.aviso.regla`: «si el aviso contiene X → gasto / ingreso / ignorar» (lo que se va aprendiendo).

Los códigos de verificación se descartan antes que nada y, como la publicidad, no se guardan ni salen en el log."""
import hashlib
import html
import re
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

from odoo import api, fields, models

from odoo.addons.conectores.controllers.web import euros

from .importar import normalizar, numero

MADRID = ZoneInfo("Europe/Madrid")
ACCIONES = [("gasto", "Gasto"), ("ingreso", "Ingreso"), ("ignorar", "Ignorar")]
ESTADOS_APP = [("nueva", "Sin cuenta"), ("activa", "Activa"), ("ignorada", "Ignorada")]

_NUM = r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:[.,]\d{1,2})?"
IMPORTE = re.compile(rf"(?<![\d.,])([+\-−]?)\s?({_NUM})\s?(?:€|eur(?:os?)?\b)|(?:€|\beur)\s?({_NUM})(?![\d])", re.I)
DIVISA = re.compile(rf"{_NUM}\s?(?:usd|gbp|chf|\$|£)|(?:usd|gbp|chf|\$|£)\s?{_NUM}", re.I)
# Todo sobre el texto normalizado (minúsculas y sin acentos)
CODIGO = re.compile(r"\b(codigo|clave|otp|contrasena|token|verificacion|verifica|verificar|no (lo )?compartas|"
                    r"confirma|confirmar|autoriza|autorizar|firma|firmar|aprueba|aprobar)\b")
NO_HECHO = re.compile(r"\b(denegad[oa]|rechazad[oa]|no se ha podido|no hemos podido|fallid[oa]|te (ha )?solicita(do)?|"
                      r"te pide|solicitud de bizum)\b")
RARO = re.compile(r"\b(anulad[oa]|cancelad[oa]|pendiente|retenid[oa]|programad[oa]|proxim[oa]|vence|manana)\b")
GASTO = re.compile(r"\b(has pagado|pagaste|pago|compra|has comprado|cargo|te han cobrado|cobro de|recibo|adeudo|domiciliacion|"
                   r"has enviado|enviaste|bizum enviado|has hecho un bizum|transferencia (emitida|enviada|realizada)|"
                   r"has transferido|retirada|reintegro|has sacado|comision)\b")
INGRESO = re.compile(r"\b(has recibido|recibiste|recibid[oa]|te (ha|han) (enviado|hecho|ingresado|transferido|devuelto)|ingreso|"
                     r"abono|nomina|devolucion|reembolso)\b")
PUBLICIDAD = re.compile(r"\b(consigue|gana|sorteo|oferta|promocion|descubre|aprovecha|solicita|prestamo|financia|"
                        r"invita|hasta|tae|tin|desde|regalo|llevate|contrata|simula)\b")
SALDO = re.compile(r"(saldo|disponible|limite)\D{0,25}$")


def _euros(cifra):
    """«1.200» son mil doscientos (tres cifras tras el punto), no 1,2."""
    return numero(cifra.replace(".", "") if re.fullmatch(r"\d{1,3}(\.\d{3})+", cifra or "") else cifra)


def hoy_madrid():
    """El día de hoy aunque no haya usuario (el móvil y Telegram entran sin sesión, y sin zona horaria)."""
    return datetime.now(MADRID).date()


def _concepto(texto, tipo):
    """Comercio o persona, si se ve claro; si no, el texto del aviso sin importes."""
    patrones = ([r"\b(?:en|a favor de|a)\s+(?!tu\b|su\b|la\b|las\b|el\b)(?=([^\n,;:]+))", r"\bde\s+(?!tu\b|su\b|la\b|el\b)(?=([^\n,;:]+))"]
                if tipo == "gasto" else [r"\bde(?: parte de)?\s+(?!tu\b|su\b|la\b|el\b)(?=([^\n,;:]+))",
                                         r"(?:^|\n)\s*([^\n,;:]+?)\s+te ha\b"])
    limpio = IMPORTE.sub(" § ", texto)
    for patron in patrones:
        for m in re.finditer(patron, limpio, re.I):
            t = re.split(r"\s+(?:con (?:la |tu |el )?(?:tarjeta|movil)|por (?:importe|un|valor|§)|el (?:d[ií]a )?\d|a las|"
                         r"en (?:tu|la) cuenta|desde tu|te ha|ha sido)\b|§|\.\s|\.$|\*{2,}|\(", m.group(1), flags=re.I)[0].strip(" .-·")
            if len(t) > 1 and not re.fullmatch(r"[\d\s/.:*-]+", t):
                return t[:120]
    return re.sub(r"\s+", " ", limpio.replace("§", " ")).strip(" .:-")[:120] or "Aviso del banco"


def leer_aviso(titulo, texto):
    """(clase, importe con signo, concepto). Clase: gasto | ingreso | duda | nada."""
    original = f"{titulo or ''}\n{texto or ''}".strip()
    t = normalizar(original)
    if CODIGO.search(t):
        return "nada", 0.0, ""
    # El primer importe que no sea el saldo que queda
    importes = [(m.group(1), _euros(m.group(2) or m.group(3))) for m in IMPORTE.finditer(original)
                if not SALDO.search(normalizar(original[:m.start()]))]
    gasto, ingreso = bool(GASTO.search(t)), bool(INGRESO.search(t))
    if not importes or not importes[0][1]:
        # Una compra en otra moneda: hay que ponerle los euros a mano
        return ("duda", 0.0, _concepto(original, "gasto")) if DIVISA.search(original) and (gasto or ingreso) else ("nada", 0.0, "")
    signo, importe = importes[0]
    if NO_HECHO.search(t):
        return "nada", 0.0, ""
    publicidad = bool(PUBLICIDAD.search(t))
    if publicidad and not (gasto or ingreso):
        return "nada", 0.0, ""
    tipo = "gasto" if gasto and not ingreso else "ingreso" if ingreso and not gasto else None
    if tipo is None and signo and not publicidad:
        tipo = "ingreso" if signo == "+" else "gasto"
    if tipo is None or publicidad or RARO.search(t) or DIVISA.search(original) or len({i for _s, i in importes}) > 1:
        return "duda", -importe if tipo == "gasto" else importe, _concepto(original, tipo or "gasto")
    return tipo, -importe if tipo == "gasto" else importe, _concepto(original, tipo)


def leer_efectivo(texto):
    """«5 café», «café 5», «+20 Lola», «12,50 € cena» → (importe con signo, concepto); None si no se entiende."""
    t = re.sub(r"\s+", " ", texto or "").strip()
    m = re.fullmatch(rf"([+\-−]?)\s?({_NUM})\s?(?:€|euros?|eur)?\s+(.*[^\W\d_].*)", t, re.I)
    if m:
        signo, cifra, concepto = m.groups()
    else:
        m = re.fullmatch(rf"(.*[^\W\d_].*?)\s+([+\-−]?)\s?({_NUM})\s?(?:€|euros?|eur)?", t, re.I)
        if not m:
            return None
        concepto, signo, cifra = m.groups()
    importe = _euros(cifra)
    if not importe:
        return None
    return (importe if signo == "+" else -importe), concepto.strip()[:200]


class App(models.Model):
    _name = "economia.app"
    _description = "App del móvil que manda avisos"
    _order = "estado desc, name"

    name = fields.Char("Nombre", required=True)
    paquete = fields.Char("Id de la app", required=True, index=True)
    estado = fields.Selection(ESTADOS_APP, default="nueva", required=True)
    cuenta_id = fields.Many2one("economia.cuenta", ondelete="set null")
    ultimo = fields.Datetime("Último aviso", readonly=True)

    _paquete_unico = models.Constraint("UNIQUE (paquete)", "Esa app ya está")


class AvisoRegla(models.Model):
    _name = "economia.aviso.regla"
    _description = "Regla para los avisos del banco"
    _order = "id desc"

    texto = fields.Char("Si el aviso contiene", required=True)
    accion = fields.Selection(ACCIONES, required=True)


class Aviso(models.Model):
    _name = "economia.aviso"
    _description = "Aviso del banco por revisar"
    _order = "fecha desc, id desc"

    app_id = fields.Many2one("economia.app", required=True, ondelete="cascade")
    cuenta_id = fields.Many2one(related="app_id.cuenta_id")
    fecha = fields.Date(required=True)
    texto = fields.Char(required=True)
    importe = fields.Float(help="El que parece; 0 si no hay euros")
    concepto = fields.Char()
    id_externo = fields.Char(required=True, index=True)

    _unico = models.Constraint("UNIQUE (id_externo)", "Ese aviso ya está")

    # ── Token del móvil (solo se guarda su huella) ──
    @api.model
    def nuevo_token(self):
        token = secrets.token_urlsafe(32)
        self.env["ir.config_parameter"].sudo().set_str("economia.avisos_huella", hashlib.sha256(token.encode()).hexdigest())
        return token

    @api.model
    def token_valido(self, token):
        huella = self.env["ir.config_parameter"].sudo().get_str("economia.avisos_huella")
        return bool(token and huella) and secrets.compare_digest(hashlib.sha256(token.encode()).hexdigest(), huella)

    # ── Entrada ──
    @api.model
    def _recibir(self, datos):
        """Un aviso del móvil: `paquete`, `app`, `titulo`, `texto`, `cuando` (ISO, opcional) e `ident` (opcional)."""
        paquete = str(datos.get("paquete") or "").strip()[:200]
        if not paquete:
            return "sin app"
        App = self.env["economia.app"]
        app = App.search([("paquete", "=", paquete)], limit=1)
        if not app:
            app = App.create({"paquete": paquete, "name": str(datos.get("app") or paquete).strip()[:100]})
        if app.estado == "ignorada":
            return "ignorada"
        app.ultimo = fields.Datetime.now()
        if app.estado != "activa" or not app.cuenta_id:
            return "app sin cuenta"
        titulo, texto = str(datos.get("titulo") or "")[:500], str(datos.get("texto") or "")[:2000]
        ahora = datetime.now(MADRID)
        try:
            cuando = datetime.fromisoformat(str(datos.get("cuando") or ""))
            cuando = min(cuando.astimezone(MADRID) if cuando.tzinfo else cuando.replace(tzinfo=MADRID), ahora)
        except (ValueError, OverflowError):
            cuando = ahora
        # Sin identificador, el mismo texto en el mismo minuto es el mismo aviso
        ident = str(datos.get("ident") or "") or f"{paquete}|{titulo}|{texto}|{cuando:%Y-%m-%d %H:%M}"
        externo = "a:" + hashlib.sha256(ident.encode()).hexdigest()[:40]
        Mov = self.env["economia.movimiento"]
        if self.search_count([("id_externo", "=", externo)]) or Mov.search_count([("id_externo", "=", externo)]):
            return "repetido"
        clase, importe, concepto = leer_aviso(titulo, texto)
        junto = normalizar(f"{titulo} {texto}")
        if not CODIGO.search(junto):
            for r in self.env["economia.aviso.regla"].search([]):
                if normalizar(r.texto) in junto:
                    if r.accion == "ignorar":
                        return "nada"
                    if importe:
                        clase, importe = r.accion, -abs(importe) if r.accion == "gasto" else abs(importe)
                    break
        if clase == "nada":
            return "nada"
        if clase == "duda":
            aviso = self.create({"app_id": app.id, "fecha": cuando.date(), "importe": importe, "concepto": concepto,
                                 "texto": " · ".join(x.strip() for x in (titulo, texto) if x.strip())[:500], "id_externo": externo})
            aviso._preguntar()
            return "por revisar"
        self._apuntar(app.cuenta_id, cuando.date(), importe, concepto, externo)
        return clase

    @api.model
    def _apuntar(self, cuenta, fecha, importe, concepto, externo):
        return self.env["economia.movimiento"].create({
            "cuenta_id": cuenta.id, "fecha": fecha, "importe": round(importe, 2), "concepto": concepto or "Aviso del banco",
            "origen": "aviso", "id_externo": externo})

    def _preguntar(self):
        for a in self:
            base = self.env["ir.config_parameter"].sudo().get_str("web.base.url") or ""
            botones = [[("Gasto", f"ec:g:{a.id}"), ("Ingreso", f"ec:i:{a.id}"), ("Ignorar", f"ec:n:{a.id}")]] if a.importe else \
                [[("Ignorar", f"ec:n:{a.id}")]]
            if base.startswith("https"):
                botones.append([("Abrir", f"{base}/economia/avisos")])
            self.env["conectores.telegram"].con_bot("economia").enviar(
                f"🤔 <b>{html.escape(a.cuenta_id.banco or a.app_id.name)}</b>: ¿qué es esto?\n{html.escape(a.texto)}", botones)

    def resolver(self, accion, importe=None, concepto=None):
        """Lo apunta (gasto o ingreso) o lo ignora, y borra el aviso. Devuelve el movimiento, si lo hay."""
        self.ensure_one()
        importe = abs(importe or self.importe)
        mov = self.env["economia.movimiento"]
        if accion != "ignorar":
            if not importe:
                raise ValueError("pon el importe en euros")
            mov = self._apuntar(self.cuenta_id, self.fecha, -importe if accion == "gasto" else importe,
                                concepto or self.concepto, self.id_externo)
        self.unlink()
        return mov

    # ── Efectivo ──
    @api.model
    def _cuenta_efectivo(self):
        Cuenta = self.env["economia.cuenta"]
        return Cuenta.search([("modo", "=", "manual"), ("tipo", "=", "efectivo"), ("activa", "=", True)], limit=1) or \
            Cuenta.create({"name": "Efectivo", "banco": "Efectivo", "modo": "manual", "tipo": "efectivo"})

    # ── Resumen de la noche ──
    @api.model
    def resumen_activo(self):
        return self.env["ir.config_parameter"].sudo().get_str("economia.resumen_noche", "1") == "1"

    @api.model
    def _texto_resumen(self, hoy=None):
        hoy = hoy or hoy_madrid()
        dominio = [("fecha", "=", hoy), ("tipo", "in", ("gasto", "ingreso"))]
        partes = []
        for tipo, n, total in self.env["economia.movimiento"]._read_group(dominio, ["tipo"], ["__count", "importe:sum"]):
            nombre = {"gasto": "gasto", "ingreso": "ingreso"}[tipo] + ("s" if n != 1 else "")
            partes.append(f"{n} {nombre}, {euros(abs(total))}")
        texto = "🌙 Hoy: " + (" · ".join(partes) if partes else "nada apuntado") + "."
        revisar = self.search_count([])
        if revisar:
            texto += f"\n🤔 Por revisar: {revisar}."
        return texto + "\n¿Has gastado algo en efectivo? Escríbelo: «5 café»."

    @api.model
    def _cron_resumen(self):
        Telegram = self.env["conectores.telegram"]
        # Solo con bot propio: al general no se le puede contestar «5 café»
        if self.resumen_activo() and Telegram.bot_propio("economia"):
            base = self.env["ir.config_parameter"].sudo().get_str("web.base.url") or ""
            Telegram.con_bot("economia").enviar(self._texto_resumen(), [[("Ver movimientos", f"{base}/economia/movimientos")]]
                                                if base.startswith("https") else None)
