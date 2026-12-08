import json
import os
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from assistente import ponte


class TestePonte(unittest.TestCase):
    def setUp(self):
        self.token = "a" * 64
        with patch.dict(os.environ, {"LSD_ASSISTENTE_PORTA": "0"}):
            self.http = ponte.servidor(self.token)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.http.server_port}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=2)

    def pedir(self, dados, autenticar=True):
        headers = {"Content-Type": "application/json"}
        if autenticar:
            headers["Authorization"] = "Bearer " + self.token
        return urlopen(Request(self.url + "/perguntar",
                               data=json.dumps(dados).encode(), headers=headers),
                       timeout=4)

    def erro(self, codigo, dados, autenticar=True):
        with self.assertRaises(HTTPError) as cm:
            self.pedir(dados, autenticar)
        with cm.exception as resposta:
            self.assertEqual(resposta.code, codigo)
            return json.load(resposta)

    def test_autenticacao(self):
        self.erro(401, {"pergunta": "Oi"}, False)

    def test_entrada_invalida(self):
        for dados in ({}, {"pergunta": " "}, {"pergunta": "x" * 1001},
                      {"pergunta": "Oi", "historico": [{"role": "system", "content": "x"}]},
                      {"pergunta": "Oi", "contexto_publico": "x" * 4001}):
            with self.subTest(dados=str(dados)[:60]):
                self.erro(400, dados)

    @staticmethod
    def gerar(*args):
        yield {"tipo": "delta", "texto": "Olá"}
        yield {"tipo": "fim"}

    def test_resposta_json(self):
        with patch.object(ponte, "gerar_resposta", self.gerar):
            with self.pedir({"pergunta": "Oi"}) as resposta:
                self.assertEqual(json.load(resposta), {"resposta": "Olá"})

    def test_streaming(self):
        with patch.object(ponte, "gerar_resposta", self.gerar):
            with self.pedir({"pergunta": "Oi", "stream": True}) as resposta:
                self.assertEqual(resposta.headers.get_content_type(), "application/x-ndjson")
                eventos = [json.loads(linha) for linha in resposta]
                self.assertEqual(eventos, list(self.gerar()))

    def test_fila_cheia(self):
        with patch.object(ponte, "ADMITIDOS", threading.BoundedSemaphore(1)):
            ponte.ADMITIDOS.acquire()
            try:
                self.erro(429, {"pergunta": "Oi"})
            finally:
                ponte.ADMITIDOS.release()

    def test_espera_fila_libera_admissao(self):
        with patch.object(ponte, "EM_USO", threading.BoundedSemaphore(1)), \
             patch.object(ponte, "ADMITIDOS", threading.BoundedSemaphore(1)), \
             patch.object(ponte, "ESPERA_FILA", 0):
            ponte.EM_USO.acquire()
            try:
                self.erro(429, {"pergunta": "Oi"})
                self.assertTrue(ponte.ADMITIDOS.acquire(False))
                ponte.ADMITIDOS.release()
            finally:
                ponte.EM_USO.release()

    def test_falha_libera_vaga(self):
        with patch.object(ponte, "EM_USO", threading.BoundedSemaphore(1)), \
             patch.object(ponte, "ADMITIDOS", threading.BoundedSemaphore(1)):
            with patch.object(ponte, "gerar_resposta", side_effect=ValueError):
                self.erro(502, {"pergunta": "Oi"})
            with patch.object(ponte, "gerar_resposta", self.gerar):
                with self.pedir({"pergunta": "Oi"}) as resposta:
                    self.assertEqual(json.load(resposta)["resposta"], "Olá")


class TesteConfiguracao(unittest.TestCase):
    def test_inteiro(self):
        with patch.dict(os.environ, {"LSDIA_TESTE": "2"}):
            self.assertEqual(ponte.inteiro_env("LSDIA_TESTE", 1, 1, 4), 2)
        for valor in ("abc", "0", "5"):
            with patch.dict(os.environ, {"LSDIA_TESTE": valor}):
                with self.assertRaises(SystemExit):
                    ponte.inteiro_env("LSDIA_TESTE", 1, 1, 4)


if __name__ == "__main__":
    unittest.main()
