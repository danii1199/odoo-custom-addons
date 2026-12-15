# odoo-custom-addons

Un **Odoo 20 Community** común donde el usuario va añadiendo sus propios módulos. Cada proyecto es una carpeta de
`addons/` (los extra-addons) que **es el propio módulo** (`__manifest__.py`, `models/`… directamente dentro), su propia memoria (`addons/<proyecto>/CLAUDE.md`) y sus propias
skills (`addons/<proyecto>/.claude/skills`).
Postgres y Odoo son **comunes**; su despliegue (Compose, `.env`, scripts) vive fuera del repo, en la carpeta de
servicios del usuario (ruta en la memoria de Claude). El repo es **público**. Todo en español: código, comentarios, interfaz y documentación.

## Estructura

```
Dockerfile             FROM odoo:20 + dependencias Python de los módulos (el código NO va en la imagen)
odoo-entrypoint.sh     genera /etc/odoo/odoo.conf: odoo.conf + addons_path + admin_passwd, y lanza el entrypoint oficial
odoo.conf              configuración de Odoo sin secretos (montada como /etc/odoo/odoo.base.conf)
addons/                extra-addons: cada carpeta es un módulo (nombre técnico = nombre de la carpeta)
  rutifuerta/          módulo `rutifuerta` (Rutifuerta, web en el sitio web de Odoo) + scripts/, CLAUDE.md, skills
  dbd/                 módulo `dbd` (enciclopedia de Dead by Daylight, web /dbd), separado de rutifuerta
  menu_inicio/         módulo `menu_inicio`: pantalla de inicio con cuadrícula de apps (estilo Enterprise, código propio)
  apachas/             módulo `apachas`: gastos compartidos tipo Splitwise (backend + web /apachas con permiso propio, correo y webhook n8n)
  overwatch/           módulo `overwatch`: selección de héroes al estilo del juego en el sitio web (/overwatch), favoritos, aleatorio, galería; datos/ con el catálogo exportado
  inicio_web/          módulo `inicio_web`: portada del sitio web (reloj, saludo, tarjetas por proyecto), apartados «Personal» (/personal, solo Dani) y «Juegos» (/juegos, para todos) y menú del sitio personalizable por usuario
  solicitudes_ig/      módulo `solicitudes_ig`: cancelar a mano, por packs, las solicitudes pendientes de Instagram (web /solicitudes-ig, solo con su grupo)
  myspoty/             futuro módulo `myspoty` (aún sin manifest; app antigua en app/), CLAUDE.md y skills
  conectores/          base de los de automatización: Telegram (avisos y botones), worker de navegador, n8n y el marco de sus webs
  diario_coche/        repostajes (consumo real, €/km) y mantenimiento del coche con avisos
  radar/               una app con tres partes: precios de tiendas, segunda mano (Wallapop, Vinted) y conciertos (venta y reventa)
  economia/            economía personal: bancos en solo lectura (Enable Banking), gastos, recibos, presupuesto y cuotas compartidas (Bizum por WhatsApp)
```

- `addons/` se monta **en solo lectura** en `/mnt/extra-addons`. `odoo-entrypoint.sh` mete en `addons_path` cada
  `addons_path` `/mnt/extra-addons` en cuanto hay algún módulo: uno nuevo no necesita tocar el compose, y una
  carpeta sin `__manifest__.py` (como `myspoty` ahora) simplemente se ignora.
- Dentro del módulo pueden ir `scripts/`, `CLAUDE.md`, `.claude/`…: Odoo solo carga lo que importa el manifest.
- Al trabajar en un proyecto, lee su `CLAUDE.md` y usa sus skills (se cargan solas al tocar archivos de esa carpeta).

## Docker (skill `odoo-docker`)

- Siempre `sg docker -c "..."` (la sesión puede no tener aún el grupo `docker`). `docker exec odoo …`,
  `docker restart odoo`, `docker logs odoo` van por nombre de contenedor y valen desde cualquier carpeta; arrancar,
  parar, recrear o reconstruir, con `servicios.sh` de la carpeta de servicios (skill `odoo-docker`).
- Contenedores `postgres` y `odoo`; los datos viven en volúmenes Docker, fuera del repo. **No** los borres.
- Odoo 20 necesita HTTPS fuera de `localhost` (si no, el backend se queda en blanco): por eso `proxy_mode = True`.
- Si se recrea la carpeta `addons/` (reestructurar, clonar de nuevo…), el contenedor sigue viendo la antigua
  (`/mnt/extra-addons` vacío): `docker restart odoo`.
- Cambiar código Python o XML de un módulo: `restart` + actualizar el módulo en su base de datos (no hace falta `--build`).
  Si cambian `Dockerfile` u `odoo-entrypoint.sh` (van dentro de la imagen), hay que reconstruirla.

## Bases de datos (skill `odoo-bases-de-datos`)

- Odoo está publicado en internet: **sin selector ni gestor web de bases** (`list_db = False`) y el navegador solo
  abre la base de `dbfilter` (variable `ODOO_DBFILTER` del despliegue, que añade `odoo-entrypoint.sh`). Las bases se
  gestionan por consola. Registro solo por invitación y verificación en dos pasos obligatoria para internos: no lo
  relajes sin que el usuario lo pida. Además, lo personal (backend, `/personal`, ajustes y los módulos de Dani)
  **solo responde por la red privada**: desde internet da 404 y un usuario interno no puede iniciar sesión
  (`inicio_web/models/red_privada.py`, 2026-12-09). Un módulo personal nuevo va en su `MODULOS_PRIVADOS`.
- Por consola: `odoo db {init,duplicate,dump,load,rename,drop}` y `odoo module {install,upgrade,uninstall,list}`
  dentro del contenedor (`docker exec -i odoo odoo ...`). Gestionan también el filestore.
- Hay una **base real** (datos del usuario) y una **base de pruebas**; sus nombres, en la memoria de Claude
  (si no los sabes, pregunta antes de tocar nada).
- En Odoo 20 el servicio `db` de `/jsonrpc` ya no existe: usa el gestor web o el CLI.

## Odoo 20: convenciones de los módulos (ver `addons/rutifuerta` como ejemplo)

- **Todo se gestiona desde el sitio web** (norma permanente del usuario, 2026-12-09): cada app se maneja entera desde
  sus páginas del sitio, incluidos sus ajustes, pensando en el móvil. El backend puede existir, pero el usuario nunca
  debe necesitarlo: nada de botones «Abrir en Odoo». Las apps de automatización usan el marco de `conectores`
  (formularios POST con CSRF, `intentar()`, `conectores.web_borrar`…; ver `addons/conectores/CLAUDE.md`) y sus ajustes
  van en `/ajustes-automatizacion`.
- Manifest: `version` `20.0.x.y.z`, `author` `danii1199`, `license` `LGPL-3`, `depends` mínimo.
- Permisos en `security/ir.access.csv` (modelo `ir.access`, nuevo en 20): columnas
  `id,name,model_id,group_id/id,operation,domain`; `model_id` es el nombre del modelo (`fuerta.routine`, no
  `model_fuerta_routine`); `operation` tipo `r`/`crud`; el dominio sustituye a las `ir.rule`.
- QWeb: un `t-call` solo pasa los valores del render y sus atributos (`<t t-call="x" rec="c"/>`); un `t-set` dentro
  del cuerpo del `t-call` **no** llega a la plantilla llamada (tampoco `additional_title` a `website.layout`).
- **Acceso por módulo**: cada módulo tiene su grupo en `security/groups.xml` (`ir.module.category` +
  `res.groups.privilege` + `res.groups` que implica `base.group_user`, con `user_ids` = `base.user_admin`, que es Dani).
  `ir.access.csv`, el menú raíz (`groups=`), las rutas web privadas (`has_group`) y el menú del sitio web usan ese
  grupo; así un usuario nuevo no ve nada hasta que se le da acceso en Ajustes → Usuarios. Excepciones (decisión del
  usuario, 2026-11-03): las webs de `dbd` y `overwatch` son **públicas en solo lectura** (builds y favoritos piden
  cuenta/grupo), y `apachas` tiene un grupo web sin tipo de usuario (`group_gastos_web`) que vale para portal.
  Cada usuario puede ocultarse entradas del menú del sitio desde la portada (`inicio_web`). Odoo copia cada
  `website.menu` por sitio web: para cambiarle los grupos, escribe en todas las copias (busca por `manual_url`).
- Un módulo que añade un campo guardado a `res.users`: `odoo module upgrade` falla la primera vez (lee los usuarios
  con el campo nuevo antes de crear la columna); usa `odoo -d <base> -u <módulo> --stop-after-init --http-port=8098`.
- Restricciones SQL con `models.Constraint("UNIQUE (...)", "mensaje")` (no `_sql_constraints`).
- Campos Binary: el valor es un `BinaryValue` (`.decode()`, `.content`), no base64; al escribir, str base64 o BinaryValue.
- Botones de cabecera en listas: `<header><button ... display="always"/></header>`. URLs de backend: `/odoo/action-<xmlid>`.
- JS del backend (OWL 3): `proxy`/`signal` en vez de `useState`/`reactive`, **sin `static props`** (rompe todo el
  webclient), refs con `signal.ref()`, iconos `<i class="oi" data-icon="..."/>`. Detalles en `addons/menu_inicio/CLAUDE.md`.
- Páginas web: `http.route(..., website=True)` + plantilla con `t-call="website.layout"` y zonas `oe_structure`
  editables; CSS propio siempre con prefijo (Bootstrap del sitio usa `.row`, `header`, `nav`, `main`…).
- Vistas `<list>` (no `<tree>`), `invisible="expr"` (no `attrs`). `ir.config_parameter`: `get_str`/`set_str`.
- Tareas periódicas con `ir.cron` en `data/` (`max_cron_threads = 1`). Fechas de "hoy" en `Europe/Madrid` (TZ del contenedor).
- Ante la duda sobre una API de Odoo 20, mira el código real del contenedor:
  `docker exec -i odoo grep -rn ... /usr/lib/python3/dist-packages/odoo` en vez de suponer por versiones anteriores.

## Automatización (módulo `conectores`)

- Los módulos que avisan por Telegram, hacen scraping o usan n8n dependen de `conectores` y usan
  `env["conectores.telegram"|"conectores.worker"|"conectores.n8n"]`. Secretos y direcciones llegan por variables de
  entorno del despliegue (nunca en el repo). Botones de Telegram: `_boton_<prefijo>` en un `_inherit` de
  `conectores.telegram` (prefijos usados: co, rc, cu, ec; gm va a n8n); una app puede tener su bot (`con_bot`).
- El worker y los flujos de n8n son **otro entorno** con su propio contrato: no se editan desde este repo.
- Tests sin red con `odoo.addons.conectores.tests.comun.simular`. En la base de pruebas, envíos apagados
  (`conectores.envios_activos` = 0).
- Crons largos: `guardar(env)` / `deshacer(env)` de `conectores` (no hacen commit durante los tests).
- Cada uno se gestiona entero desde su web privada (`/coche`, `/radar`, `/economia`) con el marco común
  `conectores.web_pagina` (pestañas; y `secciones` para una app con varias partes, como radar), `exigir(grupo)` (404
  sin el grupo) y su entrada de primer nivel en el menú del sitio (`conectores_entrada_web`; sin desplegable
  «Automatización» desde 2026-12-09, el usuario no lo quería); tarjeta en la portada (`inicio_web`).
  Ajustes comunes (Telegram, envíos, worker, n8n) y de cada módulo en `/ajustes-automatizacion` (solo administradores).
- Vistas de Odoo 20: en `<graph>` no va `aggregator` (ponlo en el campo del modelo); en `<calendar>`, `all_day` es un campo.

## Normas

- **No tocar datos reales** (la base real) sin pedirlo: prueba en una copia (skill `probar-modulo`).
  Nunca borres, restaures ni sobrescribas una base de datos o volumen sin confirmación explícita.
- No leer ni mostrar `.env`, contraseñas ni tokens; para cambiarlos, skill `ajustar-env`. Los secretos llegan a Odoo
  como archivos (`<VARIABLE>_FILE`, secrets de Docker; también la contraseña maestra y la de Postgres en
  `odoo-entrypoint.sh`) o, si no, como variable: en Python, siempre con `secreto()` de `conectores`.
- Nada de funciones que obliguen a pagar APIs (el usuario no quiere); preferir reglas deterministas.
- El repo es **público**: no escribas en archivos versionados rutas de la infraestructura, del `.env`, puertos,
  red, nombres de bases ni contraseñas.
- Nuevo proyecto o módulo: skill `nuevo-modulo` (carpeta, montaje, CLAUDE.md y skills propias).
- Sin node ni venv en el sistema: lo que haga falta, en contenedores (`node:20-alpine`, la propia imagen de Odoo).
