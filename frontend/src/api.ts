export interface ImpureIncomeItem {
  key: string;
  label: string;
  value: number;
}

export interface Stage2Metrics {
  debt_to_total_assets: number | null;
  cash_and_st_investments_to_total_assets: number | null;
  impure_income_total: number | null;
  impure_income_items: ImpureIncomeItem[];
  impure_income_source: string;
  impure_income_to_total_revenue: number | null;
  investments_to_total_assets: number | null;
  non_liquid_assets_to_total_assets: number | null;
  non_liquid_assets: number | null;
  net_liquid_assets: number | null;
  net_liquid_to_market_cap: number | null;
  market_cap: number | null;
  data_gaps: string[];
  sources?: Record<string, unknown>;
}

export interface StoredRecord {
  symbol: string;
  company_name?: string | null;
  sector?: string | null;
  industry?: string | null;
  decision: "pending" | "halal" | "haram";
  classification: "pending" | "halal" | "haram";
  stage?: number | null;
  reason: string;
  comment?: string;
  manual_override: boolean;
  reviewed_by?: string | null;
  reviewer_metadata?: Record<string, unknown> | null;
  stage1_note?: string | null;
  keyword_hits?: string[];
  failures?: string[];
  metrics?: Stage2Metrics | null;
  long_business_summary?: string | null;
  website?: string | null;
  synced_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface DbResponse {
  counts: { halal: number; haram: number; pending: number; total: number };
  halal: Record<string, StoredRecord>;
  haram: Record<string, StoredRecord>;
  pending: Record<string, StoredRecord>;
  all: StoredRecord[];
}

export interface ScreenResponse {
  status: "haram" | "pending_human_review";
  stage_reached: number;
  symbol: string;
  company_name?: string;
  sector?: string | null;
  industry?: string | null;
  long_business_summary?: string | null;
  website?: string | null;
  stage1_note?: string;
  keyword_hits?: string[];
  stage2_metrics?: Stage2Metrics;
  stored?: StoredRecord;
}

export interface BatchScreenResponse {
  results: ScreenResponse[];
  errors: Array<{ symbol: string; error: string }>;
  screened_count: number;
}

export interface FormulaConfig {
  MAX_DEBT_TO_ASSETS: number;
  MAX_CASH_TO_ASSETS: number;
  MAX_INVESTMENT_TO_ASSETS: number;
  MAX_IMPURE_INCOME_TO_REVENUE: number;
  MIN_NON_LIQUID_TO_ASSETS: number;
  impure_income_pending: boolean;
  blank_industries_policy: "stage3_review" | "haram" | "halal";
  IMPURE_INCOME_KEYS: string[];
  TOTAL_ASSETS_KEYS: string[];
  CURRENT_ASSETS_KEYS: string[];
  CURRENT_LIABILITIES_KEYS: string[];
  TOTAL_DEBT_KEYS: string[];
  LONG_TERM_DEBT_KEYS: string[];
  CURRENT_DEBT_KEYS: string[];
  CAPITAL_LEASE_KEYS: string[];
  CASH_SHORT_TERM_INV_KEYS: string[];
  CASH_EQUIV_KEYS: string[];
  SHORT_TERM_INV_KEYS: string[];
  LONG_TERM_INV_KEYS: string[];
  INVENTORY_KEYS: string[];
  NET_PPE_KEYS: string[];
  MINERAL_ASSET_KEYS: string[];
  REVENUE_KEYS: string[];
  NET_INCOME_KEYS: string[];
  EXTRA_HARAM_SECTORS: string[];
  EXTRA_HALAL_SECTORS: string[];
  EXTRA_HARAM_INDUSTRIES: string[];
  EXTRA_HALAL_INDUSTRIES: string[];
}

export interface RawStatementTable {
  columns: string[];
  rows: string[];
  data: Record<string, Record<string, unknown>>;
}

export interface RawCompanyResponse {
  symbol: string;
  freq: "yearly" | "quarterly";
  info: Record<string, unknown>;
  balance_sheet: RawStatementTable;
  income_stmt: RawStatementTable;
  cashflow: RawStatementTable;
}

const API_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/+$/, "");

export function getAdminToken(): string {
  return localStorage.getItem("admin_access_token") || import.meta.env.VITE_ADMIN_TOKEN || "";
}

export function setAdminToken(token: string): void {
  if (token.trim()) {
    localStorage.setItem("admin_access_token", token.trim());
  } else {
    localStorage.removeItem("admin_access_token");
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAdminToken();
  const headers = new Headers(init?.headers || {});
  if (token) {
    headers.set("X-Admin-Token", token);
  }
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function fmtPct(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "N/A";
  return `${(val * 100).toFixed(2)}%`;
}

export function fmtCurrency(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "N/A";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(val);
}
