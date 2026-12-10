"""Dibuja el fondo de Apachas (static/src/fondos/restaurante.svg); lo coloca static/src/css/apachas.css.

Sin dependencias: `python3 addons/apachas/scripts/fondos.py`. Un verde liso con degradado y dos símbolos de restaurante:
los cubiertos, casi del mismo tono, y la campana del camarero en dorado. Lienzo de 1600x1000 pintado con `cover`: la app
tapa el centro y en el móvil se ve la franja derecha."""
from pathlib import Path

SALIDA = Path(__file__).resolve().parent.parent / "static/src/fondos"

# Siluetas de una sola pieza, para que la transparencia no marque los solapes
TENEDOR = ("M-46-330a11 11 0 0 1 22 0V-190a13 13 0 0 0 13 13V-330a11 11 0 0 1 22 0V-177a13 13 0 0 0 13-13V-330a11 11 0 0 1 22 0V-170"
           "C46-128 34-104 17-92L24 300a24 24 0 0 1-48 0L-17-92C-34-104-46-128-46-170Z")
CUCHILLO = "M-22-322C-22-344 2-346 14-322C44-262 50-120 40-20H18L24 300a23 23 0 0 1-46 0Z"
CAMPANA = ("M-17-193a17 17 0 1 1 34 0c0 7-4 13-9 16v7C92-165 160-92 166-8H-166C-160-92-92-165-8-170v-7c-5-3-9-9-9-16Z"
           "M-186 10H186a13 13 0 0 1 0 26H-186a13 13 0 0 1 0-26Z")


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    datos = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1000" width="1600" height="1000" '
             'preserveAspectRatio="xMidYMid slice"><defs><linearGradient id="f" x1="0" y1="0" x2="1" y2="1">'
             '<stop offset="0" stop-color="#2f8f74"/><stop offset="1" stop-color="#17594d"/></linearGradient></defs>'
             '<path fill="url(#f)" d="M0 0h1600v1000H0Z"/>'
             f'<g fill="#fff" opacity=".1"><path transform="translate(120 530)" d="{TENEDOR}"/>'
             f'<path transform="translate(256 530)" d="{CUCHILLO}"/></g>'
             f'<g transform="translate(1413 760) scale(.84)"><path fill="#f2c14e" opacity=".9" d="{CAMPANA}"/>'
             '<path fill="none" stroke="#fff" stroke-width="11" stroke-linecap="round" opacity=".45" d="M-126-52C-112-92-84-120-50-134"/></g>'
             "</svg>\n")
    (SALIDA / "restaurante.svg").write_text(datos, encoding="utf-8")


if __name__ == "__main__":
    main()
