import { useState } from "react";
import {
  BatchScreenResponse,
  ScreenResponse,
  StoredRecord,
  apiFetch,
} from "../api";
import { exportDatabaseToXlsx } from "../exportExcel";
import RatiosPanel from "./RatiosPanel";

interface ScreeningViewProps {
  allRecords: StoredRecord[];
  onScreeningComplete: () => Promise<void>;
  onOpenStage3Table: () => void;
}

export default function ScreeningView({
  allRecords,
  onScreeningComplete,
  onOpenStage3Table,
}: ScreeningViewProps) {
  const [tickerInput, setTickerInput] = useState("AAPL");
  const [freq, setFreq] = useState<"yearly" | "quarterly">("yearly");
  const [nonCompliantInv, setNonCompliantInv] = useState("0");
  const [haramSectorInv, setHaramSectorInv] = useState("0");
  const [nonCompliantInc, setNonCompliantInc] = useState("0");
  const [haramSectorInc, setHaramSectorInc] = useState("0");
  const [showAddOns, setShowAddOns] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [singleResult, setSingleResult] = useState<ScreenResponse | null>(null);
  const [batchResult, setBatchResult] = useState<BatchScreenResponse | null>(null);

  const handleRunScreening = async () => {
    const tokens = tickerInput
      .split(/[\s,;]+/)
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean);

    if (tokens.length === 0) return;

    setLoading(true);
    setError("");
    setSingleResult(null);
    setBatchResult(null);

    const nci = Number(nonCompliantInv) || 0;
    const hsi = Number(haramSectorInv) || 0;
    const ncinc = Number(nonCompliantInc) || 0;
    const hsinc = Number(haramSectorInc) || 0;

    try {
      if (tokens.length === 1) {
        const qs = new URLSearchParams({
          freq,
          non_compliant_investments: String(nci),
          haram_sector_investments: String(hsi),
          non_compliant_income: String(ncinc),
          haram_sector_income: String(hsinc),
        });
        const res = await apiFetch<ScreenResponse>(
          `/api/screen/${encodeURIComponent(tokens[0])}?${qs.toString()}`,
          { method: "POST" }
        );
        setSingleResult(res);
      } else {
        const res = await apiFetch<BatchScreenResponse>("/api/screen/batch", {
          method: "POST",
          body: JSON.stringify({
            symbols: tokens,
            freq,
            non_compliant_investments: nci,
            haram_sector_investments: hsi,
            non_compliant_income: ncinc,
            haram_sector_income: hsinc,
          }),
        });
        setBatchResult(res);
      }
      await onScreeningComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Screening failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
      <div
        style={{
          border: "1px solid #e5e7eb",
          borderRadius: 8,
          padding: "1.25rem",
          background: "#ffffff",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: "0.9rem",
            flexWrap: "wrap",
            gap: "0.75rem",
          }}
        >
          <div>
            <h2 style={{ margin: 0, fontSize: "1.15rem" }}>Run Equity Screening</h2>
            <p style={{ margin: "0.2rem 0 0", color: "#4b5563", fontSize: "0.88rem" }}>
              Enter a single US ticker (e.g. AAPL) or multiple tickers separated by commas or spaces.
            </p>
          </div>
          <button
            onClick={() => exportDatabaseToXlsx(allRecords)}
            style={{ background: "#1d4ed8", color: "#ffffff", borderColor: "#1d4ed8" }}
          >
            Export .xlsx ({allRecords.length})
          </button>
        </div>

        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap", alignItems: "flex-start" }}>
          <textarea
            rows={2}
            value={tickerInput}
            onChange={(e) => setTickerInput(e.target.value)}
            placeholder="AAPL or AAPL, MSFT, JPM, KO"
            style={{ flex: 1, minWidth: 260 }}
          />
          <select
            value={freq}
            onChange={(e) => setFreq(e.target.value as "yearly" | "quarterly")}
          >
            <option value="yearly">Yearly</option>
            <option value="quarterly">Quarterly</option>
          </select>
          <button
            onClick={handleRunScreening}
            disabled={loading}
            style={{ background: "#111827", color: "#ffffff", borderColor: "#111827" }}
          >
            {loading ? "Screening..." : "Run Screening"}
          </button>
          <button onClick={() => setShowAddOns((v) => !v)}>
            {showAddOns ? "Hide Manual Add-Ons" : "Manual Add-Ons"}
          </button>
        </div>

        {showAddOns && (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
              gap: "0.75rem",
              marginTop: "0.9rem",
              paddingTop: "0.9rem",
              borderTop: "1px solid #e5e7eb",
            }}
          >
            <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.85rem" }}>
              Non-Compliant Investments ($)
              <input
                type="number"
                min="0"
                value={nonCompliantInv}
                onChange={(e) => setNonCompliantInv(e.target.value)}
              />
            </label>
            <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.85rem" }}>
              Haram Sector Investments ($)
              <input
                type="number"
                min="0"
                value={haramSectorInv}
                onChange={(e) => setHaramSectorInv(e.target.value)}
              />
            </label>
            <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.85rem" }}>
              Non-Compliant Income ($)
              <input
                type="number"
                min="0"
                value={nonCompliantInc}
                onChange={(e) => setNonCompliantInc(e.target.value)}
              />
            </label>
            <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.85rem" }}>
              Haram Sector Income ($)
              <input
                type="number"
                min="0"
                value={haramSectorInc}
                onChange={(e) => setHaramSectorInc(e.target.value)}
              />
            </label>
          </div>
        )}
      </div>

      {error && (
        <div
          style={{
            padding: "0.8rem 1rem",
            background: "#fef2f2",
            border: "1px solid #fca5a5",
            color: "#991b1b",
            borderRadius: 6,
          }}
        >
          {error}
        </div>
      )}

      {singleResult && (
        <div
          style={{
            border: "1px solid #e5e7eb",
            borderRadius: 8,
            padding: "1.25rem",
            background: "#ffffff",
            display: "flex",
            flexDirection: "column",
            gap: "1rem",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
            <div>
              <h3 style={{ margin: 0 }}>
                {singleResult.symbol} — {singleResult.company_name || singleResult.symbol}
              </h3>
              <div style={{ color: "#4b5563", fontSize: "0.88rem" }}>
                Sector: {singleResult.sector || "N/A"} | Industry: {singleResult.industry || "N/A"}
              </div>
            </div>
            <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
              <span
                style={{
                  padding: "0.25rem 0.65rem",
                  borderRadius: 999,
                  fontWeight: 600,
                  fontSize: "0.82rem",
                  background: singleResult.status === "haram" ? "#fee2e2" : "#fef3c7",
                  color: singleResult.status === "haram" ? "#991b1b" : "#92400e",
                }}
              >
                {singleResult.status === "haram"
                  ? `Stage ${singleResult.stage_reached} Failed (Haram)`
                  : "Stage 3: Pending Human Review"}
              </span>
              <button onClick={onOpenStage3Table}>Review in Stage 3 Table</button>
            </div>
          </div>

          {singleResult.stage1_note && (
            <div style={{ fontSize: "0.9rem", color: "#374151" }}>
              <strong>Stage 1 Note:</strong> {singleResult.stage1_note}
            </div>
          )}
          {singleResult.stored?.reason && (
            <div style={{ fontSize: "0.9rem", color: "#991b1b" }}>
              <strong>Failure Reason:</strong> {singleResult.stored.reason}
            </div>
          )}

          <RatiosPanel metrics={singleResult.stage2_metrics || singleResult.stored?.metrics} />
        </div>
      )}

      {batchResult && (
        <div
          style={{
            border: "1px solid #e5e7eb",
            borderRadius: 8,
            padding: "1.25rem",
            background: "#ffffff",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
            <h3 style={{ margin: 0 }}>Batch Screening Results ({batchResult.screened_count} screened)</h3>
            <button onClick={onOpenStage3Table}>Open Stage 3 Table</button>
          </div>
          <table>
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Company</th>
                <th>Stage</th>
                <th>Outcome</th>
                <th>Notes</th>
              </tr>
            </thead>
            <tbody>
              {batchResult.results.map((r) => (
                <tr key={r.symbol}>
                  <td style={{ fontWeight: 600 }}>{r.symbol}</td>
                  <td>{r.company_name || r.symbol}</td>
                  <td>Stage {r.stage_reached}</td>
                  <td>
                    <span
                      style={{
                        padding: "0.15rem 0.5rem",
                        borderRadius: 999,
                        fontSize: "0.78rem",
                        fontWeight: 600,
                        background: r.status === "haram" ? "#fee2e2" : "#fef3c7",
                        color: r.status === "haram" ? "#991b1b" : "#92400e",
                      }}
                    >
                      {r.status === "haram" ? "HARAM" : "PENDING REVIEW"}
                    </span>
                  </td>
                  <td style={{ fontSize: "0.86rem", color: "#374151" }}>
                    {r.stored?.reason || r.stage1_note || "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {batchResult.errors.length > 0 && (
            <div style={{ marginTop: "0.75rem", color: "#991b1b", fontSize: "0.86rem" }}>
              <strong>Errors:</strong>{" "}
              {batchResult.errors.map((e) => `${e.symbol}: ${e.error}`).join(" | ")}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
