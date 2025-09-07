#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Encaminha argumentos para o script Python.
# Uso simples: ./run.sh [pasta_entrada] [--opcoes]

if [ "$#" -eq 0 ]; then
  python3 "$SCRIPT_DIR/compressor.py"
else
  python3 "$SCRIPT_DIR/compressor.py" "$@"
fi
