"""Entradas de los módulos de automatización en el menú del sitio web, como entradas de primer nivel.

Odoo copia cada `website.menu` por sitio web, así que cada módulo llama a `conectores_entrada_web` desde su
`data/website_menu.xml` (en cada instalación y actualización) y a `conectores_quitar_entrada_web` desde su
`uninstall_hook`. La entrada se reconoce por `manual_url`. Hasta 2026-12-09 iban dentro de un desplegable
«Automatización» (`manual_url` = `/automatizacion`); el usuario no lo quería: la migración 20.0.1.3.0 lo deshace y
aquí se saca cualquier entrada que siga dentro."""
from odoo import api, models

URL_DESPLEGABLE_ANTIGUO = "/automatizacion"


class WebsiteMenu(models.Model):
    _inherit = "website.menu"

    @api.model
    def conectores_entrada_web(self, url, nombre, secuencia, grupo):
        """Crea (si falta) la entrada `url` en el primer nivel del menú de cada sitio, con la secuencia `secuencia` y
        solo para el grupo `grupo` (xmlid)."""
        Menu = self.sudo()
        grupo = self.env.ref(grupo)
        for website in self.env["website"].sudo().search([]):
            entrada = Menu.search([("website_id", "=", website.id), ("manual_url", "=", url)], limit=1)
            if not entrada:
                entrada = Menu.create({"name": nombre, "url": url, "website_id": website.id,
                                       "parent_id": website.menu_id.id, "sequence": secuencia})
            elif entrada.parent_id != website.menu_id:
                entrada.write({"parent_id": website.menu_id.id, "sequence": secuencia})
            entrada.group_ids = [(6, 0, grupo.ids)]
        self.conectores_quitar_desplegable()
        return True

    @api.model
    def conectores_quitar_entrada_web(self, url):
        self.sudo().search([("manual_url", "=", url)]).unlink()
        self.conectores_quitar_desplegable()
        return True

    @api.model
    def conectores_quitar_desplegable(self):
        """Saca al primer nivel lo que quede en el desplegable «Automatización» antiguo y lo borra."""
        Menu = self.sudo()
        for padre in Menu.search([("manual_url", "=", URL_DESPLEGABLE_ANTIGUO)]):
            for hija in padre.child_id:
                hija.write({"parent_id": padre.parent_id.id, "sequence": padre.sequence + hija.sequence // 10})
            padre.unlink()
        return True
