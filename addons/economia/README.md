# Economía

Tu economía, dentro del apartado Personal del sitio web (`/economia`, solo con el grupo del módulo):

- **Cuentas** de cada banco por separado y la suma de todas. Se leen por Enable Banking (PSD2,
  **solo lectura**: nadie puede mover dinero desde aquí); también se pueden subir extractos (Excel, CSV o Norma 43)
  o llevar cuentas a mano (efectivo, hucha).
- **Movimientos** por categoría, con reglas que aprenden, y gastos e ingresos apuntados a mano.
- **Avisos**: las notificaciones de tus bancos en el móvil (Android) se apuntan solas; las dudosas, a un toque.
- **Recibos y suscripciones** propias con aviso antes de cada cobro, y **presupuesto** mensual con aviso al pasarse.
- **Cuotas compartidas** (antes su propio módulo): cuotas mensuales y recordatorios de Bizum por WhatsApp (n8n + WAHA).

Avisos por Telegram a través del módulo `conectores`. Para leer los bancos hace falta una aplicación de Enable
Banking (modo restringido, gratis para tus propias cuentas) y su clave privada en las variables de entorno
`ENABLE_BANKING_APP_ID` y `ENABLE_BANKING_KEY`, mejor como archivos (`…_FILE`, secrets de Docker).
