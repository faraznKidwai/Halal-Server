#!/usr/bin/env bash
set -euo pipefail

PROVIDER="${1:-cloudflared}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

cleanup() {
  echo ""
  echo "Stopping tunnels..."
  [[ -n "${BACK_PID:-}" ]] && kill "$BACK_PID" 2>/dev/null || true
  [[ -n "${FRONT_PID:-}" ]] && kill "$FRONT_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

if [[ "$PROVIDER" == "cloudflared" ]]; then
  command -v cloudflared >/dev/null 2>&1 || { echo "cloudflared not found. Install from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"; exit 1; }
  echo "Starting Cloudflare Quick Tunnels for backend (:$BACKEND_PORT) and frontend (:$FRONTEND_PORT)..."
  cloudflared tunnel --url "http://127.0.0.1:${BACKEND_PORT}" > /tmp/cf_backend.log 2>&1 &
  BACK_PID=$!
  cloudflared tunnel --url "http://127.0.0.1:${FRONTEND_PORT}" > /tmp/cf_frontend.log 2>&1 &
  FRONT_PID=$!
  sleep 4
  echo "Backend tunnel log:  /tmp/cf_backend.log"
  grep -oE 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' /tmp/cf_backend.log | head -n 1 || true
  echo "Frontend tunnel log: /tmp/cf_frontend.log"
  grep -oE 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' /tmp/cf_frontend.log | head -n 1 || true
  echo ""
  echo "Set VITE_API_BASE=<backend-tunnel-url> in frontend/.env.local and restart Vite if calling backend directly,"
  echo "or share the Frontend tunnel URL (Vite proxies /api -> localhost:${BACKEND_PORT} automatically)."
  echo "Press Ctrl+C to tear down both tunnels."
  wait
elif [[ "$PROVIDER" == "ngrok" ]]; then
  command -v ngrok >/dev/null 2>&1 || { echo "ngrok not found."; exit 1; }
  echo "Starting ngrok tunnel for frontend (:$FRONTEND_PORT, which proxies /api to :$BACKEND_PORT)..."
  ngrok http "$FRONTEND_PORT"
else
  echo "Usage: $0 [cloudflared|ngrok]"
  exit 1
fi
