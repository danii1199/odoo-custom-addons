{
    "name": "Economía",
    "summary": "Tu economía en el apartado Personal: saldos de tus bancos (solo lectura), gastos e ingresos, "
               "recibos, presupuesto y lo que te deben de las suscripciones compartidas",
    "description": "Cuentas de cada banco por separado y la suma de todas: saldo y movimientos por Enable Banking "
                   "(PSD2, solo lectura, sin poder operar) o subiendo el extracto (Excel, CSV o Norma 43), y cuentas a "
                   "mano (efectivo, hucha). Gastos e ingresos por categoría con reglas que aprenden, apuntes a mano, "
                   "recibos y suscripciones propias con aviso antes del cobro, presupuesto mensual con aviso al "
                   "pasarse. Incluye Cuotas compartidas (antes su propio módulo): cuotas mensuales y recordatorios de "
                   "Bizum por WhatsApp (n8n + WAHA). Todo desde la web /economia (solo con el grupo).",
    "version": "20.0.2.3.0",
    "category": "Productivity",
    "author": "danii1199",
    "license": "LGPL-3",
    "depends": ["conectores"],
    "data": [
        "security/groups.xml",
        "security/ir.access.csv",
        "data/plantillas.xml",
        "data/categorias.xml",
        "data/ir_cron.xml",
        "views/cuotas_views.xml",
        "views/economia_views.xml",
        "views/menus.xml",
        "views/web_cuotas.xml",
        "views/web_economia.xml",
        "views/web_avisos.xml",
        "data/website_menu.xml",
    ],
    "assets": {
        "web.assets_frontend": ["economia/static/src/css/economia.css"],
    },
    "uninstall_hook": "uninstall_hook",
    "application": True,
    "installable": True,
}
