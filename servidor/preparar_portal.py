"""Ajusta apenas duas opções do atualizador existente, mantendo backups privados."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

NOMES = ("LSD_ASSISTENTE_URL", "LSD_ASSISTENTE_TOKEN")


def trocar(origem, texto, modo):
    with tempfile.NamedTemporaryFile(mode="w", dir=origem.parent, delete=False) as arq:
        arq.write(texto)
        path = Path(arq.name)
    try:
        os.chmod(path, modo)
        if origem.name == "atualizar-lsd.sh":
            subprocess.run(["bash", "-n", str(path)], check=True)
        os.replace(path, origem)
    finally:
        path.unlink(missing_ok=True)


def preparar(raiz, origem_env):
    os.umask(0o077)
    script = raiz / "atualizar-lsd.sh"
    env = raiz / ".lsd-deploy.env"
    atual = script.read_text()
    env_atual = env.read_text() if env.exists() else ""
    fontes = dict(linha.split("=", 1) for linha in origem_env.read_text().splitlines() if "=" in linha)
    if (set(fontes) != set(NOMES) or fontes[NOMES[0]] != "http://172.17.0.1:18089/perguntar"
            or re.fullmatch(r"[0-9a-f]{64}", fontes[NOMES[1]]) is None):
        raise SystemExit("Arquivo privado da ponte inválido; nenhum arquivo alterado.")
    candidatos = list(re.finditer(r"(?m)^([ \t]*allowed[ \t]*=[ \t]*\{)([^}\n]*)\}", atual))
    if len(candidatos) != 1 or "SEO_PUBLIC_ORIGIN" not in candidatos[0][2]:
        raise SystemExit("O formato do atualizador mudou; nenhum arquivo alterado.")
    m = candidatos[0]
    novo_script = atual[:m.start(2)] + "".join(repr(k) + "," for k in NOMES if k not in m[2]) + atual[m.start(2):]
    linhas = [l for l in env_atual.splitlines() if l.partition("=")[0].strip() not in NOMES]
    novo_env = "\n".join(linhas + [k+"="+fontes[k] for k in NOMES])+"\n"
    if (novo_script, novo_env) == (atual, env_atual):
        print("Variáveis do portal já estão configuradas.")
        return
    dir_backup = Path(tempfile.mkdtemp(prefix="backup-deploy-", dir=origem_env.parent))
    shutil.copy2(script, dir_backup / script.name)
    if env.exists():
        shutil.copyfile(env, dir_backup / env.name)
    modo = script.stat().st_mode & 0o777
    if novo_script != atual:
        trocar(script, novo_script, modo)
    if novo_env != env_atual:
        trocar(env, novo_env, 0o600)
    print("Atualizador preparado; backup privado guardado fora do repositório.")


if __name__ == "__main__":
    preparar(Path(sys.argv[1]), Path(sys.argv[2]))
