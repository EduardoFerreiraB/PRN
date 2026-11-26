#!/usr/bin/env bash
# Demonstração ao vivo da PRN: abre 6 painéis no tmux, um por nó.
#
#   ./demo.sh [--ttl N] [--leituras N] [--pausar-apos K] [--intervalo X]
#
# Ctrl+C num painel derruba aquele nó. Enter no painel S pausa/retoma o sensor.
# Para encerrar tudo: tmux kill-session -t prn
set -euo pipefail
cd "$(dirname "$0")"

TTL=3; LEITURAS=0; PAUSAR=0; INTERVALO=2
while [[ $# -gt 0 ]]; do
  case "$1" in
    --ttl) TTL="$2"; shift 2 ;;
    --leituras) LEITURAS="$2"; shift 2 ;;
    --pausar-apos) PAUSAR="$2"; shift 2 ;;
    --intervalo) INTERVALO="$2"; shift 2 ;;
    *) echo "opção desconhecida: $1"; exit 1 ;;
  esac
done

if ! command -v tmux >/dev/null; then
  echo "tmux não encontrado. Instale com: sudo apt install tmux"
  exit 1
fi
if tmux has-session -t prn 2>/dev/null; then
  echo "A sessão 'prn' já existe. Encerre antes com: tmux kill-session -t prn"
  exit 1
fi

# cria a pasta da execução (resultados/demo_<data-hora>) e pega o id
read -r ID PASTA < <(python3 -c '
from pathlib import Path
from prn.registro import nova_execucao
i, p = nova_execucao(Path("resultados"), "demo")
print(i, p)')

comando() {  # comando de um painel: roda o nó e mantém o painel aberto depois que ele cair
  echo "python3 no.py --papel $1 --execucao $ID --saida $PASTA ${2:-}; echo; echo '[nó $1 encerrado — Enter fecha o painel]'; read"
}

# layout 2x3:  S | R1 | R2   /   C | R3 | R4
S=$(tmux new-session -d -s prn -x 240 -y 50 -P -F '#{pane_id}' "sleep 1; $(comando S "--interativo --ttl-inicial $TTL --leituras $LEITURAS --pausar-apos $PAUSAR --intervalo $INTERVALO")")
C=$(tmux split-window -v -t "$S" -P -F '#{pane_id}' "$(comando C)")
R1=$(tmux split-window -h -l 66% -t "$S" -P -F '#{pane_id}' "$(comando R1)")
R2=$(tmux split-window -h -l 50% -t "$R1" -P -F '#{pane_id}' "$(comando R2)")
R3=$(tmux split-window -h -l 66% -t "$C" -P -F '#{pane_id}' "$(comando R3)")
R4=$(tmux split-window -h -l 50% -t "$R3" -P -F '#{pane_id}' "$(comando R4)")

for par in "$S:S (sensor)" "$R1:R1" "$R2:R2" "$C:C (coletor)" "$R3:R3" "$R4:R4"; do
  tmux select-pane -t "${par%%:*}" -T "${par#*:}"
done
tmux set-option -t prn pane-border-status top >/dev/null
tmux set-option -t prn mouse on >/dev/null  # clique para escolher o painel
tmux select-pane -t "$S"

echo "Execução: $ID  (logs em $PASTA)"
echo "Encerrar tudo:   tmux kill-session -t prn"
echo "Rastrear leitura: python3 analisar.py rastrear $PASTA --seq 5"
echo "Resumo:          python3 analisar.py resumo $PASTA"
if [[ -n "${TMUX:-}" ]]; then
  tmux switch-client -t prn
else
  tmux attach -t prn
fi
