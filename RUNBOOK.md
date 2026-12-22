# Shariah Equity Screener — Tunnel & Deployment Runbook

## 1. Temporary Global Hosting (Pre-Deployment)

### Step 1: Configure environment variables
1. Copy `.env.example` to `.env` and set a strong `ADMIN_ACCESS_TOKEN`:
   ```bash
   cp .env.example .env
   ```
   Keep `SYNC_ENABLED=false` during testing so `/api/sync` remains locked.
2. (Optional) If exposing the backend on its own tunnel URL, copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_API_BASE=https://<your-backend-tunnel-url>`.
   > Note: If you only share the **Frontend** tunnel URL, Vite's dev proxy forwards `/api` -> `http://127.0.0.1:8000` automatically, so `VITE_API_BASE` can stay empty.

### Step 2: Start Backend & Frontend
```bash
# Terminal 1: FastAPI
.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Vite
cd frontend && npm run dev
```

### Step 3: Open HTTPS Tunnels
- **Linux/macOS:**
  ```bash
  chmod +x scripts/dev_tunnel.sh
  ./scripts/dev_tunnel.sh cloudflared   # or: ./scripts/dev_tunnel.sh ngrok
  ```
- **Windows (PowerShell):**
  ```powershell
  .\scripts\dev_tunnel.ps1 -Provider cloudflared
  ```
- When accessing from a remote browser with `ADMIN_ACCESS_TOKEN` set, enter the token in the **Remote Access Token** input in the top bar of the UI (sent via `X-Admin-Token` header).

### Step 4: Tear Down Tunnels
Press `Ctrl+C` (Linux/macOS) or `Enter` (PowerShell) in the tunnel terminal. All tunnel processes terminate immediately and local ports return to private-only access.

---

## 2. Production Cloudflare D1 + Workers + Pages
1. Create D1 database and apply schema:
   ```bash
   npx wrangler d1 create shariah-screener-db
   npx wrangler d1 execute shariah-screener-db --file=cloudflare/schema.sql --remote
   ```
2. Update `database_id` in `cloudflare/wrangler.toml` and deploy Worker:
   ```bash
   cd cloudflare && npx wrangler deploy
   ```
3. Set `SYNC_ENABLED=true`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_D1_DATABASE_ID`, and `CLOUDFLARE_API_TOKEN` in `.env`, then trigger `POST /api/sync` (or click **Sync to D1** in the UI) to push finalized `halal` / `haram` decisions.
