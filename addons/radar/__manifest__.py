{
    "name": "Radar",
    "summary": "Vigila precios de tiendas online, búsquedas de segunda mano (Wallapop, Vinted) y conciertos, con avisos por Telegram",
    "description": "Una sola app con tres partes. Precios: URLs de productos con precio objetivo, histórico diario y "
                   "aviso al llegar al objetivo diciendo si la bajada es real. Segunda mano: búsquedas guardadas de "
                   "Wallapop y Vinted con aviso de cada artículo nuevo que cumpla el filtro. Conciertos: artistas "
                   "seguidos, fechas en Madrid y vigilancia de venta, agotado y reventa. Todo con el worker de "
                   "navegador y avisos por Telegram (conectores). Web /radar (solo con el grupo) con una pestaña por "
                   "parte, para gestionarlo todo desde el móvil. Junta los antiguos rastreador_precios, segunda_mano y "
                   "radar_conciertos (scripts/fusionar.py).",
    "version": "20.0.2.5.0",
    "category": "Productivity",
    "author": "danii1199",
    "license": "LGPL-3",
    "depends": ["conectores"],
    "data": [
        "security/groups.xml",
        "security/ir.access.csv",
        "data/fuentes.xml",
        "data/ir_cron.xml",
        "views/precios_views.xml",
        "views/segunda_mano_views.xml",
        "views/conciertos_views.xml",
        "views/menus.xml",
        "views/web_precios.xml",
        "views/web_segunda_mano.xml",
        "views/web_conciertos.xml",
        "data/website_menu.xml",
    ],
    "assets": {
        "web.assets_frontend": ["radar/static/src/css/radar.css"],
    },
    "uninstall_hook": "uninstall_hook",
    "application": True,
    "installable": True,
}
