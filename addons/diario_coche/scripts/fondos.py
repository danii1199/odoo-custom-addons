"""Dibuja los fondos de Coche (static/src/fondos/*.svg), uno por apartado; los coloca static/src/css/coche.css.

Sin dependencias: `python3 addons/diario_coche/scripts/fondos.py`. Lienzo de 1600x1000 pintado con `cover`. Las fichas tapan el
centro (x entre 240 y 1360 en un portátil), así que los dibujos van en los laterales y abajo; en el móvil se ve la franja
izquierda (x entre 0 y 460)."""
import math
import random
from pathlib import Path

SALIDA = Path(__file__).resolve().parent.parent / "static/src/fondos"
W, H = 1600, 1000
PAPEL = "#fbf1dc"


def svg(nombre, fondo, *cuerpo):
    datos = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
             f'preserveAspectRatio="xMidYMid slice"><path fill="{fondo}" d="M0 0h{W}v{H}H0Z"/>{"".join(cuerpo)}</svg>\n')
    (SALIDA / f"{nombre}.svg").write_text(datos, encoding="utf-8")
    print(f"{nombre}.svg  {len(datos) / 1024:.1f} KB")


def rect(x, y, w, h, color, r=0, extra=""):
    return f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" rx="{r}" fill="{color}" {extra}/>'


def circ(x, y, r, color, extra=""):
    return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{color}" {extra}/>'


def traza(d, color, ancho=4, extra=""):
    return f'<path fill="none" stroke="{color}" stroke-width="{ancho}" stroke-linecap="round" stroke-linejoin="round" d="{d}" {extra}/>'


def forma(d, color, extra=""):
    return f'<path fill="{color}" d="{d}" {extra}/>'


def grupo(x, y, cuerpo, giro=0, escala=1):
    return f'<g transform="translate({x:.0f} {y:.0f}) rotate({giro}) scale({escala})">{cuerpo}</g>'


def resumen():
    """Mapa topográfico con su carretera."""
    az = random.Random(21)
    cimas = [(az.uniform(0, W), az.uniform(0, H), az.uniform(120, 250), az.uniform(.5, 1.1)) for _ in range(13)]
    celda = 20

    def alt(x, y):
        return sum(a * math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * r * r)) for cx, cy, r, a in cimas)

    nx, ny = W // celda + 1, H // celda + 1
    z = [[alt(i * celda, j * celda) for i in range(nx)] for j in range(ny)]

    def curvas(nivel):
        """Marching squares y unión de los segmentos en líneas seguidas."""
        vecinos = {}
        for j in range(ny - 1):
            for i in range(nx - 1):
                cortes = []
                for lado, (i1, j1), (i2, j2) in ((("h", i, j), (i, j), (i + 1, j)), (("v", i + 1, j), (i + 1, j), (i + 1, j + 1)),
                                                 (("h", i, j + 1), (i, j + 1), (i + 1, j + 1)), (("v", i, j), (i, j), (i, j + 1))):
                    a, b = z[j1][i1], z[j2][i2]
                    if (a > nivel) != (b > nivel):
                        t = (nivel - a) / (b - a)
                        cortes.append((lado, ((i1 + (i2 - i1) * t) * celda, (j1 + (j2 - j1) * t) * celda)))
                for k in range(0, len(cortes) - 1, 2):
                    (p, pp), (q, qq) = cortes[k], cortes[k + 1]
                    vecinos.setdefault(p, (pp, []))[1].append(q)
                    vecinos.setdefault(q, (qq, []))[1].append(p)
        vistos = set()
        extremos = [p for p, (_, v) in vecinos.items() if len(v) == 1]
        for inicio in extremos + list(vecinos):
            if inicio in vistos:
                continue
            camino, actual = [], inicio
            while actual is not None:
                vistos.add(actual)
                camino.append(vecinos[actual][0])
                actual = next((v for v in vecinos[actual][1] if v not in vistos), None)
            if len(camino) > 5:
                yield camino, inicio not in extremos

    out = []
    finas, gruesas = "", ""
    for k in range(1, 16):
        for camino, cerrada in curvas(k * .11):
            d = "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in camino) + ("Z" if cerrada else "")
            if k % 4 == 0:
                gruesas += d
            else:
                finas += d
    out.append(f'<path fill="none" stroke="#58b3c2" stroke-width="1.3" opacity=".34" d="{finas}"/>'
               f'<path fill="none" stroke="#7fd0d8" stroke-width="2.4" opacity=".36" d="{gruesas}"/>')
    via = "M-40 905C210 980 330 800 250 640S40 430 180 290S520 250 640 120S900-20 1010 90S1180 330 1370 300S1560 420 1470 590S1230 760 1330 890S1560 960 1660 930"
    ramal = "M180 290C120 200 60 150-30 140M1470 590C1540 600 1600 570 1650 560"
    out.append(f'<g fill="none" stroke-linecap="round"><path stroke="#0c3242" stroke-width="13" d="{ramal}"/><path stroke="#5f97a3" stroke-width="7" d="{ramal}"/>'
               f'<path stroke="#0c3242" stroke-width="32" d="{via}"/><path stroke="#e9c46a" stroke-width="24" d="{via}"/>'
               f'<path stroke="#33474d" stroke-width="18" d="{via}"/><path stroke="#fdf3d0" stroke-width="2.6" stroke-dasharray="16 14" stroke-linecap="butt" d="{via}"/></g>')
    svg("resumen", "#14495c", *out)


def repostajes():
    """La gasolinera: surtidores, marquesina y el cartel con los precios."""
    def surtidor(x, y, color, e=1.0):
        return grupo(x, y, rect(-62, -14, 124, 14, "#0a2531", 4) + rect(-52, -250, 104, 238, color, 12) + rect(-52, -250, 104, 30, "#fff", 12) + rect(-38, -206, 76, 52, "#0e3444", 6)
                     + rect(-28, -194, 56, 10, "#8fe3b0", 3) + rect(-28, -176, 36, 10, "#8fe3b0", 3) + forma("M0-132C14-112 22-100 22-88A22 22 0 0 1-22-88C-22-100-14-112 0-132Z", "#fff")
                     + traza("M52-190C104-190 96-60 70-70S84-150 64-150", "#0a2531", 9) + rect(50, -164, 22, 30, "#0a2531", 5), 0, e)
    c = ""
    for x, y, r in ((300, 240, .8), (1290, 300, .7), (60, 180, .6), (1530, 130, .8), (420, 560, .6), (1180, 620, .7), (760, 700, .6), (600, 860, .5), (980, 840, .5)):
        c += grupo(x, y, forma("M0-60C30-20 44 0 44 24A44 44 0 0 1-44 24C-44 0-30-20 0-60Z", "#f0b541", 'opacity=".28"') , 0, r)
    c += rect(0, 940, W, 60, "#0c3242") + traza("M0 970H1600", "#fdf3d0", 5, 'stroke-dasharray="46 34"')
    c += rect(0, 372, 250, 40, "#fdf3d0", 6) + rect(0, 398, 250, 14, "#e4674f") + rect(196, 412, 16, 528, "#c9d8dc")
    c += surtidor(82, 940, "#e4674f", 1.25) + surtidor(330, 940, "#3fa7ff", .8) + surtidor(640, 940, "#e4674f", .75) + surtidor(960, 940, "#3fa7ff", .75) + surtidor(1260, 940, "#f0993a", .8)
    c += rect(1478, 640, 18, 300, "#c9d8dc") + rect(1392, 250, 190, 400, "#0a2531", 16) + rect(1402, 260, 170, 380, "#fdf3d0", 10) + rect(1402, 260, 170, 74, "#e4674f", 10)
    c += forma("M1487 272C1499 290 1506 300 1506 309A19 19 0 0 1 1468 309C1468 300 1475 290 1487 272Z", "#fff")
    for k, color in enumerate(("#2fb573", "#3fa7ff", "#333f46")):
        y = 356 + k * 94
        c += rect(1418, y, 46, 70, color, 8) + rect(1476, y, 84, 70, "#14262e", 6) + "".join(rect(1486 + d * 18, y + 18, 11, 34, "#ffce54", 3) for d in range(4))
    svg("repostajes", "#1a5567", c)


def mantenimiento():
    """El taller: el panel de herramientas y el banco con ruedas y aceite."""
    llave = forma("M-13-70H13V80H-13Z", "#c9d8dc") + forma("M-38-118L-38-84L-16-62H16L38-84V-118L18-100V-84H-18V-100Z", "#c9d8dc") + circ(0, 92, 27, "#c9d8dc") + circ(0, 92, 12, "#33464f")
    destornillador = rect(-5, -110, 10, 120, "#c9d8dc") + forma("M-9-128H9L5-104H-5Z", "#c9d8dc") + rect(-19, 4, 38, 92, "#e4674f", 15) + rect(-6, 14, 5, 70, "#fff6", 2)
    martillo = rect(-9, -60, 18, 170, "#b9783f", 6) + rect(-52, -98, 92, 42, "#c9d8dc", 6) + forma("M40-98L70-80L40-56Z", "#c9d8dc")
    alicates = traza("M-6-30C-44 20-38 70-30 104M6-30C44 20 38 70 30 104", "#3fa7ff", 17) + forma("M-22-34L-14-104L0-112L14-104L22-34L0-18Z", "#c9d8dc") + circ(0, -32, 9, "#33464f")
    rueda = circ(0, 0, 100, "#1a262c") + circ(0, 0, 86, "#2c3b43") + circ(0, 0, 60, "#c9d8dc") + "".join(f'<g transform="rotate({k * 72})">{rect(-9, -56, 18, 48, "#7d929b", 6)}</g>' for k in range(5)) + circ(0, 0, 16, "#33464f")
    aceite = rect(-48, -130, 96, 130, "#f0b541", 12) + rect(-34, -158, 34, 30, "#c9542f", 5) + rect(-34, -100, 68, 62, "#fff", 6) + forma("M0-92C12-76 18-68 18-60A18 18 0 0 1-18-60C-18-68-12-76 0-92Z", "#2c3b43")
    c = '<defs><pattern id="h" width="50" height="50" patternUnits="userSpaceOnUse"><circle cx="25" cy="25" r="4.5" fill="#2a3f49"/></pattern></defs>' + f'<path fill="url(#h)" d="M0 0h{W}v820H0Z"/>'
    for x, y, d, g, e in ((62, 300, llave, 0, 1), (170, 290, destornillador, 0, 1), (66, 590, martillo, 0, .95), (182, 570, alicates, 0, .95), (1420, 280, alicates, 0, 1), (1530, 290, martillo, 0, 1),
                          (1430, 570, destornillador, 0, 1), (1535, 570, llave, 0, 1), (340, 640, destornillador, 0, .7), (1250, 640, llave, 0, .7), (800, 690, llave, 0, .6)):
        c += f'<g opacity=".35">{circ(x, y - 124 * e, 7, "#0f1c22")}</g>' + grupo(x + 6, y + 8, d, g, e).replace("<g ", '<g style="filter:brightness(0)" opacity=".22" ', 1) + grupo(x, y, d, g, e)
    c += rect(0, 900, W, 26, "#a8703f") + rect(0, 926, W, 74, "#6b4426") + "".join(rect(x, 940, 150, 44, "#8a5a2b", 5) + rect(x + 55, 958, 40, 8, "#dcb98a", 4) for x in range(20, W, 180))
    c += (grupo(110, 798, rueda) + grupo(268, 900, aceite, 0, .9) + grupo(470, 822, rueda, 10, .78) + grupo(690, 900, aceite, 0, .8) + grupo(980, 826, rueda, 20, .74) + grupo(1180, 900, aceite, 0, .85)
          + grupo(1490, 796, rueda, 30, 1.04) + grupo(1340, 900, aceite, 0, .8))
    svg("mantenimiento", "#3d5966", c)


def vehiculos():
    """El aparcamiento visto desde arriba, con una plaza libre."""
    def auto(x, y, color, giro=0):
        return grupo(x, y, rect(-40, -82, 88, 176, "#0003", 26) + "".join(rect(a, b, 12, 34, "#10191e", 4) for a in (-50, 38) for b in (-62, 34)) + rect(-44, -88, 88, 176, color, 26)
                     + forma("M-33-34Q0-54 33-34L27-8H-27Z", "#173341") + forma("M-28 46H28L33 64Q0 76-33 64Z", "#173341") + rect(-29, -6, 58, 50, "#ffffff26", 8)
                     + rect(-36, -86, 18, 9, "#fff3b8", 4) + rect(18, -86, 18, 9, "#fff3b8", 4) + rect(-36, 79, 18, 7, "#e2495b", 3) + rect(18, 79, 18, 7, "#e2495b", 3), giro)
    colores = ("#e2495b", "#3fa7ff", "#f0b541", "#fbf1dc", "#2fb58c", "#8a6cf0", "#f0993a", "#9db4bd")
    az = random.Random(19)
    c = ""
    for fila, (y, giro) in enumerate(((60, 180), (395, 0), (620, 180), (935, 0))):
        for k, x in enumerate(range(8, W + 120, 124)):
            c += rect(x - 3, y - 108, 6, 216, "#fdf3d0", 2)
            if (fila, k) in ((1, 1), (2, 11), (3, 6)) or (fila == 0 and 1 < k < 11) or az.random() < .12:
                continue
            c += auto(x + 62, y + az.randrange(-6, 6), colores[(k * 3 + fila * 2) % 8], giro)
    c += rect(0, 504, W, 7, "#fdf3d0")
    for y in (228, 778):
        c += traza(f"M0 {y}H{W}", "#fdf3d0", 5, 'stroke-dasharray="40 34" opacity=".6"')
    svg("vehiculos", "#34505c", c)

if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for dibujo in (resumen, repostajes, mantenimiento, vehiculos):
        dibujo()
