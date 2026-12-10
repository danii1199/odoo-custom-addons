{
    "name": "Portada del sitio",
    "summary": "Página de inicio del sitio web: panel personal con reloj, saludo, el cielo de Madrid y accesos a cada proyecto",
    "description": "Sustituye la portada vacía del sitio web por un panel: reloj, dónde está el sol o la luna en Madrid "
                   "y una tarjeta por proyecto instalado (Rutifuerta, Dead by Daylight, Overwatch, Apachas y los de automatización: coche, radar y economía) con un dato "
                   "en vivo. Cada tarjeta solo aparece si el módulo está instalado y el usuario tiene acceso. Apartados "
                   "«Personal» (/personal, con su propio grupo: Rutifuerta, coche y solicitudes de Instagram) y «Juegos» (/juegos, para todos: Dead by Daylight y Overwatch).",
    "version": "20.0.1.12.1",
    "category": "Website",
    "author": "danii1199",
    "license": "LGPL-3",
    "depends": ["website", "portal"],
    "data": [
        "security/groups.xml",
        "views/momento.xml",
        "views/portada.xml",
        "views/mi_menu.xml",
        "views/res_users.xml",
        "data/website_menu.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "inicio_web/static/src/css/fondos.css",
            "inicio_web/static/src/css/portada.css",
            "inicio_web/static/src/js/portada.js",
        ],
    },
    "installable": True,
    "auto_install": False,
}
