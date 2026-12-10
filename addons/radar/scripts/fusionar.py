"""Fusión de rastreador_precios, segunda_mano y radar_conciertos en el módulo radar (2026-12-09). Una vez por base.

Los modelos no cambian de nombre (precio.*, segunda.*, radar.*), así que las tablas y los datos se quedan como
están: solo cambia a qué módulo pertenecen sus registros. Desinstalar los antiguos e instalar radar borraría
los datos, por eso se hace así:

1. Quien tenga el grupo de segunda mano o el de conciertos pasa al de precios (que será radar.group_user).
2. Los crons (noupdate: si no, quedarían duplicados) toman los ids que usa radar en data/ir_cron.xml.
3. rastreador_precios pasa a llamarse radar (fila del módulo y sus ids externos).
4. Los ids externos de segunda_mano y radar_conciertos pasan a radar. Los que chocan con uno que ya tiene radar
   (grupo, categoría, privilegio, menú raíz, una plantilla) se renombran con el módulo de sufijo: como radar ya no
   los declara, la actualización los borra.
5. Se borran las filas de los dos módulos (sus restricciones y relaciones de tablas pasan antes a radar).
6. Las vistas guardan su id externo en `key` (el sitio web busca las plantillas por él): se pone al día.
7. Fuera las entradas sueltas del menú del sitio (/precios, /segunda-mano, /conciertos).

Después, con el código nuevo en addons/ (y sin las carpetas antiguas):
    odoo -d <base> -u radar,conectores,diario_coche,garantias,cuotas_compartidas,inicio_web --stop-after-init

Uso (Odoo parado o sin tráfico; antes, copia de la base):
    docker exec -i odoo odoo shell -d <base> --no-http < addons/radar/scripts/fusionar.py
"""
import logging

_log = logging.getLogger("radar.fusionar")

PRINCIPAL = "rastreador_precios"
OTROS = ("segunda_mano", "radar_conciertos")
CRONS = {
    ("rastreador_precios", "cron_revisar"): "cron_precios",
    ("segunda_mano", "cron_revisar"): "cron_segunda_mano",
    ("radar_conciertos", "cron_descubrir"): "cron_conciertos_descubrir",
    ("radar_conciertos", "cron_vigilar"): "cron_conciertos_vigilar",
}
URLS_ANTIGUAS = ["/precios", "/segunda-mano", "/conciertos"]


def fusionar(env):
    cr = env.cr
    cr.execute("SELECT name, id, state FROM ir_module_module WHERE name IN %s",
               ((PRINCIPAL, "radar") + OTROS,))
    modulos = {nombre: (ident, estado) for nombre, ident, estado in cr.fetchall()}
    if "radar" in modulos:
        print("Ya está hecho: el módulo radar existe en esta base.")
        return False
    if PRINCIPAL not in modulos:
        print("No hay rastreador_precios en esta base: no hay nada que fusionar (instala radar sin más).")
        return False
    radar_id = modulos[PRINCIPAL][0]

    # 1. Usuarios de los grupos que desaparecen → grupo de precios (será radar.group_user)
    cr.execute("SELECT res_id FROM ir_model_data WHERE module = %s AND name = 'group_user'", (PRINCIPAL,))
    grupo = cr.fetchone()[0]
    cr.execute("""
        INSERT INTO res_groups_users_rel (gid, uid)
        SELECT DISTINCT %s, r.uid FROM res_groups_users_rel r
          JOIN ir_model_data d ON d.res_id = r.gid AND d.model = 'res.groups' AND d.name = 'group_user'
         WHERE d.module IN %s
        ON CONFLICT DO NOTHING""", (grupo, OTROS))
    print(f"Usuarios añadidos al grupo de Radar: {cr.rowcount}")

    # 2. Crons (y la acción de servidor que va con cada uno)
    for (modulo, nombre), nuevo in CRONS.items():
        for sufijo in ("", "_ir_actions_server"):
            cr.execute("UPDATE ir_model_data SET name = %s WHERE module = %s AND name = %s",
                       (nuevo + sufijo, modulo, nombre + sufijo))

    # 3. rastreador_precios → radar
    cr.execute("UPDATE ir_module_module SET name = 'radar' WHERE id = %s", (radar_id,))
    cr.execute("UPDATE ir_model_data SET module = 'radar' WHERE module = %s", (PRINCIPAL,))
    cr.execute("UPDATE ir_model_data SET name = 'module_radar' WHERE module = 'base' AND name = %s",
               ("module_" + PRINCIPAL,))

    for modulo in OTROS:
        if modulo not in modulos:
            continue
        ident = modulos[modulo][0]
        # 4. Sus ids externos a radar (los que chocan, con sufijo: la actualización los borra)
        cr.execute("""
            UPDATE ir_model_data d SET name = d.name || '_' || %s
             WHERE d.module = %s AND EXISTS (SELECT 1 FROM ir_model_data o WHERE o.module = 'radar' AND o.name = d.name)
        """, (modulo, modulo))
        print(f"{modulo}: {cr.rowcount} ids externos renombrados por chocar")
        cr.execute("UPDATE ir_model_data SET module = 'radar' WHERE module = %s", (modulo,))
        print(f"{modulo}: {cr.rowcount} ids externos pasan a radar")
        # 5. Restricciones y relaciones de tablas a radar; fuera la fila del módulo
        cr.execute("UPDATE ir_model_constraint SET module = %s WHERE module = %s", (radar_id, ident))
        cr.execute("UPDATE ir_model_relation SET module = %s WHERE module = %s", (radar_id, ident))
        cr.execute("DELETE FROM ir_model_data WHERE module = 'base' AND model = 'ir.module.module' AND name = %s",
                   ("module_" + modulo,))
        cr.execute("DELETE FROM ir_module_module WHERE id = %s", (ident,))

    # 6. key de las vistas = su id externo
    cr.execute("""
        UPDATE ir_ui_view v SET key = 'radar.' || d.name
          FROM ir_model_data d
         WHERE d.model = 'ir.ui.view' AND d.res_id = v.id AND d.module = 'radar' AND v.key IS NOT NULL""")
    cr.execute("""
        UPDATE ir_ui_view SET key = 'radar.' || split_part(key, '.', 2)
         WHERE split_part(key, '.', 1) IN %s""", ((PRINCIPAL,) + OTROS,))

    # 7. Entradas antiguas del menú del sitio (radar crea /radar al actualizarse)
    env["website.menu"].sudo().search([("url", "in", URLS_ANTIGUAS)]).unlink()

    env.invalidate_all()
    cr.commit()
    print("Fusión hecha. Ahora: -u radar,conectores,diario_coche,garantias,cuotas_compartidas,inicio_web")
    return True


fusionar(env)  # noqa: F821 (env lo da odoo shell)
