"""Cliente de Enable Banking (PSD2, solo lectura): saldos y movimientos de las cuentas propias.

Gratis en «modo restringido»: una app registrada en enablebanking.com que solo lee las cuentas que se le enlazan.
Nada de operar: la API de información de cuentas (AIS) no puede mover dinero.

Secretos solo por variables de entorno del despliegue (nunca en la base ni en el repo):
- `ENABLE_BANKING_APP_ID`: id de la aplicación (es el `kid` del token).
- `ENABLE_BANKING_KEY`: clave privada RSA en PEM (los saltos de línea pueden venir como «\\n»), o
  `ENABLE_BANKING_KEY_FILE`: ruta a un archivo con ella.

Cada llamada lleva un JWT RS256 firmado con esa clave (iss enablebanking.com, aud api.enablebanking.com, ≤ 24 h).
Se firma con `cryptography` (ya está en la imagen de Odoo), sin PyJWT."""
import base64
import json
import time
from datetime import datetime, timedelta, timezone

import requests

from odoo import _, api, models
from odoo.exceptions import UserError

from odoo.addons.conectores.models.conectores import secreto

URL = "https://api.enablebanking.com"
PAIS = "ES"
DIAS_PERMISO = 180   # lo que se pide al banco; él puede dar menos (se guarda lo que devuelve)


def _b64(datos):
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def firmar_jwt(app_id, clave_pem, ahora=None, duracion=3600):
    """JWT RS256 para la API de Enable Banking."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    ahora = int(ahora or time.time())
    cabecera = {"typ": "JWT", "alg": "RS256", "kid": app_id}
    cuerpo = {"iss": "enablebanking.com", "aud": "api.enablebanking.com", "iat": ahora, "exp": ahora + duracion}
    firmado = f"{_b64(json.dumps(cabecera).encode())}.{_b64(json.dumps(cuerpo).encode())}"
    clave = serialization.load_pem_private_key(clave_pem.encode(), password=None)
    firma = clave.sign(firmado.encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{firmado}.{_b64(firma)}"


class Banco(models.AbstractModel):
    _name = "economia.banco"
    _description = "Economía: conexión con los bancos (Enable Banking)"

    @api.model
    def _credenciales(self):
        """Id de la aplicación y clave privada (PEM). Lo seguro: archivos (`ENABLE_BANKING_APP_ID_FILE`,
        `ENABLE_BANKING_KEY_FILE`, secrets de Docker); también valen las variables sin _FILE (PEM con «\\n»)."""
        return secreto("ENABLE_BANKING_APP_ID"), secreto("ENABLE_BANKING_KEY").replace("\\n", "\n").strip()

    @api.model
    def configurado(self):
        app_id, clave = self._credenciales()
        return bool(app_id and clave)

    @api.model
    def llamar(self, metodo, ruta, datos=None, params=None):
        """Llama a la API y devuelve el JSON. Cualquier fallo, como UserError con un motivo legible."""
        app_id, clave = self._credenciales()
        if not (app_id and clave):
            raise UserError(_("Falta configurar Enable Banking (ENABLE_BANKING_APP_ID y ENABLE_BANKING_KEY)"))
        try:
            token = firmar_jwt(app_id, clave)
        except (ValueError, TypeError) as e:
            raise UserError(_("La clave de Enable Banking no vale: %s", e)) from e
        try:
            r = requests.request(metodo, URL + ruta, json=datos, params=params, timeout=40,
                                 headers={"Authorization": f"Bearer {token}"})
        except requests.RequestException as e:
            raise UserError(_("Enable Banking no responde (%s)", type(e).__name__)) from e
        if r.status_code >= 400:
            try:
                detalle = r.json()
                detalle = detalle.get("message") or detalle.get("detail") or detalle.get("error") or str(detalle)
            except ValueError:
                detalle = r.text[:200]
            raise UserError(_("Enable Banking: %(codigo)s %(detalle)s", codigo=r.status_code, detalle=str(detalle)[:250]))
        return r.json() if r.content else {}

    @api.model
    def bancos(self):
        """Nombres de los bancos españoles disponibles (para conectar uno)."""
        return sorted(a["name"] for a in self.llamar("GET", "/aspsps", params={"country": PAIS}).get("aspsps", []))

    @api.model
    def iniciar(self, banco, estado, url_vuelta, dias=DIAS_PERMISO):
        """Empieza el permiso con `banco`: devuelve la URL del banco a la que hay que ir."""
        hasta = datetime.now(timezone.utc) + timedelta(days=dias)
        r = self.llamar("POST", "/auth", {
            "access": {"valid_until": hasta.isoformat(timespec="seconds")},
            "aspsp": {"name": banco, "country": PAIS}, "state": estado, "redirect_url": url_vuelta,
            "psu_type": "personal", "language": "es"})
        return r["url"]

    @api.model
    def crear_sesion(self, codigo):
        """Tras volver del banco: la sesión con sus cuentas (`session_id`, `accounts`, `access.valid_until`)."""
        return self.llamar("POST", "/sessions", {"code": codigo})

    @api.model
    def saldos(self, uid):
        return self.llamar("GET", f"/accounts/{uid}/balances").get("balances", [])

    @api.model
    def movimientos(self, uid, desde):
        """Todos los movimientos desde `desde` (date), siguiendo las páginas."""
        todos, params = [], {"date_from": desde.isoformat()}
        for _pagina in range(50):
            r = self.llamar("GET", f"/accounts/{uid}/transactions", params=params)
            todos += r.get("transactions") or []
            if not r.get("continuation_key"):
                break
            params = {"date_from": desde.isoformat(), "continuation_key": r["continuation_key"]}
        return todos

    @api.model
    def cerrar_sesion(self, session_id):
        self.llamar("DELETE", f"/sessions/{session_id}")
