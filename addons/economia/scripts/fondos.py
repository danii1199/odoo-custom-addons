"""Dibuja los fondos de Economía (static/src/fondos/*.svg), uno por apartado; los coloca static/src/css/economia.css.

Sin dependencias: `python3 addons/economia/scripts/fondos.py`. Lienzo de 1600x1000 pintado con `cover`. Las fichas tapan el
centro (x entre 240 y 1360 en un portátil), así que los dibujos van en los laterales y abajo; en el móvil se ve la franja
izquierda (x entre 0 y 460). Arriba en el centro van el título y las pestañas: ahí no se dibuja nada que estorbe."""
import math
import random
from pathlib import Path

SALIDA = Path(__file__).resolve().parent.parent / "static/src/fondos"
W, H = 1600, 1000
ORO, ORO2, ORO3, PAPEL = "#f2c14e", "#d99a2b", "#a86f17", "#fbf1dc"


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


def moneda(x, y, r, giro=0):
    """Moneda de euro de frente; el símbolo va dibujado para no depender de ninguna letra."""
    euro = (f'<path fill="none" stroke="{ORO3}" stroke-width="13" d="M28-30A40 40 0 1 0 28 30M-50-11H12M-50 11H8"/>')
    return grupo(x, y, circ(0, 0, 100, ORO2) + circ(0, 0, 88, ORO) + euro, giro, round(r / 100, 2))


def resumen():
    """Pilas de monedas que crecen, con la línea de evolución, y la hucha."""
    c = ""
    cimas = []
    for i, x in enumerate(range(250, 1600, 112)):
        n = 3 + round(i * 2.1 + (1.5 if i % 3 == 1 else -1 if i % 3 == 2 else 0))
        for k in range(n):
            y, d = 985 - (k + 1) * 24, (-3, 2, 4, -2)[(k + i) % 4]
            c += rect(x + d, y, 92, 22, ORO2, 7) + rect(x + d, y, 92, 14, ORO, 7)
        cimas.append((x + 46, 985 - n * 24 - 62))
    c += traza("M" + "L".join(f"{x} {y}" for x, y in [(60, 905)] + cimas), "#8fe3b0", 7, 'opacity=".75"')
    c += "".join(circ(x, y, 12, "#8fe3b0") for x, y in cimas)
    hucha = (forma("M-62 48h26v40h-26ZM30 48h26v40h-26Z", "#d9748a") + '<ellipse rx="100" ry="72" fill="#f49bab"/>'
             + forma("M40-62L86-92L84-34Z", "#d9748a") + rect(82, -18, 34, 42, "#d9748a", 12) + circ(94, -4, 4, "#8a3449") + circ(106, -4, 4, "#8a3449")
             + circ(56, -20, 7, "#5b1c2c") + rect(-30, -66, 46, 8, "#8a3449", 4) + traza("M-98-6C-128-22-122 18-104 8", "#d9748a", 8))
    c += grupo(128, 640, hucha) + moneda(122, 510, 32, 14) + moneda(60, 420, 22, -18) + moneda(176, 330, 17, 20)
    reja = "".join(f"M0 {y}h{W}" for y in range(180, 1000, 100))
    svg("resumen", "#11523f", traza(reja, "#a6e3b8", 1.5, 'opacity=".16"'), rect(0, 985, W, 15, "#0a3a2c"), c)


def cuentas():
    """El banco (templo con columnas), la cámara acorazada y la ciudad detrás."""
    az = random.Random(5)
    c, x = "", 0
    while x < W:
        an, al = az.randrange(70, 130), az.randrange(150, 400)
        c += rect(x, H - al, an, al, "#193f56")
        c += "".join(rect(vx, vy, 12, 18, "#f7d98a" if az.random() < .3 else "#245673") for vx in range(x + 14, x + an - 20, 28)
                     for vy in range(H - al + 20, H - 30, 40))
        x += an + 6
    banco = (forma("M-125-150L0-220L125-150Z", "#f3e6cc") + circ(0, -176, 17, ORO) + rect(-118, -150, 236, 18, "#d9c7a3")
             + "".join(rect(cx - 13, -128, 26, 108, "#f3e6cc") + rect(cx - 18, -132, 36, 9, "#d9c7a3") + rect(cx - 18, -26, 36, 9, "#d9c7a3")
                       for cx in (-92, -46, 46, 92)) + rect(-22, -96, 44, 79, "#7a4a2a", 4) + circ(12, -56, 3, ORO)
             + rect(-124, -17, 248, 12, "#d9c7a3") + rect(-138, -5, 276, 14, "#bda986"))
    c += rect(0, 960, W, 40, "#0f2c3d") + grupo(128, 952, banco, 0, .92)
    radios = "".join(f"M0 0L{150 * math.cos(a):.0f} {150 * math.sin(a):.0f}" for a in (k * math.tau / 5 - .3 for k in range(5)))
    puerta = (circ(0, 0, 236, "#2c6280") + circ(0, 0, 212, "#8fa9b6") + circ(0, 0, 186, "#5f7f90")
              + "".join(circ(199 * math.cos(k * math.tau / 16), 199 * math.sin(k * math.tau / 16), 8, "#dfe9ee") for k in range(16))
              + traza(radios, "#dfe9ee", 15) + "".join(circ(150 * math.cos(k * math.tau / 5 - .3), 150 * math.sin(k * math.tau / 5 - .3), 18, ORO) for k in range(5))
              + circ(0, 0, 44, "#dfe9ee") + circ(0, 0, 22, "#5f7f90"))
    c += grupo(1565, 430, puerta) + moneda(80, 300, 34, -12) + moneda(170, 400, 24, 16) + moneda(52, 480, 18, 8)
    svg("cuentas", "#1f4f6b", c)


def movimientos():
    """Dos carriles: lo que entra sube (izquierda, verde) y lo que sale baja (derecha, coral)."""
    def flecha(x, y, color, baja=False, e=1.0, o=1.0):
        return f'<g opacity="{o}">' + grupo(x, y, forma("M0-92L78-6H36V92H-36V-6H-78Z", color), 180 if baja else 0, e) + "</g>"

    def billete(x, y, giro, e=1.0):
        return grupo(x, y, rect(-72, -38, 144, 76, "#8fd6a8", 7) + rect(-63, -29, 126, 58, "#3f9a6c", 4) + circ(0, 0, 20, "#8fd6a8")
                     + circ(-46, 0, 6, "#8fd6a8") + circ(46, 0, 6, "#8fd6a8"), giro, e)
    c = "".join(traza(f"M{x} 0V{H}", "#fff", 2, 'opacity=".07" stroke-dasharray="3 22"') for x in range(30, W, 60))
    for y, e, o in ((170, .5, .45), (390, .85, .8), (660, 1.1, 1), (920, .8, .7)):
        c += flecha(90, y, "#4fd39a", False, e, o)
        c += flecha(1505, H - y + 60, "#ff8a73", True, e, o)
    for x, y in ((290, 300), (330, 760), (430, 530), (560, 900)):
        c += flecha(x, y, "#4fd39a", False, .3, .4) + flecha(W - x, H - y, "#ff8a73", True, .3, .4)
    c += (moneda(190, 285, 32, -10) + moneda(45, 520, 24, 12) + billete(160, 800, -14) + billete(1430, 690, 12)
          + moneda(1410, 370, 34, 14) + moneda(1562, 560, 24, -8) + billete(1475, 120, -10, .8))
    svg("movimientos", "#134a52", c)


def recibos():
    """Los recibos tendidos en la cuerda, cada uno con lo que se paga: luz, agua, tele, móvil, casa y música."""
    iconos = {
        "luz": forma("M6-34L-20 6H-2L-8 36L22-8H3Z", "#f0a92b"),
        "agua": forma("M0-36C16-12 24 0 24 12A24 24 0 0 1-24 12C-24 0-16-12 0-36Z", "#3f9fd8"),
        "tele": rect(-32, -24, 64, 44, "#d9485f", 7) + forma("M-9-14L14-2L-9 10Z", PAPEL) + rect(-16, 24, 32, 6, "#d9485f", 3),
        "movil": rect(-18, -34, 36, 66, "#5a4fc2", 7) + rect(-12, -25, 24, 42, "#cfc9ff", 2) + circ(0, 25, 4, PAPEL),
        "casa": forma("M0-34L34-4H24V30H-24V-4H-34Z", "#2f9a6c") + rect(-7, 6, 14, 24, PAPEL),
        "musica": circ(-14, 20, 11, "#b5408f") + circ(20, 12, 11, "#b5408f") + traza("M-5 20V-24L29-32V12", "#b5408f", 7),
    }

    def recibo(x, y, icono, giro, al=190):
        borde = "".join(f"L{66 - k * 11} {al - (10 if k % 2 else 0)}" for k in range(13))
        cuerpo = (forma(f"M-66 0H66V{al}{borde}V0Z", "#00000040", 'transform="translate(7 9)"') + forma(f"M-66 0H66V{al}{borde}V0Z", PAPEL)
                  + f'<g transform="translate(0 56)">{iconos[icono]}</g>'
                  + "".join(rect(-46, 106 + k * 18, w, 7, "#cdbb98", 3) for k, w in enumerate((92, 64))) + rect(8, 146, 38, 11, "#8a6f45", 3)
                  + "".join(rect(px - 6, -18, 12, 34, "#e0a458", 3) + rect(px - 6, -4, 12, 4, "#8a5a22") for px in (-40, 40)))
        return grupo(x, y, cuerpo, giro)
    c = ""
    for y, trozos in ((250, ((80, "luz", -4), (228, "musica", 3), (1395, "agua", -3), (1535, "tele", 4))),
                      (560, ((70, "casa", 3), (214, "movil", -4), (800, "luz", 2), (1390, "musica", 4), (1532, "casa", -3))),
                      (865, ((90, "agua", -3), (240, "tele", 4), (460, "luz", -2), (690, "casa", 3), (920, "movil", -3), (1150, "agua", 2), (1385, "luz", -4), (1530, "movil", 3)))):
        c += traza(f"M-20 {y - 26}Q800 {y + 46} 1620 {y - 26}", "#e9d3b0", 5)
        c += "".join(recibo(x, y - 26 + 36 * (1 - ((x - 800) / 820) ** 2), i, g) for x, i, g in trozos)
    svg("recibos", "#5f3a63", "".join(traza(f"M{x} 0V{H}", "#fff", 26, 'opacity=".035"') for x in range(20, W, 80)), c)


def presupuesto():
    """La despensa: un frasco de monedas para cada cosa, unos más llenos que otros."""
    az = random.Random(9)
    tapas = ("#e4674f", "#4fb8a5", "#f0b541", "#7c8fe0", "#e287a8")

    def frasco(x, y, lleno, tapa):
        c = rect(-52, -150, 104, 150, "#ffffff2e", 20)
        filas = round(lleno * 6)
        for f in range(filas):
            for k in range(4 if f % 2 == 0 else 3):
                mx = -34 + k * 23 + (0 if f % 2 == 0 else 11)
                c += circ(mx, -15 - f * 19, 13, ORO2) + circ(mx, -15 - f * 19, 9, ORO)
        c += (traza("M-42-122V-36", "#fff", 6, 'opacity=".4"') + rect(-46, -172, 92, 26, tapa, 7) + rect(-46, -154, 92, 8, "#00000030", 3)
              + rect(-27, -76, 54, 34, PAPEL, 4) + rect(-18, -65, 36, 5, "#b59a6d", 2) + rect(-18, -55, 22, 5, "#b59a6d", 2))
        return grupo(x, y, c)
    c = "".join(traza(f"M0 {y}H{W}", "#3f2412", 3, 'opacity=".35"') for y in range(60, H, 125))
    for fila, y in enumerate((390, 680, 965)):
        c += rect(0, y, W, 24, "#a8703f") + rect(0, y + 16, W, 10, "#5a3419")
        for i, x in enumerate(range(72, W, 146)):
            lleno, tapa = az.choice((.25, .4, .6, .8, 1)), tapas[(i + fila * 2) % 5]
            if fila or not 260 < x < 1340:
                c += frasco(x, y, lleno, tapa)
    svg("presupuesto", "#73482a", c)


def cuotas():
    """Una moneda partida en porciones, como una pizza: cada uno paga la suya."""
    tonos = (("#f2c14e", "#d99a2b"), ("#ff9d6b", "#d66f3f"), ("#7fdcb0", "#45a97c"), ("#f58fae", "#c95f80"), ("#8fc7f5", "#5794c9"), ("#ffe08a", "#d9b44a"))

    def porcion(r, ancho, t):
        a = math.radians(ancho / 2)

        def sector(q):
            return f"M0 0L{q * math.sin(-a):.0f} {-q * math.cos(a):.0f}A{q} {q} 0 0 1 {q * math.sin(a):.0f} {-q * math.cos(a):.0f}Z"
        m = r * .62
        return (forma(sector(r), tonos[t % 6][1]) + forma(sector(round(r * .9)), tonos[t % 6][0])
                + circ(0, -m - r * .06, r * .085, "#173f3a") + forma(f"M{-r * .14:.0f} {-m + r * .2:.0f}a{r * .14:.0f} {r * .16:.0f} 0 0 1 {r * .28:.0f} 0Z", "#173f3a"))

    def tarta(x, y, r, partes, giro=0, aparte=0):
        return grupo(x, y, "".join(f'<g transform="rotate({k * 360 / partes:.0f}) translate(0 {-r * (.36 if k == aparte else .06):.0f})">{porcion(r, 360 / partes, k)}</g>'
                                   for k in range(partes)), giro)
    az = random.Random(2)
    c = "".join(circ(az.randrange(W), az.randrange(H), az.randrange(4, 9), "#fff", 'opacity=".09"') for _ in range(90))
    c += tarta(112, 610, 150, 6, 10, 1) + tarta(1490, 330, 165, 5, -8, 4) + tarta(1500, 800, 120, 4, 20, 0) + tarta(150, 270, 74, 3, 0, 1) + tarta(330, 905, 92, 6, 0, 2)
    c += tarta(760, 930, 78, 5, 14, 0) + tarta(1130, 900, 84, 6, 0, 5)
    svg("cuotas", "#1b6158", c)


def suscripciones():
    """Los servicios que se renuevan solos: cada uno en su ficha, con la flecha de renovación alrededor."""
    iconos = (forma("M-22-32L36 0L-22 32Z", "#fff"), circ(-18, 24, 13, "#fff") + circ(24, 14, 13, "#fff") + traza("M-8 24V-28L34-36V14", "#fff", 8),
              forma("M-34 24a22 22 0 0 1 2-44a30 30 0 0 1 56-2a24 24 0 0 1 8 46Z", "#fff"),
              forma("M0 34C-60-4-34-42-12-32Q-3-28 0-18Q3-28 12-32C34-42 60-4 0 34Z", "#fff"),
              rect(-40, -20, 80, 46, "#fff", 22) + traza("M-22-6V14M-32 4H-12", "#3a4f9a", 7) + circ(18, -2, 6, "#3a4f9a") + circ(28, 10, 6, "#3a4f9a"),
              forma("M-30-34H-4V30Q-16 22-30 26ZM30-34H4V30Q16 22 30 26Z", "#fff"))
    colores = ("#e2495b", "#2fb573", "#3f9fe8", "#e0609a", "#8a6cf0", "#f0993a")

    def ficha(x, y, i, e=1.0, giro=0):
        r = 112
        arcos = ""
        for g in (0, 180):
            arcos += (f'<g transform="rotate({g})">' + traza(f"M{-r} -20A{r + 2} {r + 2} 0 0 1 72-88", "#9fc4ff", 9, 'opacity=".75"')
                      + forma("M62-116L104-66L50-62Z", "#9fc4ff", 'opacity=".75"') + "</g>")
        return grupo(x, y, arcos + rect(-58, -58, 116, 116, colores[i % 6], 28) + iconos[i % 6], giro, e)
    c = "".join(rect(x, y, 44, 44, "#fff", 11, 'opacity=".045"') for x in range(20, W, 88) for y in range(20, H, 88))
    for x, y, i, e, g in ((110, 300, 0, .9, -8), (118, 570, 1, 1, 6), (105, 845, 2, .9, -4), (1490, 220, 3, .9, 6), (1485, 490, 4, 1, -6),
                          (1495, 770, 5, .95, 5), (360, 900, 3, .7, 5), (640, 915, 0, .65, -5), (930, 905, 2, .65, 4), (1220, 910, 1, .7, -6)):
        c += ficha(x, y, i, e, g)
    svg("suscripciones", "#27427f", c)


def mensajes():
    """Una conversación: globos que preguntan por el Bizum y los dos tics."""
    def globo(x, y, an, lineas, mio):
        al = 34 + 24 * len(lineas) + (14 if mio else 0)
        fondo, tinta = ("#a9ecbd", "#4f9a6c") if mio else ("#fbf8ef", "#bdb6a2")
        pico = f"M{an - 22} 0h40l-30 34Z" if mio else "M22 0h-40l30 34Z"
        c = forma(pico, fondo) + rect(0, 0, an, al, fondo, 18)
        c += "".join(rect(20, 22 + k * 24, (an - 40) * w, 9, tinta, 4) for k, w in enumerate(lineas))
        if mio:
            c += "".join(traza(f"M{an - 46 + d} {al - 18}l7 7l13-15", "#2f8fd8", 4) for d in (0, 10))
        return grupo(x, y, c)
    az = random.Random(8)
    dibujos = (lambda: circ(0, 0, 18, "none", 'stroke="#fff" stroke-width="4"') + traza("M7-6A9 9 0 1 0 7 6M-13-2H3M-13 3H2", "#fff", 3),
               lambda: traza("M-18-12h36v24h-22l-10 10v-10h-4Z", "#fff", 4), lambda: traza("M0 16C-30-4-14-22 0-8C14-22 30-4 0 16Z", "#fff", 4))
    c = '<g opacity=".1">' + "".join(grupo(x + az.randrange(-18, 18), y + az.randrange(-18, 18), dibujos[az.randrange(3)](), az.randrange(-25, 25))
                                     for x in range(50, W, 110) for y in range(50, H, 110)) + "</g>"
    for x, y, an, li, mio in ((24, 250, 180, (1, .6), False), (40, 385, 186, (.9, 1, .5), True), (24, 570, 170, (.7,), False), (34, 690, 196, (1, .8), True),
                              (24, 850, 190, (1, .9, .4), False), (1385, 190, 190, (1, .7), True), (1372, 330, 176, (.8, 1, .6), False), (1392, 510, 180, (.8,), True),
                              (1372, 630, 190, (1, .5), False), (1384, 770, 192, (1, .9, .7), True), (420, 880, 210, (.9, .5), False), (900, 870, 220, (1, .7), True)):
        c += globo(x, y, an, li, mio)
    svg("mensajes", "#0f5a4c", c)


def envios():
    """Aviones de papel con su estela: los avisos que ya han salido."""
    def avion(x, y, e, giro):
        return grupo(x, y, forma("M-80 10L90-60L10 70L-8 30Z", "#fff") + forma("M90-60L-8 30L-22 78L-40 18Z", "#cfe3f0") + forma("M-22 78L-8 30L10 46Z", "#9dbfd4"), giro, e)
    c = "".join(traza(f"M{x} {y}h{a}", "#fff", 22, 'opacity=".13"') for x, y, a in
                ((30, 190, 130), (80, 222, 90), (1400, 600, 150), (1370, 632, 80), (40, 480, 110), (1440, 150, 100), (500, 930, 190), (580, 962, 110), (1040, 905, 150)))
    for d in ("M-20 980C120 940 250 830 150 760S-10 800 60 690S160 640 170 610", "M1340 1010C1420 930 1620 920 1560 800S1390 800 1440 690S1500 540 1500 420",
              "M-20 430C60 440 90 400 110 350", "M380 1000C520 900 640 1010 760 900"):
        c += traza(d, "#fff", 5, 'opacity=".65" stroke-dasharray="4 20"')
    c += avion(165, 545, .95, -22) + avion(1500, 330, 1.15, -28) + avion(135, 290, .6, -14) + avion(810, 870, .7, 0) + avion(1440, 880, .55, 8)
    svg("envios", "#2b6d96", c)


def avisos():
    """Móviles que avisan: la notificación del banco sale de la pantalla con su moneda."""
    def movil(x, y, giro, e, llega):
        c = rect(-74, -150, 148, 300, "#1d2030", 24) + rect(-64, -138, 128, 276, "#8fa4e8", 16) + rect(-18, -130, 36, 8, "#1d2030", 4)
        c += "".join(rect(-50 + 36 * (k % 3), 20 + 38 * (k // 3), 26, 26, "#fff", 7, 'opacity=".35"') for k in range(9))
        c += rect(-104, -92, 208, 76, "#00000040", 16, 'transform="translate(5 8)"') + rect(-104, -92, 208, 76, PAPEL, 16)
        c += moneda(-70, -54, 23) + rect(-36, -72, 84, 10, "#6b6f86", 5) + rect(-36, -50, 58, 9, "#c3bfb0", 4)
        flecha = "M70-40v-26m-11 11l11-11l11 11" if llega else "M70-66v26m-11-11l11 11l11-11"
        c += traza(flecha, "#2f9a6c" if llega else "#d9485f", 7)
        c += "".join(traza(f"M{s * 88} {-128 - k * 4}q{s * 14}-16 {s * 4}-34", "#f2c14e", 6) for s in (-1, 1) for k in (0,))
        return grupo(x, y, c, giro, e)
    c = "".join(circ(x, y, r, "none", 'stroke="#fff" stroke-width="3" opacity=".09"')
                for x, y in ((150, 330), (1470, 420), (800, 940)) for r in (190, 260, 330, 400))
    for x, y, g, e, llega in ((140, 330, -8, .95, False), (150, 780, 7, 1, True), (1465, 300, 8, 1, True), (1470, 760, -6, 1.05, False),
                              (520, 935, -5, .75, True), (1070, 945, 6, .75, False)):
        c += movil(x, y, g, e, llega)
    svg("avisos", "#34418a", c)


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for dibujo in (resumen, cuentas, movimientos, recibos, presupuesto, cuotas, suscripciones, mensajes, envios, avisos):
        dibujo()
