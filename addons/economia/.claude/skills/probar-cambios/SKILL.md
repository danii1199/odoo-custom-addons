---
name: probar-cambios
description: Cómo probar cambios del módulo economia (bancos, gastos, recibos, presupuesto y cuotas) en la base de pruebas, con Telegram, worker y n8n simulados. Úsala antes de cualquier prueba que escriba datos.
---

# Probar economia

Lo general está en la skill raíz `probar-modulo`. Desde la raíz del repo y con `sg docker -c "..."`, siempre en
la **base de pruebas** (en ella los envíos a Telegram y n8n están apagados: Ajustes → Conectores).

```bash
docker exec -i odoo odoo -d <base_de_pruebas> --db-filter='^<base_de_pruebas>$' -u economia --test-enable --test-tags /economia --stop-after-init --http-port=8099 > <scratchpad>/log 2>&1
grep -E "ERROR|FAIL|of [0-9]+ tests" <scratchpad>/log
```

Los tests no tocan la red: `odoo.addons.conectores.tests.comun.simular(env, worker=..., n8n_ok=...)` captura lo que
iría a Telegram y n8n y hace de worker. Enable Banking se simula con `patch.object(type(env["economia.banco"]), "llamar", …)` (ver `banco_falso` en `tests/test_economia.py`): nunca llames a la API real desde los tests. Si añades campos guardados, antes de reiniciar Odoo hay que desplegar en la
base real (ver memoria: reiniciar rompe la base real).
