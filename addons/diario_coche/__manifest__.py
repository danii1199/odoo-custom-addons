{
    "name": "Diario del coche",
    "summary": "Repostajes con consumo real (L/100 km) y coste por km, y calendario de mantenimiento con avisos",
    "description": "Registro rápido de repostajes (km, litros, importe y precio/litro: con dos de los tres basta) y cálculo "
                   "del consumo real de lleno a lleno y del coste por kilómetro. Historial y calendario de mantenimiento "
                   "(neumáticos, aceite, filtros, pastillas, seguro, ITV) con próxima fecha y kilometraje, y avisos por "
                   "Telegram 30 días o 1.000 km antes de cada vencimiento. Web /coche (solo con el grupo) para gestionarlo todo desde el móvil.",
    "version": "20.0.1.3.0",
    "category": "Productivity",
    "author": "danii1199",
    "license": "LGPL-3",
    "depends": ["conectores"],
    "data": [
        "security/groups.xml",
        "security/ir.access.csv",
        "data/datos.xml",
        "data/ir_cron.xml",
        "views/coche_views.xml",
        "views/web_templates.xml",
        "data/website_menu.xml",
    ],
    "assets": {
        "web.assets_frontend": ["diario_coche/static/src/css/coche.css"],
    },
    "uninstall_hook": "uninstall_hook",
    "application": True,
    "installable": True,
}
