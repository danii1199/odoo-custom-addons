# radar — Radar

Una sola app para vigilar cosas y avisar por Telegram, con tres partes: **Precios** (tiendas online), **Segunda
mano** (Wallapop y Vinted) y **Conciertos** (artistas seguidos, venta y reventa). Junta, desde el 2026-12-09
(petición del usuario: «que esté todo en la misma aplicación»), los antiguos `rastreador_precios`, `segunda_mano` y
`radar_conciertos`.

Depende de `conectores` (Telegram, worker y n8n). Lo externo (worker, flujos de n8n) es de otros entornos: si hace
falta un cambio allí, pídelo por el buzón del operador, no lo edites desde aquí.

## Estructura

- Un grupo (`radar.group_user`, Dani al instalar), una app en el backend («Radar» con submenús Precios, Segunda mano
  y Conciertos, `views/menus.xml`) y una entrada «Radar» en el menú del sitio (`/radar`, `data/website_menu.xml`).
- Cada parte tiene su modelo, su controlador y sus plantillas: `models/{precios,segunda_mano,conciertos}.py`,
  `controllers/{precios,segunda_mano,conciertos}.py`, `views/web_{precios,segunda_mano,conciertos}.xml` (ids de
  plantilla con el prefijo de su parte) y `views/*_views.xml` del backend. `models/telegram.py`: botones `rc`.
- `controllers/radar.py`: `GRUPO`, `SECCIONES` (pestañas de la app que pinta `conectores.web_pagina` encima del
  título; cada parte conserva sus pestañas propias debajo) y `valores_radar(seccion, **kw)`. `/radar` lleva a
  Precios. Las direcciones antiguas (`/precios…`, `/segunda-mano…`, `/conciertos…`) redirigen (301) a `/radar/…`
  (enlaces guardados en el móvil); sin el grupo, 404.
- Tarjeta única «Radar» en la portada (`inicio_web`).
- Los modelos conservan sus nombres (`precio.*`, `segunda.*`, `radar.*`): no renombrarlos, son las tablas de datos.

## Precios

- `precio.producto` (URL única, objetivo, frecuencia) y `precio.historico` (uno por producto y día: último, mínimo y máximo).
- Cron cada 15 min: revisa los productos cuya `proxima_revision` pasó (worker `/precio`: selectores de Amazon,
  PcComponentes, MediaMarkt… y si no JSON-LD/metaetiquetas).
- `analizar(precio, previos)`: real si baja del mínimo de los 30 días anteriores; avisa si antes hubo una subida.
- Un aviso por cruce del objetivo: se rearma cuando el precio vuelve a subir por encima. Evento `precio_objetivo` a
  n8n (flujo «Odoo: eventos»).
- Web `/radar/precios`: alta pegando la URL, objetivo, frecuencia, pausar/activar, «🔄 Revisar ya», borrado y
  `/radar/precios/<id>` con cifras, histórico y gráfico SVG. «▼ hoy»: `precio.producto.bajadas_hoy()` (también la portada).

## Segunda mano

- `segunda.busqueda`: palabras, plataforma (wallapop/vinted/ambas), precio mín/máx, estado mínimo, frecuencia,
  «todas las palabras en el título», palabras excluidas, reservados. `cumple(art)` = filtro completo.
  `limite`: resultados que se piden a cada plataforma (40 por defecto; 100 es el máximo del worker). Al ampliarlo, lo
  que sale pasado el puesto 40 y detrás de todo lo conocido se guarda como visto y sin avisar (no es nuevo).
- `segunda.articulo`: único por (búsqueda, plataforma, `id_externo`). Se guardan también los que no cumplen
  (`cumple=False`, `motivo_descartado`) para no volver a evaluarlos.
- Cron cada 5 min (worker `/wallapop/buscar`, `/vinted/buscar`). La **primera revisión** de una búsqueda no avisa
  (marca todo como visto). Aviso con foto y botón al anuncio. Vinted: el worker usa un perfil persistente.
- Web `/radar/segunda-mano`: pestañas Artículos (abrir uno lo marca visto; «✕ Quitar» lo descarta en vez de
  borrarlo, para que no vuelva como nuevo) y Búsquedas (alta y edición con todos los filtros, pausar, borrar) y
  `/radar/segunda-mano/busqueda/<id>` (revisar ya, los que cumplen y los descartados con el motivo). Los dos listados
  se ordenan con `?orden=…` (`_listado`) y van por páginas.
- **Listados con paginador** (2026-12-10, lo pidió el usuario: nada de «mostrar X» ni de cortar sin avisar): 20 por
  página con `paginar()` + `conectores.web_paginador` en Precios (vigilados y en pausa), Segunda mano (artículos, y en
  cada búsqueda los que cumplen y los `descartados`) y Conciertos (próximos e `ignorados`; los vigilados salen todos).
  Dos listados en una página = dos parámetros, cada uno conserva el otro. Los formularios mandan `volver` = `aqui`.

## Conciertos

- `radar.artista`, `radar.fuente` (plataforma + URL de búsqueda con `{artista}` + patrón de fichas) y
  `radar.evento` (único por fuente e id externo; estados: Próxima salida, En venta, Agotado, Vigilando reventa,
  Reventa / entradas liberadas, Cancelado).
- Cron cada 6 h: artistas × fuentes activas → worker `/entradas/buscar` → Telegram con «👀 Vigilar / 🙈 Ignorar»
  (`_boton_rc`). Cron cada 10 min: los vigilados → worker `/entradas/estado` → `_transicion` decide estado y aviso
  (y aviso 30 min antes de que abra la venta).
- Comprobado el 2026-12-08: Entradas.com, See Tickets y Dice bloquean navegadores automatizados (403 / reto
  antibots). **No se intenta saltar el bloqueo**: salen como «No disponible» y no se pueden activar (`BLOQUEADAS`). Ticketmaster va por su API oficial
  (`TICKETMASTER_API_KEY`). Wegow se lee de su web pública (pocos eventos). «URL personalizada»: schema.org/Event.
- **La Ganzúa** (2026-12-10; agenda, `AGENDAS`): JSON-LD en `/conciertos/entradas-<artista-con-guiones>`
  (`{artista_url}`); al worker va como `personalizada`. Da fechas, sala y precio pero **no si quedan entradas**: sus
  eventos no se pueden vigilar (`vigilable()`). Repite conciertos con otro enlace: se ignora la misma fecha y artista.
  Wegow puede dar 0 eventos de un artista que sí tiene gira. Live Nation no vale: una sola página para todo.
- Web `/radar/conciertos`: pestañas Eventos (vigilar, dejar de vigilar, ignorar y recuperar; historial), Artistas
  (seguir, editar, pausar, «🔎 Buscar ya», baja con sus eventos) y Fuentes (activar/desactivar con su nota).

## Fusión de los tres módulos (2026-12-09)

`scripts/fusionar.py` (una vez por base, con `odoo shell`; explicado en su cabecera): renombra `rastreador_precios`
a `radar`, pasa a `radar` los ids externos de los otros dos (los que chocan, con sufijo, y la actualización los
borra), da a los crons los ids de `data/ir_cron.xml` (son noupdate: si no, quedarían duplicados), une los grupos y
pone al día `ir_ui_view.key`. Hecho en la base de pruebas y en la real el 2026-12-09, con copia previa; los datos
quedaron iguales. No hace falta volver a usarlo salvo en una base restaurada de antes de esa fecha.

## Pruebas

Skill `probar-cambios` de este módulo. Tests: `test_precios`, `test_segunda_mano`, `test_conciertos` (lógica),
`test_web_*` (cada web con `comprobar_web`/`comprobar_posts` de conectores) y `test_radar` (secciones, menú y
redirecciones).

## Diseño: un fondo por apartado (2026-12-10)

Petición del usuario: que cada apartado tenga su fondo según lo que significa.
Precios: etiquetas de rebaja y códigos de barras · Segunda mano: mercadillo (Artículos) y lupas (Búsquedas) ·
Conciertos: escenario y público (Eventos), discos y guitarras (Artistas), entradas (Fuentes).
- Los dibujos son de este módulo: los genera `scripts/fondos.py` en `static/src/fondos/` (no edites los SVG a mano) y los
  coloca `static/src/css/radar.css`, con el color de las fichas de cada apartado (`--cx-panel`). La página se reconoce por
  `data-app` de `conectores.web_pagina` (sale de la URL). Un apartado nuevo: su dibujo en el script y su bloque en el CSS.
- Nada de texto directamente sobre el dibujo (ver `conectores/CLAUDE.md`).
