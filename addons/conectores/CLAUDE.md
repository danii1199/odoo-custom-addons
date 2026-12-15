# conectores — Conectores

Base común de los módulos de automatización: Telegram (avisos, fotos, documentos, botones y webhook de botones), worker de navegador (scraping) y webhooks de n8n.

Depende de `conectores` (Telegram, worker y n8n). Lo externo (worker, flujos de n8n) es de otros entornos: si hace
falta un cambio allí, pídelo por el buzón del operador, no lo edites desde aquí.

## Arquitectura

- `models/conectores.py`: `conectores.config.valor(clave)` (variable de entorno del contenedor o parámetro
  `conectores.<clave>`), `conectores.telegram` (`enviar`, `enviar_foto`, `enviar_documento`, `responder_boton`,
  `cambiar_botones`, `registrar_webhook`, `_recibir`), `conectores.worker.llamar(ruta, datos)` y
  `conectores.n8n.webhook(ruta, datos)` / `.evento(tipo, datos)`. Helpers `guardar(env)`/`deshacer(env)` para crons
  (no hacen commit en tests).
- `controllers/main.py`: `POST /conectores/telegram`, público pero solo con la cabecera secreta del webhook.
- **Páginas web de los módulos** (2026-12-08; gestión completa desde la web el 2026-12-09, norma del usuario: el
  backend nunca hace falta): `views/web_templates.xml` (`conectores.web_pagina`, marco con título, pestañas
  `pestanas=[(url, texto)]`/`actual`, enlace «⚙ Ajustes» para administradores y aviso tras un POST; se llama con
  atributos; `conectores.web_borrar` y `conectores.web_accion`, formularios POST de un botón), `static/src/css/web.css`
  (`.cx-*`, móvil primero, color con `--cx-acento`; formularios, `details.cx-editar` plegables, pestañas, gráfico),
  `controllers/web.py` (`exigir(grupo)` → 404 sin el grupo, `registro(env, modelo, id)` → 404 si no existe,
  `leer_numero/entero/fecha/texto/opcion/archivo` para los formularios —«45,3» y «1.459» decimales; un archivo da str
  base64—, `intentar(url, funcion, aviso)` = savepoint + vuelve con el aviso o con «No se ha guardado: motivo»,
  `paginar(ruta, total, params…)` = listado por páginas para `conectores.web_paginador` (da `offset` y `limit`),
  `direccion()` = la propia página con sus parámetros para el `volver` de los formularios (`volver_a` en `web_accion`),
  `grafico(puntos)` = línea SVG sin JS, `valores()` (quita de `secciones` las que el usuario se oculta en
  «Personalizar menú»; la app las declara en `website.partes_de_apps()`), `volver(url, aviso)`, formateo español) y
  `models/website_menu.py`: `conectores_entrada_web(url, nombre, secuencia, grupo)` mete la entrada
  en el primer nivel del menú de cada sitio, solo para el grupo (se reconoce por `manual_url`), y
  `conectores_quitar_entrada_web(url)` (en el `uninstall_hook` de cada módulo). Hasta 2026-12-09 iban dentro de un
  desplegable «Automatización» (`/automatizacion`); el usuario no lo quería: la migración 20.0.1.3.0 lo deshizo y
  `conectores_quitar_desplegable()` saca lo que quede (secuencia = la del desplegable + la de la entrada / 10). La
  secuencia de `data/website_menu.xml` solo se usa al crear la entrada (después manda el orden que tenga en el sitio).
  Coche sale a Dani dentro de «Personal» (ver `inicio_web`). Una app con varias partes pasa
  `secciones`/`seccion` a `web_pagina` (pestañas de la app encima del título; ejemplo: radar). Por esto depende de `website`.
  Tests: `tests/comun.py`: `comprobar_web(case, url, grupo, clase_tarjeta)`, `comprobar_posts(case, urls)` (404 sin el
  grupo, 400 sin CSRF) y `post(case, url, datos, archivos)`.
- `controllers/ajustes.py`: **`/ajustes-automatizacion`** (solo `base.group_system`, entrada «Ajustes» en el
  menú del sitio): envíos on/off, «Registrar webhook» y «Enviar prueba» de Telegram, si worker (`GET /salud`) y n8n
  (`GET /healthz`) responden, y qué variables del despliegue están puestas (sí/no: los secretos ni se ven ni se editan).
  Un módulo añade sus ajustes heredando `conectores.web_ajustes` (xpath `//div[@id='cx_ajustes_modulos']`, valor
  `parametro(clave, defecto)`) con su ruta POST protegida con `exigir_ajustes()` (ejemplo: economia).
- `models/panel.py`: Ajustes → Conectores del backend (lo mismo que /ajustes-automatizacion; se mantiene, pero el usuario usa la web).

## Diseño de las páginas (2026-12-10)

Cada módulo trae un dibujo de fondo por apartado (`static/src/fondos/`, generado por su `scripts/fondos.py`) y en su CSS pone
`--fz-base`, `--fz-barra` y `--fz-imagen` (en `body:has(… .cx-app[data-app^=…])`) y `--cx-panel`. `web_pagina` escribe
`data-app` con los tres primeros trozos de la URL (`radar-conciertos-artistas`); la capa fija la pinta `inicio_web`
(`fondos.css`). Aquí va lo común (`web.css`): fichas opacas para título, pestañas, notas y bloques —el texto nunca va
directamente sobre el dibujo— y la franja izquierda en el móvil. Ejemplo a copiar: `economia`. El fondo de
`/ajustes-automatizacion` está en `inicio_web`.

## Decisiones

- **Un bot general (despliegue) y los que añada el usuario** (petición suya, 2026-12-11: gestionar desde la web «este bot va
  para este módulo»), y un único receptor (Odoo): n8n no es accesible desde internet. `models/bot.py` (`conectores.bot`) y
  `/ajustes-automatizacion`: pega el token, se comprueba con `getMe`, se registra su webhook `/conectores/telegram/<id>` y se
  marcan sus apps (cada app, un solo bot). Excepción a «secretos solo del despliegue»: el token va a la base **cifrado**
  con una clave derivada de `TELEGRAM_WEBHOOK_SECRET` y nunca se vuelve a enseñar; si ese secreto cambia, se vuelven a pegar.
  Una app entra en la lista con `_apps()` y envía con `con_bot("<clave>").enviar(…)` (sin bot, sale por el general). Lo que el
  usuario **escribe** al bot llega a `_mensaje_<clave>(texto)`. Ejemplo: `economia`. No registrar la URL de la API (lleva el token).
- Los botones se reparten por prefijo del `callback_data`: `_boton_<prefijo>` en un `_inherit` de `conectores.telegram`
  (co = coche, rc = radar · conciertos, cu y ec = economia) o reenvío a n8n (`REENVIOS_N8N`: gm → flujo de Gmail).
- Solo se aceptan botones del chat configurado (`TELEGRAM_CHAT_ID`). `/start` o `/id` al bot devuelve el chat id.
- Secretos y direcciones solo del despliegue (repo público: nada de nombres de red aquí). Los secretos se leen con
  `secreto(NOMBRE)` (models/conectores.py): primero el archivo de `NOMBRE_FILE` (secrets de Docker en /run/secrets/,
  lo recomendado desde 2026-12-09: no salen en `docker inspect` ni en el entorno), si no la variable `NOMBRE`. Úsalo en
  cualquier módulo que necesite una clave; nunca la escribas en el log ni en la base.
- `conectores.envios_activos` = 0 en bases de pruebas: no se manda nada (se registra en el log).
- El contrato del worker y de los webhooks lo mantiene el operador; si hay que cambiarlo, pídeselo (buzón).

## Uso

Sitio web → Ajustes (`/ajustes-automatizacion`, solo administradores): comprueba qué falta, «Registrar webhook» (una vez, con el bot ya en el `.env`) y «Enviar prueba».

## Pruebas

Skill `probar-cambios` de este módulo.
