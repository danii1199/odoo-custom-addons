"""Lo personal de Dani no existe fuera de su red privada (petición del usuario, 2026-12-09: «que todo lo que sea mío
no sea nada nada público»). Odoo está abierto a internet (Tailscale Funnel), pero estas rutas solo responden si la
petición llega por Tailscale (o desde el propio servidor); desde internet dan 404 a todo el mundo, **también a Dani
con su sesión**. Es una capa más, por debajo de los permisos de cada módulo, que siguen mandando.

- Rutas de los módulos personales (`MODULOS_PRIVADOS`: todas las de su controlador, se llamen como se llamen) y las
  de `RUTAS_PRIVADAS` (el backend /odoo, /personal, /ajustes-automatizacion…). Se mira el patrón de la ruta, no la
  URL, así que tampoco se cuelan con prefijo de idioma (/es/economia).
- IP del cliente: con `proxy_mode`, Odoo toma la última de X-Forwarded-For, que pone Tailscale (no se puede
  falsificar desde fuera). Valen solo Tailscale (100.64.0.0/10 y su IPv6) y el propio equipo (tests, shell). Las IPs
  internas de Docker no valen: si algún día llegara tráfico de internet sin la cabecera, se quedaría fuera.
- Peticiones sin X-Forwarded-Host (no han pasado por Tailscale: el propio servidor, n8n o el worker por la red de
  Docker; los puertos del contenedor solo escuchan en local) cuentan como privadas también desde IPs internas.
- **Usuarios internos** (Dani: el único; los demás son de portal): fuera de la red privada no pueden iniciar sesión
  (ni con contraseña ni con clave de API) y una sesión abierta en Tailscale se cierra si se usa desde internet. Así
  tampoco salen sus datos por la API (JSON-RPC, /json/2, XML-RPC), que no va por rutas de los módulos.
- El menú del sitio y la portada tampoco enseñan estas entradas fuera de la red privada."""
import ipaddress

from werkzeug.exceptions import NotFound, ServiceUnavailable

from odoo import api, models
from odoo.exceptions import AccessDenied
from odoo.http import request
from odoo.http.session import logout

REDES_PRIVADAS = [ipaddress.ip_network(r) for r in ("100.64.0.0/10", "fd7a:115c:a1e0::/48", "127.0.0.0/8", "::1/128")]
# Solo para peticiones que no han pasado por el proxy (sin X-Forwarded-Host): red de Docker y LAN del propio equipo
REDES_LOCALES = [ipaddress.ip_network(r) for r in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
MODULOS_PRIVADOS = ("economia", "rutifuerta", "diario_coche", "solicitudes_ig", "radar")
# Patrones de ruta: exactos o como prefijo (terminados en «/»)
RUTAS_PRIVADAS = ("/personal", "/ajustes-automatizacion", "/ajustes-automatizacion/", "/odoo", "/odoo/", "/web",
                  "/web/webclient/", "/economia", "/economia/", "/cuotas", "/cuotas/", "/rutifuerta", "/rutifuerta/",
                  "/coche", "/coche/", "/solicitudes-ig", "/solicitudes-ig/", "/radar", "/radar/", "/precios",
                  "/precios/", "/segunda-mano", "/segunda-mano/", "/conciertos", "/conciertos/")
# Privadas como las demás, pero desde internet dan 503 en vez de 404: las llama el móvil solo y, si en ese momento tiene
# Tailscale apagado, un 503 hace que lo vuelva a intentar más tarde (con un 404 se rinde)
RUTAS_REINTENTO = ("/economia/aviso-movil",)


def desde_red_privada():
    """True si la petición actual llega por Tailscale o desde el propio servidor (o no hay petición: crons, shell)."""
    if not request or not getattr(request, "httprequest", None):
        return True
    try:
        ip = ipaddress.ip_address((request.httprequest.remote_addr or "").split("%")[0])
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if any(ip in red for red in REDES_PRIVADAS):
        return True
    sin_proxy = not request.httprequest.environ.get("HTTP_X_FORWARDED_HOST")
    return sin_proxy and any(ip in red for red in REDES_LOCALES)


def es_interno(user):
    return bool(user) and not user.share and not user._is_public()


def ruta_privada(ruta):
    """¿La ruta (patrón o URL sin idioma ni parámetros) es de las que solo existen en la red privada?"""
    ruta = (ruta or "").split("?")[0].split("#")[0] or "/"
    return any(ruta == p or (p.endswith("/") and ruta.startswith(p)) for p in RUTAS_PRIVADAS)


def endpoint_privado(rule):
    funcion = getattr(rule.endpoint, "original_endpoint", None) or getattr(rule.endpoint, "func", None) or rule.endpoint
    modulo = getattr(funcion, "__module__", "") or ""
    partes = modulo.split(".")
    if len(partes) > 2 and partes[:2] == ["odoo", "addons"] and partes[2] in MODULOS_PRIVADOS:
        return True
    return ruta_privada(rule.rule)


def oculto_fuera(url):
    """Para el menú y la portada: la URL no se enseña porque aquí (fuera de la red privada) no existe."""
    return ruta_privada(url) and not desde_red_privada()


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _authenticate_explicit(cls, routing):
        fuera = not desde_red_privada()
        if fuera and request.session.uid is not None and \
                es_interno(request.env["res.users"].sudo().browse(request.session.uid).exists()):
            # Sesión de un usuario interno usada desde internet: se cierra y sigue como visitante
            logout(request.session, keep_db=True)
            request.env = api.Environment(request.env.cr, None, {k: v for k, v in request.env.context.items()
                                                                 if k in ("lang", "tz", "website_id")})
        super()._authenticate_explicit(routing)
        if fuera and request.env.uid and es_interno(request.env.user):
            # Clave de API (bearer) u otra vía que no es la sesión
            raise AccessDenied()

    @classmethod
    def _pre_dispatch(cls, rule, args):
        if endpoint_privado(rule) and not desde_red_privada():
            raise ServiceUnavailable() if rule.rule in RUTAS_REINTENTO else NotFound()
        return super()._pre_dispatch(rule, args)


class ResUsers(models.Model):
    _inherit = "res.users"

    def _check_credentials(self, credential, env):
        # Fuera de la red privada, un usuario interno no entra (ni con contraseña ni con clave de API)
        # sudo: en el segundo paso (/web/login/totp) aún no hay sesión y el público no puede leer al usuario
        if es_interno(self.sudo()) and not desde_red_privada():
            raise AccessDenied()
        return super()._check_credentials(credential, env)
