{
    "name": "Conectores",
    "summary": "Telegram, worker de navegador y n8n para los demás módulos (avisos, botones y scraping)",
    "description": "Base común de los módulos de automatización: enviar avisos por Telegram (texto, foto, documento, "
                   "botones), recibir los botones pulsados (webhook de Telegram) y repartirlos, llamar al worker "
                   "Python/Playwright y a los webhooks de n8n, y el marco común de sus páginas web (entradas en el menú del sitio) y sus ajustes en /ajustes-automatizacion. Los secretos llegan por variables de entorno.",
    "version": "20.0.1.6.1",
    "category": "Productivity",
    "author": "danii1199",
    "license": "LGPL-3",
    "depends": ["base", "website"],
    "data": [
        "security/ir.access.csv",
        "data/ir_config_parameter.xml",
        "views/panel_views.xml",
        "views/web_templates.xml",
        "data/website_menu.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "conectores/static/src/css/web.css",
        ],
    },
    "uninstall_hook": "uninstall_hook",
    "installable": True,
}
