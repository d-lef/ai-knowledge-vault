#!/usr/bin/env bash
# Deploy: check what is about to ship (static check + tests), fast-forward the
# server's tree, restart every instance, check each answers.
# Usage: DEPLOY_HOST=<ssh host> [APP_HOME=<path on server>] bin/deploy.sh
set -euo pipefail
host=${DEPLOY_HOST:?set DEPLOY_HOST to the ssh host of your server}
ssh "$host" "APP_HOME='${APP_HOME:-}' bash -s" <<'REMOTE'
set -euo pipefail
cd "${APP_HOME:-$HOME/telegram-mcp}"
export APP_HOME=$(pwd)
dirty=$(git status --short --untracked-files=no)
if [ -n "$dirty" ]; then
  echo "REFUSING: the server tree has uncommitted changes:"; echo "$dirty"; exit 1
fi
before=$(git rev-parse --short HEAD)
# Check exactly what is about to ship, in a scratch tree; a failure stops here,
# with the running code untouched.
git fetch -q origin main
scratch=$(mktemp -d)
git worktree add -q --detach "$scratch" origin/main
if ! "$scratch/bin/check.sh" "$scratch" 2>&1 | sed 's/^/  /'; then ok=0; else ok=1; fi
git worktree remove --force "$scratch"
if [ "$ok" != 1 ]; then echo "REFUSING: checks failed; nothing deployed."; exit 1; fi
git pull -q --ff-only origin main
echo "server $before -> $(git rev-parse --short HEAD)"
for dir in instances/*/; do
  i=$(basename "$dir")
  port=$(grep -oP '^MCP_PORT=\K.*' "$dir/.env")
  sudo systemctl restart "telegram-mcp@$i"
  sleep 5
  printf "%s: %s · " "$i" "$(systemctl show "telegram-mcp@$i" -p ActiveState --value)"
  curl -s -m 10 "http://127.0.0.1:$port/health"; echo
  sudo journalctl -u "telegram-mcp@$i" --since '1 minute ago' -o cat --no-pager | grep -iE 'error|traceback' | tail -3 || true
done
REMOTE
