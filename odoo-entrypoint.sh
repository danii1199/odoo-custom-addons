#!/bin/bash
# Genera /etc/odoo/odoo.conf a partir de odoo.conf (montado como odoo.base.conf) y añade lo que no va en git:
#  - addons_path: /mnt/extra-addons (= addons/ del repo; cada subcarpeta con __manifest__.py es un módulo),
#    solo si ya hay alguno
#  - admin_passwd: contraseña maestra del gestor de bases de datos (ODOO_MASTER_PASSWORD_FILE o ODOO_MASTER_PASSWORD)
#  - db_password: contraseña de Postgres (PASSWORD_FILE o PASSWORD). Va al archivo (permisos 600) y no como argumento
#    del proceso, donde se vería con `ps`.
#  - dbfilter: qué bases se pueden abrir desde el navegador (variable de entorno ODOO_DBFILTER, opcional)
# Secretos: lo más seguro es un archivo montado en solo lectura (secrets de Docker Compose, /run/secrets/…) con su ruta
# en <VARIABLE>_FILE; si no, la variable de entorno. Los módulos leen así los suyos (conectores: secreto()).
# Después sigue con el entrypoint oficial de la imagen.
set -e

# secreto NOMBRE → valor de $NOMBRE_FILE (archivo) o de $NOMBRE
secreto() {
    local ruta_var="${1}_FILE"
    if [ -n "${!ruta_var:-}" ]; then
        [ -r "${!ruta_var}" ] || { echo "No se puede leer el archivo de ${1} (${ruta_var})" >&2; exit 1; }
        local valor
        valor="$(< "${!ruta_var}")"
        printf '%s' "${valor%$'\n'}"
    else
        printf '%s' "${!1:-}"
    fi
}

master="$(secreto ODOO_MASTER_PASSWORD)"
: "${master:?Falta ODOO_MASTER_PASSWORD_FILE u ODOO_MASTER_PASSWORD (protege el gestor de bases de datos)}"
db_password="$(secreto PASSWORD)"

paths=""
if compgen -G "/mnt/extra-addons/*/__manifest__.py" > /dev/null; then
    paths=/mnt/extra-addons
fi

umask 077
{
    cat /etc/odoo/odoo.base.conf
    echo
    if [ -n "$paths" ]; then echo "addons_path = $paths"; fi
    echo "admin_passwd = $master"
    if [ -n "$db_password" ]; then echo "db_password = $db_password"; fi
    if [ -n "${ODOO_DBFILTER:-}" ]; then echo "dbfilter = $ODOO_DBFILTER"; fi
} > /etc/odoo/odoo.conf
chmod 600 /etc/odoo/odoo.conf
# Que no lleguen al proceso de Odoo ni al entrypoint oficial (que pasaría la de Postgres como argumento)
unset master db_password ODOO_MASTER_PASSWORD ODOO_MASTER_PASSWORD_FILE PASSWORD PASSWORD_FILE

exec /entrypoint.sh "$@"
