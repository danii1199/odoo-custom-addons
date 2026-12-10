"""Dibuja los fondos ilustrados del sitio (static/src/fondos/*.svg); los coloca static/src/css/fondos.css.

Sin dependencias: `python3 addons/inicio_web/scripts/fondos.py`. Son dibujos propios y deterministas (semilla fija): para
cambiar un color o un trazo se toca aquí y se vuelve a lanzar. Todos se pintan con `cover`, así que en un móvil solo
se ve una franja de unos 460 px de ancho: la central (x entre 570 y 1030) o, en el valle, la del sol y la casa (x entre
970 y 1430, por `--fz-posicion: 85% bottom`). Donde va el texto (arriba, en el centro) no se dibuja nada que estorbe."""
import math
import random
from pathlib import Path

SALIDA = Path(__file__).resolve().parent.parent / "static/src/fondos"
W, H = 1600, 1000


def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def svg(nombre, cuerpo, w=W, h=H):
    datos = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
             f'preserveAspectRatio="xMidYMid slice">{"".join(cuerpo)}</svg>\n')
    (SALIDA / f"{nombre}.svg").write_text(datos, encoding="utf-8")
    print(f"{nombre}.svg  {len(datos) / 1024:.1f} KB")


def linea(puntos, cerrar=False):
    return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in puntos) + ("Z" if cerrar else "")


# ---------------------------------------------------------------- Portada: un valle que cambia con la hora
MOMENTOS = {
    #            cielo de arriba al horizonte                       astro (color, x, y, r)        montes de lejos a cerca
    "amanecer": (("#3a3474", "#8b4a7c", "#d9706a", "#f2a56b"), ("#ffe2a8", 1330, 500, 62),
                 ("#8d4a73", "#653a69", "#452b57", "#2d1f42")),
    "dia": (("#12508f", "#1d6ea6", "#3189b3", "#5fb0bd"), ("#fff1b8", 1330, 190, 54),
            ("#2c7f8b", "#1f6a6a", "#17534d", "#0f3d38")),
    "atardecer": (("#27306b", "#6a3b80", "#bf4c68", "#ef8b50"), ("#ffd07a", 1330, 520, 80),
                  ("#7a3a6b", "#562d5f", "#3b224e", "#271839")),
    "noche": (("#0d2350", "#15386f", "#235687", "#3b7c9c"), ("#f4f0d8", 1330, 190, 40),
              ("#1f5280", "#17406d", "#113159", "#0c2445")),
}


def monte(base, alto, fase, x):
    return base - alto * (.55 * math.sin(x / 265 + fase) + .3 * math.sin(x / 118 + fase * 2.1)
                          + .15 * math.sin(x / 47 + fase * 3.7))


def valle(momento, pixel=False):
    cielo, (c_astro, ax, ay, ar), montes = MOMENTOS[momento]
    az = random.Random(7)
    paso = 20 if pixel else 8
    out = ['<defs><linearGradient id="c" x2="0" y2="1">',
           *(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip((0, .3, .55, .72), cielo)),
           "</linearGradient></defs>"]
    if pixel:   # cielo a franjas, como en una consola antigua
        out = []
        colores = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in cielo]
        for i in range(18):
            t = i / 17 * 3
            a, b = colores[int(min(t, 2))], colores[int(min(t, 2)) + 1]
            f = t - int(min(t, 2))
            c = "#" + "".join(f"{round(p + (q - p) * f):02x}" for p, q in zip(a, b))
            out.append(f'<path fill="{c}" d="M0 {i * 40}h{W}v{H - i * 40}H0Z"/>')
    else:
        out.append(f'<path fill="url(#c)" d="M0 0h{W}v{H}H0Z"/>')

    if momento == "noche":
        for _ in range(90):
            x, y = az.uniform(0, W), az.uniform(0, 520)
            if pixel:
                out.append(f'<path fill="#fff" opacity="{az.choice((.35, .6, .9))}" d="M{int(x / 5) * 5} {int(y / 5) * 5}h5v5h-5Z"/>')
            else:
                out.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(az.uniform(.8, 2.1))}" fill="#fff" opacity="{n(az.uniform(.3, .9))}"/>')
    if pixel:
        lado = 10
        pasos = range(-ar // lado - 1, ar // lado + 2)
        celdas = "".join(f"M{ax + i * lado} {ay + j * lado}h{lado}v{lado}h-{lado}Z" for i in pasos for j in pasos
                         if (i + .5) ** 2 + (j + .5) ** 2 <= (ar / lado) ** 2)
        out.append(f'<path fill="{c_astro}" d="{celdas}"/>')
    else:
        for k, o in ((2.6, .1), (1.7, .16), (1, 1)):
            out.append(f'<circle cx="{ax}" cy="{ay}" r="{n(ar * k)}" fill="{c_astro}" opacity="{o}"/>')
        if momento == "noche":
            out.append(f'<circle cx="{ax + 17}" cy="{ay - 9}" r="{ar - 5}" fill="#1a4379"/>')
    if momento != "noche":   # nubes: tiras redondeadas, no manchas
        for x, y, largo in ((30, 330, 120), (70, 358, 70), (620, 92, 150), (1390, 330, 150), (1340, 358, 90), (1440, 110, 130)):
            out.append(f'<path d="M{x} {y}h{largo}" stroke="#fff" stroke-width="{20 if pixel else 16}" opacity=".2" '
                       f'stroke-linecap="{"butt" if pixel else "round"}"/>')

    for i, (color, base, alto, fase) in enumerate(zip(montes, (655, 745, 840, 935), (95, 70, 60, 42), (.4, 2.2, 4.4, .9))):
        puntos = []
        for x in range(0, W + paso, paso):
            y = monte(base, alto, fase, x)
            if pixel:
                y = round(y / paso) * paso
                puntos += [(x, y), (x + paso, y)]
            else:
                puntos.append((x, y))
        out.append(f'<path fill="{color}" d="{linea(puntos)}V{H}H0Z"/>')
        if i == 2:   # pinos y la casa, en el monte de delante
            pinos = ""
            for _ in range(34):
                x = az.choice((az.uniform(0, 1080), az.uniform(1290, W)))
                y, t = monte(base, alto, fase, x) + 5, az.uniform(16, 34)
                if pixel:
                    x, y, t = round(x / 10) * 10, round(y / 10) * 10, round(t / 10) * 10
                    pinos += f"M{x} {y}v-{t}h10v{t}ZM{x - 10} {y}v-{t - 10}h30v{t - 10}Z"
                else:
                    pinos += f"M{n(x - t * .32)} {n(y)}L{n(x)} {n(y - t * 1.6)}L{n(x + t * .32)} {n(y)}Z"
            out.append(f'<path fill="{montes[3]}" d="{pinos}"/>')
            cx, cy = 1170, round(monte(base, alto, fase, 1200) / 10) * 10 + 10
            luz = "#ffd76a" if momento in ("noche", "atardecer") else "#bfe3e6"
            tejado = f"M{cx - 10} {cy - 30}h80v-10h-10v-10h-60v10h-10Z" if pixel else f"M{cx - 9} {cy - 30}L{cx + 30} {cy - 58}L{cx + 69} {cy - 30}Z"
            out.append(f'<path fill="{montes[3]}" d="M{cx + 46} {cy - 40}v-26h9v26Z"/>'
                       f'<path fill="#f3e6d0" opacity=".9" d="M{cx} {cy}v-30h60v30Z"/><path fill="#b5483a" d="{tejado}"/>'
                       f'<path fill="{luz}" d="M{cx + 10} {cy - 22}h12v12h-12ZM{cx + 38} {cy - 22}h12v12h-12Z"/>')
    svg(("juegos-" if pixel else "inicio-") + momento, out)


# ---------------------------------------------------------------- Ajustes: panel de conexiones con sus cables
def ajustes():
    az = random.Random(12)
    out = [f'<defs><pattern id="p" width="80" height="80" patternUnits="userSpaceOnUse"><circle cx="40" cy="40" r="9" fill="#252a66"/>'
           f'<circle cx="40" cy="41.5" r="9" fill="none" stroke="#6a72cf" stroke-width="1.5" opacity=".7"/></pattern></defs>'
           f'<path fill="#353b86" d="M0 0h{W}v{H}H0Z"/><path fill="url(#p)" d="M0 0h{W}v{H}H0Z"/>']
    for x1, y1, x2, y2, c in ((1, 1, 4, 3, "#ff8a5c"), (2, 7, 5, 10, "#4fd1b5"), (0, 4, 3, 8, "#ffd166"), (15, 1, 18, 4, "#4fd1b5"),
                              (16, 6, 19, 9, "#ff8a5c"), (14, 9, 18, 7, "#ffd166"), (7, 11, 12, 10, "#f47fb0")):
        x1, y1, x2, y2 = (v * 80 + 40 for v in (x1, y1, x2, y2))
        caida = max(y1, y2) + az.uniform(110, 190)
        d = f"M{x1} {y1}C{x1} {n(caida)} {x2} {n(caida)} {x2} {y2}"
        out.append(f'<path fill="none" stroke="#1b1f52" stroke-width="13" opacity=".55" transform="translate(5 8)" d="{d}"/>'
                   f'<path fill="none" stroke="{c}" stroke-width="10" stroke-linecap="round" d="{d}"/>'
                   + "".join(f'<circle cx="{x}" cy="{y}" r="15" fill="{c}"/><circle cx="{x}" cy="{y}" r="6" fill="#1b1f52"/>'
                             for x, y in ((x1, y1), (x2, y2))))
    svg("ajustes", out)


# ---------------------------------------------------------------- Solicitudes IG: franjas de cámara instantánea
def solicitudes():
    out = [f'<path fill="#5b1c4c" d="M0 0h{W}v{H}H0Z"/><g fill="none" stroke-width="46">']
    cx, cy = 960, 400
    for k, c in enumerate(("#ffc75f", "#ff9a4d", "#f7673e", "#e1306c", "#a62a86")):
        r = 380 + k * 45
        out.append(f'<path stroke="{c}" d="M-60 {cy + r}H{cx}A{r} {r} 0 0 0 {cx + r} {cy}V-60"/>')
    out.append("</g>")
    svg("solicitudes", out)


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for m in MOMENTOS:
        valle(m)
        valle(m, pixel=True)
    for dibujo in (ajustes, solicitudes):
        dibujo()
