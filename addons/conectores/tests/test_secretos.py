import os
import tempfile
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..models.conectores import secreto


@tagged("post_install", "-at_install")
class TestSecretos(TransactionCase):

    def test_secreto(self):
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as f:
            f.write("desde-archivo\n")
        try:
            with patch.dict(os.environ, {"PRUEBA_SECRETO_FILE": f.name, "PRUEBA_SECRETO": "desde-variable"}):
                self.assertEqual(secreto("PRUEBA_SECRETO"), "desde-archivo")   # el archivo manda
                self.assertEqual(self.env["conectores.config"].valor("prueba_secreto"), "desde-archivo")
            with patch.dict(os.environ, {"PRUEBA_SECRETO": "desde-variable"}):
                self.assertEqual(secreto("PRUEBA_SECRETO"), "desde-variable")
            with patch.dict(os.environ, {"PRUEBA_SECRETO_FILE": "/no/existe", "PRUEBA_SECRETO": "respaldo"}):
                self.assertEqual(secreto("PRUEBA_SECRETO"), "respaldo")
        finally:
            os.unlink(f.name)
        self.assertEqual(secreto("PRUEBA_SECRETO_QUE_NO_ESTA"), "")
