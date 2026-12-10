"""Las ticketeras que bloquean la lectura automática ya no se pueden activar: se apagan las que lo estuvieran."""


def migrate(cr, version):
    cr.execute("""UPDATE radar_fuente SET activa = false, ultimo_error = NULL
                  WHERE plataforma IN ('entradas', 'seetickets', 'dice') AND COALESCE(url_busqueda, '') = ''""")
