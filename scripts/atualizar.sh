#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
STATE="$HOME/.config/assistente-lsd"
papel="${1:-}"
case "$papel" in ubuntu|servidor|verificar|diagnostico) ;; *) echo "Uso: bash scripts/atualizar.sh {ubuntu|servidor|verificar|diagnostico}"; exit 2 ;; esac

if [[ "$papel" != verificar && "$papel" != diagnostico && "${LSDIA_JA_ATUALIZOU:-0}" != 1 && -e "$ROOT/.git" ]]; then
  git -C "$ROOT" pull --ff-only
  LSDIA_JA_ATUALIZOU=1 exec bash "$ROOT/scripts/atualizar.sh" "$papel"
fi

if [[ "$papel" == ubuntu ]]; then
  command -v openssl >/dev/null
  command -v ssh >/dev/null
  command -v flock >/dev/null
  curl -fsS --max-time 6 http://127.0.0.1:11434/api/tags |
    python3 -c 'import sys,json; assert any(m["name"].split(":")[0]=="assistente-lsd" for m in json.load(sys.stdin)["models"]), "Modelo assistente-lsd não encontrado"'
  mkdir -p -- "$STATE"
  chmod 700 "$STATE"
  exec 9>"$STATE/ubuntu.lock"
  flock -n 9 || { echo 'A ponte já está aberta em outro terminal.'; exit 1; }
  if [[ ! -e "$STATE/token" ]]; then
    openssl rand -hex 32 > "$STATE/token"
  fi
  chmod 600 "$STATE/token"
  IFS= read -r LSD_ASSISTENTE_TOKEN < "$STATE/token"
  [[ "$LSD_ASSISTENTE_TOKEN" =~ ^[0-9a-f]{64}$ ]]
  export LSD_ASSISTENTE_TOKEN LSD_ASSISTENTE_PORTA=8089
  host="${LSDIA_HOST:-}"
  porta="${LSDIA_SSH_PORTA:-}"
  ssh_opts=()
  if [[ "${LSDIA_SSH_BATCH:-0}" == 1 ]]; then
    [[ -n "$host" ]] || { echo 'Configure LSDIA_HOST para o modo automático.'; exit 2; }
    porta="${porta:-22}"
    ssh_opts=(-o BatchMode=yes -o StrictHostKeyChecking=yes)
  else
    [[ -n "$host" ]] || read -rp 'Host SSH do servidor LSD: ' host
    [[ -n "$porta" ]] || read -rp 'Porta SSH [22]: ' porta
  fi
  [[ "$host" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]] || { echo 'Digite só o host ou IP, sem o usuário.'; exit 2; }
  [[ "${porta:-22}" =~ ^[0-9]+$ ]] || { echo 'A porta SSH precisa ser um número.'; exit 2; }

  python3 "$ROOT/assistente/ponte.py" &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' EXIT
  sleep 1
  kill -0 "$pid"
  abrir_tunel() {
    printf '%s\n' "$LSD_ASSISTENTE_TOKEN" |
    ssh "${ssh_opts[@]}" -T -p "${porta:-22}" -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
      -R 127.0.0.1:18088:127.0.0.1:8089 "${LSDIA_SSH_USUARIO:-suporte}@$host" '
        set -eu
        umask 077
        read -r segredo
        [ "${#segredo}" -eq 64 ]
        mkdir -p "$HOME/.config/assistente-lsd"
        chmod 700 "$HOME/.config/assistente-lsd"
        cfg=$(mktemp "$HOME/.config/assistente-lsd/.portal.XXXXXX")
        trap '\''rm -f -- "$cfg"'\'' EXIT
        printf "LSD_ASSISTENTE_URL=http://172.17.0.1:18089/perguntar\nLSD_ASSISTENTE_TOKEN=%s\n" "$segredo" > "$cfg"
        mv -f -- "$cfg" "$HOME/.config/assistente-lsd/portal.env"
        unset segredo
        echo "Túnel ativo. Deixe esta janela aberta e execute o modo servidor no LSD."
        exec sleep infinity
      '
  }
  if [[ "${LSDIA_SSH_BATCH:-0}" == 1 ]]; then
    abrir_tunel &
    ssh_pid=$!
    trap 'kill "$pid" "$ssh_pid" 2>/dev/null || true' EXIT
    # Sob systemd, a saída de qualquer processo reinicia toda a unidade.
    wait -n "$pid" "$ssh_pid"
  else
    abrir_tunel
  fi
  exit
fi

if [[ "$papel" == diagnostico ]]; then
  test -s "$STATE/portal.env" || { echo 'Configuração privada da ponte não encontrada.'; exit 1; }
  sudo -v
  sudo systemctl is-active --quiet lsdia-relay.service || { echo 'Relay inativo.'; exit 1; }
  awk -F= '$1=="LSD_ASSISTENTE_TOKEN" { print $2 }' "$STATE/portal.env" |
    sudo docker exec -i lsd-site python -c "$(cat "$ROOT/servidor/diagnostico.py")"
  exit
fi

PORTAL="${LSDIA_PORTAL_DIR:-$HOME/LSD-SITE}"
test -f "$PORTAL/atualizar-lsd.sh" || { echo "Atualizador do portal não encontrado em: $PORTAL"; exit 1; }
if [[ "$papel" == servidor ]]; then
  python3 "$ROOT/servidor/preparar_consultas.py" "$PORTAL"
fi
test -s "$STATE/portal.env" || { echo "Rode primeiro o modo ubuntu e mantenha o túnel aberto."; exit 1; }
sudo -v
gateway=$(sudo docker inspect -f '{{(index .NetworkSettings.Networks "bridge").Gateway}}' lsd-site)
[[ "$gateway" == 172.17.0.1 ]] || { echo 'Gateway Docker diferente do validado; nenhuma alteração feita.'; exit 1; }
http=$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 3 --max-time 8 \
  -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:18088/perguntar)
[[ "$http" == 401 ]] || { echo "O túnel não está pronto (HTTP $http)."; exit 1; }
if [[ "$papel" == verificar ]]; then
  echo 'Túnel e rede Docker conferidos; streaming e cancelamento exigem teste integrado. Nenhum deploy executado.'
  exit
fi

sudo install -d -m 0755 /usr/local/lib/lsdia
sudo install -m 0644 "$ROOT/servidor/relay.py" /usr/local/lib/lsdia/relay.py
sudo install -m 0644 "$ROOT/servidor/lsdia-relay.service" /etc/systemd/system/lsdia-relay.service
sudo systemctl daemon-reload
sudo systemctl enable lsdia-relay.service >/dev/null
sudo systemctl restart lsdia-relay.service
for i in 1 2 3 4 5; do
  if sudo systemctl is-active --quiet lsdia-relay.service; then break; fi
  sleep 1
done
sudo systemctl is-active --quiet lsdia-relay.service

awk -F= '$1=="LSD_ASSISTENTE_TOKEN" { print $2 }' "$STATE/portal.env" |
sudo docker exec -i lsd-site python -c '
import json, sys, urllib.request
token = sys.stdin.readline().strip()
if len(token) != 64: raise SystemExit("Segredo indisponível.")
dados = json.dumps({"pergunta":"Responda somente: conexão funcionando."}).encode()
req = urllib.request.Request("http://172.17.0.1:18089/perguntar", data=dados,
                              headers={"Authorization":"Bearer "+token, "Content-Type":"application/json"})
with urllib.request.urlopen(req,timeout=180) as r:
    if not json.load(r).get("resposta"): raise SystemExit("Modelo não respondeu.")
    print("Resposta do Ollama recebida pelo Docker.")
'
python3 "$ROOT/servidor/preparar_portal.py" "$PORTAL" "$STATE/portal.env"
cd "$PORTAL"
bash -n atualizar-lsd.sh
bash ./atualizar-lsd.sh
echo 'Atualização executada. Abra o Perfil em outro computador com uma conta autorizada e confira o Assistente do LSD.'
