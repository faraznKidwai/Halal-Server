export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const corsHeaders = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    if (request.method !== "GET") {
      return Response.json({ error: "Read-only API" }, { status: 405, headers: corsHeaders });
    }

    if (url.pathname === "/api/health") {
      return Response.json({ status: "ok" }, { headers: corsHeaders });
    }

    if (url.pathname === "/api/companies") {
      const q = (url.searchParams.get("q") || "").trim().toUpperCase();
      const cls = (url.searchParams.get("classification") || "").trim().toLowerCase();
      let sql = "SELECT symbol, company_name, classification, reason, updated_at FROM companies WHERE 1=1";
      const params = [];
      if (q) {
        sql += " AND (UPPER(symbol) LIKE ? OR UPPER(company_name) LIKE ?)";
        params.push(`%${q}%`, `%${q}%`);
      }
      if (cls === "halal" || cls === "haram") {
        sql += " AND classification = ?";
        params.push(cls);
      }
      sql += " ORDER BY symbol ASC LIMIT 200";
      const { results } = await env.DB.prepare(sql).bind(...params).all();
      return Response.json({ results }, { headers: corsHeaders });
    }

    const match = url.pathname.match(/^\/api\/companies\/([A-Za-z0-9.\-]+)$/);
    if (match) {
      const symbol = match[1].toUpperCase();
      const row = await env.DB.prepare(
        "SELECT symbol, company_name, classification, reason, updated_at FROM companies WHERE symbol = ?"
      )
        .bind(symbol)
        .first();
      if (!row) {
        return Response.json({ error: "Symbol not found" }, { status: 404, headers: corsHeaders });
      }
      return Response.json(row, { headers: corsHeaders });
    }

    return Response.json({ error: "Not found" }, { status: 404, headers: corsHeaders });
  },
};
