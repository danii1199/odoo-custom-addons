"""Dibuja los fondos de Rutifuerta (web/fondos/*.svg, los sirve el controlador solo con permiso), uno por apartado; los coloca web/css/app.css.

Sin dependencias: `python3 addons/rutifuerta/scripts/fondos.py`. Lienzo de 1600x1000 pintado con `cover`. La app tapa el
centro, así que los dibujos van en los laterales y abajo; en el móvil se ve la franja izquierda (x entre 0 y 460)."""
import math
import random
from pathlib import Path

SALIDA = Path(__file__).resolve().parent.parent / "web/fondos"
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


def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def hoy():
    """La curva de la pista de atletismo, con la salida de cada calle."""
    az = random.Random(3)
    cx, cy = 800, 1500
    out = []
    grano = "".join(f"M{az.randrange(W)} {az.randrange(H)}h3" for _ in range(900))
    out.append(f'<path stroke="#7d2c1b" stroke-width="3" opacity=".5" d="{grano}"/>')
    radios = [620 + k * 128 for k in range(9)]
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{radios[0]}" fill="#4d7a3c"/><g fill="none" stroke="#fbeee0" stroke-width="6" opacity=".62">'
               + "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}"/>' for r in radios) + "</g>")
    a = math.radians(-112)   # línea de salida escalonada, con el número de cada calle
    for k, r in enumerate(radios[:-1]):
        b = a + k * .035
        x1, y1, x2, y2 = cx + r * math.cos(b), cy + r * math.sin(b), cx + (r + 128) * math.cos(b), cy + (r + 128) * math.sin(b)
        m, t = r + 64, b + 62 / (r + 64)
        out.append(f'<path stroke="#fbeee0" stroke-width="7" opacity=".62" d="M{n(x1)} {n(y1)}L{n(x2)} {n(y2)}"/>'
                   f'<text x="{n(cx + m * math.cos(t))}" y="{n(cy + m * math.sin(t))}" fill="#fbeee0" opacity=".62" font-family="Arial,sans-serif" '
                   f'font-weight="700" font-size="76" text-anchor="middle" dominant-baseline="central" '
                   f'transform="rotate({n(math.degrees(t) + 90)} {n(cx + m * math.cos(t))} {n(cy + m * math.sin(t))})">{k + 1}</text>')
    svg("hoy", "#a8412a", *out)


def texto(x, y, t, tam, color, giro=0):
    return (f'<text transform="translate({x:.0f} {y:.0f}) rotate({giro})" fill="{color}" font-family="Arial,sans-serif" font-weight="700" '
            f'font-size="{tam}" text-anchor="middle" dominant-baseline="central">{t}</text>')


def calendario():
    """Hojas del calendario con los días hechos tachados en verde."""
    def hoja(x, y, dia, giro, hecho, e=1.0):
        c = rect(-62, -66, 140, 156, "#0003", 12) + rect(-70, -76, 140, 156, PAPEL, 12) + rect(-70, -76, 140, 40, "#e4674f", 12) + rect(-70, -50, 140, 14, "#e4674f")
        c += "".join(rect(px - 5, -92, 10, 30, "#c9d8dc", 5) for px in (-36, 36)) + texto(0, 22, dia, 72, "#173a52" if not hecho else "#a9b8bf")
        if hecho:
            c += traza("M-40 24L-10 54L46-14", "#2fb573", 17)
        return grupo(x, y, c, giro, e)
    c = "".join(rect(x, y, 78, 70, "#fff", 8, 'opacity=".045"') for x in range(14, W, 88) for y in range(20, H, 80))
    for x, y, d, g, h, e in ((92, 270, 3, -8, 1, 1), (190, 450, 8, 7, 1, .9), (84, 620, 12, 5, 1, 1), (196, 800, 17, -8, 0, .95), (74, 940, 21, 4, 0, .8),
                             (1500, 220, 5, 8, 1, 1), (1420, 400, 10, -7, 1, .9), (1520, 570, 14, -4, 1, 1), (1415, 750, 19, 9, 0, .95), (1530, 900, 24, -6, 0, 1),
                             (430, 930, 26, 5, 0, .8), (700, 940, 27, -5, 0, .8), (960, 930, 29, 6, 0, .8), (1210, 940, 31, -4, 0, .8)):
        c += hoja(x, y, d, g, h, e)
    svg("calendario", "#27587a", c)


def semana():
    """El vestuario: una taquilla por día de la semana."""
    c = rect(0, 0, W, 90, "#17424a") + rect(0, 900, W, 100, "#17424a")
    colores = ("#2f8a8f", "#2a7d85")
    dias = "LMXJVSD"
    for k, x in enumerate(range(-6, W, 115)):
        c += rect(x, 90, 109, 800, colores[k % 2], 6) + rect(x + 6, 96, 97, 788, "#fff", 4, 'opacity=".06"')
        c += "".join(rect(x + 28, 250 + j * 20, 54, 8, "#154249", 4) for j in range(4)) + "".join(rect(x + 28, 780 + j * 20, 54, 8, "#154249", 4) for j in range(3))
        c += circ(x + 54, 176, 33, "#ffd23f") + texto(x + 54, 179, dias[k % 7], 38, "#154249")
        c += rect(x + 84, 470, 10, 64, "#d5e5e6", 5) + circ(x + 89, 560, 11, "#f0993a") + traza(f"M{x + 83} 552v-9a6 6 0 0 1 12 0v9", "#d5e5e6", 4)
    toalla = forma("M-34 0H34V150H-34Z", "#fbf1dc") + rect(-34, 112, 68, 10, "#e4674f") + rect(-34, 128, 68, 6, "#e4674f")
    bolsa = rect(-100, -82, 200, 82, "#e4674f", 26) + rect(-58, -82, 14, 82, "#fbf1dc") + rect(44, -82, 14, 82, "#fbf1dc") + traza("M-50-80C-44-138 44-138 50-80", "#fbf1dc", 10)
    bota = rect(-17, -92, 34, 92, "#9fe0f0", 10) + rect(-12, -110, 24, 22, "#e4674f", 5) + rect(-17, -60, 34, 22, "#fff8")
    c += rect(0, 900, W, 22, "#a8703f") + rect(0, 922, W, 8, "#5a3419")
    c += grupo(52, 560, toalla) + grupo(1545, 600, toalla)
    c += grupo(150, 900, bolsa) + grupo(300, 900, bota) + grupo(620, 900, bolsa, 0, .8) + grupo(820, 900, bota, 0, .9) + grupo(1080, 900, bolsa, 0, .8) + grupo(1340, 900, bota) + grupo(1480, 900, bolsa)
    svg("semana", "#1f5a62", c)


def rutinas():
    """La sala de pesas: mancuernas, pesas rusas, gomas, esterillas y discos en sus baldas."""
    def mancuerna(color):
        return rect(-34, -40, 68, 13, "#c9d8dc", 5) + "".join(rect(sx - 15, -66, 30, 66, color, 8) + rect(sx + (17 if sx > 0 else -27), -56, 10, 46, color, 4) for sx in (-46, 46))

    def rusa(color):
        return traza("M-24-58C-38-118 38-118 24-58", "#2b2f45", 14) + circ(0, -36, 42, color) + rect(-26, -8, 52, 8, "#2b2f45", 3) + circ(0, -36, 18, "#fff4")

    def disco(color):
        return circ(0, -62, 62, "#1d2033") + circ(0, -62, 50, color) + circ(0, -62, 22, "#1d2033") + circ(0, -62, 9, "#c9d8dc")
    esterilla = "".join(circ(0, -38, r, col) for r, col in ((38, "#8a6cf0"), (30, "#6b4fd0"), (22, "#8a6cf0"), (13, "#6b4fd0"), (5, "#2b2f45")))
    comba = traza("M-40-30C-70-110 70-110 40-30C26 6-26 6-14-40C0-84 44-60 22-20", "#ffd23f", 7) + rect(-50, -42, 18, 42, "#e4674f", 7) + rect(32, -42, 18, 42, "#e4674f", 7)
    piezas = [mancuerna("#e4674f"), rusa("#2fb58c"), disco("#3fa7ff"), esterilla, mancuerna("#ffd23f"), rusa("#e287a8"), comba, disco("#f0993a"), mancuerna("#3fa7ff"), rusa("#f0993a")]
    c = "".join(rect(x, 0, 8, H, "#2b2f45") for x in (20, 380, 800, 1212, 1572))
    for fila, y in enumerate((330, 560, 780, 975)):
        c += rect(0, y, W, 18, "#8f97b8") + rect(0, y + 12, W, 8, "#2b2f45")
        for k, x in enumerate(range(76, W, 161)):
            if fila or not 260 < x < 1340:
                c += grupo(x, y, piezas[(k + fila * 3) % 10], 0, .98)
    svg("rutinas", "#434a70", c)


def sigilo():
    """Entrenar sin hacer ruido: la casa de noche, el gato dormido y los calcetines."""
    az = random.Random(17)
    c = "".join(rect(x, 0, 40, 860, "#fff", 0, 'opacity=".025"') for x in range(0, W, 80))

    def ventana(x, y):
        v = rect(-92, -126, 184, 252, "#11163a", 8) + rect(-80, -114, 160, 228, "#2f3f8a", 4)
        v += circ(26, -52, 30, "#f4f0d8") + circ(40, -60, 26, "#2f3f8a") + "".join(circ(az.randrange(-70, 70), az.randrange(-104, 96), az.choice((2, 3)), "#fff") for _ in range(14))
        return grupo(x, y, v + rect(-5, -114, 10, 228, "#11163a") + rect(-80, -6, 160, 10, "#11163a") + rect(-104, 122, 208, 16, "#5a63a8", 4))
    gato = (traza("M74-14C130-10 128-58 100-52", "#0f1330", 15) + '<ellipse cx="10" cy="-30" rx="78" ry="34" fill="#0f1330"/>' + circ(-56, -42, 31, "#0f1330")
            + forma("M-84-58L-80-92L-58-70ZM-52-70L-30-90L-30-56Z", "#0f1330") + traza("M-70-42q6 7 12 0M-50-42q6 7 12 0", "#ffd23f", 3.5))
    calcetin = forma("M-16-84H18V-34L52-12C64 0 54 18 36 16L-8 6C-16 2-16-6-16-12Z", "#e287a8") + rect(-16, -84, 34, 13, "#fbf1dc") + rect(-16, -62, 34, 8, "#fbf1dc")

    def zeta(x, y, e):
        return grupo(x, y, traza("M-16-18H16L-16 18H16", "#b9c2f5", 9), -8, e)
    c += ventana(125, 340) + ventana(1475, 330)
    c += rect(0, 860, W, 140, "#3c3166") + "".join(traza(f"M{x} 860L{x - 60} 1000", "#2b2350", 4) for x in range(40, W + 80, 130))
    c += f'<ellipse cx="800" cy="935" rx="560" ry="46" fill="#4fb8a5" opacity=".85"/><ellipse cx="800" cy="935" rx="500" ry="36" fill="none" stroke="#fff" stroke-width="3" opacity=".4"/>'
    c += grupo(150, 880, gato, 0, 1.15) + zeta(60, 745, .7) + zeta(40, 680, .95) + zeta(66, 600, 1.25)
    c += grupo(1420, 900, calcetin) + grupo(1510, 912, calcetin, 12) + grupo(420, 930, calcetin, -8, .8)
    lampara = forma("M-34-170H34L62-96H-62Z", "#ffd98a") + rect(-5, -96, 10, 190, "#8f97d8") + rect(-38, 92, 76, 12, "#8f97d8", 5)
    c += circ(1370, 700, 190, "#ffd98a", 'opacity=".08"') + grupo(1370, 772, lampara, 0, .95)
    svg("sigilo", "#262c66", c)


def entrenador():
    """La pizarra del entrenador: jugadas, silbato y cronómetro."""
    silbato = circ(22, 12, 44, "#ffd23f") + forma("M-74-32H30V4H-20L-74-2Z", "#ffd23f") + circ(22, 12, 18, "#2a4a30") + rect(-30, -46, 26, 16, "#d9a52b", 3) + traza("M60-12C100-60 60-110 10-100", "#e4674f", 7)
    crono = rect(-12, -92, 24, 24, "#c9d8dc", 4) + circ(0, 0, 72, "#c9d8dc") + circ(0, 0, 58, PAPEL) + traza("M0 0V-40M0 0L24 14", "#e4674f", 7) + "".join(f'<g transform="rotate({k * 30})">{rect(-2, -54, 4, 10, "#2a4a30")}</g>' for k in range(12))
    borde = 'stroke="#fff" stroke-width="6"'
    c = ('<g opacity=".28">' + rect(60, 60, 1480, 880, "none", 10, borde) + traza("M800 60V940M60 300H260V700H60M1540 300H1340V700H1540", "#fff", 6)
         + circ(800, 500, 150, "none", borde) + "</g>")
    for x, y, t in ((110, 250, "x"), (200, 560, "o"), (90, 700, "x"), (1480, 230, "o"), (1400, 520, "x"), (1520, 690, "o"), (560, 890, "x"), (1050, 880, "o"), (210, 900, "o")):
        c += grupo(x, y, traza("M-22-22L22 22M22-22L-22 22", "#ffb39e", 10)) if t == "x" else circ(x, y, 25, "none", 'stroke="#9fe0f0" stroke-width="9"')
    for d in ("M128 290C200 340 110 440 180 520", "M1462 270C1380 320 1480 420 1420 480", "M600 880C760 800 880 960 1010 890", "M112 730C150 800 130 860 178 884"):
        c += traza(d, "#fff", 6, 'stroke-dasharray="18 14"')
    c += grupo(130, 420, silbato, -10, 1.1) + grupo(1480, 830, crono) + grupo(1500, 380, silbato, 12, .85) + grupo(340, 890, crono, 0, .75)
    svg("entrenador", "#2f6b41", c)


def actualizar():
    """Los vídeos que llegan: pantallas con su botón y las flechas de descarga."""
    def pantalla(x, y, color, giro, e=1.0):
        return grupo(x, y, rect(-92, -56, 200, 128, "#0003", 14) + rect(-100, -66, 200, 128, "#24102c", 14) + rect(-90, -56, 180, 92, color, 7) + forma("M-18-36L26-10L-18 16Z", "#fff")
                     + rect(-84, 44, 168, 7, "#fff5", 3) + rect(-84, 44, 92, 7, "#ffd23f", 3), giro, e)

    def baja(x, y, e=1.0, o=1.0):
        return f'<g opacity="{o}">' + grupo(x, y, traza("M0-44V26M-30 0L0 30L30 0M-40 54H40", "#ffd23f", 14), 0, e) + "</g>"
    c = "".join(rect(x, y, 34, 22, "#fff", 5, 'opacity=".08"') for y in (70, 968) for x in range(10, W, 62)) + rect(0, 56, W, 3, "#fff2") + rect(0, 104, W, 3, "#fff2")
    for x, y, col, g, e in ((112, 250, "#e4674f", -6, 1), (120, 560, "#3fa7ff", 5, 1), (112, 850, "#2fb58c", -5, 1), (1490, 330, "#8a6cf0", 6, 1), (1485, 640, "#f0993a", -5, 1), (1490, 900, "#e4674f", 5, .9),
                            (440, 900, "#f0993a", 4, .8), (800, 905, "#3fa7ff", -4, .8), (1150, 900, "#2fb58c", 5, .8)):
        c += pantalla(x, y, col, g, e)
    c += baja(110, 405, .9) + baja(116, 712, .9) + baja(1490, 190, .9) + baja(1488, 490, .9) + baja(1488, 780, .75) + baja(620, 900, .7, .8) + baja(975, 900, .7, .8)
    svg("actualizar", "#5c2d68", c)

if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for dibujo in (hoy, calendario, semana, rutinas, sigilo, entrenador, actualizar):
        dibujo()
