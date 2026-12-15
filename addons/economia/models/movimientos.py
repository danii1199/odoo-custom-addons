"""Movimientos (gastos e ingresos), sus categorías con presupuesto y las reglas que los clasifican solos.

- `economia.movimiento`: importe con signo (negativo = gasto). `origen`: `banco` (Enable Banking), `extracto` (archivo
  subido), `aviso` (notificación del banco en el móvil, models/avisos.py) o `manual` (efectivo, un dinero que te dan…). Los que van a una cuenta «a mano» mueven
  su saldo. Un traspaso entre cuentas propias no cuenta ni como gasto ni como ingreso.
- `economia.categoria`: de gasto, de ingreso o traspaso; con presupuesto mensual (aviso por Telegram si se pasa).
- `economia.regla`: «si el concepto contiene X → categoría Y». Al recategorizar un movimiento en la web se puede
  crear la regla, así aprende."""
import hashlib
import html
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from odoo.addons.conectores.controllers.web import euros

from .importar import normalizar

TIPOS_CATEGORIA = [("gasto", "Gasto"), ("ingreso", "Ingreso"), ("traspaso", "Traspaso entre cuentas")]
ORIGENES = [("banco", "Banco"), ("extracto", "Extracto"), ("manual", "A mano"), ("aviso", "Aviso del móvil")]

DIAS_AVISO = 7   # lo que puede tardar el banco en contabilizar lo que avisó por el móvil


def mes_de(d):
    """(primer día, primer día del mes siguiente)."""
    inicio = d.replace(day=1)
    return inicio, inicio + relativedelta(months=1)


class Categoria(models.Model):
    _name = "economia.categoria"
    _description = "Categoría de gastos o ingresos"
    _order = "tipo, sequence, name"

    name = fields.Char(required=True)
    icono = fields.Char(default="•")
    tipo = fields.Selection(TIPOS_CATEGORIA, default="gasto", required=True)
    sequence = fields.Integer(default=10)
    presupuesto = fields.Float("Presupuesto mensual", help="0 = sin presupuesto")
    avisado_mes = fields.Char(readonly=True, help="Mes (AAAA-MM) en que ya se avisó de que se pasó del presupuesto")
    activa = fields.Boolean(default=True)
    regla_ids = fields.One2many("economia.regla", "categoria_id", "Reglas")

    _nombre_unico = models.Constraint("UNIQUE (name, tipo)", "Ya hay una categoría con ese nombre")

    @api.depends("name", "icono")
    def _compute_display_name(self):
        for c in self:
            c.display_name = f"{c.icono} {c.name}" if c.icono else c.name

    def gastado(self, desde, hasta, banco=None):
        """{categoría: importe gastado (positivo)} entre `desde` (incluido) y `hasta` (excluido)."""
        dominio = [("fecha", ">=", desde), ("fecha", "<", hasta), ("tipo", "=", "gasto"), ("categoria_id", "in", self.ids)]
        if banco:
            dominio.append(("banco", "=", banco))
        res = dict.fromkeys(self, 0.0)
        for grupo in self.env["economia.movimiento"]._read_group(dominio, ["categoria_id"], ["importe:sum"]):
            res[grupo[0]] = -grupo[1]
        return res

    @api.model
    def _avisar_presupuesto(self, hoy):
        desde, hasta = mes_de(hoy)
        mes = f"{hoy:%Y-%m}"
        con = self.search([("tipo", "=", "gasto"), ("presupuesto", ">", 0), ("avisado_mes", "!=", mes)])
        for c, gastado in con.gastado(desde, hasta).items():
            if gastado > c.presupuesto:
                texto = (f"🎯 <b>{html.escape(c.name)}</b>: llevas {euros(gastado)} este mes y el presupuesto es "
                         f"{euros(c.presupuesto)} (+{euros(gastado - c.presupuesto)}).")
                if self.env["conectores.telegram"].con_bot("economia").enviar(texto):
                    c.avisado_mes = mes


class Regla(models.Model):
    _name = "economia.regla"
    _description = "Regla para clasificar movimientos"
    _order = "sequence, id"

    texto = fields.Char("Si el concepto contiene", required=True)
    categoria_id = fields.Many2one("economia.categoria", required=True, ondelete="cascade")
    sentido = fields.Selection([("todos", "Gastos e ingresos"), ("gasto", "Solo gastos"), ("ingreso", "Solo ingresos")],
                               default="todos", required=True)
    sequence = fields.Integer(default=10)

    @api.model
    def clasificar(self, movimientos):
        """Pone categoría a los movimientos que no tienen: traspaso si la otra cuenta es tuya; si no, la primera regla
        que encaje."""
        reglas = [(normalizar(r.texto), r) for r in self.search([])]
        propias = {i.replace(" ", "") for i in self.env["economia.cuenta"].with_context(active_test=False)
                   .search([("iban", "!=", False)]).mapped("iban")}
        traspaso = self.env["economia.categoria"].search([("tipo", "=", "traspaso")], limit=1)
        for m in movimientos.filtered(lambda m: not m.categoria_id):
            if traspaso and m.contraparte_iban and m.contraparte_iban.replace(" ", "") in propias:
                m.categoria_id = traspaso
                continue
            texto = normalizar(f"{m.concepto} {m.contraparte or ''}")
            sentido = "gasto" if m.importe < 0 else "ingreso"
            for patron, r in reglas:
                if patron and patron in texto and r.sentido in ("todos", sentido) and \
                        (r.categoria_id.tipo == "traspaso" or r.categoria_id.tipo == sentido):
                    m.categoria_id = r.categoria_id
                    break


class Movimiento(models.Model):
    _name = "economia.movimiento"
    _description = "Movimiento (gasto o ingreso)"
    _order = "fecha desc, id desc"
    _rec_name = "concepto"

    cuenta_id = fields.Many2one("economia.cuenta", ondelete="cascade", index=True)
    banco = fields.Char(related="cuenta_id.banco", store=True, index=True)
    fecha = fields.Date(required=True, index=True, default=fields.Date.context_today)
    importe = fields.Float(required=True, help="Negativo = gasto; positivo = ingreso")
    concepto = fields.Char(required=True)
    contraparte = fields.Char()
    contraparte_iban = fields.Char()
    categoria_id = fields.Many2one("economia.categoria", ondelete="set null", index=True)
    tipo = fields.Selection([("gasto", "Gasto"), ("ingreso", "Ingreso"), ("traspaso", "Traspaso")],
                            compute="_compute_tipo", store=True, index=True)
    origen = fields.Selection(ORIGENES, default="manual", required=True)
    id_externo = fields.Char(index=True, copy=False)
    recibo_id = fields.Many2one("economia.recibo", ondelete="set null")
    nota = fields.Char()

    _unico = models.Constraint("UNIQUE (cuenta_id, id_externo)", "Ese movimiento ya está guardado")

    @api.depends("importe", "categoria_id.tipo")
    def _compute_tipo(self):
        for m in self:
            m.tipo = "traspaso" if m.categoria_id.tipo == "traspaso" else ("gasto" if m.importe < 0 else "ingreso")

    # ── saldo de las cuentas «a mano» y de las que se siguen por los avisos del móvil ──
    def _mover_saldo(self, signo):
        for m in self.filtered(lambda m: (m.origen == "manual" and m.cuenta_id.modo == "manual")
                               or (m.origen == "aviso" and m.cuenta_id.modo == "extracto")):
            m.cuenta_id.poner_saldo(m.cuenta_id.saldo + signo * m.importe)

    @api.model_create_multi
    def create(self, vals_list):
        movs = super().create(vals_list)
        self.env["economia.regla"].clasificar(movs)
        movs._mover_saldo(1)
        self.env["economia.recibo"]._reconocer(movs)
        return movs

    def write(self, vals):
        cambia_saldo = {"importe", "cuenta_id", "origen"} & set(vals) and not self.env.context.get("mantener_saldo")
        if cambia_saldo:
            self._mover_saldo(-1)
        res = super().write(vals)
        if cambia_saldo:
            self._mover_saldo(1)
        return res

    def unlink(self):
        self._mover_saldo(-1)
        return super().unlink()

    # ── altas desde el banco y desde un extracto ──
    @api.model
    def _avisos_por_confirmar(self, cuenta):
        return self.search([("cuenta_id", "=", cuenta.id), ("origen", "=", "aviso")])

    def _confirmar_aviso(self, fecha, importe, externo, origen, concepto):
        """Si lo que trae el banco o el extracto ya se apuntó por un aviso del móvil (mismo importe y pocos días de
        diferencia: el banco lo contabiliza después), ese movimiento pasa a ser el del banco, con su categoría y su
        nota, en vez de duplicarse. Devuelve el movimiento confirmado (vacío si ninguno encaja)."""
        fecha = fields.Date.to_date(fecha)
        candidatos = self.filtered(lambda m: abs(m.importe - importe) < 0.005 and
                                   timedelta(days=-1) <= fecha - m.fecha <= timedelta(days=DIAS_AVISO))
        m = candidatos.sorted(lambda m: (abs(fecha - m.fecha), m.id))[:1]
        if m:
            m.with_context(mantener_saldo=True).write(
                {"origen": origen, "id_externo": externo, "fecha": fecha, "concepto": concepto or m.concepto})
            self.env["economia.regla"].clasificar(m)
        return m

    @api.model
    def _desde_banco(self, cuenta, transacciones):
        """Crea los movimientos que aún no estén (solo los ya contabilizados: los pendientes cambian de id)."""
        ya = set(self.search([("cuenta_id", "=", cuenta.id), ("id_externo", "!=", False)]).mapped("id_externo"))
        vals, avisos = [], self._avisos_por_confirmar(cuenta)
        for tx in transacciones:
            if tx.get("status") not in (None, "BOOK"):
                continue
            importe = abs(float(tx["transaction_amount"]["amount"]))
            gasto = tx.get("credit_debit_indicator") == "DBIT"
            if gasto:
                importe = -importe
            dia = tx.get("booking_date") or tx.get("value_date") or tx.get("transaction_date")
            concepto = " ".join(x for x in (tx.get("remittance_information") or []) if x).strip() or tx.get("note") or ""
            parte = (tx.get("creditor") if gasto else tx.get("debtor")) or {}
            cuenta_parte = (tx.get("creditor_account") if gasto else tx.get("debtor_account")) or {}
            externo = tx.get("entry_reference") or tx.get("transaction_id") or "h:" + hashlib.sha1(
                f"{dia}|{importe}|{concepto}|{parte.get('name')}".encode()).hexdigest()
            if not dia or externo in ya:
                continue
            ya.add(externo)
            confirmado = avisos._confirmar_aviso(dia, round(importe, 2), externo, "banco", concepto[:300])
            if confirmado:
                avisos -= confirmado
                continue
            vals.append({"cuenta_id": cuenta.id, "fecha": dia, "importe": round(importe, 2), "origen": "banco",
                         "concepto": (concepto or parte.get("name") or "Movimiento")[:300],
                         "contraparte": parte.get("name"), "contraparte_iban": cuenta_parte.get("iban"),
                         "id_externo": externo})
        return self.create(vals)

    @api.model
    def _desde_extracto(self, cuenta, filas):
        """Movimientos de un extracto sin repetir: ni los de otro extracto (mismo día, importe y concepto) ni, en una
        cuenta conectada, los que ya trajo el banco (mismo día e importe)."""
        existentes = self.search([("cuenta_id", "=", cuenta.id)])
        ya = set(existentes.mapped("id_externo"))
        del_banco = {}
        for m in existentes.filtered(lambda m: m.origen == "banco"):
            clave = (m.fecha, round(m.importe, 2))
            del_banco[clave] = del_banco.get(clave, 0) + 1
        vistos, vals, avisos = {}, [], self._avisos_por_confirmar(cuenta)
        for f in filas:
            base = (f["fecha"], round(f["importe"], 2), normalizar(f["concepto"]))
            vistos[base] = vistos.get(base, 0) + 1
            externo = "x:" + hashlib.sha1(f"{base}|{vistos[base]}".encode()).hexdigest()
            if externo in ya:
                continue
            clave = (f["fecha"], round(f["importe"], 2))
            if del_banco.get(clave):
                del_banco[clave] -= 1
                continue
            confirmado = avisos._confirmar_aviso(f["fecha"], clave[1], externo, "extracto", f["concepto"])
            if confirmado:
                avisos -= confirmado
                continue
            vals.append({"cuenta_id": cuenta.id, "fecha": f["fecha"], "importe": round(f["importe"], 2),
                         "concepto": f["concepto"] or "Movimiento", "origen": "extracto", "id_externo": externo})
        return self.create(vals)

    # ── resúmenes para la web y la portada ──
    @api.model
    def resumen(self, desde, hasta, banco=None):
        dominio = [("fecha", ">=", desde), ("fecha", "<", hasta), ("tipo", "in", ("gasto", "ingreso"))]
        if banco:
            dominio.append(("banco", "=", banco))
        ingresos = gastos = 0.0
        for tipo, total in self._read_group(dominio, ["tipo"], ["importe:sum"]):
            if tipo == "ingreso":
                ingresos = total
            else:
                gastos = -total
        return {"ingresos": ingresos, "gastos": gastos, "ahorro": ingresos - gastos}

    @api.model
    def por_categoria(self, desde, hasta, banco=None, tipo="gasto"):
        """[(categoría o vacío, importe positivo)] de mayor a menor."""
        dominio = [("fecha", ">=", desde), ("fecha", "<", hasta), ("tipo", "=", tipo)]
        if banco:
            dominio.append(("banco", "=", banco))
        filas = [(cat, abs(total)) for cat, total in self._read_group(dominio, ["categoria_id"], ["importe:sum"])]
        return sorted(filas, key=lambda f: -f[1])

    @api.model
    def meses(self, n, hoy, banco=None):
        """Ingresos y gastos de los últimos `n` meses (el actual incluido), del más viejo al más nuevo."""
        res = []
        for i in range(n - 1, -1, -1):
            inicio = (hoy.replace(day=1) - relativedelta(months=i))
            r = self.resumen(inicio, inicio + relativedelta(months=1), banco)
            res.append({"mes": inicio, **r})
        return res


def primer_dia(texto, hoy):
    """«AAAA-MM» → date del día 1; si no vale, el mes de hoy."""
    try:
        anio, mes = (int(x) for x in str(texto).split("-")[:2])
        return date(anio, mes, 1)
    except (TypeError, ValueError):
        return hoy.replace(day=1)
