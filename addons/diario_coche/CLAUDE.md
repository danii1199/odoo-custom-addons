# diario_coche — Diario del coche

Repostajes con consumo real y coste por km, y mantenimiento (neumáticos, aceite, filtros, pastillas, seguro, ITV) con avisos por Telegram 30 días o 1.000 km antes.

Depende de `conectores` (Telegram, worker y n8n). Lo externo (worker, flujos de n8n) es de otros entornos: si hace
falta un cambio allí, pídelo por el buzón del operador, no lo edites desde aquí.

## Arquitectura

- `coche.vehiculo` (al instalar: «Toyota Corolla 2023»), `km_actuales` = máximo de km manual, repostajes y mantenimientos.
- `coche.repostaje`: con dos de litros/importe/precio por litro se calcula el tercero. Consumo **de lleno a lleno**
  (`_recalcular_consumos`): los parciales suman litros e importe al siguiente lleno.
- `coche.mantenimiento.tipo` (intervalos km/meses editables) y `coche.mantenimiento` (historial; el último de cada
  tipo es el `vigente` y marca `proxima_fecha`/`proximo_km`, editables a mano).
- Cron diario: aviso «se acerca» (≤ 30 días o ≤ 1.000 km) y «vencido», una vez cada uno; botones de Telegram
  «✅ Hecho hoy» (crea el registro con los km actuales) y «⏰ +7 días» (`_boton_co`).

## Decisiones

- Cambiar fecha/km/próximos de un mantenimiento rearma sus avisos.
- La ITV se lleva por fecha (intervalo 24 meses; la primera, a mano: 4 años desde matriculación).

## Uso

Desde el móvil, sitio web → Coche (sin backend).

## Web /coche (2026-12-08; gestión completa el 2026-12-09, petición del operador)

Todo se gestiona desde aquí (norma del usuario: el backend nunca hace falta). `controllers/web.py` + `views/web_templates.xml`: pestañas Resumen (cifras, próximos mantenimientos con «✅ Hecho hoy», repostaje rápido y gráfico de consumo), Repostajes (histórico con edición y borrado; con litros e importe se recalcula el €/litro), Mantenimiento (estado por tipo, alta con factura/póliza adjunta, edición con próximos a mano, hecho, borrado; tipos con intervalo de km y meses: cambiarlo recalcula el próximo de ese tipo; no se borra un tipo usado) y Vehículos (alta, edición, archivar). Con varios coches, `?v=<id>`. El aviso de un mantenimiento solo se rearma si cambian de verdad fecha, km, tipo o próximos. Solo con el grupo del módulo (`exigir` de `conectores`: 404 para los demás; los POST llevan CSRF). Marco, formularios y CSS comunes de `conectores` (`.cx-*`). Entrada «/coche» en el menú del sitio (`data/website_menu.xml` → `conectores_entrada_web`; el `uninstall_hook` la quita) y tarjeta en la portada (`inicio_web`). Tests: `tests/test_web.py` (`comprobar_web`, `comprobar_posts` y cada formulario).

## Pruebas

Skill `probar-cambios` de este módulo.

## Diseño: un fondo por apartado (2026-12-10)

Petición del usuario: que cada apartado tenga su fondo según lo que significa.
Resumen: mapa con carretera · Repostajes: gasolinera · Mantenimiento: taller · Vehículos: aparcamiento desde arriba.
- Los dibujos son de este módulo: los genera `scripts/fondos.py` en `static/src/fondos/` (no edites los SVG a mano) y los
  coloca `static/src/css/coche.css`, con el color de las fichas de cada apartado (`--cx-panel`). La página se reconoce por
  `data-app` de `conectores.web_pagina` (sale de la URL). Un apartado nuevo: su dibujo en el script y su bloque en el CSS.
- Nada de texto directamente sobre el dibujo (ver `conectores/CLAUDE.md`).
