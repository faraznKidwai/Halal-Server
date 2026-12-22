import { useEffect, useState } from "react";
import { FormulaConfig, apiFetch } from "../api";

const ARRAY_FIELDS: Array<{ key: keyof FormulaConfig; label: string }> = [
  { key: "IMPURE_INCOME_KEYS", label: "IMPURE_INCOME_KEYS (Single Source of Truth)" },
  { key: "TOTAL_ASSETS_KEYS", label: "TOTAL_ASSETS_KEYS" },
  { key: "CURRENT_ASSETS_KEYS", label: "CURRENT_ASSETS_KEYS" },
  { key: "CURRENT_LIABILITIES_KEYS", label: "CURRENT_LIABILITIES_KEYS" },
  { key: "TOTAL_DEBT_KEYS", label: "TOTAL_DEBT_KEYS" },
  { key: "LONG_TERM_DEBT_KEYS", label: "LONG_TERM_DEBT_KEYS" },
  { key: "CURRENT_DEBT_KEYS", label: "CURRENT_DEBT_KEYS" },
  { key: "CAPITAL_LEASE_KEYS", label: "CAPITAL_LEASE_KEYS" },
  { key: "CASH_SHORT_TERM_INV_KEYS", label: "CASH_SHORT_TERM_INV_KEYS" },
  { key: "CASH_EQUIV_KEYS", label: "CASH_EQUIV_KEYS" },
  { key: "SHORT_TERM_INV_KEYS", label: "SHORT_TERM_INV_KEYS" },
  { key: "LONG_TERM_INV_KEYS", label: "LONG_TERM_INV_KEYS" },
  { key: "INVENTORY_KEYS", label: "INVENTORY_KEYS" },
  { key: "NET_PPE_KEYS", label: "NET_PPE_KEYS" },
  { key: "MINERAL_ASSET_KEYS", label: "MINERAL_ASSET_KEYS" },
  { key: "REVENUE_KEYS", label: "REVENUE_KEYS" },
  { key: "NET_INCOME_KEYS", label: "NET_INCOME_KEYS" },
  { key: "EXTRA_HARAM_SECTORS", label: "EXTRA_HARAM_SECTORS" },
  { key: "EXTRA_HALAL_SECTORS", label: "EXTRA_HALAL_SECTORS" },
  { key: "EXTRA_HARAM_INDUSTRIES", label: "EXTRA_HARAM_INDUSTRIES" },
  { key: "EXTRA_HALAL_INDUSTRIES", label: "EXTRA_HALAL_INDUSTRIES" },
];

export default function FormulaEditorView() {
  const [config, setConfig] = useState<FormulaConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const data = await apiFetch<FormulaConfig>("/api/config/formulas");
        setConfig(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load formula config");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <p>Loading formula configuration...</p>;
  if (!config) return <p style={{ color: "#991b1b" }}>{error || "Unable to load config."}</p>;

  const updatePct = (
    field:
      | "MAX_DEBT_TO_ASSETS"
      | "MAX_CASH_TO_ASSETS"
      | "MAX_INVESTMENT_TO_ASSETS"
      | "MAX_IMPURE_INCOME_TO_REVENUE"
      | "MIN_NON_LIQUID_TO_ASSETS",
    pctString: string
  ) => {
    const num = Number(pctString);
    if (Number.isNaN(num)) return;
    setConfig({ ...config, [field]: Math.max(0, Math.min(1, num / 100)) });
  };

  const updateArrayField = (field: keyof FormulaConfig, rawText: string) => {
    const items = rawText
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    setConfig({ ...config, [field]: items });
  };

  const handleSave = async () => {
    setSaving(true);
    setMessage("");
    setError("");
    try {
      const res = await apiFetch<{ status: string; config: FormulaConfig }>("/api/config/formulas", {
        method: "PUT",
        body: JSON.stringify(config),
      });
      setConfig(res.config);
      setMessage("Saved formula configuration and invalidated stale snapshot cache.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save configuration");
    } finally {
      setSaving(false);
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
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "0.75rem",
        }}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: "1.15rem" }}>Formula & Threshold Editor</h2>
          <p style={{ margin: "0.2rem 0 0", color: "#4b5563", fontSize: "0.88rem" }}>
            Percentages are edited as % and stored as decimals in backend/screening_config.json.
          </p>
        </div>
        <button
          onClick={handleSave}
          disabled={saving}
          style={{ background: "#111827", color: "#ffffff", borderColor: "#111827" }}
        >
          {saving ? "Saving..." : "Save Configuration"}
        </button>
      </div>

      {message && (
        <div style={{ padding: "0.75rem 1rem", background: "#ecfdf5", border: "1px solid #6ee7b7", color: "#065f46", borderRadius: 6 }}>
          {message}
        </div>
      )}
      {error && (
        <div style={{ padding: "0.75rem 1rem", background: "#fef2f2", border: "1px solid #fca5a5", color: "#991b1b", borderRadius: 6 }}>
          {error}
        </div>
      )}

      {/* Thresholds & Policies */}
      <div
        style={{
          border: "1px solid #e5e7eb",
          borderRadius: 8,
          padding: "1.25rem",
          background: "#ffffff",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
          gap: "1rem",
        }}
      >
        <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.88rem" }}>
          Max Debt / Total Assets (%)
          <input
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={Number((config.MAX_DEBT_TO_ASSETS * 100).toFixed(2))}
            onChange={(e) => updatePct("MAX_DEBT_TO_ASSETS", e.target.value)}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.88rem" }}>
          Max Cash & ST Inv / Assets (%)
          <input
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={Number((config.MAX_CASH_TO_ASSETS * 100).toFixed(2))}
            onChange={(e) => updatePct("MAX_CASH_TO_ASSETS", e.target.value)}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.88rem" }}>
          Max Investments / Assets (%)
          <input
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={Number((config.MAX_INVESTMENT_TO_ASSETS * 100).toFixed(2))}
            onChange={(e) => updatePct("MAX_INVESTMENT_TO_ASSETS", e.target.value)}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.88rem" }}>
          Max Impure Income / Revenue (%)
          <input
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={Number((config.MAX_IMPURE_INCOME_TO_REVENUE * 100).toFixed(2))}
            onChange={(e) => updatePct("MAX_IMPURE_INCOME_TO_REVENUE", e.target.value)}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.88rem" }}>
          Min Non-Liquid / Assets (%)
          <input
            type="number"
            step="0.1"
            min="0"
            max="100"
            value={Number((config.MIN_NON_LIQUID_TO_ASSETS * 100).toFixed(2))}
            onChange={(e) => updatePct("MIN_NON_LIQUID_TO_ASSETS", e.target.value)}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: "0.88rem" }}>
          Blank Industries Policy
          <select
            value={config.blank_industries_policy}
            onChange={(e) =>
              setConfig({
                ...config,
                blank_industries_policy: e.target.value as "stage3_review" | "haram" | "halal",
              })
            }
          >
            <option value="stage3_review">Stage 3 Human Review</option>
            <option value="haram">Auto Haram</option>
            <option value="halal">Auto Halal</option>
          </select>
        </label>

        <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.9rem", paddingTop: "1rem" }}>
          <input
            type="checkbox"
            checked={config.impure_income_pending}
            onChange={(e) => setConfig({ ...config, impure_income_pending: e.target.checked })}
          />
          Impure Income Formula Pending Confirmation
        </label>
      </div>

      {/* Key Arrays */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
          gap: "1rem",
        }}
      >
        {ARRAY_FIELDS.map(({ key, label }) => {
          const arr = (config[key] as string[]) || [];
          return (
            <div
              key={String(key)}
              style={{
                border: "1px solid #e5e7eb",
                borderRadius: 8,
                padding: "1rem",
                background: "#ffffff",
                display: "flex",
                flexDirection: "column",
                gap: "0.4rem",
              }}
            >
              <strong style={{ fontSize: "0.86rem" }}>{label}</strong>
              <span style={{ fontSize: "0.78rem", color: "#6b7280" }}>One line item key per line</span>
              <textarea
                rows={4}
                value={arr.join("\n")}
                onChange={(e) => updateArrayField(key, e.target.value)}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}
