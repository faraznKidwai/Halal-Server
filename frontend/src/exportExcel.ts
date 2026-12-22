import * as XLSX from "xlsx";
import { StoredRecord, fmtCurrency, fmtPct } from "./api";

function toExportRow(r: StoredRecord) {
  const m = r.metrics;
  const impureBreakdown =
    m?.impure_income_items && m.impure_income_items.length > 0
      ? m.impure_income_items.map((i) => `${i.label}: ${fmtCurrency(i.value)}`).join("; ")
      : "None ($0)";

  return {
    Symbol: r.symbol,
    Company: r.company_name || r.symbol,
    Sector: r.sector || "",
    Industry: r.industry || "",
    Stage: r.stage ?? "",
    Decision: r.decision.toUpperCase(),
    "Manual Override": r.manual_override ? "Yes" : "No",
    "Reviewed By": r.reviewed_by || "",
    "Comment / Reason": r.comment || r.reason || "",
    "Debt / Assets": fmtPct(m?.debt_to_total_assets),
    "Cash & ST Inv / Assets": fmtPct(m?.cash_and_st_investments_to_total_assets),
    "Investments / Assets": fmtPct(m?.investments_to_total_assets),
    "Impure Income / Revenue": fmtPct(m?.impure_income_to_total_revenue),
    "Non-Liquid / Assets": fmtPct(m?.non_liquid_assets_to_total_assets),
    "Net Liquid Assets": fmtCurrency(m?.net_liquid_assets),
    "Market Cap": fmtCurrency(m?.market_cap),
    "Impure Income Total": fmtCurrency(m?.impure_income_total),
    "Impure Income Source": m?.impure_income_source || "",
    "Impure Income Breakdown": impureBreakdown,
    "Data Gaps": m?.data_gaps?.join("; ") || "",
    "Updated At": r.updated_at || "",
  };
}

export function exportDatabaseToXlsx(records: StoredRecord[]): void {
  const allRows = records.map(toExportRow);
  const halalRows = records.filter((r) => r.decision === "halal").map(toExportRow);
  const haramRows = records.filter((r) => r.decision === "haram").map(toExportRow);

  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(
    wb,
    XLSX.utils.json_to_sheet(allRows.length ? allRows : [{ Info: "No screened records" }]),
    "All Screened"
  );
  XLSX.utils.book_append_sheet(
    wb,
    XLSX.utils.json_to_sheet(halalRows.length ? halalRows : [{ Info: "No Halal records" }]),
    "Halal"
  );
  XLSX.utils.book_append_sheet(
    wb,
    XLSX.utils.json_to_sheet(haramRows.length ? haramRows : [{ Info: "No Haram records" }]),
    "Haram"
  );

  XLSX.writeFile(wb, `shariah_screening_${new Date().toISOString().slice(0, 10)}.xlsx`);
}
