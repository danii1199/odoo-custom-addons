---
name: probar-cambios
description: Cómo probar cambios del módulo diario_coche (diario del coche) en la base de pruebas, con Telegram, worker y n8n simulados. Úsala antes de cualquier prueba que escriba datos.
---

# Probar diario_coche

Lo general está en la skill raíz `probar-modulo`. Desde la raíz del repo y con `sg docker -c "..."`, siempre en
la **base de pruebas** (en ella los envíos a Telegram y n8n están apagados: Ajustes → Conectores).

```bash
docker exec -i odoo odoo -d <base_de_pruebas> --db-filter='^<base_de_pruebas>$' -u diario_coche --test-enable --test-tags /diario_coche --stop-after-init --http-port=8099 > <scratchpad>/log 2>&1
grep -E "ERROR|FAIL|of [0-9]+ tests" <scratchpad>/log
```

Los tests no tocan la red: `odoo.addons.conectores.tests.comun.simular(env, worker=..., n8n_ok=...)` captura lo que
iría a Telegram y n8n y hace de worker. Si añades campos guardados, antes de reiniciar Odoo hay que desplegar en la
base real (ver memoria: reiniciar rompe la base real).
