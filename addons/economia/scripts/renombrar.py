"""cuotas_compartidas pasa a llamarse economia (2026-12-09). Una vez por base.

Los modelos de cuotas no cambian de nombre (cuota.*), así que sus tablas y datos se quedan como están: solo cambia
el nombre del módulo. Desinstalar cuotas_compartidas e instalar economia borraría los datos, por eso se hace así:

1. La fila del módulo y sus ids externos pasan a `economia` (también el id `base.module_…`).
2. Las vistas guardan su id externo en `key` (el sitio web busca las plantillas por él): se pone al día.
3. Fuera la entrada /cuotas del menú del sitio (economia crea /economia al actualizarse; /cuotas redirige).
El parámetro `cuotas_compartidas.max_envios_dia` mantiene su nombre (así se conserva el valor guardado).

Después, con el código nuevo en addons/ (y sin la carpeta antigua):
    odoo -d <base> -u economia,inicio_web --stop-after-init

Uso (Odoo parado o sin tráfico; antes, copia de la base):
    docker exec -i odoo odoo shell -d <base> --no-http < addons/economia/scripts/renombrar.py
"""
ANTIGUO, NUEVO = "cuotas_compartidas", "economia"


def renombrar(env):
    cr = env.cr
    cr.execute("SELECT name, id FROM ir_module_module WHERE name IN %s", ((ANTIGUO, NUEVO),))
    modulos = dict(cr.fetchall())
    if NUEVO in modulos:
        print("Ya está hecho: el módulo economia existe en esta base.")
        return False
    if ANTIGUO not in modulos:
        print("No hay cuotas_compartidas en esta base: instala economia sin más.")
        return False

    # 1. Módulo e ids externos
    cr.execute("UPDATE ir_module_module SET name = %s WHERE id = %s", (NUEVO, modulos[ANTIGUO]))
    cr.execute("UPDATE ir_model_data SET module = %s WHERE module = %s", (NUEVO, ANTIGUO))
    print(f"{cr.rowcount} ids externos pasan a economia")
    cr.execute("UPDATE ir_model_data SET name = %s WHERE module = 'base' AND name = %s",
               ("module_" + NUEVO, "module_" + ANTIGUO))
    cr.execute("UPDATE ir_module_module_dependency SET name = %s WHERE name = %s", (NUEVO, ANTIGUO))

    # 2. key de las vistas
    cr.execute("""
        UPDATE ir_ui_view SET key = %s || '.' || split_part(key, '.', 2)
         WHERE split_part(key, '.', 1) = %s""", (NUEVO, ANTIGUO))
    print(f"{cr.rowcount} vistas con la key al día")

    # 3. Entrada antigua del menú del sitio (en todas sus copias por sitio web)
    env["website.menu"].sudo().search([("url", "=", "/cuotas")]).unlink()

    env.invalidate_all()
    cr.commit()
    print("Renombrado. Ahora: -u economia,inicio_web")
    return True


renombrar(env)  # noqa: F821 (env lo da odoo shell)
