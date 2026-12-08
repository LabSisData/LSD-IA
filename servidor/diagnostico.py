"""Diagnóstico somente leitura, executado no contêiner autorizado."""
import json
import re
import sys
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, HTTPRedirectHandler, build_opener

BASE = "http://172.17.0.1:18089"


class SemRedirecionamento(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def consultar(token, rota, opener):
    req = Request(BASE + rota, headers={"Authorization": "Bearer " + token})
    with opener.open(req, timeout=8) as resposta:
        dados = json.loads(resposta.read(65536))
    if not isinstance(dados, dict):
        raise ValueError("Resposta inválida")
    return dados


def diagnosticar(token, opener):
    if not re.fullmatch(r"[0-9a-f]{64}", token):
        raise ValueError("Configuração privada inválida")
    status = consultar(token, "/status", opener)
    resultado = {"ponte_acessivel": True,
                 "modelo_disponivel": status.get("disponivel") is True,
                 "ollama_acessivel": status.get("ollama_acessivel"),
                 "max_geracoes": status.get("max_geracoes"),
                 "max_fila": status.get("max_fila"),
                 "max_tokens": status.get("max_tokens") if type(status.get("max_tokens")) is int else None,
                 "contexto_tokens": status.get("contexto_tokens") if type(status.get("contexto_tokens")) is int else None}
    try:
        dados = consultar(token, "/metricas", opener)
        chaves = ("validas", "invalidas", "aguardando", "ativas", "recusadas_fila",
                  "recusadas_timeout", "concluidas", "falhas", "desconexoes",
                  "duracao_media_ms", "espera_media_ms", "uptime_s")
        resultado["metricas"] = {k: dados[k] for k in chaves
                                 if k in dados and (type(dados[k]) in (int, float) or dados[k] is None)}
    except HTTPError as erro:
        if erro.code != 404:
            raise
        resultado["metricas"] = None  # ponte de versão anterior
    return resultado


def main():
    token = sys.stdin.readline(128).strip()
    opener = build_opener(ProxyHandler({}), SemRedirecionamento())
    try:
        dados = diagnosticar(token, opener)
    except HTTPError as erro:
        print(f"Diagnóstico falhou: HTTP {erro.code}.", file=sys.stderr)
        return 1
    except (OSError, ValueError):
        print("Diagnóstico falhou: ponte inacessível ou resposta inválida.", file=sys.stderr)
        return 1
    print(json.dumps(dados, indent=2, ensure_ascii=False))
    return 0 if dados["modelo_disponivel"] else 2


if __name__ == "__main__":
    sys.exit(main())
