"""Lectura de los extractos que se descargan de la web del banco: Excel (.xlsx, .xls), CSV y Norma 43 (AEB 43).

`leer_extracto(nombre, contenido)` → (filas, saldo): filas = [{fecha, fecha_valor, concepto, importe}] con el importe
con signo (negativo = gasto) y el saldo final si el archivo lo trae (si no, None). Sin red ni base de datos: se
prueba con archivos de ejemplo. Cada banco pone las columnas a su manera, así que se busca la fila de cabecera por
los nombres (fecha, concepto, importe o cargo/abono, saldo)."""
import csv
import io
import re
import unicodedata
from datetime import date, datetime, timedelta


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", texto).strip()


def numero(valor):
    """«1.234,56», «-12,30 €», «1,234.56», 12.3 → float. Vacío → None."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    t = re.sub(r"[^\d,.\-+]", "", str(valor))
    if not re.search(r"\d", t):
        return None
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        t = t.replace(".", "").replace(",", ".")
    return float(t)


def fecha(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, (int, float)) and 20000 < valor < 80000:   # número de serie de Excel
        return date(1899, 12, 30) + timedelta(days=int(valor))
    t = str(valor or "").strip()[:10]
    for formato in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(t, formato).date()
        except ValueError:
            continue
    return None


# Nombres de columna (normalizados) que se reconocen; el primero que encaje gana
COLUMNAS = {
    "fecha": ("fecha operacion", "f. operacion", "fecha contable", "fecha", "f.operacion", "date"),
    "fecha_valor": ("fecha valor", "f. valor", "f.valor"),
    "concepto": ("concepto", "descripcion", "movimiento", "detalle"),
    "extra": ("observaciones", "mas datos", "informacion adicional", "referencia", "movimiento"),
    "importe": ("importe", "cantidad", "amount"),
    "cargo": ("cargo", "debe", "gastos"),
    "abono": ("abono", "haber", "ingresos"),
    "saldo": ("saldo", "disponible", "balance"),
}


def _columnas(cabecera):
    nombres = [normalizar(c) for c in cabecera]
    encontradas = {}
    for clave, candidatos in COLUMNAS.items():
        for cand in candidatos:
            for i, n in enumerate(nombres):
                if i in encontradas.values():
                    continue
                if n == cand or (n.startswith(cand) and clave not in ("fecha",)):
                    encontradas[clave] = i
                    break
            if clave in encontradas:
                break
    return encontradas


def _tabla(filas):
    """Busca la cabecera en las primeras 30 filas y convierte el resto en movimientos."""
    for i, fila in enumerate(filas[:30]):
        col = _columnas(fila)
        if "fecha" in col and ("importe" in col or "cargo" in col or "abono" in col) and "concepto" in col:
            break
    else:
        return [], None
    movimientos, saldos = [], []

    def celda(f, clave):
        j = col.get(clave)
        return f[j] if j is not None and j < len(f) else None

    for f in filas[i + 1:]:
        d = fecha(celda(f, "fecha"))
        if not d:
            continue
        importe = numero(celda(f, "importe"))
        if importe is None:
            cargo, abono = numero(celda(f, "cargo")) or 0.0, numero(celda(f, "abono")) or 0.0
            importe = abono - abs(cargo)
        if importe is None:
            continue
        concepto = " · ".join(str(x).strip() for x in (celda(f, "concepto"), celda(f, "extra"))
                              if x not in (None, "") and str(x).strip())
        movimientos.append({"fecha": d, "fecha_valor": fecha(celda(f, "fecha_valor")) or d,
                            "concepto": concepto[:300], "importe": round(importe, 2)})
        s = numero(celda(f, "saldo"))
        if s is not None:
            saldos.append((d, len(saldos), s))
    return movimientos, _saldo_final(saldos)


def _saldo_final(saldos):
    """El saldo de la fila más reciente. Si el archivo va de más nuevo a más viejo, es la primera de esa fecha."""
    if not saldos:
        return None
    descendente = saldos[0][0] >= saldos[-1][0]
    ultima = max(s[0] for s in saldos)
    del_dia = [s for s in saldos if s[0] == ultima]
    return (del_dia[0] if descendente else del_dia[-1])[2]


def _norma43(texto):
    """Cuaderno 43 de la AEB: registros 11 (cuenta), 22 (movimiento), 23 (más concepto), 33 (saldo final)."""
    movimientos, saldo = [], None
    for linea in texto.splitlines():
        linea = linea.rstrip("\r\n")
        if linea.startswith("22") and len(linea) >= 42:
            d = datetime.strptime(linea[10:16], "%y%m%d").date()
            valor = datetime.strptime(linea[16:22], "%y%m%d").date()
            importe = int(linea[28:42]) / 100
            if linea[27] == "1":   # 1 = debe (cargo), 2 = haber (abono)
                importe = -importe
            movimientos.append({"fecha": d, "fecha_valor": valor, "importe": round(importe, 2),
                                "concepto": " ".join(linea[52:80].split())})
        elif linea.startswith("23") and movimientos:
            extra = " ".join(linea[4:80].split())
            if extra:
                m = movimientos[-1]
                m["concepto"] = (extra if not m["concepto"] or m["concepto"].isdigit() else m["concepto"] + " · " + extra)[:300]
        elif linea.startswith("33") and len(linea) >= 73:
            saldo = int(linea[59:73]) / 100 * (-1 if linea[58] == "1" else 1)
    return movimientos, saldo


def _decodificar(contenido):
    for codificacion in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return contenido.decode(codificacion)
        except UnicodeDecodeError:
            continue
    return contenido.decode("latin-1", "ignore")


def leer_extracto(nombre, contenido):
    nombre = (nombre or "").lower()
    if contenido[:2] == b"PK" or nombre.endswith(".xlsx"):
        import openpyxl
        libro = openpyxl.load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
        for hoja in libro.worksheets:
            res = _tabla([list(f) for f in hoja.iter_rows(values_only=True)])
            if res[0]:
                return res
        return [], None
    if contenido[:4] == b"\xd0\xcf\x11\xe0" or nombre.endswith(".xls"):
        import xlrd
        libro = xlrd.open_workbook(file_contents=contenido)
        for hoja in libro.sheets():
            filas = []
            for r in range(hoja.nrows):
                fila = []
                for c in range(hoja.ncols):
                    cel = hoja.cell(r, c)
                    if cel.ctype == xlrd.XL_CELL_DATE:
                        fila.append(xlrd.xldate.xldate_as_datetime(cel.value, libro.datemode))
                    else:
                        fila.append(cel.value)
                filas.append(fila)
            res = _tabla(filas)
            if res[0]:
                return res
        return [], None
    texto = _decodificar(contenido)
    lineas = [l for l in texto.splitlines() if l.strip()]
    if lineas and lineas[0].startswith("11") and any(l.startswith("22") for l in lineas):
        return _norma43(texto)
    muestra = "\n".join(lineas[:20])
    try:
        separador = csv.Sniffer().sniff(muestra, delimiters=";,\t|").delimiter
    except csv.Error:
        separador = ";"
    return _tabla(list(csv.reader(io.StringIO(texto), delimiter=separador)))
