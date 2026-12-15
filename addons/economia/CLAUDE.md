# economia — Economía (apartado Personal)

La economía propia de Dani (petición del 2026-12-09: «mi apartado de economía… información de mis bancos sin poder
operar… y los gastos míos propios»). Antes era el módulo `cuotas_compartidas`, que quedó dentro como la parte
**Cuotas** (`scripts/renombrar.py` hizo el cambio de nombre en cada base sin perder datos).

Depende de `conectores` (Telegram, n8n). Lo externo (worker, flujos de n8n) es de otros entornos: si hace falta un
cambio allí, pídelo por el buzón del operador, no lo edites desde aquí.

## Partes (web /economia, pestañas de la app con `secciones`; controllers/economia.py tiene lo común)

- **Resumen** (`/economia/resumen`): lo que tienes, ingresos/gastos/ahorro del mes, por banco, evolución del saldo
  (`grafico` de conectores sobre `economia.saldo`), gastos por categoría contra el presupuesto, últimos 6 meses,
  próximos recibos y lo que te deben de cuotas.
- **Cuentas** (`controllers/cuentas.py`): agrupadas por `banco` con subtotal y total. Selector «Todos · un
  banco · otro…» (`?banco=`, pestañas de la página; vale también en Resumen y Movimientos): petición del usuario,
  «gestión de cada uno y de la suma». Tres modos: `api` (Enable Banking), `extracto` (subir Excel/CSV/Norma
  43, `models/importar.py`) y `manual` (efectivo, hucha: su saldo lo mueven los movimientos a mano).
- **Movimientos** (`controllers/gastos.py`): del mes, con filtros; apuntar gasto o ingreso a mano (p. ej. «un
  ingreso en mano»); cambiar categoría y crear regla («si el concepto contiene X») que también clasifica lo que
  estaba sin categoría. Los del banco no se borran (volverían).
- **Recibos**: mis suscripciones y recibos (lo que me cobran a mí), coste al mes/año, aviso por Telegram antes del
  cobro; con «texto del cargo» se enlaza el cargo del banco y la fecha avanza sola.
- **Presupuesto**: categorías (gasto/ingreso/traspaso, `data/categorias.xml` noupdate con reglas de comercios
  españoles), presupuesto mensual (aviso por Telegram al pasarse, una vez al mes) y reglas.
- **Avisos** (`/economia/avisos`, abajo): las notificaciones de los bancos en el móvil, convertidas en movimientos.
- **Cuotas** (lo de antes, abajo).

## Avisos del móvil y bot propio (2026-12-11)

El usuario quiere sus gastos casi al momento sin intermediarios (ni Enable Banking, que sigue en el módulo sin usar) y sin
subir extractos a diario. `models/avisos.py`, `controllers/avisos.py`, `views/web_avisos.xml`, `tests/test_avisos.py`.
- Su Android reenvía las notificaciones de las apps de sus bancos con **Message487** (F-Droid, código abierto, reintenta) a
  `POST /economia/aviso-movil` con un token (en la base, solo su huella; se crea en la web y se ve una vez). Solo red
  privada: desde internet da **503** (`RUTAS_REINTENTO` de `inicio_web/models/red_privada.py`), no 404, para que el móvil
  lo reintente cuando vuelva Tailscale. Vale también un JSON o formulario simple (paquete, app, titulo, texto).
- **Privacidad:** de una app sin cuenta asignada solo se guarda el nombre; códigos de verificación y publicidad se
  descartan sin guardar ni registrar; un aviso dudoso se borra al resolverlo. Message487 no filtra por texto, así que
  los códigos sí llegan a este servidor: no poner nunca el texto de un aviso en el log.
- `leer_aviso()` es una función pura con reglas hechas **sin ejemplos reales**: al tenerlos, añadir casos al test con
  textos inventados. Ante la duda, «por revisar» (web o botones `ec:g|i|n`), con regla opcional para la próxima vez.
- Cuando llega el extracto (o el banco por API), el movimiento del aviso **se confirma** en vez de duplicarse
  (`_confirmar_aviso`: mismo importe, hasta `DIAS_AVISO`). En cuentas con extractos, un aviso mueve el saldo.
- Un traspaso entre cuentas propias avisado por los dos bancos sale como gasto y como ingreso: se le pone la categoría traspaso.
- **Bot propio** (`con_bot("economia")`; lo añade el usuario en `/ajustes-automatizacion`; sin él, el general): «5 café» / «+20 Lola»
  apunta efectivo (`_mensaje_economia`), /resumen, resumen de la noche (`cron_resumen`, se apaga en la web) y
  recordatorio mensual de extractos (`_recordar_extractos`). Los dos primeros y el resumen solo con bot propio.

## Diseño: un fondo por apartado (2026-12-10)

Petición del usuario: «relacionado con economía y que cada apartado tuviese su fondo propio en relación a lo que significa».
Resumen: pilas de monedas y hucha · Cuentas: banco y cámara acorazada · Movimientos: flechas que suben (entra) y bajan
(sale) · Recibos: tendidos en la cuerda · Presupuesto: frascos de monedas · Cuotas: moneda en porciones · Suscripciones:
apps que se renuevan · Avisos: móviles con la notificación · Mensajes: globos de WhatsApp · Envíos: aviones de papel.
- Los dibujos son de este módulo: los genera `scripts/fondos.py` en `static/src/fondos/` (no edites los SVG a mano) y los
  coloca `static/src/css/economia.css`, que también da a cada apartado el color de sus fichas (`--cx-panel`).
- La página se reconoce por `data-app` de `conectores.web_pagina` (sale de la URL: `economia-cuotas-envios`). La capa
  fija la pinta `inicio_web` (`fondos.css`, variables `--fz-*`). Un apartado nuevo: su dibujo en el script y su bloque en el CSS.
- Nada de texto directamente sobre el dibujo: título, notas y filtros van en su ficha opaca (en el móvil se solapan).

## Bancos: Enable Banking (PSD2, solo lectura)

- `models/banco.py`: JWT RS256 firmado a mano con `cryptography` (no hay PyJWT en la imagen), `kid` = id de la app.
  Credenciales con `secreto()` de conectores: archivos `ENABLE_BANKING_APP_ID_FILE` y `ENABLE_BANKING_KEY_FILE` (el
  .pem, secrets de Docker; lo recomendado) o las variables sin `_FILE` (PEM con `\n`). Nunca en el repo ni en la base.
- Flujo: POST `/economia/banco/conectar` → `conexion.iniciar()` (`POST /auth`, `state` aleatorio) → web/app del banco
  → `/economia/banco/vuelta?code&state` → `completar()` (`POST /sessions`: cuentas por uid; al renovar se reconocen
  por huella o IBAN) → `sincronizar()` (saldos preferidos `PREFERENCIA_SALDO`, movimientos BOOK desde el último −7
  días; 90 días la primera vez). La dirección de vuelta (`web.base.url` + `/economia/banco/vuelta`) se registra en
  la app de Enable Banking. En los bancos que van por Redsys, una sesión nueva anula la anterior.
- Este repo es público: **ningún banco del usuario por su nombre** en código, tests ni documentación (los de ejemplo, inventados).
  El formulario de conectar sugiere los que ya estén en su base (`bancos_conocidos()`).
- Cron cada 6 h (`cron_bancos`) y diario (`cron_economia`: saldo del día de cada cuenta, avisos de recibos,
  presupuesto y permisos por caducar —Telegram una semana antes—).
- Traspasos entre cuentas propias (contraparte con IBAN tuyo, o categoría traspaso) no cuentan como gasto ni ingreso.
- Extractos sin repetir: id `x:` + sha1 (día, importe, concepto, n.º de repetición); en una cuenta conectada se
  saltan los que ya trajo el banco (mismo día e importe).

## Cuotas compartidas

### Arquitectura

- `cuota.suscripcion` (día de cobro, datos del Bizum), `cuota.participante` (teléfono con prefijo, cuota),
  `cuota.mensual` (única por participante y mes; pendiente/pagado, recordatorios seguidos, `detenida`),
  `cuota.plantilla` (textos al azar con {nombre} {servicio} {importe} {mes} {bizum} {dias}) y `cuota.envio` (registro).
- Cron diario: `_generar` (cuando llega el día de cobro; se pone al día si el servidor estuvo apagado) → primer
  aviso; `_recordar` (a partir del día siguiente, solo pendientes, uno por persona y día); resumen a Telegram con
  botones «✅ X pagó» (`_boton_cu`).
- Envío: un POST al webhook `whatsapp-cuotas` de n8n con todos los mensajes; n8n los manda uno a uno.

### Decisiones

- Anti-bloqueo en Odoo: plantilla al azar distinta de la anterior, orden al azar, solo el nombre de pila,
  tope diario (`cuotas_compartidas.max_envios_dia`, 15). En n8n: pausa al azar 15–45 s, «escribiendo…» proporcional
  al texto y orden al azar.
- Tras **7 recordatorios seguidos** sin pagar se paran los WhatsApps de esa cuota y se avisa por Telegram;
  «Reanudar» pone el contador a cero. «Marcar como pagado» los para al instante.
- Si n8n no acepta el lote, no cuenta como enviado (se reintenta al día siguiente) y se avisa por Telegram.

### Uso

Desde el móvil, sitio web → Personal → Economía → Cuotas (sin backend). Tope diario en /ajustes-automatizacion.

### Web /economia/cuotas (antes /cuotas, que redirige con 301)

`controllers/cuotas.py` + `views/web_cuotas.xml`: pestañas Cuotas (`?mes=AAAA-MM`; marcar pagado y «↩ Deshacer»,
reanudar avisos parados, «Generar cuotas del mes» a mano y lo atrasado), Suscripciones, Mensajes y Envíos. El máximo
de envíos al día (`cuotas_compartidas.max_envios_dia`: conserva el nombre antiguo para no perder el valor) está en
`/ajustes-automatizacion` (ruta `POST /ajustes-automatizacion/cuotas`). `cuota.envio` es de solo lectura para el
grupo: `_enviar` lo crea con `sudo()`. Botones de Telegram con prefijo `cu`; webhook de n8n `whatsapp-cuotas`.

## Web y acceso

Solo con `economia.group_user` (`exigir`: 404 al resto; POST con CSRF). Datos muy personales: solo Dani. Entrada
`/economia` en el menú del sitio (`data/website_menu.xml`), que a Dani le sale dentro de **Personal** (`inicio_web`,
`SECCIONES["personal"]["apps"]`) con su tarjeta (lo que tienes, gastado este mes, permisos caducados, lo que te
deben). Ajustes de Enable Banking (configurado sí/no, dirección de vuelta, «Probar conexión») en
`/ajustes-automatizacion`. CSS propio `.eco-*` (`static/src/css/economia.css`) sobre el marco `.cx-*`.

## Pruebas

Skill `probar-cambios` de este módulo.
