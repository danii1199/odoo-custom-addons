# Portada del sitio (módulo de Odoo `inicio_web`)

Página de inicio del sitio web (`/`): panel personal con reloj, saludo según la hora, fecha, el cielo de ahora en Madrid y una
tarjeta por proyecto. Petición del usuario (2026-11-02): algo original para no tener la portada en blanco; es de uso
privado y la ve poca gente.

- `views/portada.xml`: hereda `website.homepage` y añade el panel dentro del `t-call` a `website.layout` (no depende del `#wrap`: si se borra con el editor, no se rompe; el CSS lo pone primero), y el `#wrap` sigue siendo editable
  con el editor del sitio (lo que se ponga sale debajo). Odoo copia la herencia también a la copia del sitio
  (`website_id = 1`) si la portada ya se había editado.
- `models/website.py`: `website.inicio_datos()` (pública porque QWeb no deja llamar a métodos con `_`). No depende
  de los otros módulos: cada tarjeta mira si existe su modelo (`"ow.hero" in env`) y si el usuario tiene el grupo.
  Consultas con sudo, siempre filtradas al usuario actual o sobre catálogos públicos.
  - Mi rutina: días entrenados esta semana (`fuerta.history.done_on`), L–D marcados.
  - Dead by Daylight (también sin sesión): recuentos del catálogo y enlace a la build aleatoria.
  - Overwatch (pública): héroes y, con su grupo, favoritos; «héroe del día» al azar entre los favoritos (fijo durante el día) con su fondo.
  - Gastos (grupo `apachas.group_gastos_web`): saldo total en sus grupos activos.
  - Solicitudes IG (grupo `solicitudes_ig.group_ig_user`): sus solicitudes pendientes o abiertas.
  - Automatización (2026-12-08, `_inicio_automatizacion`), cada una con su grupo: coche (mantenimiento más urgente
    y último consumo), radar (una tarjeta para sus tres partes, 2026-12-09: bajadas de hoy con
    `precio.producto.bajadas_hoy()`, en objetivo, artículos de segunda mano sin ver, conciertos vigilados y próxima
    fecha) y economía (2026-12-09, sustituye a la de cuotas: lo que tienes, gastado este mes, permisos de bancos
    caducados y lo que te deben).
    Sus datos son compartidos entre quienes tienen el grupo (los modelos no tienen usuario).
  - Sin tarjeta «Backend» ni «Garantías» (2026-12-09, petición del usuario; el módulo garantias se eliminó).
- **Personalizar menú** (2026-11-03, petición del usuario: «entro y solo quiero ver gastos»): en la portada, un
  `<details>` con una casilla por entrada de primer nivel del menú del sitio que el usuario puede ver (sin la
  portada); POST `/inicio/menu` guarda las URLs desmarcadas en `res.users.ini_menu_oculto` (separadas por espacios,
  con sudo y solo las URLs posibles). `website.menu._compute_visible` las esconde para ese usuario y la portada
  quita sus tarjetas. Solo esconde: los permisos no cambian. Incluye las entradas de dentro de un desplegable
  (las de dentro, no el desplegable en sí: `DOMINIO_MENU` en `models/res_users.py`; si se ocultan todas sus entradas,
  Odoo ya no pinta el desplegable). Desde 2026-12-09 no hay ninguno: el de «Automatización» se deshizo.
  También desde el **perfil**: «Personalizar menú» en el desplegable del usuario (`views/mi_menu.xml` hereda
  `portal.user_dropdown`, así que lo tienen internos y portal) abre `/mi-menu` (casillas con el estilo del tema;
  `volver=mi-menu` hace que el POST vuelva ahí con «Guardado»). Depende de `portal` por esa herencia.
  Y el **administrador** desde la ficha del usuario (2026-12-03, petición del usuario): pestaña «Menú del sitio»
  (`views/res_users.xml`, solo `base.group_system`) con casillas de `ini_menu_oculto_ids`, un Many2many calculado
  (no guardado) a `website.menu` de primer nivel cuya inversa reescribe `ini_menu_oculto` (conserva las URLs
  guardadas que ya no están en el menú).
- **Subniveles en «Personalizar menú»** (2026-12-10, petición del usuario): `website.inicio_menu()` da un árbol con las apps
  de cada apartado (Personal, Juegos) y las partes de Radar y Economía (`website.partes_de_apps()` de `conectores`: cada app
  declara las suyas en su `models/website.py`). En la portada es un botón **flotante arriba a la derecha** (petición del
  usuario: que no ocupe espacio; en el móvil, solo el engranaje). Plantilla recursiva `inicio_web.menu_arbol`, en la portada y en /mi-menu.
  Una app oculta no sale en la página del apartado; una parte oculta pierde su pestaña (`secciones_visibles` de
  `conectores`), pero su dirección sigue funcionando. Guardar conserva lo oculto que no sale en el formulario.
  Las vistas de dentro de Rutifuerta no están (las cambia su JS, no son páginas).
- **Apartados** (`SECCIONES` en models/website.py): una entrada del menú que abre una página como la portada con solo
  sus apps; a quien ve el apartado, sus apps no le salen sueltas (`website.menu._compute_visible` con
  `apps_en_secciones(user)`) y en la portada las sustituye una tarjeta del apartado. No dan ni quitan permisos: cada
  app sigue pidiendo su grupo. Para mover otra app, añade su URL a `apps`; para otro apartado, otra clave en
  `SECCIONES`, su entrada en `data/website_menu.xml` y su ruta en `controllers/main.py`.
  - **Personal** (2026-12-09, «un apartado personal que solo vea yo»): grupo `inicio_web.group_personal`
    (`security/groups.xml`, solo Dani al instalar), `/personal` (404 sin el grupo, secuencia 12): Rutifuerta, Coche,
    Solicitudes IG y Economía (2026-12-09).
  - **Juegos** (2026-12-09, «como personal pero con juegos, y que lo vea todo el mundo»): sin grupo, también sin
    sesión, `/juegos` (secuencia 13): Dead by Daylight y Overwatch.
  El panel es la plantilla `inicio_web.panel`; la portada la llama dentro de `website.homepage` y la página de cada
  apartado (`inicio_web.seccion`) con el valor de render `ini_seccion` (llega a los `t-call`;
  `inicio_datos(seccion=<clave>)`).
- **Lo personal no existe desde internet** (2026-12-09, petición del usuario: «que nadie pero nadie tenga acceso…
  que todo lo que sea mío no sea nada nada público»): `models/red_privada.py`. Odoo está abierto a internet, pero las
  rutas de los módulos personales (`MODULOS_PRIVADOS`: economia, rutifuerta, diario_coche, solicitudes_ig, radar) y
  `RUTAS_PRIVADAS` (backend `/odoo`, `/web`, `/personal`, `/ajustes-automatizacion`…) dan 404 salvo por la tailnet
  (100.64.0.0/10 y su IPv6) o desde el propio equipo; un usuario interno (solo Dani) no inicia sesión desde fuera y su
  sesión se cierra si se usa desde internet (tampoco sale nada por la API). La IP sale de X-Forwarded-For (proxy_mode,
  la última, que pone el proxy). Menú y portada esconden esas entradas fuera de la red privada. Para hacer privado
  otro módulo, añádelo a `MODULOS_PRIVADOS`. Tests: `tests/test_red_privada.py` (simulan internet con las cabeceras
  del proxy, también con la IP falsificada).
- Sin sesión: aviso de rincón privado + botón «Entrar» y solo la tarjeta de Juegos (en /juegos, sin el aviso).
- `controllers/main.py`: `/personal`, `/juegos` y `/mi-menu` (GET) y `/inicio/menu` (POST). `tests/test_portada.py`: portada pública, ocultar una entrada, un usuario de portal desde /mi-menu y los apartados Personal y Juegos.
- `static/src/`: CSS bajo `.ini-app` (más `fondos.css`, abajo) y JS (reloj, saludo, cielo y foco que sigue al ratón), en `web.assets_frontend`.
- **El cielo de Madrid** (2026-12-10; sustituye a la frase del día, que el usuario no quería: pidió «algo más novedoso
  y original»; el saludo con su nombre sí le gusta): `pintarCielo` en `portada.js`. De día, el sol en su arco y la luz que queda; de
  noche, la luna con su fase y lo que falta para que amanezca. Todo calculado, sin APIs; las horas del sol salen de
  `iniSol()` (`views/momento.xml`), la misma que elige el fondo. No volver a poner frases, ni contornos o sombras en el arco y sus textos (no le gustaron).
- Ojo: el sitio puede tener su **copia de `website.homepage`** (editor del sitio). Hasta 20.0.1.10.0 la copia llevaba el
  panel antiguo dentro y la portada no recibía los cambios; la migración lo quitó.

Actualizar: como añade un campo a `res.users`, `odoo module upgrade` falla («column res_users.ini_menu_oculto does
not exist») la primera vez; usa `odoo -d <base> -u inicio_web --stop-after-init --http-port=8098`. Después vale:
`sg docker -c "docker exec -i odoo odoo module upgrade -d <base> inicio_web && docker restart odoo"`.

## Fondos ilustrados (2026-12-10)

Petición del usuario: «que no sea un negro mustio», un diseño original para cada app. `static/src/css/fondos.css` pone la
escena de **todas** las páginas del sitio en una capa fija (`body::before`) y tiñe cabecera y pie; reconoce cada app por su
clase raíz con `:has()` (los módulos no dependen de este). Los SVG de `static/src/fondos/` los genera
`scripts/fondos.py` (no los edites a mano).
- Portada, Personal y páginas sueltas: un valle con cuatro versiones según la hora (`html[data-momento]`, lo pone el
  script en línea de `views/momento.xml`); /juegos, el mismo valle en píxeles (`.ini-app[data-seccion=juegos]`).
- Economía, Radar, Coche y Rutifuerta tienen un fondo por apartado (Apachas, uno solo) **en su propio módulo** (su CLAUDE.md lo
  explica). Aquí siguen los de Ajustes (panel de cables) y Solicitudes IG (franjas), de una sola página.
- Dead by Daylight y Overwatch no se tocan (`.dbd-page`, `.ow-page`): ya tienen su estética.
- Las fichas de cada app son opacas y de su color (CSS de cada módulo; en las de `conectores`, `--cx-panel` según
  `data-app`, que sale de la URL). Una app nueva
  sin escena propia sale sobre el valle.
- El menú del backend (`menu_inicio`) lleva una copia de `inicio-atardecer.svg`.

## Esquema de color (2026-11-04)

`portada.js` va en `web.assets_frontend`, así que se carga en **todo** el sitio. Al principio pone
`document.documentElement.style.colorScheme` a `dark` o `light` según el fondo del `body` (el tema es oscuro). Sin
esto, los controles nativos (calendario de `input[type=date]`, listas de `select`) salían en claro sobre fondo oscuro, y
Samsung Internet con modo oscuro volvía a oscurecer la página por su cuenta.
