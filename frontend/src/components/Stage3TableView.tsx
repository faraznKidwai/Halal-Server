import { useState } from "react";
import { StoredRecord, apiFetch } from "../api";
import { exportDatabaseToXlsx } from "../exportExcel";
import RatiosPanel from "./RatiosPanel";

interface Stage3TableViewProps {
  records: StoredRecord[];
  counts: { halal: number; haram: number; pending: number; total: number };
  onRefresh: () => Promise<void>;
}

export default function Stage3TableView({
  records,
  counts,
  onRefresh,
}: Stage3TableViewProps) {
  const [filterText, setFilterText] = useState("");
  const [decisionFilter, setDecisionFilter] = useState<"all" | "pending" | "halal" | "haram">("all");
  const [drawerRecord, setDrawerRecord] = useState<StoredRecord | null>(null);

  // Decision modal state
  const [modalTarget, setModalTarget] = useState<{
    record: StoredRecord;
    decision: "halal" | "haram";
  } | null>(null);
  const [commentInput, setCommentInput] = useState("");
  const [reviewerName, setReviewerName] = useState("admin");
  const [saving, setSaving] = useState(false);
  const [syncMessage, setSyncMessage] = useState("");
  const [error, setError] = useState("");

  const filtered = records.filter((r) => {
    if (decisionFilter !== "all" && r.decision !== decisionFilter) return false;
    const hay = `${r.symbol} ${r.company_name || ""} ${r.sector || ""} ${r.industry || ""}`.toLowerCase();
    return hay.includes(filterText.toLowerCase());
  });

  const openDecisionModal = (record: StoredRecord, decision: "halal" | "haram") => {
    setError("");
    const failedStage1Or2 = record.stage === 1 || record.stage === 2;
    const failureText =
      record.failures && record.failures.length > 0
        ? record.failures.join("; ")
        : record.reason || "";

    // Pre-populate failure reason automatically if company failed Stage 1 or Stage 2 and Haram is clicked
    if (decision === "haram" && failedStage1Or2 && failureText) {
      setCommentInput(failureText);
    } else {
      // Require admin to enter a reason/comment when Halal is clicked or passing company is marked Haram
      setCommentInput("");
    }
    setModalTarget({ record, decision });
  };

  const handleSaveDecision = async () => {
    if (!modalTarget || !commentInput.trim()) return;
    setSaving(true);
    setError("");

    const { record, decision } = modalTarget;
    const isManualOverride = (record.stage === 1 || record.stage === 2) && decision === "halal";

    try {
      await apiFetch("/api/stage3/review", {
        method: "POST",
        body: JSON.stringify({
          symbol: record.symbol,
          classification: decision,
          reason: commentInput.trim(),
          comment: commentInput.trim(),
          manual_override: isManualOverride,
          reviewed_by: reviewerName.trim() || "admin",
          company_name: record.company_name || record.symbol,
          sector: record.sector ?? null,
          industry: record.industry ?? null,
        }),
      });
      setModalTarget(null);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save decision");
    } finally {
      setSaving(false);
    }
  };

  const handleSyncToD1 = async () => {
    setSyncMessage("");
    setError("");
    try {
      const res = await apiFetch<{ status: string; synced?: number }>("/api/sync", {
        method: "POST",
      });
      setSyncMessage(`Synced ${res.synced ?? 0} finalized records to Cloudflare D1.`);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "D1 sync failed");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
      <div
        style={{
          border: "1px solid #e5e7eb",
          borderRadius: 8,
          padding: "1rem 1.25rem",
          background: "#ffffff",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "0.75rem",
        }}
      >
        <div style={{ display: "flex", gap: "0.6rem", alignItems: "center", flexWrap: "wrap" }}>
          <input
            value={filterText}
            onChange={(e) => setFilterText(e.target.value)}
            placeholder="Filter by symbol, company, sector..."
            style={{ width: 250 }}
          />
          <select
            value={decisionFilter}
            onChange={(e) =>
              setDecisionFilter(e.target.value as "all" | "pending" | "halal" | "haram")
            }
          >
            <option value="all">All ({counts.total})</option>
            <option value="pending">Pending ({counts.pending})</option>
            <option value="halal">Halal ({counts.halal})</option>
            <option value="haram">Haram ({counts.haram})</option>
          </select>
        </div>

        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button onClick={() => exportDatabaseToXlsx(records)}>
            Export .xlsx
          </button>
          <button
            onClick={handleSyncToD1}
            style={{ background: "#111827", color: "#ffffff", borderColor: "#111827" }}
          >
            Sync to D1
          </button>
        </div>
      </div>

      {syncMessage && (
        <div style={{ padding: "0.75rem 1rem", background: "#ecfdf5", border: "1px solid #6ee7b7", color: "#065f46", borderRadius: 6 }}>
          {syncMessage}
        </div>
      )}
      {error && (
        <div style={{ padding: "0.75rem 1rem", background: "#fef2f2", border: "1px solid #fca5a5", color: "#991b1b", borderRadius: 6 }}>
          {error}
        </div>
      )}

      <div style={{ border: "1px solid #e5e7eb", borderRadius: 8, overflowX: "auto", background: "#ffffff" }}>
        <table>
          <thead>
            <tr>
              <th>Symbol</th>
              <th>Company</th>
              <th>Sector / Industry</th>
              <th>Stage</th>
              <th>Current Status</th>
              <th>Comment / Reason</th>
              <th>Details</th>
              <th>Decision</th>
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={8} style={{ color: "#6b7280", padding: "1.25rem", textAlign: "center" }}>
                  No screened companies match your filter.
                </td>
              </tr>
            ) : (
              filtered.map((r) => {
                const badgeStyle =
                  r.decision === "halal"
                    ? { bg: "#dcfce7", color: "#166534", label: "HALAL" }
                    : r.decision === "haram"
                    ? { bg: "#fee2e2", color: "#991b1b", label: "HARAM" }
                    : { bg: "#fef3c7", color: "#92400e", label: "PENDING" };

                return (
                  <tr key={r.symbol}>
                    <td style={{ fontWeight: 700 }}>{r.symbol}</td>
                    <td>{r.company_name || r.symbol}</td>
                    <td style={{ fontSize: "0.85rem", color: "#374151" }}>
                      {r.sector || "-"} / {r.industry || "-"}
                    </td>
                    <td>{r.stage ?? "-"}</td>
                    <td>
                      <span
                        style={{
                          display: "inline-block",
                          padding: "0.15rem 0.5rem",
                          borderRadius: 999,
                          fontSize: "0.76rem",
                          fontWeight: 700,
                          background: badgeStyle.bg,
                          color: badgeStyle.color,
                        }}
                      >
                        {badgeStyle.label}
                      </span>
                      {r.manual_override && (
                        <div style={{ fontSize: "0.74rem", color: "#b45309", marginTop: 2 }}>
                          Manual Override
                        </div>
                      )}
                    </td>
                    <td style={{ fontSize: "0.85rem", maxWidth: 260 }}>
                      {r.comment || r.reason || <span style={{ color: "#9ca3af" }}>Awaiting comment</span>}
                    </td>
                    <td>
                      <button onClick={() => setDrawerRecord(r)}>Details</button>
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: "0.4rem" }}>
                        <button
                          onClick={() => openDecisionModal(r, "halal")}
                          style={{
                            background: "#166534",
                            color: "#ffffff",
                            borderColor: "#166534",
                            padding: "0.35rem 0.65rem",
                            fontSize: "0.82rem",
                          }}
                        >
                          Halal
                        </button>
                        <button
                          onClick={() => openDecisionModal(r, "haram")}
                          style={{
                            background: "#991b1b",
                            color: "#ffffff",
                            borderColor: "#991b1b",
                            padding: "0.35rem 0.65rem",
                            fontSize: "0.82rem",
                          }}
                        >
                          Haram
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Right-Side Details Drawer */}
      {drawerRecord && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0, 0, 0, 0.35)",
            display: "flex",
            justifyContent: "flex-end",
            zIndex: 40,
          }}
          onClick={() => setDrawerRecord(null)}
        >
          <div
            style={{
              width: "min(620px, 95vw)",
              height: "100%",
              background: "#ffffff",
              padding: "1.5rem",
              overflowY: "auto",
              boxShadow: "-4px 0 24px rgba(0,0,0,0.15)",
              display: "flex",
              flexDirection: "column",
              gap: "1rem",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <h3 style={{ margin: 0 }}>
                  {drawerRecord.symbol} — {drawerRecord.company_name || drawerRecord.symbol}
                </h3>
                <div style={{ color: "#4b5563", fontSize: "0.88rem" }}>
                  {drawerRecord.sector || "N/A"} / {drawerRecord.industry || "N/A"}
                </div>
              </div>
              <button onClick={() => setDrawerRecord(null)}>Close</button>
            </div>

            {drawerRecord.website && (
              <a
                href={drawerRecord.website}
                target="_blank"
                rel="noreferrer"
                style={{ color: "#1d4ed8", fontSize: "0.9rem" }}
              >
                {drawerRecord.website}
              </a>
            )}

            <div>
              <h4 style={{ margin: "0 0 0.35rem" }}>Business Summary</h4>
              <p style={{ margin: 0, fontSize: "0.9rem", lineHeight: 1.55, color: "#1f2937" }}>
                {drawerRecord.long_business_summary || "No longBusinessSummary stored for this record."}
              </p>
            </div>

            <div>
              <h4 style={{ margin: "0 0 0.35rem" }}>Keyword Hits & Stage Notes</h4>
              <p style={{ margin: "0 0 0.35rem", fontSize: "0.88rem" }}>
                <strong>Stage Note:</strong> {drawerRecord.stage1_note || drawerRecord.reason || "N/A"}
              </p>
              <p style={{ margin: 0, fontSize: "0.88rem" }}>
                <strong>Keyword Hits:</strong>{" "}
                {drawerRecord.keyword_hits && drawerRecord.keyword_hits.length > 0
                  ? drawerRecord.keyword_hits.join(", ")
                  : "None"}
              </p>
            </div>

            <div>
              <h4 style={{ margin: "0 0 0.5rem" }}>Financial Ratios & Data Gaps</h4>
              <RatiosPanel metrics={drawerRecord.metrics} />
            </div>
          </div>
        </div>
      )}

      {/* Decision Modal */}
      {modalTarget && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.45)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 50,
          }}
        >
          <div
            style={{
              background: "#ffffff",
              borderRadius: 10,
              padding: "1.5rem",
              width: "min(500px, 92vw)",
              display: "flex",
              flexDirection: "column",
              gap: "0.85rem",
            }}
          >
            <h3 style={{ margin: 0 }}>
              Mark {modalTarget.record.symbol} as{" "}
              <span style={{ color: modalTarget.decision === "halal" ? "#166534" : "#991b1b" }}>
                {modalTarget.decision.toUpperCase()}
              </span>
            </h3>

            {(modalTarget.record.stage === 1 || modalTarget.record.stage === 2) &&
              modalTarget.decision === "halal" && (
                <div
                  style={{
                    background: "#fef2f2",
                    border: "1px solid #fca5a5",
                    color: "#991b1b",
                    padding: "0.6rem 0.8rem",
                    borderRadius: 6,
                    fontSize: "0.86rem",
                  }}
                >
                  Manual Override: This company failed Stage {modalTarget.record.stage}. A written
                  justification is required.
                </div>
              )}

            <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.86rem" }}>
              Reviewer
              <input
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                placeholder="admin"
              />
            </label>

            <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.86rem" }}>
              Comment / Reason (Required)
              <textarea
                rows={4}
                value={commentInput}
                onChange={(e) => setCommentInput(e.target.value)}
                placeholder="Enter mandatory Shariah review comment/reason..."
              />
            </label>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem" }}>
              <button onClick={() => setModalTarget(null)}>Cancel</button>
              <button
                onClick={handleSaveDecision}
                disabled={saving || !commentInput.trim()}
                style={{
                  background: modalTarget.decision === "halal" ? "#166534" : "#991b1b",
                  color: "#ffffff",
                  borderColor: "transparent",
                }}
              >
                {saving ? "Saving..." : `Confirm ${modalTarget.decision.toUpperCase()}`}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
