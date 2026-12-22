import { Stage2Metrics, fmtCurrency, fmtPct } from "../api";

interface RatiosPanelProps {
  metrics?: Stage2Metrics | null;
}

export default function RatiosPanel({ metrics }: RatiosPanelProps) {
  if (!metrics) {
    return <p style={{ color: "#4b5563", margin: 0 }}>No Stage 2 financial ratio metrics available.</p>;
  }

  const rows = [
    {
      label: "Debt / Total Assets",
      value: fmtPct(metrics.debt_to_total_assets),
      rule: "< 33%",
      pass: metrics.debt_to_total_assets !== null && metrics.debt_to_total_assets < 0.33,
    },
    {
      label: "Cash & ST Investments / Total Assets",
      value: fmtPct(metrics.cash_and_st_investments_to_total_assets),
      rule: "< 30%",
      pass:
        metrics.cash_and_st_investments_to_total_assets === null ||
        metrics.cash_and_st_investments_to_total_assets < 0.3,
    },
    {
      label: "Investments / Total Assets",
      value: fmtPct(metrics.investments_to_total_assets),
      rule: "< 33%",
      pass: metrics.investments_to_total_assets === null || metrics.investments_to_total_assets < 0.33,
    },
    {
      label: "Impure Income / Total Revenue",
      value: fmtPct(metrics.impure_income_to_total_revenue),
      rule: "< 5%",
      pass:
        metrics.impure_income_to_total_revenue === null ||
        metrics.impure_income_to_total_revenue < 0.05,
    },
    {
      label: "Non-Liquid Assets / Total Assets",
      value: fmtPct(metrics.non_liquid_assets_to_total_assets),
      rule: ">= 20%",
      pass:
        metrics.non_liquid_assets_to_total_assets !== null &&
        metrics.non_liquid_assets_to_total_assets >= 0.2,
    },
    {
      label: "Net Liquid Assets vs Market Cap",
      value: `${fmtCurrency(metrics.net_liquid_assets)} / ${fmtCurrency(metrics.market_cap)}`,
      rule: "Net Liquid < Market Cap",
      pass:
        metrics.net_liquid_assets !== null &&
        metrics.market_cap !== null &&
        metrics.net_liquid_assets < metrics.market_cap,
    },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
      <table style={{ border: "1px solid #e5e7eb" }}>
        <thead>
          <tr>
            <th>Ratio</th>
            <th>Value</th>
            <th>Threshold</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label}>
              <td style={{ fontWeight: 500 }}>{r.label}</td>
              <td>{r.value}</td>
              <td style={{ color: "#4b5563" }}>{r.rule}</td>
              <td>
                <span
                  style={{
                    display: "inline-block",
                    padding: "0.15rem 0.5rem",
                    borderRadius: 999,
                    fontSize: "0.78rem",
                    fontWeight: 600,
                    background: r.pass ? "#dcfce7" : "#fee2e2",
                    color: r.pass ? "#166534" : "#991b1b",
                  }}
                >
                  {r.pass ? "PASS" : "FAIL / GAP"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <div>
        <h4 style={{ margin: "0 0 0.4rem", fontSize: "0.95rem" }}>
          Impure Income Breakdown ({metrics.impure_income_source}) — Total:{" "}
          {fmtCurrency(metrics.impure_income_total)}
        </h4>
        {metrics.impure_income_items && metrics.impure_income_items.length > 0 ? (
          <table style={{ border: "1px solid #e5e7eb" }}>
            <thead>
              <tr>
                <th>Key</th>
                <th>Matched Label</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              {metrics.impure_income_items.map((item, idx) => (
                <tr key={`${item.key}-${idx}`}>
                  <td>{item.key}</td>
                  <td>{item.label}</td>
                  <td>{fmtCurrency(item.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p style={{ margin: 0, color: "#4b5563", fontSize: "0.88rem" }}>
            No matching impure income line items found (assumed $0).
          </p>
        )}
      </div>

      {metrics.data_gaps && metrics.data_gaps.length > 0 && (
        <div
          style={{
            background: "#fffbeb",
            border: "1px solid #fde68a",
            borderRadius: 6,
            padding: "0.65rem 0.85rem",
          }}
        >
          <strong style={{ fontSize: "0.88rem", color: "#92400e" }}>Data Gaps / Notes:</strong>
          <ul style={{ margin: "0.35rem 0 0", paddingLeft: "1.2rem", color: "#78350f", fontSize: "0.86rem" }}>
            {metrics.data_gaps.map((gap, i) => (
              <li key={i}>{gap}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
