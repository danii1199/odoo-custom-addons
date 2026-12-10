"""Si el sitio tiene su propia copia de la portada con el panel antiguo dentro del #wrap (se guardó con el editor), los
cambios del módulo no le llegan: se quita de la copia solo ese panel y se activa la herencia que pone el actual."""
from lxml import etree

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    Vista = api.Environment(cr, SUPERUSER_ID, {})["ir.ui.view"].with_context(active_test=False)
    for portada in Vista.search([("key", "=", "website.homepage"), ("website_id", "!=", False)]):
        arch = etree.fromstring(portada.arch_db)
        viejos = arch.xpath("//section[contains(concat(' ', @class, ' '), ' ini-app ')]")
        if not viejos:
            continue
        for nodo in viejos + arch.xpath("//t[@t-set='ini']"):
            nodo.getparent().remove(nodo)
        portada.arch_db = etree.tostring(arch, encoding="unicode")
        Vista.search([("key", "=", "inicio_web.portada"), ("inherit_id", "=", portada.id)]).active = True
