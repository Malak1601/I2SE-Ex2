#!/usr/bin/env bash
# Put OnceIn on the internet for a class demo:  bash scripts/demo_online.sh
#
# Runs the app on this laptop and opens a free Cloudflare "quick tunnel": you get a random
# https://….trycloudflare.com address that every phone can open, on any Wi-Fi or on mobile data.
# No account is needed. Everything runs on the laptop, so every feature works, including the
# photo check (free hosting services have too little memory for the AI model).
#
# Stop with Ctrl+C: the tunnel closes and the address stops working.
# Requires: cloudflared (https://github.com/cloudflare/cloudflared/releases), a .env with a
# strong LECTURER_PIN and SECRET_KEY (the app refuses to go online without them).
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${PORT:-5000}"
CLOUDFLARED="$(command -v cloudflared || echo "$HOME/.local/bin/cloudflared")"
[ -x "$CLOUDFLARED" ] || { echo "cloudflared not found: install it first (see README)."; exit 1; }

LOG="$(mktemp)"
"$CLOUDFLARED" tunnel --url "http://localhost:$PORT" --no-autoupdate >"$LOG" 2>&1 &
TUNNEL_PID=$!
trap 'kill $TUNNEL_PID 2>/dev/null; rm -f "$LOG"' EXIT

echo "Opening the tunnel..."
URL=""
for _ in $(seq 60); do
  URL="$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG" | head -1 || true)"
  [ -n "$URL" ] && break
  sleep 0.5
done
[ -n "$URL" ] || { echo "The tunnel did not start:"; tail -5 "$LOG"; exit 1; }

echo
echo "=================================================================="
echo "  OnceIn is online:  $URL"
echo "  Lecturer:          $URL/lecturer/   (your PIN from .env)"
echo "  Open the lecturer page through THIS address, so the QR codes use it."
echo "  Stop with Ctrl+C."
echo "=================================================================="
echo

PUBLIC_BASE_URL="$URL" TRUST_PROXY=1 PORT="$PORT" .venv/bin/python run.py
