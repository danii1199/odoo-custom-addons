"""Cuentas y conexiones con los bancos.

- `economia.conexion`: un permiso con un banco por Enable Banking (sesión, válido hasta…). Renovarlo = conectar otra
  vez (en los bancos de Redsys, una sesión nueva anula la anterior).
- `economia.cuenta`: una cuenta con su saldo. `modo`: `api` (viene del banco), `extracto` (se sube el archivo del
  banco) o `manual` (efectivo, hucha…: su saldo lo mueven los movimientos que se apuntan a mano). `banco` agrupa las
  cuentas para ver cada banco por separado y la suma de todos.
- `economia.saldo`: saldo de cada cuenta por día (para la evolución)."""
import html
import logging
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.conectores.models.conectores import deshacer, guardar

from .importar import leer_extracto

_log = logging.getLogger(__name__)

TIPOS_CUENTA = [("corriente", "Cuenta corriente"), ("ahorro", "Ahorro"), ("inversion", "Inversión"),
                ("efectivo", "Efectivo"), ("otro", "Otro")]
MODOS = [("api", "Conectada al banco"), ("extracto", "Con extractos"), ("manual", "A mano")]
# Saldo preferido de los que da el banco: disponible al cierre, disponible, contable…
PREFERENCIA_SALDO = ["CLAV", "ITAV", "XPCD", "CLBD", "ITBD", "OPAV", "OPBD", "PRCD", "INFO", "OTHR"]
DIAS_PRIMERA_CARGA = 90
DIAS_SOLAPE = 7   # al sincronizar se vuelve a pedir una semana para recoger lo que el banco apunta con retraso


def elegir_saldo(saldos):
    """(importe, fecha) del saldo más útil de los que devuelve el banco."""
    if not saldos:
        return None, None
    saldos = sorted(saldos, key=lambda s: PREFERENCIA_SALDO.index(s.get("balance_type"))
                    if s.get("balance_type") in PREFERENCIA_SALDO else 99)
    s = saldos[0]
    return float(s["balance_amount"]["amount"]), s.get("reference_date")


class Conexion(models.Model):
    _name = "economia.conexion"
    _description = "Permiso con un banco (Enable Banking)"
    _order = "name"

    name = fields.Char("Banco", required=True, help="Nombre del banco, tal como sale en Enable Banking")
    estado = fields.Selection([("pendiente", "Esperando al banco"), ("activa", "Activa"), ("caducada", "Caducada"),
                               ("error", "Con error")], default="pendiente", required=True)
    session_id = fields.Char(readonly=True, copy=False)
    token_estado = fields.Char(readonly=True, copy=False, index=True)
    valido_hasta = fields.Datetime("Permiso válido hasta", readonly=True)
    dias_restantes = fields.Integer(compute="_compute_dias_restantes")
    ultimo_error = fields.Char(readonly=True)
    avisado_caducidad = fields.Boolean(readonly=True)
    cuenta_ids = fields.One2many("economia.cuenta", "conexion_id", "Cuentas")

    @api.depends("valido_hasta")
    def _compute_dias_restantes(self):
        ahora = fields.Datetime.now()
        for c in self:
            c.dias_restantes = (c.valido_hasta - ahora).days if c.valido_hasta else 0

    @api.model
    def bancos_conocidos(self):
        """Bancos que ya tiene el usuario (permisos y cuentas que no son a mano), para sugerirlos al conectar."""
        cuentas = self.env["economia.cuenta"].with_context(active_test=False).search([("modo", "!=", "manual")])
        return sorted(set(self.search([]).mapped("name")) | set(cuentas.mapped("banco")))

    def iniciar(self, url_vuelta):
        """Pide el permiso al banco: devuelve la URL del banco donde el usuario lo da."""
        self.ensure_one()
        self.write({"token_estado": secrets.token_urlsafe(24), "estado": "pendiente" if not self.session_id else self.estado})
        return self.env["economia.banco"].iniciar(self.name, self.token_estado, url_vuelta)

    def completar(self, codigo):
        """Vuelta del banco con el código: crea la sesión y da de alta o actualiza sus cuentas."""
        self.ensure_one()
        anterior = self.session_id
        r = self.env["economia.banco"].crear_sesion(codigo)
        hasta = (r.get("access") or {}).get("valid_until")
        self.write({"session_id": r["session_id"], "estado": "activa", "ultimo_error": False, "token_estado": False,
                    "avisado_caducidad": False,
                    "valido_hasta": fields.Datetime.to_datetime(hasta[:19].replace("T", " ")) if hasta else False})
        Cuenta = self.env["economia.cuenta"].with_context(active_test=False)
        cuentas = Cuenta
        for a in r.get("accounts") or []:
            iban = (a.get("account_id") or {}).get("iban")
            huella = a.get("identification_hash")
            # Al renovar, el banco da uids nuevos: se reconoce la cuenta por su huella o su IBAN
            cuenta = Cuenta.search([("conexion_id", "=", self.id), "|", ("uid", "=", a["uid"]),
                                    "|", ("huella", "=", huella or "-"), ("iban", "=", iban or "-")], limit=1)
            vals = {"uid": a["uid"], "huella": huella, "conexion_id": self.id, "modo": "api", "banco": self.name,
                    "moneda": a.get("currency") or "EUR", "ultimo_error": False}
            if iban:
                vals["iban"] = iban
            if cuenta:
                cuenta.write(vals)
            else:
                nombre = a.get("name") or a.get("product") or (iban and f"{self.name} ···{iban[-4:]}") or self.name
                tipo = "ahorro" if a.get("cash_account_type") == "SVGS" else "corriente"
                cuenta = Cuenta.create({**vals, "name": nombre, "tipo": tipo})
            cuentas |= cuenta
        if anterior and anterior != self.session_id:
            try:
                self.env["economia.banco"].cerrar_sesion(anterior)
            except UserError:
                pass   # si ya no existe, da igual
        return cuentas

    def marcar_error(self, motivo):
        caducada = any(t in (motivo or "").lower() for t in ("expired", "caduc", "revoked", "401", "403", "invalid session"))
        self.write({"estado": "caducada" if caducada else "error", "ultimo_error": (motivo or "")[:250]})


class Cuenta(models.Model):
    _name = "economia.cuenta"
    _description = "Cuenta (banco, ahorro o efectivo)"
    _order = "banco, sequence, name"

    name = fields.Char("Nombre", required=True)
    sequence = fields.Integer(default=10)
    banco = fields.Char("Banco", required=True, default="Efectivo",
                        help="Agrupa las cuentas: cada banco por separado y la suma de todos")
    modo = fields.Selection(MODOS, default="manual", required=True)
    tipo = fields.Selection(TIPOS_CUENTA, default="corriente", required=True)
    iban = fields.Char("IBAN")
    moneda = fields.Char(default="EUR")
    saldo = fields.Float()
    saldo_fecha = fields.Datetime("Saldo a fecha")
    activa = fields.Boolean(default=True)
    incluir = fields.Boolean("Contar en el total", default=True)
    conexion_id = fields.Many2one("economia.conexion", ondelete="set null", readonly=True)
    uid = fields.Char("Id en Enable Banking", readonly=True, copy=False)
    huella = fields.Char(readonly=True, copy=False)
    ultima_sincronizacion = fields.Datetime(readonly=True)
    ultimo_error = fields.Char(readonly=True)
    ultimo_extracto = fields.Datetime(readonly=True)
    recordado_extracto = fields.Char(readonly=True, help="Mes (AAAA-MM) en que ya se recordó subir el extracto")
    movimiento_ids = fields.One2many("economia.movimiento", "cuenta_id", "Movimientos")

    _uid_unico = models.Constraint("UNIQUE (uid)", "Esa cuenta del banco ya está dada de alta")

    def _apuntar_saldo(self):
        """Guarda el saldo de hoy en el histórico (uno por cuenta y día)."""
        Saldo = self.env["economia.saldo"]
        hoy = fields.Date.context_today(self)
        for c in self:
            s = Saldo.search([("cuenta_id", "=", c.id), ("fecha", "=", hoy)], limit=1)
            if s:
                s.saldo = c.saldo
            else:
                Saldo.create({"cuenta_id": c.id, "fecha": hoy, "saldo": c.saldo})

    def poner_saldo(self, saldo):
        self.write({"saldo": saldo, "saldo_fecha": fields.Datetime.now()})
        self._apuntar_saldo()

    def sincronizar(self):
        """Saldo y movimientos nuevos de las cuentas conectadas. Los errores quedan en la cuenta y en su conexión."""
        Banco = self.env["economia.banco"]
        Mov = self.env["economia.movimiento"]
        nuevos = Mov
        hoy = fields.Date.context_today(self)
        for c in self.filtered(lambda c: c.modo == "api" and c.uid and c.activa):
            try:
                saldo, _fecha = elegir_saldo(Banco.saldos(c.uid))
                ultima = Mov.search([("cuenta_id", "=", c.id), ("origen", "=", "banco")], order="fecha desc", limit=1)
                desde = (ultima.fecha - timedelta(days=DIAS_SOLAPE)) if ultima else hoy - timedelta(days=DIAS_PRIMERA_CARGA)
                nuevos |= Mov._desde_banco(c, Banco.movimientos(c.uid, desde))
            except UserError as e:
                motivo = str(e.args[0] if e.args else e)
                c.write({"ultimo_error": motivo[:250], "ultima_sincronizacion": fields.Datetime.now()})
                c.conexion_id.marcar_error(motivo)
                continue
            vals = {"ultimo_error": False, "ultima_sincronizacion": fields.Datetime.now()}
            if saldo is not None:
                vals.update(saldo=saldo, saldo_fecha=fields.Datetime.now())
            c.write(vals)
            c._apuntar_saldo()
            if c.conexion_id.estado != "activa":
                c.conexion_id.write({"estado": "activa", "ultimo_error": False})
        return nuevos

    def importar_extracto(self, nombre, contenido):
        """Movimientos de un extracto descargado del banco (Excel, CSV o Norma 43). Devuelve un resumen."""
        self.ensure_one()
        filas, saldo = leer_extracto(nombre, contenido)
        if not filas:
            raise UserError("No he encontrado movimientos en el archivo (¿es el extracto de movimientos?)")
        nuevos = self.env["economia.movimiento"]._desde_extracto(self, filas)
        if saldo is not None and self.modo != "api":
            self.poner_saldo(saldo)
        self.ultimo_extracto = fields.Datetime.now()
        return {"leidos": len(filas), "nuevos": len(nuevos), "saldo": saldo}

    @api.model
    def bancos(self):
        """Nombres de banco con cuentas activas, para el selector «Todos · un banco · otro…»."""
        return sorted(set(self.search([("activa", "=", True)]).mapped("banco")))

    @api.model
    def _cron_sincronizar(self):
        for c in self.search([("modo", "=", "api"), ("activa", "=", True), ("conexion_id.estado", "in", ("activa", "error"))]):
            try:
                c.sincronizar()
                guardar(self.env)
            except Exception:  # noqa: BLE001 (una cuenta rota no para las demás)
                _log.exception("Error sincronizando la cuenta %s", c.name)
                deshacer(self.env)

    @api.model
    def _recordar_extractos(self, hoy):
        """Una vez al mes, por Telegram: las cuentas con extractos a las que este mes no se les ha subido ninguno."""
        inicio, mes = hoy.replace(day=1), f"{hoy:%Y-%m}"
        faltan = self.search([("modo", "=", "extracto"), ("activa", "=", True)]).filtered(
            lambda c: c.recordado_extracto != mes and c.create_date.date() < inicio
            and not (c.ultimo_extracto and c.ultimo_extracto.date() >= inicio))
        if not faltan:
            return
        base = self.env["ir.config_parameter"].sudo().get_str("web.base.url") or ""
        texto = ("📄 Toca subir el extracto del mes pasado para cuadrar lo que falte:\n"
                 + "\n".join(f"· {html.escape(c.banco)} · {html.escape(c.name)}" for c in faltan))
        if self.env["conectores.telegram"].con_bot("economia").enviar(
                texto, [[("Subir extracto", f"{base}/economia/cuentas")]] if base.startswith("https") else None):
            faltan.recordado_extracto = mes

    @api.model
    def _avisar_caducidad(self, hoy):
        """Aviso por Telegram una semana antes de que caduque el permiso con un banco (o al caducar)."""
        base = self.env["ir.config_parameter"].sudo().get_str("web.base.url") or ""
        limite = fields.Datetime.to_datetime(hoy) + timedelta(days=7)
        for c in self.env["economia.conexion"].search([("avisado_caducidad", "=", False), "|",
                                                       ("estado", "=", "caducada"), "&", ("estado", "=", "activa"),
                                                       ("valido_hasta", "<=", limite)]):
            if c.estado == "caducada":
                texto = f"🏦 <b>{html.escape(c.name)}</b>: el permiso para leer tus cuentas ha caducado. Renuévalo para seguir viendo saldos y movimientos."
            else:
                texto = (f"🏦 <b>{html.escape(c.name)}</b>: el permiso para leer tus cuentas caduca en {max(c.dias_restantes, 0)} "
                         "días. Renuévalo desde Economía → Cuentas.")
            if self.env["conectores.telegram"].con_bot("economia").enviar(texto, [[("Renovar", f"{base}/economia/cuentas")]] if base.startswith("https") else None):
                c.avisado_caducidad = True


class Saldo(models.Model):
    _name = "economia.saldo"
    _description = "Saldo de una cuenta por día"
    _order = "fecha desc"

    cuenta_id = fields.Many2one("economia.cuenta", required=True, ondelete="cascade", index=True)
    fecha = fields.Date(required=True, index=True)
    saldo = fields.Float()

    _unico = models.Constraint("UNIQUE (cuenta_id, fecha)", "Ya hay saldo de ese día")


class Diario(models.AbstractModel):
    """Tarea diaria de Economía: saldo del día de cada cuenta (evolución), avisos de recibos, presupuesto y permisos
    de los bancos por caducar."""
    _name = "economia.diario"
    _description = "Economía: tarea diaria"

    @api.model
    def _cron(self):
        hoy = fields.Date.context_today(self)
        pasos = (("saldos", lambda: self.env["economia.cuenta"].search([("activa", "=", True)])._apuntar_saldo()),
                 ("recibos", lambda: self.env["economia.recibo"]._avisar(hoy)),
                 ("presupuesto", lambda: self.env["economia.categoria"]._avisar_presupuesto(hoy)),
                 ("permisos", lambda: self.env["economia.cuenta"]._avisar_caducidad(hoy)),
                 ("extractos", lambda: self.env["economia.cuenta"]._recordar_extractos(hoy)))
        for nombre, paso in pasos:
            try:
                paso()
                guardar(self.env)
            except Exception:  # noqa: BLE001 (un paso roto no para los demás)
                _log.exception("Economía: falló el paso diario «%s»", nombre)
                deshacer(self.env)
