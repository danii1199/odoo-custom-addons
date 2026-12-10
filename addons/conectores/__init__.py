from . import controllers, models


def uninstall_hook(env):
    env["website.menu"].conectores_quitar_entrada_web("/ajustes-automatizacion")
