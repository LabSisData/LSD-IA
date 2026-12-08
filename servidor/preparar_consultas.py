"""Valida a integração versionada no LSD-SITE sem modificar o código do portal."""
import ast
from pathlib import Path
import sys


def verificar(raiz):
    caminhos = [raiz / "backend" / nome for nome in (
        "app.py", "assistente_lsd.py", "assistente_historico.py", "consultas_portal.py", "informacoes_publicas.py",
    )]
    try:
        fontes = {caminho.name: caminho.read_text(encoding="utf-8") for caminho in caminhos}
    except OSError as erro:
        raise SystemExit("Atualize o clone do LSD-SITE para a main com o assistente integrado; nenhum arquivo alterado.") from erro
    for nome, fonte in fontes.items():
        compile(fonte, nome, "exec")
    registro = ast.parse(fontes["app.py"])
    chamadas = [no for no in ast.walk(registro) if isinstance(no, ast.Call)
                and isinstance(no.func, ast.Name) and no.func.id == "configurar_assistente"]
    if len(chamadas) != 1 or not {"consultar", "contexto_publico", "consultar_publico"}.issubset(
        palavra.arg for palavra in chamadas[0].keywords
    ):
        raise SystemExit("O portal não registra consultas com separação pública/privada; nenhum arquivo alterado.")
    modulo = ast.parse(fontes["assistente_lsd.py"])
    configurar = next((no for no in modulo.body if isinstance(no, ast.FunctionDef)
                       and no.name == "configurar_assistente"), None)
    if configurar is None or not {"consultar", "contexto_publico", "consultar_publico"}.issubset(
        argumento.arg for argumento in configurar.args.args
    ):
        raise SystemExit("Contrato do assistente incompatível; nenhum arquivo alterado.")
    print("Integração pública/privada do LSD-SITE validada; nenhum código sobrescrito.")


if __name__ == "__main__":
    verificar(Path(sys.argv[1]))
