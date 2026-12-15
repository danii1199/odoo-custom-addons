"""Simulaciones para los tests de los módulos que usan conectores (sin red)."""
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def simular(env, worker=None, n8n_ok=True):
    """Captura lo que se mandaría a Telegram y n8n; `worker(ruta, datos)` hace de worker."""
    enviados = {"telegram": [], "n8n": [], "bots": []}   # bots: por cuál salió cada mensaje de "telegram"

    def api(self, metodo, datos=None, archivos=None):
        enviados["telegram"].append((metodo, datos, archivos))
        enviados["bots"].append(self.env.context.get("telegram_bot") or "")
        return {"message_id": len(enviados["telegram"])}

    def webhook(self, ruta, datos, timeout=20):
        enviados["n8n"].append((ruta, datos))
        return n8n_ok

    def llamar(self, ruta, datos=None, timeout=180):
        return worker(ruta, datos or {}) if worker else {}

    def salud(self):
        return True, "simulado"

    with patch.object(type(env["conectores.telegram"]), "_api", api), \
            patch.object(type(env["conectores.n8n"]), "webhook", webhook), \
            patch.object(type(env["conectores.n8n"]), "salud", salud), \
            patch.object(type(env["conectores.worker"]), "salud", salud), \
            patch.object(type(env["conectores.worker"]), "llamar", llamar):
        yield enviados


def comprobar_web(case, url, grupo, clase_tarjeta):
    """Para un HttpCase: la página `url` (y su entrada del menú del sitio y su tarjeta de la portada) solo existe para
    quien tiene `grupo`; internos sin el grupo, portal y visitantes reciben 404 y no ven ni el menú ni la tarjeta.
    Devuelve el login del usuario con el grupo (ya autenticado al terminar)."""
    env = case.env
    Users = env["res.users"].with_context(no_reset_password=True)
    interno = env.ref("base.group_user")
    Users.create({"name": "Con grupo", "login": "web_con", "password": "web-con-1234",
                  "group_ids": [(6, 0, [interno.id, env.ref(grupo).id])]})
    Users.create({"name": "Sin grupo", "login": "web_sin", "password": "web-sin-1234",
                  "group_ids": [(6, 0, [interno.id])]})
    Users.create({"name": "Portal", "login": "web_portal", "password": "web-portal-1234",
                  "group_ids": [(6, 0, [env.ref("base.group_portal").id])]})
    enlace = f'href="{url}"'
    for login in (None, "web_sin", "web_portal"):
        case.authenticate(login, f"{login.replace('_', '-')}-1234" if login else None)
        case.assertEqual(case.url_open(url).status_code, 404, (login, url))
        portada = case.url_open("/").text
        case.assertNotIn(enlace, portada, (login, "menú o tarjeta"))
        case.assertNotIn(clase_tarjeta, portada, login)
    case.authenticate("web_con", "web-con-1234")
    r = case.url_open(url)
    case.assertEqual(r.status_code, 200)
    case.assertIn("cx-app", r.text)
    case.assertIn(enlace, r.text, "entrada del menú del sitio")
    if env["ir.module.module"].search_count([("name", "=", "inicio_web"), ("state", "=", "installed")]):
        case.assertIn(clase_tarjeta, case.url_open("/").text, "tarjeta de la portada")
    return "web_con"


def comprobar_posts(case, urls):
    """Para un HttpCase, tras `comprobar_web`: cada POST de `urls` da 404 a un interno sin el grupo (aunque mande un
    token CSRF válido) y 400 sin token CSRF a quien sí tiene el grupo. Deja autenticado al usuario con el grupo."""
    case.authenticate("web_sin", "web-sin-1234")
    for url in urls:
        r = case.url_open(url, data={"csrf_token": case.csrf_token()}, allow_redirects=False)
        case.assertEqual(r.status_code, 404, ("sin grupo", url))
    case.authenticate("web_con", "web-con-1234")
    for url in urls:
        r = case.url_open(url, data={"name": "x"}, allow_redirects=False)
        case.assertEqual(r.status_code, 400, ("sin CSRF", url))


def post(case, url, datos=None, archivos=None):
    """POST de un formulario con el token CSRF; devuelve la respuesta final (tras la redirección con el aviso)."""
    r = case.url_open(url, data={"csrf_token": case.csrf_token(), **(datos or {})}, files=archivos)
    case.assertEqual(r.status_code, 200, url)
    case.env.invalidate_all()
    return r
