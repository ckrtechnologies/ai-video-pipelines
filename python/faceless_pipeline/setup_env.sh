#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$BASE_DIR/.venv"

python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install -r "$BASE_DIR/requirements.txt"

if [ ! -d "/Applications/Google Chrome.app" ] && ! command -v google-chrome >/dev/null 2>&1; then
    echo "Installing Playwright Chromium browser..."
    "$VENV_DIR/bin/playwright" install chromium
else
    echo "System Chrome detected; Playwright will use channel='chrome'."
fi

echo "Setup complete. Activate with: source $VENV_DIR/bin/activate"
