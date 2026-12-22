import { useState } from "react";
import { RawCompanyResponse, RawStatementTable, apiFetch } from "../api";

function formatCell(val: unknown): string {
  if (val === null || val === undefined) return "—";
  if (typeof val === "number") {
    return Number.isInteger(val)
      ? new Intl.NumberFormat("en-US").format(val)
      : new Intl.NumberFormat("en-US", { maximumFractionDigits: 4 }).format(val);
  }
  if (typeof val === "boolean") return val ? "true" : "false";
  if (typeof val === "object") return JSON.stringify(val);
  return String(val);
}

function StatementSection({ title, table }: { title: string; table: RawStatementTable }) {
  return (
    <div style={{ border: "1px solid #e5e7eb", borderRadius: 8, padding: "1rem", background: "#ffffff" }}>
      <h3 style={{ margin: "0 0 0.75rem", fontSize: "1.05rem" }}>
        {title} ({table.rows.length} line items)
      </h3>
      {table.rows.length === 0 || table.columns.length === 0 ? (
        <p style={{ color: "#6b7280", margin: 0 }}>No data returned by Yahoo Finance.</p>
      ) : (
        <div style={{ overflowX: "auto", maxHeight: 500, overflowY: "auto" }}>
          <table>
            <thead>
              <tr>
                <th style={{ position: "sticky", left: 0, background: "#f9fafb", zIndex: 2 }}>Line Item</th>
                {table.columns.map((col) => (
                  <th key={col}>{col.slice(0, 10)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row) => (
                <tr key={row}>
                  <td style={{ fontWeight: 500, position: "sticky", left: 0, background: "#ffffff" }}>
                    {row}
                  </td>
                  {table.columns.map((col) => (
                    <td key={`${row}-${col}`}>{formatCell(table.data[col]?.[row])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function CompanyView() {
  const [symbol, setSymbol] = useState("AAPL");
  const [freq, setFreq] = useState<"yearly" | "quarterly">("yearly");
  const [infoFilter, setInfoFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState<RawCompanyResponse | null>(null);

  const handleFetch = async () => {
    const clean = symbol.trim().toUpperCase();
    if (!clean) return;
    setLoading(true);
    setError("");
    try {
      const res = await apiFetch<RawCompanyResponse>(
        `/api/company-raw/${encodeURIComponent(clean)}?freq=${freq}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load raw company data");
    } finally {
      setLoading(false);
    }
  };

  const infoEntries = data
    ? Object.entries(data.info).filter(([k, v]) =>
        `${k} ${formatCell(v)}`.toLowerCase().includes(infoFilter.toLowerCase())
      )
    : [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
      <div
        style={{
          border: "1px solid #e5e7eb",
          borderRadius: 8,
          padding: "1.25rem",
          background: "#ffffff",
          display: "flex",
          gap: "0.6rem",
          alignItems: "center",
          flexWrap: "wrap",
        }}
      >
        <input
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleFetch()}
          placeholder="Enter any symbol (e.g. AAPL, JPM, TSLA)"
          style={{ width: 260 }}
        />
        <select
          value={freq}
          onChange={(e) => setFreq(e.target.value as "yearly" | "quarterly")}
        >
          <option value="yearly">Yearly</option>
          <option value="quarterly">Quarterly</option>
        </select>
        <button
          onClick={handleFetch}
          disabled={loading}
          style={{ background: "#111827", color: "#ffffff", borderColor: "#111827" }}
        >
          {loading ? "Loading..." : "Fetch Raw yfinance Data"}
        </button>
      </div>

      {error && (
        <div style={{ padding: "0.75rem 1rem", background: "#fef2f2", border: "1px solid #fca5a5", color: "#991b1b", borderRadius: 6 }}>
          {error}
        </div>
      )}

      {data && (
        <>
          <div style={{ border: "1px solid #e5e7eb", borderRadius: 8, padding: "1rem", background: "#ffffff" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem", gap: "0.75rem", flexWrap: "wrap" }}>
              <h3 style={{ margin: 0, fontSize: "1.05rem" }}>
                {data.symbol} — Raw Yahoo Finance Info ({Object.keys(data.info).length} fields)
              </h3>
              <input
                value={infoFilter}
                onChange={(e) => setInfoFilter(e.target.value)}
                placeholder="Filter info fields..."
                style={{ width: 240 }}
              />
            </div>
            <div style={{ maxHeight: 420, overflowY: "auto" }}>
              <table>
                <thead>
                  <tr>
                    <th style={{ width: "30%" }}>Field</th>
                    <th>Value</th>
                  </tr>
                </thead>
                <tbody>
                  {infoEntries.map(([k, v]) => (
                    <tr key={k}>
                      <td style={{ fontWeight: 600 }}>{k}</td>
                      <td style={{ wordBreak: "break-word" }}>{formatCell(v)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <StatementSection title="Balance Sheet" table={data.balance_sheet} />
          <StatementSection title="Income Statement" table={data.income_stmt} />
          <StatementSection title="Cash Flow" table={data.cashflow} />
        </>
      )}
    </div>
  );
}
