from __future__ import annotations

import os
from typing import Any
import requests


def push_to_cloudflare_d1(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Push finalized (halal/haram) public records to Cloudflare D1 via HTTP API."""
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    database_id = os.getenv("CLOUDFLARE_D1_DATABASE_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()

    if not (account_id and database_id and api_token):
        raise RuntimeError(
            "Missing Cloudflare D1 credentials. Set CLOUDFLARE_ACCOUNT_ID, "
            "CLOUDFLARE_D1_DATABASE_ID, and CLOUDFLARE_API_TOKEN."
        )

    if not records:
        return {"synced": 0, "message": "No finalized records to sync."}

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}"
        f"/d1/database/{database_id}/query"
    )
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    }

    # Batch upserts in chunks of 50 statements per D1 API call
    synced_symbols: list[str] = []
    chunk_size = 50
    for i in range(0, len(records), chunk_size):
        chunk = records[i : i + chunk_size]
        statements = []
        for rec in chunk:
            sym = str(rec["symbol"]).upper().strip()
            name = str(rec.get("company_name") or sym)
            classification = str(rec.get("decision") or rec.get("classification") or "").lower()
            reason = str(rec.get("comment") or rec.get("reason") or "")
            updated_at = str(rec.get("updated_at") or "")
            statements.append(
                {
                    "sql": (
                        "INSERT INTO companies (symbol, company_name, classification, reason, updated_at) "
                        "VALUES (?1, ?2, ?3, ?4, ?5) "
                        "ON CONFLICT(symbol) DO UPDATE SET "
                        "company_name = excluded.company_name, "
                        "classification = excluded.classification, "
                        "reason = excluded.reason, "
                        "updated_at = excluded.updated_at"
                    ),
                    "params": [sym, name, classification, reason, updated_at],
                }
            )
            synced_symbols.append(sym)

        # D1 /query accepts a single SQL string or batch; execute sequentially or via multi-statement
        for stmt in statements:
            resp = requests.post(url, headers=headers, json=stmt, timeout=20)
            if not resp.ok:
                raise RuntimeError(f"Cloudflare D1 API error ({resp.status_code}): {resp.text}")
            data = resp.json()
            if not data.get("success", False):
                raise RuntimeError(f"Cloudflare D1 query failed: {data.get('errors')}")

    return {"synced": len(synced_symbols), "symbols": synced_symbols}
