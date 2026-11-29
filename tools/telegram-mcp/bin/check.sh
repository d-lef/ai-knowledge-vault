#!/usr/bin/env bash
# Checks a tree before it ships: a static check, then the tests (main path end
# to end against a fake Telegram). Runs on the server with the project's
# virtualenv. Usage: bin/check.sh [tree]   (default: this checkout)
# APP_HOME is where the running checkout and its .venv live on the server.
set -euo pipefail
tree=${1:-$(cd "$(dirname "$0")/.." && pwd)}
home=${APP_HOME:-$HOME/telegram-mcp}
lint="$home/.venv-check"
if [ ! -x "$lint/bin/pyflakes" ]; then
  python3 -m venv "$lint" && "$lint/bin/pip" -q install pyflakes
fi
cd "$tree"
"$lint/bin/pyflakes" *.py tests/*.py
echo "static check: clean"
export MCP_DATA_DIR=$(mktemp -d)
trap 'rm -rf "$MCP_DATA_DIR"' EXIT
"$home/.venv/bin/python" -c "import server" >/dev/null
for t in tests/test_*.py; do "$home/.venv/bin/python" "$t"; done
