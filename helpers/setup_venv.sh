#!/bin/bash
# Create or update the project's venv from requirements.txt file.
# Safe to re-run: run again if requirements.txt changes.
set -euo pipefail

# Always work from the repo's root.
cd "$(dirname "$0")/.."

VENV=.venv
PYTHON=${PYTHON:-python3}

# Make venv if it does not exist.
if [[ ! -x $VENV/bin/python ]]; then
    echo "Creating $VENV..."
    "$PYTHON" -m venv "$VENV"
fi

"$VENV/bin/pip" install --upgrade pip
"$VENV/bin/pip" install -r requirements.txt

"$VENV/bin/python" -c 'import splat'

echo "venv ready. To use it in your terminal, run:"
echo "  source $PWD/$VENV/bin/activate"
