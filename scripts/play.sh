#!/bin/bash
# 🧠 MELOTECA PLAY — Controlada por El Erudito (opencode)
# Uso: play.sh "artista|album" "artista2|album2" ...
# O:   play.sh --message "Variedad total" "artista|album" ...
# Si Meloteca no está corriendo, la abre. Si ya está, la cierra y reabre con la cola.

MELOTECA_DIR="$HOME/meloteca"
AUTO_FILE="/tmp/meloteca-autoplay.json"
LOCK_FILE="$HOME/.local/share/meloteca/meloteca.lock"
MELOTECA_SCRIPT="$HOME/.config/opencode/scripts/meloteca.sh"

# Parsear argumentos
MESSAGE=""
QUEUES=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --message)
            MESSAGE="$2"
            shift 2
            ;;
        *)
            QUEUES+=("$1")
            shift
            ;;
    esac
done

if [[ ${#QUEUES[@]} -eq 0 ]]; then
    echo '{"error": "Sin álbumes. Uso: play.sh \"Artista|Álbum\" ..."}' 
    exit 1
fi

# Construir JSON
JSON=$(python3 -c "
import json
queue = $(python3 -c "import sys,json; print(json.dumps(sys.argv[1:]))" "${QUEUES[@]}")
data = {'queue': queue, 'message': '$MESSAGE'}
with open('$AUTO_FILE', 'w') as f:
    json.dump(data, f, ensure_ascii=False)
print(json.dumps({'status': 'ok', 'queue': queue, 'message': '$MESSAGE'}))
")

echo "$JSON"

# Matar Meloteca si está corriendo
if [[ -f "$LOCK_FILE" ]]; then
    PID=$(cat "$LOCK_FILE" 2>/dev/null)
    if [[ -n "$PID" ]] && kill -0 "$PID" 2>/dev/null; then
        kill "$PID" 2>/dev/null
        sleep 0.5
    fi
    rm -f "$LOCK_FILE"
fi

# Lanzar Meloteca (leerá el auto_file y cargará la cola)
cd "$MELOTECA_DIR"
nohup python3 meloteca.py > /tmp/meloteca.log 2>&1 &
disown

echo '{"status": "launched"}'
