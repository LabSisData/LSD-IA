"""Ponte privada entre o servidor do LSD e o Ollama no Ubuntu."""
import json
import os
import re
import secrets
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import BoundedSemaphore
from urllib.request import Request, urlopen

SITE = "https://lsd.maranguape.ifce.edu.br"
MODELO = os.getenv("LSD_ASSISTENTE_MODELO", "assistente-lsd")
EM_USO = BoundedSemaphore(1)


def responder_pergunta(pergunta):
    reduzida = "".join(c for c in unicodedata.normalize("NFKD", pergunta.casefold())
                       if not unicodedata.combining(c))
    if re.search(r"\b(membros|integrantes|equipe)\b", reduzida) and re.search(
            r"\b(quem|quais|lista|liste|listar|mostre|mostra|nomes)\b", reduzida):
        try:
            with urlopen(SITE + "/src/js/equipe-data.js", timeout=8) as fonte:
                dados = fonte.read(250_000).decode("utf-8")
            trecho = dados.split("const equipeMembros = [", 1)[1].split("];", 1)[0]
            nomes = list(dict.fromkeys(json.loads(x) for x in re.findall(
                r'\bnome\s*:\s*("(?:\\.|[^"\\])*")', trecho)))
        except (OSError, ValueError, IndexError):
            nomes = []
        if nomes:
            return "Equipe publicada no site do LSD:\n- " + "\n- ".join(nomes) + "\n\nFonte: " + SITE + "/#equipe"
        return "Não consegui consultar a equipe agora. Confira em " + SITE + "/#equipe"
    req = Request("http://127.0.0.1:11434/api/chat", method="POST",
                  headers={"Content-Type": "application/json"},
                  data=json.dumps({"model": MODELO, "think": False, "stream": False,
                                   "options": {"num_predict": 256, "num_ctx": 2048},
                                   "messages": [{"role": "user", "content": pergunta}]}).encode())
    with urlopen(req, timeout=60) as fonte:
        return json.loads(fonte.read(65536))["message"]["content"]


def servidor(token):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(8)
            super().setup()

        def devolver(self, status, dados):
            corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            try:
                self.wfile.write(corpo)
            except OSError:
                pass

        def do_POST(self):
            if self.path != "/perguntar":
                return self.devolver(404, {"erro": "Rota inexistente"})
            if not secrets.compare_digest(self.headers.get("Authorization", "").encode(),
                                          ("Bearer " + token).encode()):
                return self.devolver(401, {"erro": "Acesso negado"})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 1 <= n <= 8192:
                    raise ValueError()
                dados = json.loads(self.rfile.read(n))
                pergunta = dados.get("pergunta") if isinstance(dados, dict) else None
                if not isinstance(pergunta, str) or not 1 <= len(pergunta.strip()) <= 1000:
                    raise ValueError()
            except (OSError, ValueError):
                return self.devolver(400, {"erro": "Pergunta inválida"})
            if not EM_USO.acquire(blocking=False):
                return self.devolver(429, {"erro": "Assistente ocupado"})
            try:
                resposta = responder_pergunta(pergunta.strip())
            except Exception:
                return self.devolver(502, {"erro": "Assistente indisponível"})
            finally:
                EM_USO.release()
            return self.devolver(200, {"resposta": resposta})

    return ThreadingHTTPServer(("127.0.0.1", int(os.getenv("LSD_ASSISTENTE_PORTA", "8088"))), Handler)


if __name__ == "__main__":
    token = os.getenv("LSD_ASSISTENTE_TOKEN", "")
    if len(token) < 32 or not token.isascii() or any(c.isspace() for c in token):
        raise SystemExit("Configure LSD_ASSISTENTE_TOKEN com um segredo de pelo menos 32 caracteres.")
    with servidor(token) as http:
        http.serve_forever()
