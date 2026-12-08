import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from servidor import diagnostico


class TesteDiagnostico(unittest.TestCase):
    def test_status_e_metricas(self):
        with patch.object(diagnostico, "consultar", side_effect=[
            {"disponivel": True, "ollama_acessivel": True, "max_geracoes": 1,
             "max_tokens": 1024, "contexto_tokens": 8192},
            {"ativas": 1, "falhas": 0, "token": "nao imprimir", "uptime_s": 12}
        ]):
            dados = diagnostico.diagnosticar("a" * 64, None)
        self.assertTrue(dados["modelo_disponivel"])
        self.assertEqual(dados["max_tokens"], 1024)
        self.assertEqual(dados["contexto_tokens"], 8192)
        self.assertEqual(dados["metricas"], {"ativas": 1, "falhas": 0, "uptime_s": 12})

    def test_ponte_antiga(self):
        with patch.object(diagnostico, "consultar", side_effect=[
            {"disponivel": True}, HTTPError("url", 404, "Not Found", {}, None)
        ]):
            self.assertIsNone(diagnostico.diagnosticar("a" * 64, None)["metricas"])

    def test_token_invalido(self):
        with patch.object(diagnostico, "consultar") as consulta:
            with self.assertRaises(ValueError):
                diagnostico.diagnosticar("invalido", None)
            consulta.assert_not_called()

    def test_erro_autenticacao_metricas(self):
        with patch.object(diagnostico, "consultar", side_effect=[
            {"disponivel": True}, HTTPError("url", 401, "Unauthorized", {}, None)
        ]):
            with self.assertRaises(HTTPError):
                diagnostico.diagnosticar("a" * 64, None)


if __name__ == "__main__":
    unittest.main()
