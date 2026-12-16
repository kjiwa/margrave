#!/bin/sh
# Usage: docs.sh <outdir>
# Builds the API reference of the public modules (`margrave.__all__`) into <outdir>.
# No search: pdoc's index embeds variable values, including paths on this machine.
# Runs $PYTHON (default python3), which needs requirements-docs.txt installed.
set -eu

readonly PROGRAM="${0##*/}"
SCRIPT_DIR=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
readonly SCRIPT_DIR
ROOT=$(CDPATH='' cd -- "$SCRIPT_DIR/.." && pwd)
readonly ROOT
readonly PYTHON="${PYTHON:-python3}"

main() {
  if [ "$#" -ne 1 ]; then
    printf 'usage: %s <outdir>\n' "$PROGRAM" >&2
    exit 2
  fi
  PYTHONPATH="$ROOT" "$PYTHON" -W error -m pdoc \
    --docformat markdown \
    --edit-url margrave=https://github.com/kjiwa/margrave/blob/main/margrave/ \
    --template-directory "$SCRIPT_DIR/pdoc" \
    --no-search \
    --output-directory "$1" \
    margrave
}

main "$@"
