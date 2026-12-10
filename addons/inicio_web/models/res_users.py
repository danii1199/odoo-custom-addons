from odoo import api, fields, models

# Entradas del menú del sitio con enlace: las de primer nivel (hijas del menú raíz de cada sitio web) y las de dentro
# de un desplegable (p. ej. «Automatización»), sin la portada ni los propios desplegables
DOMINIO_MENU = [("parent_id", "!=", False), ("child_id", "=", False), ("website_id", "!=", False),
                ("url", "not in", [False, "", "/"]),
                "|", ("parent_id.parent_id", "=", False), ("parent_id.parent_id.parent_id", "=", False)]


class ResUsers(models.Model):
    _inherit = "res.users"

    # URLs de las entradas del menú del sitio que el usuario ha ocultado para sí (separadas por espacios).
    # Se cambia desde la portada («Personalizar menú», /inicio/menu) o, el administrador, desde la ficha del usuario.
    ini_menu_oculto = fields.Char("Menú del sitio: entradas ocultas", default="")
    # Lo mismo como casillas, para la ficha del usuario en Ajustes → Usuarios (solo administradores)
    ini_menu_oculto_ids = fields.Many2many(
        "website.menu", string="Entradas ocultas del menú del sitio", compute="_compute_ini_menu_oculto_ids",
        inverse="_inverse_ini_menu_oculto_ids", domain=DOMINIO_MENU, groups="base.group_system",
        help="Lo que se marque no le sale a este usuario en el menú del sitio ni en la portada. Solo esconde: "
             "no quita ni da permisos. El usuario también puede cambiarlo desde «Personalizar menú».")

    def ini_menu_ocultos(self):
        return set((self.sudo().ini_menu_oculto or "").split())

    @api.depends("ini_menu_oculto")
    def _compute_ini_menu_oculto_ids(self):
        menus = self.env["website.menu"].sudo().search(DOMINIO_MENU)
        for user in self:
            ocultos = user.ini_menu_ocultos()
            user.ini_menu_oculto_ids = menus.filtered(lambda m: m.url in ocultos)

    def _inverse_ini_menu_oculto_ids(self):
        posibles = set(self.env["website.menu"].sudo().search(DOMINIO_MENU).mapped("url"))
        for user in self:
            # Se conservan las URLs guardadas que ya no están en el menú (por si la entrada vuelve)
            fuera = user.ini_menu_ocultos() - posibles
            user.sudo().ini_menu_oculto = " ".join(sorted(fuera | set(user.ini_menu_oculto_ids.mapped("url"))))
