"""Dibuja los fondos de Radar (static/src/fondos/*.svg), uno por apartado; los coloca static/src/css/radar.css.

Sin dependencias: `python3 addons/radar/scripts/fondos.py`. Lienzo de 1600x1000 pintado con `cover`. Las fichas tapan el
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


def etiqueta(x, y, color, giro, e=1.0, rebaja=True):
    c = (forma("M0-92L52-44V92H-52V-44Z", "#0003", 'transform="translate(8 10)"') + forma("M0-92L52-44V92H-52V-44Z", color)
         + circ(0, -50, 10, "#5c2a08") + traza("M0-50C-10-100 20-130 0-170", "#fbe3bd", 4))
    if rebaja:
        c += traza("M-24 46L24-12", "#fff", 10) + circ(-20, 0, 11, "none", 'stroke="#fff" stroke-width="8"') + circ(20, 36, 11, "none", 'stroke="#fff" stroke-width="8"')
    else:
        c += traza("M0-18V46M-24 22L0 48L24 22", "#fff", 11)
    return grupo(x, y, c + rect(-30, 66, 60, 8, "#fff8", 4), giro, e)


def precios():
    """Etiquetas de rebaja colgando y códigos de barras."""
    az = random.Random(6)

    def barras(x, y, an, al):
        c, px = rect(x - 14, y - 12, an + 28, al + 40, PAPEL, 8), x
        while px < x + an - 8:
            g = az.choice((3, 3, 5, 8))
            c += rect(px, y, g, al, "#43200a")
            px += g + az.choice((4, 5, 8))
        return c + "".join(rect(x + k * an / 9, y + al + 8, an / 14, 10, "#43200a", 2) for k in range(9))
    c = "".join(traza(f"M{x} 0V{H}", "#fff", 30, 'opacity=".035"') for x in range(40, W, 120))
    for x, y, t, g, e, r in ((70, 300, "#e2495b", -9, 1, True), (190, 420, "#f5a524", 8, .85, False), (80, 590, "#2fa58c", 6, 1, False),
                             (195, 770, "#e2495b", -7, .9, True), (1425, 270, "#2fa58c", 8, .95, True), (1535, 420, "#f5a524", -8, 1, False),
                             (1420, 600, "#e2495b", -5, 1, True), (1530, 770, "#2fa58c", 9, .85, False), (330, 640, "#f5a524", 4, .6, True)):
        c += etiqueta(x, y, t, g, e, r)
    for x, y, an in ((24, 890, 180), (420, 900, 220), (860, 890, 190), (1210, 905, 170), (1440, 890, 140)):
        c += barras(x, y, an, 66)
    svg("precios", "#94470f", c)


def farolillos(y):
    c = traza(f"M-20 {y}Q200 {y + 70} 420 {y}T860 {y}T1300 {y}T1740 {y}", "#e9d3b0", 4)
    for k, x in enumerate(range(10, W, 74)):
        d = 34 * math.sin((x + 20) % 880 / 880 * math.tau)
        c += forma(f"M{x} {y + d:.0f}h44l-22 50Z", ("#f0b541", "#e4674f", "#7fdcb0", "#fbf1dc")[k % 4])
    return c


TRASTOS = {
    "camara": rect(-50, -60, 100, 64, "#2d3b45", 10) + rect(-20, -74, 40, 18, "#2d3b45", 5) + circ(0, -28, 24, "#dfe9ee") + circ(0, -28, 15, "#4a90b8") + circ(36, -48, 5, "#e4674f"),
    "lampara": forma("M-20-120H20L44-64H-44Z", "#f0b541") + rect(-4, -64, 8, 54, "#8a5a2b") + rect(-28, -12, 56, 12, "#8a5a2b", 5),
    "consola": rect(-64, -62, 128, 60, "#3b4a9a", 18) + rect(-34, -53, 68, 42, "#9fe0c9", 4) + circ(-49, -32, 8, "#fff") + circ(49, -40, 5, "#e4674f") + circ(49, -24, 5, "#f0b541"),
    "libros": rect(-44, -20, 88, 20, "#e4674f", 3) + rect(-38, -40, 80, 20, "#fbf1dc", 3) + rect(-46, -60, 84, 20, "#4f7fd0", 3),
    "jarron": forma("M-14-112H14L10-88C44-66 36-8 18 0H-18C-36-8-44-66-10-88Z", "#e287a8") + traza("M-30-46H30", "#fff", 5, 'opacity=".7"'),
    "radio": rect(-58, -70, 116, 70, "#c9713c", 12) + circ(-24, -34, 22, "#5a2f16") + circ(-24, -34, 12, "#8a4c25") + rect(10, -54, 38, 16, "#fbe9c8", 3) + circ(20, -20, 7, "#fbe9c8") + circ(40, -20, 7, "#fbe9c8") + traza("M30-70L52-112", "#dfe9ee", 4),
}


def segunda_mano():
    """El mercadillo: toldos de rayas y las mesas llenas de trastos con historia."""
    c = farolillos(128)
    for x0, an, objetos in ((-40, 440, ("consola", "lampara", "camara")), (400, 380, ("libros", "radio", "jarron")), (780, 420, ("camara", "consola", "lampara")), (1200, 440, ("jarron", "radio", "libros"))):
        rayas = 10
        t = an / rayas
        c += rect(x0 + 18, 640, 10, 360, "#6b4426") + rect(x0 + an - 28, 640, 10, 360, "#6b4426")
        for k in range(rayas):
            color = "#fbf1dc" if k % 2 else ("#e4674f", "#f0b541", "#4f7fd0", "#2fb58c")[(x0 + 40) // 400 % 4]
            c += forma(f"M{x0 + k * t:.0f} 600h{t:.0f}v66a{t / 2:.0f} {t / 2:.0f} 0 0 1-{t:.0f} 0Z", color)
        c += rect(x0 + 8, 596, an - 16, 10, "#6b4426", 4) + rect(x0 + 10, 890, an - 20, 18, "#a8703f", 3) + rect(x0 + 18, 908, an - 36, 92, "#8a5a2b")
        c += "".join(grupo(x0 + an * (k + 1) / 4 + (k - 1) * 22, 890, TRASTOS[o], 0, 1.05) for k, o in enumerate(objetos))
    for x, y, o, g in ((110, 420, "camara", -10), (190, 545, "libros", 6), (1430, 360, "consola", 8), (1520, 530, "lampara", -6), (60, 290, "radio", 5)):
        c += grupo(x, y, TRASTOS[o], g, .9)
    svg("segunda-mano", "#0d5450", c)


def busquedas():
    """La lupa que no para de buscar entre los trastos."""
    def lupa(x, y, r, giro, dentro):
        return grupo(x, y, rect(-r * .13, r, r * .26, r * 1.1, "#e9a23b", 12) + rect(-r * .09, r * .86, r * .18, r * .3, "#b9c9cf") + circ(0, 0, r, "#dfe9ee")
                     + circ(0, 0, r * .86, "#1c8a82") + grupo(0, r * .34, dentro, -giro, round(r / 100, 2)) + traza(f"M{-r * .6:.0f}-{r * .2:.0f}A{r * .62:.0f} {r * .62:.0f} 0 0 1 {-r * .12:.0f}-{r * .6:.0f}", "#fff", 9, 'opacity=".6"'), giro)
    az = random.Random(11)
    nombres = list(TRASTOS)
    c = '<g opacity=".16">' + "".join(grupo(x + az.randrange(-20, 20), y + az.randrange(-20, 20), TRASTOS[az.choice(nombres)], az.randrange(-20, 20), .55)
                                        for x in range(60, W, 150) for y in range(120, H + 60, 150)) + "</g>"
    c += lupa(128, 350, 96, 24, TRASTOS["consola"]) + lupa(120, 730, 104, -22, TRASTOS["camara"]) + lupa(1480, 270, 110, -20, TRASTOS["radio"]) + lupa(1490, 680, 100, 26, TRASTOS["lampara"])
    c += lupa(700, 850, 70, 60, TRASTOS["jarron"])
    svg("busquedas", "#0f4a5a", c)


def conciertos():
    """El escenario: focos, altavoces y el público con los brazos en alto."""
    az = random.Random(13)
    c = ""
    for x, a, color in ((90, 18, "#ffd166"), (260, 34, "#ff7aa8"), (1340, -34, "#8f7bff"), (1510, -18, "#ffd166"), (800, 0, "#ff7aa8")):
        c += f'<g transform="translate({x} 70) rotate({-a})"><path fill="{color}" opacity=".17" d="M-22 0H22L190 1100H-190Z"/></g>'
    c += rect(0, 56, W, 12, "#2e0a1d") + rect(0, 92, W, 8, "#2e0a1d") + traza("M" + "L".join(f"{x} {62 if k % 2 else 96}" for k, x in enumerate(range(0, W + 40, 40))), "#2e0a1d", 5)
    for x, a, color in ((90, 18, "#ffd166"), (260, 34, "#ff7aa8"), (1340, -34, "#8f7bff"), (1510, -18, "#ffd166")):
        c += grupo(x, 108, rect(-24, -14, 48, 50, "#2e0a1d", 8) + rect(-26, 30, 52, 10, color, 4), -a)
    for x in (112, 1488):
        for y in (330, 560):
            c += rect(x - 92, y, 184, 220, "#35102a", 10) + rect(x - 84, y + 8, 168, 204, "#4a1a3a", 7)
            c += circ(x, y + 136, 64, "#22081a") + circ(x, y + 136, 46, "#5f2a4c") + circ(x, y + 136, 18, "#22081a") + circ(x - 36, y + 42, 24, "#22081a") + circ(x - 36, y + 42, 12, "#5f2a4c") + circ(x + 36, y + 42, 24, "#22081a") + circ(x + 36, y + 42, 12, "#5f2a4c")
    for fila, (y, color) in enumerate(((880, "#4b1233"), (940, "#2e0a1d"))):
        for x in range(-20 + fila * 40, W + 60, 84):
            d, r = az.randrange(-18, 18), az.randrange(26, 33)
            c += circ(x, y + d, r, color) + rect(x - 42, y + d + 24, 84, 160, color, 36)
            if az.random() < .6:
                s = az.choice((-1, 1))
                c += traza(f"M{x + s * 34} {y + d + 50}L{x + s * 46} {y + d - 20}L{x + s * 36} {y + d - 78}", color, 17)
                if az.random() < .35:
                    c += rect(x + s * 36 - 11, y + d - 112, 22, 36, "#ffe9a8", 4)
    svg("conciertos", "#6f1c48", c)


def artistas():
    """Discos, micrófonos, guitarras y estrellas."""
    disco = circ(0, 0, 100, "#1d0c22") + "".join(circ(0, 0, r, "none", 'stroke="#4a2a52" stroke-width="2.5"') for r in (88, 76, 64, 52)) + circ(0, 0, 38, "#ffd166") + circ(0, 0, 8, "#1d0c22")
    micro = rect(-14, -10, 28, 150, "#3a2540", 12) + rect(-26, -26, 52, 20, "#cbb7d6", 8) + circ(0, -58, 42, "#e9dff0") + traza("M-36-74H36M-41-58H41M-36-42H36M-16-96V-20M16-96V-20", "#a58fb5", 4)
    guitarra = rect(-9, -190, 18, 170, "#6b3a1e") + rect(-17, -224, 34, 42, "#3f2010", 6) + forma("M0-50C44-58 50-14 32 4C62 22 56 96 0 96C-56 96-62 22-32 4C-50-14-44-58 0-50Z", "#e4674f") + circ(0, 12, 17, "#3f2010") + rect(-22, 56, 44, 9, "#3f2010", 3) + traza("M-4-182V58M4-182V58", "#fbf1dc", 1.6)
    az = random.Random(15)
    c = "".join(grupo(az.randrange(W), az.randrange(H), forma("M0-16L4-4L16 0L4 4L0 16L-4 4L-16 0L-4-4Z", "#ffd9ee"), 0, round(az.uniform(.4, 1), 2)).replace("<g ", '<g opacity=".4" ') for _ in range(60))
    c += (grupo(70, 320, disco) + grupo(165, 530, guitarra, 18) + grupo(80, 800, micro, -18, 1.05) + grupo(1500, 270, micro, 22, 1.1) + grupo(1520, 560, disco, 0, 1.15)
          + grupo(1440, 830, guitarra, -20, .95) + grupo(420, 930, disco, 0, .7) + grupo(800, 910, micro, 70, .7) + grupo(1150, 950, disco, 0, .8))
    svg("artistas", "#572a66", c)


def fuentes():
    """Las taquillas: entradas troqueladas de cada tienda."""
    def entrada(x, y, color, giro, e=1.0):
        c = (f'<path fill="{color}" d="M-110-52H110V-18A18 18 0 0 0 110 18V52H-110V18A18 18 0 0 0-110-18Z"/>' + traza("M52-44V44", "#fff", 4, 'stroke-dasharray="3 10"')
             + forma("M-64-28L-56-9L-36-8L-52 5L-46 25L-64 13L-82 25L-76 5L-92-8L-72-9Z", "#fff") + rect(-22, -24, 56, 9, "#fff", 4) + rect(-22, -4, 40, 9, "#fffa", 4) + rect(-22, 16, 48, 9, "#fffa", 4)
             + "".join(rect(68 + k * 8, -30, 3 + k % 2 * 2, 60, "#fff") for k in range(4)))
        return grupo(x, y, c, giro, e)
    colores = ("#e0457b", "#f0993a", "#3f9fe8", "#2fb58c", "#8a6cf0")
    c = '<g opacity=".13">' + "".join(entrada(x + (y // 130 % 2) * 130, y, "#fff", -12, .42) for x in range(0, W + 100, 260) for y in range(60, H + 60, 130)) + "</g>"
    for k, (x, y, g, e) in enumerate(((112, 290, -12, 1), (130, 470, 9, 1), (100, 650, -6, 1), (135, 840, 12, 1), (1490, 220, 10, 1.05), (1480, 420, -9, 1), (1500, 620, 7, 1),
                                      (1470, 820, -11, 1.05), (470, 920, 6, .9), (800, 900, -7, .9), (1140, 925, 5, .9))):
        c += entrada(x, y, colores[k % 5], g, e)
    svg("fuentes", "#45204f", c)

if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for dibujo in (precios, segunda_mano, busquedas, conciertos, artistas, fuentes):
        dibujo()
