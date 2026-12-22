from __future__ import annotations

from typing import Any, Literal
import yfinance as yf

from backend.cache import cache_get, cache_set
from backend.config_store import get_config_hash, load_config
from backend.serializers import clean_value, latest_statement_value, safe_float, serialize_statement_table

# ==============================================================================
# EDITABLE ARRAYS (loaded from yahoo_finance_sectors_industries.xlsx)
# Add more sectors/industries here anytime.
# ==============================================================================
EXTRA_HARAM_SECTORS: list[str] = []
EXTRA_HALAL_SECTORS: list[str] = []
EXTRA_HARAM_INDUSTRIES: list[str] = []
EXTRA_HALAL_INDUSTRIES: list[str] = []

BLANK_INDUSTRIES_POLICY: Literal["stage3_review", "haram", "halal"] = "stage3_review"

HALAL_INDUSTRIES: list[str] = [
    "Semiconductors", "Consumer Electronics", "Computer Hardware",
    "Semiconductor Equipment & Materials", "Communication Equipment",
    "Electronic Components", "Scientific & Technical Instruments",
    "Electronics & Computer Distribution", "Solar",
    "Drug Manufacturers - General", "Biotechnology", "Diagnostics & Research",
    "Medical Devices", "Healthcare Plans", "Medical Instruments & Supplies",
    "Medical Distribution", "Drug Manufacturers - Specialty & Generic",
    "Medical Care Facilities", "Health Information Services",
    "Pharmaceutical Retailers", "Specialty Industrial Machinery", "Railroads",
    "Farm & Heavy Construction Machinery", "Engineering & Construction",
    "Building Products & Equipment", "Industrial Distribution",
    "Integrated Freight & Logistics", "Specialty Business Services",
    "Waste Management", "Electrical Equipment & Parts", "Conglomerates",
    "Airlines", "Trucking", "Tools & Accessories", "Metal Fabrication",
    "Consulting Services", "Security & Protection Services", "Marine Shipping",
    "Pollution & Treatment Controls", "Staffing & Employment Services",
    "Airports & Air Services", "Business Equipment & Supplies",
    "Infrastructure Operations", "Internet Retail", "Auto Manufacturers",
    "Home Improvement Retail", "Travel Services", "Apparel Retail",
    "Auto Parts", "Lodging", "Specialty Retail", "Packaging & Containers",
    "Auto & Truck Dealerships", "Residential Construction",
    "Footwear & Accessories", "Furnishings, Fixtures & Appliances",
    "Apparel Manufacturing", "Luxury Goods", "Recreational Vehicles",
    "Department Stores", "Textile Manufacturing", "Telecom Services",
    "Discount Stores", "Beverages - Non-Alcoholic",
    "Household & Personal Products", "Oil & Gas Integrated",
    "Oil & Gas Midstream", "Oil & Gas E&P",
    "Oil & Gas Refining & Marketing", "Oil & Gas Equipment & Services",
    "Uranium", "Oil & Gas Drilling", "Thermal Coal", "Specialty Chemicals",
    "Gold", "Copper", "Building Materials", "Steel", "Agricultural Inputs",
    "Chemicals", "Other Industrial Metals & Mining", "Silver",
    "Other Precious Metals & Mining", "Lumber & Wood Production", "Aluminum",
    "Coking Coal", "Paper & Paper Products", "REIT - Healthcare Facilities",
    "REIT - Industrial", "REIT - Retail", "REIT - Residential",
    "REIT - Office", "Real Estate - Development", "REIT - Diversified",
    "Utilities - Regulated Electric",
    "Utilities - Independent Power Producers", "Utilities - Diversified",
    "Utilities - Regulated Gas", "Utilities - Renewable",
    "Utilities - Regulated Water",
]

NON_HALAL_INDUSTRIES: list[str] = [
    "Banks - Diversified", "Credit Services", "Insurance - Diversified",
    "Asset Management", "Capital Markets", "Banks - Regional",
    "Insurance - Property & Casualty", "Financial Data & Stock Exchanges",
    "Insurance Brokers", "Insurance - Life", "Shell Companies",
    "Insurance - Specialty", "Insurance - Reinsurance", "Mortgage Finance",
    "Financial Conglomerates", "Aerospace & Defense", "Restaurants",
    "Resorts & Casinos", "Gambling", "Entertainment",
    "Advertising Agencies", "Electronic Gaming & Multimedia",
    "Broadcasting", "Tobacco", "Beverages - Brewers",
    "Beverages - Wineries & Distilleries", "REIT - Hotel & Motel",
    "REIT - Mortgage",
]

BLANK_EXCEL_INDUSTRIES: list[str] = [
    "Software - Infrastructure", "Software - Application",
    "Information Technology Services", "Rental & Leasing Services",
    "Leisure", "Personal Services", "Internet Content & Information",
    "Publishing", "Packaged Foods", "Confectioners", "Food Distribution",
    "Farm Products", "Grocery Stores", "Education & Training Services",
    "REIT - Specialty", "Real Estate Services",
]

FAIL_INDUSTRY_SUBSTRINGS: list[str] = [
    "banks", "insurance", "mortgage finance", "credit services",
    "capital markets", "financial conglomerates", "brewers", "wineries",
    "distilleries", "tobacco", "gambling", "casinos",
]

REVIEW_INDUSTRY_SUBSTRINGS: list[str] = [
    "aerospace & defense", "asset management", "confectioners",
]

BUSINESS_SUMMARY_KEYWORDS: list[str] = [
    "casino", "gambling", "sportsbook", "betting", "alcohol", "brewery",
    "winery", "spirits", "tobacco", "cigarette", "vaping", "pork",
    "adult entertainment", "pornograph", "cannabis", "firearm", "ammunition",
    "interest-bearing loans",
]

# Ratio thresholds
MAX_DEBT_TO_ASSETS = 0.33
MAX_CASH_TO_ASSETS = 0.30
MAX_INVESTMENT_TO_ASSETS = 0.33
MAX_IMPURE_INCOME_TO_REVENUE = 0.05
MIN_NON_LIQUID_TO_ASSETS = 0.20

# TODO: Set to False once you finalize the impure income calculation formula
IMPURE_INCOME_PENDING = True

# yfinance balance sheet / income statement key fallbacks
TOTAL_ASSETS_KEYS = ["Total Assets"]
CURRENT_ASSETS_KEYS = ["Current Assets"]
CURRENT_LIABILITIES_KEYS = ["Current Liabilities"]

TOTAL_DEBT_KEYS = ["Total Debt", "Long Term Debt And Capital Lease Obligation"]
LONG_TERM_DEBT_KEYS = ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"]
CURRENT_DEBT_KEYS = ["Current Debt", "Current Debt And Capital Lease Obligation"]
CAPITAL_LEASE_KEYS = ["Capital Lease Obligations", "Long Term Capital Lease Obligation"]

CASH_SHORT_TERM_INV_KEYS = [
    "Cash Cash Equivalents And Short Term Investments",
    "Cash And Short Term Investments",
]
CASH_EQUIV_KEYS = ["Cash And Cash Equivalents", "Cash Financial"]
SHORT_TERM_INV_KEYS = ["Other Short Term Investments", "Available For Sale Securities"]
LONG_TERM_INV_KEYS = [
    "Investments And Advances",
    "Long Term Equity Investment",
    "Investmentin Financial Assets",
]

INVENTORY_KEYS = ["Inventory"]
NET_PPE_KEYS = ["Net PPE", "Properties"]
MINERAL_ASSET_KEYS = [
    "Mineral Properties",
    "Oil And Gas Properties",
    "Exploration And Evaluation Assets",
]

REVENUE_KEYS = ["Total Revenue", "Operating Revenue"]
NET_INCOME_KEYS = [
    "Net Income",
    "Net Income Common Stockholders",
    "Net Income Continuous Operations",
]


# Add confirmed yfinance income_stmt line items here to sum into Impure Income
IMPURE_INCOME_KEYS: list[str] = [
    "Interest Income",
    "Net Interest Income",
    "Interest Income Non Operating",
    # Example additions once confirmed:
    # "Other Income Expense",
    # "Other Non Operating Income Expenses",
]


def _statement_line_item_values(stmt: Any, keys: list[str]) -> list[dict[str, Any]]:
    """Return matched line items from the latest statement column as an array."""
    if stmt is None or getattr(stmt, "empty", True):
        return []
    items: list[dict[str, Any]] = []
    seen_labels: set[str] = set()
    for key in keys:
        val, matched_label = latest_statement_value(stmt, [key])
        num = safe_float(val)
        label = str(matched_label or key)
        if num is not None and label.lower() not in seen_labels:
            seen_labels.add(label.lower())
            items.append({"key": key, "label": label, "value": num})
    return items


def compute_impure_income(
    inc: Any,
    info: dict[str, Any],
    impure_income_override: float | None = None,
    manual_add_ons: float = 0.0,
    impure_income_keys: list[str] | None = None,
) -> dict[str, Any]:
    if impure_income_override is not None:
        total = float(impure_income_override) + float(manual_add_ons or 0.0)
        return {
            "total": total,
            "source": "override",
            "items": [{"key": "override", "label": "Manual Override", "value": float(impure_income_override)}],
        }

    keys = impure_income_keys if impure_income_keys is not None else load_config()["IMPURE_INCOME_KEYS"]
    items = _statement_line_item_values(inc, keys)
    if items:
        total = sum(item["value"] for item in items) + float(manual_add_ons or 0.0)
        return {"total": total, "source": "statement_array_sum", "items": items}

    # Fallback if income_stmt didn't expose those rows
    fallback_val = _first_float(info, ["totalOtherIncomeExpenseNet"])
    if fallback_val is not None:
        return {
            "total": fallback_val + float(manual_add_ons or 0.0),
            "source": "info_fallback",
            "items": [{"key": "totalOtherIncomeExpenseNet", "label": "info.totalOtherIncomeExpenseNet", "value": fallback_val}],
        }

    return {"total": float(manual_add_ons or 0.0), "source": "missing_assumed_0", "items": []}


def _first_float(info: dict[str, Any], keys: list[str]) -> float | None:
    for key in keys:
        val = safe_float(info.get(key))
        if val is not None:
            return val
    return None


def _sum_statement_keys(bs: Any, keys: list[str]) -> tuple[float | None, list[str]]:
    if bs is None or getattr(bs, "empty", True):
        return None, []
    total = 0.0
    matched: list[str] = []
    for key in keys:
        val, _ = latest_statement_value(bs, [key])
        num = safe_float(val)
        if num is not None:
            total += num
            matched.append(key)
    return (total if matched else None), matched


def _find_keyword_hits(summary: str | None) -> list[str]:
    text = (summary or "").lower()
    if not text:
        return []
    return [kw for kw in BUSINESS_SUMMARY_KEYWORDS if kw in text]


def is_etf_security(info: dict[str, Any]) -> bool:
    quote_type = str(info.get("quoteType") or "").strip().upper()
    return quote_type == "ETF"


def stage1_sector_screen(
    company_name: str | None,
    sector: str | None,
    industry: str | None,
    summary: str | None = None,
    is_etf: bool = False,
    cfg: dict[str, Any] | None = None,
) -> tuple[Literal["pass", "fail", "review"], str, list[str]]:
    cfg = cfg or load_config()
    sec = (sector or "").strip().lower()
    ind = (industry or "").strip().lower()

    extra_haram_sec = {s.strip().lower() for s in cfg.get("EXTRA_HARAM_SECTORS", EXTRA_HARAM_SECTORS) if s.strip()}
    extra_halal_sec = {s.strip().lower() for s in cfg.get("EXTRA_HALAL_SECTORS", EXTRA_HALAL_SECTORS) if s.strip()}
    extra_haram_ind = cfg.get("EXTRA_HARAM_INDUSTRIES", EXTRA_HARAM_INDUSTRIES)
    extra_halal_ind = cfg.get("EXTRA_HALAL_INDUSTRIES", EXTRA_HALAL_INDUSTRIES)
    blank_policy = cfg.get("blank_industries_policy", BLANK_INDUSTRIES_POLICY)

    haram_ind = {i.strip().lower() for i in (NON_HALAL_INDUSTRIES + extra_haram_ind) if i.strip()}
    halal_ind = {i.strip().lower() for i in (HALAL_INDUSTRIES + extra_halal_ind) if i.strip()}
    blank_ind = {i.strip().lower() for i in BLANK_EXCEL_INDUSTRIES if i.strip()}

    keyword_hits = _find_keyword_hits(summary)

    if is_etf:
        return (
            "review",
            "ETF: screen underlying holdings or use a certified Shariah ETF list",
            keyword_hits,
        )

    if sec in extra_haram_sec:
        return "fail", f"Stage 1 failed: sector '{sector}' is in EXTRA_HARAM_SECTORS", keyword_hits

    if ind in haram_ind or any(sub in ind for sub in FAIL_INDUSTRY_SUBSTRINGS):
        return "fail", f"Stage 1 failed: industry '{industry}' is listed as Non-Halal", keyword_hits

    if any(sub in ind for sub in REVIEW_INDUSTRY_SUBSTRINGS):
        return (
            "review",
            f"Stage 1 flagged for human review: industry '{industry}' requires scholar review",
            keyword_hits,
        )

    if sec in extra_halal_sec or ind in halal_ind:
        note = f"Stage 1 passed ({company_name} - {sector} / {industry})"
        if keyword_hits:
            note += f"; business summary keywords flagged: {', '.join(keyword_hits)}"
            return "review", note, keyword_hits
        return "pass", note, keyword_hits

    if ind in blank_ind or not ind:
        if blank_policy == "haram":
            return "fail", f"Stage 1 failed: blank/unclassified industry '{industry}' set to Haram", keyword_hits
        if blank_policy == "halal":
            return "pass", f"Stage 1 passed via blank policy ({industry})", keyword_hits
        return "review", f"Stage 1 flagged for human review: industry '{industry}' is blank in Excel", keyword_hits

    return "review", f"Stage 1 flagged for human review: unrecognized industry '{industry}'", keyword_hits


def fetch_raw_company(symbol: str, freq: str = "yearly") -> dict[str, Any]:
    """Fetch unedited yfinance info, balance_sheet, income_stmt, and cashflow."""
    sym = symbol.upper().strip()
    ticker = yf.Ticker(sym)
    info = ticker.info or {}
    if not info:
        raise ValueError(f"No Yahoo Finance data found for {sym}")

    bs = ticker.quarterly_balance_sheet if freq == "quarterly" else ticker.balance_sheet
    inc = ticker.quarterly_income_stmt if freq == "quarterly" else ticker.income_stmt
    cf = ticker.quarterly_cashflow if freq == "quarterly" else ticker.cashflow

    return {
        "symbol": sym,
        "freq": freq,
        "info": clean_value(info),
        "balance_sheet": serialize_statement_table(bs),
        "income_stmt": serialize_statement_table(inc),
        "cashflow": serialize_statement_table(cf),
    }


def fetch_financial_snapshot(
    symbol: str,
    freq: str = "yearly",
    ttl: int = 120,
    impure_income_override: float | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = cfg or load_config()
    sym = symbol.upper().strip()
    cfg_hash = get_config_hash()
    cache_key = f"snap:{sym}:{freq}:{cfg_hash}"
    if ttl > 0 and impure_income_override is None and (cached := cache_get(cache_key, ttl_seconds=ttl)) is not None:
        return cached

    ticker = yf.Ticker(sym)
    info = ticker.info or {}
    if not info:
        raise ValueError(f"No Yahoo Finance data found for {sym}")

    bs = ticker.quarterly_balance_sheet if freq == "quarterly" else ticker.balance_sheet
    inc = ticker.quarterly_income_stmt if freq == "quarterly" else ticker.income_stmt
    cf = ticker.quarterly_cashflow if freq == "quarterly" else ticker.cashflow

    impure_bundle = compute_impure_income(
        inc,
        info,
        impure_income_override=impure_income_override,
        impure_income_keys=cfg["IMPURE_INCOME_KEYS"],
    )

    total_assets, asset_sources = latest_statement_value(bs, cfg["TOTAL_ASSETS_KEYS"])
    if total_assets is None:
        total_assets = _first_float(info, ["totalAssets"])
        asset_sources = ["info.totalAssets"] if total_assets is not None else []

    current_assets, _ = latest_statement_value(bs, cfg["CURRENT_ASSETS_KEYS"])
    current_liabilities, _ = latest_statement_value(bs, cfg["CURRENT_LIABILITIES_KEYS"])

    total_debt, debt_sources = latest_statement_value(bs, cfg["TOTAL_DEBT_KEYS"])
    if total_debt is None:
        lt_debt, _ = _sum_statement_keys(bs, cfg["LONG_TERM_DEBT_KEYS"])
        cur_debt, _ = _sum_statement_keys(bs, cfg["CURRENT_DEBT_KEYS"])
        lease_debt, _ = _sum_statement_keys(bs, cfg["CAPITAL_LEASE_KEYS"])
        debt_parts = [x for x in (lt_debt, cur_debt, lease_debt) if x is not None]
        if debt_parts:
            total_debt = sum(debt_parts)
            debt_sources = ["parts_sum"]
        else:
            total_debt = _first_float(info, ["totalDebt"])
            debt_sources = ["info.totalDebt"] if total_debt is not None else []

    cash_and_st_inv, cash_sources = latest_statement_value(bs, cfg["CASH_SHORT_TERM_INV_KEYS"])
    if cash_and_st_inv is None:
        cash_eq, _ = _sum_statement_keys(bs, cfg["CASH_EQUIV_KEYS"])
        st_inv, _ = _sum_statement_keys(bs, cfg["SHORT_TERM_INV_KEYS"])
        cash_parts = [x for x in (cash_eq, st_inv) if x is not None]
        if cash_parts:
            cash_and_st_inv = sum(cash_parts)
            cash_sources = ["parts_sum"]
        else:
            cash_sources = []

    total_investments, inv_sources = _sum_statement_keys(bs, cfg["LONG_TERM_INV_KEYS"])
    st_inv_only, _ = _sum_statement_keys(bs, cfg["SHORT_TERM_INV_KEYS"])
    if st_inv_only is not None:
        total_investments = (total_investments or 0.0) + st_inv_only
        inv_sources = [*inv_sources, "short_term_investments"]

    inventory, _ = latest_statement_value(bs, cfg["INVENTORY_KEYS"])
    net_ppe, _ = latest_statement_value(bs, cfg["NET_PPE_KEYS"])
    mineral_assets, _ = _sum_statement_keys(bs, cfg["MINERAL_ASSET_KEYS"])

    non_liquid_parts = [x for x in (inventory, net_ppe, mineral_assets) if x is not None]
    if non_liquid_parts:
        non_liquid_assets = sum(non_liquid_parts)
        non_liquid_source = "statement_parts"
    elif total_assets is not None and current_assets is not None:
        non_liquid_assets = total_assets - current_assets
        non_liquid_source = "total_assets_minus_current_assets_fallback"
    else:
        non_liquid_assets = None
        non_liquid_source = "missing"

    total_revenue, rev_sources = latest_statement_value(inc, cfg["REVENUE_KEYS"])
    if total_revenue is None:
        total_revenue = _first_float(info, ["totalRevenue"])
        rev_sources = ["info.totalRevenue"] if total_revenue is not None else []

    net_income, _ = latest_statement_value(inc, cfg["NET_INCOME_KEYS"])

    market_cap = _first_float(info, ["marketCap"])
    if market_cap is None:
        price = _first_float(info, ["currentPrice", "regularMarketPrice"])
        shares = _first_float(info, ["sharesOutstanding"])
        if price is not None and shares is not None:
            market_cap = price * shares

    snapshot = {
        "symbol": sym,
        "name": info.get("longName") or info.get("shortName") or sym,
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "is_etf": is_etf_security(info),
        "currency": info.get("currency", "USD"),
        "total_assets": total_assets,
        "current_assets": current_assets,
        "current_liabilities": current_liabilities,
        "total_debt": total_debt,
        "cash_and_st_investments": cash_and_st_inv,
        "total_investments": total_investments,
        "non_liquid_assets": non_liquid_assets,
        "total_revenue": total_revenue,
        "net_income": net_income,
        "market_cap": market_cap,
        "impure_income_total": impure_bundle["total"],
        "impure_income_items": impure_bundle["items"],
        "impure_income_source": impure_bundle["source"],
        "impure_income_override": impure_income_override,
        "sources": {
            "assets": asset_sources,
            "debt": debt_sources,
            "cash_and_st_investments": cash_sources,
            "investments": inv_sources,
            "non_liquid_assets": non_liquid_source,
            "revenue": rev_sources,
            "impure_income": impure_bundle["source"],
        },
        "raw_review_packet": {
            "info": info,
            "balance_sheet": bs.to_dict() if bs is not None and not bs.empty else {},
            "income_stmt": inc.to_dict() if inc is not None and not inc.empty else {},
            "cashflow": cf.to_dict() if cf is not None and not cf.empty else {},
        },
    }

    if ttl > 0 and impure_income_override is None:
        cache_set(cache_key, snapshot)
    return snapshot


def stage2_ratio_screen(
    snap: dict[str, Any],
    non_compliant_investments: float = 0.0,
    haram_sector_investments: float = 0.0,
    non_compliant_income: float = 0.0,
    haram_sector_income: float = 0.0,
    cfg: dict[str, Any] | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    cfg = cfg or load_config()
    max_debt_to_assets = float(cfg["MAX_DEBT_TO_ASSETS"])
    max_cash_to_assets = float(cfg["MAX_CASH_TO_ASSETS"])
    max_investment_to_assets = float(cfg["MAX_INVESTMENT_TO_ASSETS"])
    max_impure_income_to_revenue = float(cfg["MAX_IMPURE_INCOME_TO_REVENUE"])
    min_non_liquid_to_assets = float(cfg["MIN_NON_LIQUID_TO_ASSETS"])
    impure_income_pending = bool(cfg["impure_income_pending"])

    failures: list[str] = []
    data_gaps: list[str] = []

    total_assets = safe_float(snap.get("total_assets"))
    current_liabilities = safe_float(snap.get("current_liabilities"))
    total_debt = safe_float(snap.get("total_debt"))
    cash_and_st_inv = safe_float(snap.get("cash_and_st_investments"))
    total_investments = safe_float(snap.get("total_investments"))
    non_liquid_assets = safe_float(snap.get("non_liquid_assets"))
    total_revenue = safe_float(snap.get("total_revenue"))
    market_cap = safe_float(snap.get("market_cap"))

    # Ratio 1a: Debt / Total Assets < threshold
    debt_to_assets = (
        (total_debt / total_assets)
        if (total_debt is not None and total_assets not in (None, 0))
        else None
    )
    if debt_to_assets is None:
        data_gaps.append("Missing Total Debt or Total Assets")
        failures.append("Failure in Debt / Total Assets ratio (None)")
    elif debt_to_assets >= max_debt_to_assets:
        failures.append(f"Failure in Debt / Total Assets ratio ({debt_to_assets:.4f})")

    # Ratio 1b: Cash & Short-Term Investments / Total Assets < threshold
    cash_to_assets = (
        (cash_and_st_inv / total_assets)
        if (cash_and_st_inv is not None and total_assets not in (None, 0))
        else None
    )
    if cash_to_assets is None:
        data_gaps.append("Missing Cash & Short-Term Investments")
    elif cash_to_assets >= max_cash_to_assets:
        failures.append(f"Failure in Cash & ST Investments / Total Assets ratio ({cash_to_assets:.4f})")

    # Ratio 2: Impure Income / Total Revenue < threshold
    manual_inc = float(non_compliant_income or 0.0) + float(haram_sector_income or 0.0)
    bundle_total = safe_float(snap.get("impure_income_total")) or 0.0
    impure_income = bundle_total + manual_inc
    impure_source = snap.get("impure_income_source") or "missing_assumed_0"

    if impure_income_pending:
        data_gaps.append("Impure income formula pending confirmation (using IMPURE_INCOME_KEYS array sum)")

    impure_inc_ratio = (
        (impure_income / total_revenue)
        if total_revenue not in (None, 0)
        else None
    )
    if impure_inc_ratio is None:
        data_gaps.append("Missing or zero Total Revenue for impure income ratio")
    elif impure_inc_ratio >= max_impure_income_to_revenue:
        failures.append(f"Failure in Impure Income / Revenue ratio ({impure_inc_ratio:.4f})")

    # Ratio 3: Total Investments (plus optional manual non-compliant investment add-ons) / Total Assets < threshold
    manual_inv = float(non_compliant_investments or 0.0) + float(haram_sector_investments or 0.0)
    combined_investments = (
        (total_investments + manual_inv)
        if total_investments is not None
        else (manual_inv if manual_inv > 0 else None)
    )
    inv_to_assets = (
        (combined_investments / total_assets)
        if (combined_investments is not None and total_assets not in (None, 0))
        else None
    )
    if inv_to_assets is None:
        data_gaps.append("Missing investment line items in balance sheet")
    elif inv_to_assets >= max_investment_to_assets:
        failures.append(f"Failure in Investments / Total Assets ratio ({inv_to_assets:.4f})")

    # Ratio 4: Non-Liquid Assets / Total Assets >= threshold
    non_liq_ratio = (
        (non_liquid_assets / total_assets)
        if (non_liquid_assets is not None and total_assets not in (None, 0))
        else None
    )
    if non_liq_ratio is None:
        data_gaps.append("Missing Non-Liquid Assets or Total Assets")
        failures.append("Failure in Non-Liquid Assets / Total Assets ratio (None)")
    elif non_liq_ratio < min_non_liquid_to_assets:
        failures.append(f"Failure in Non-Liquid Assets / Total Assets ratio ({non_liq_ratio:.4f})")

    # Ratio 5: Net Liquid Assets (Total Assets - Non-Liquid Assets - Current Liabilities) < Market Cap
    net_liquid_assets = (
        (total_assets - non_liquid_assets - current_liabilities)
        if (
            total_assets is not None
            and non_liquid_assets is not None
            and current_liabilities is not None
        )
        else None
    )
    net_liquid_to_mcap = (
        (net_liquid_assets / market_cap)
        if (net_liquid_assets is not None and market_cap not in (None, 0))
        else None
    )
    if net_liquid_assets is None or market_cap is None:
        data_gaps.append("Missing net_liquid_assets or market_cap")
        failures.append(
            f"Failure in Net Liquid Assets < Market Cap ratio (net_liquid_assets={net_liquid_assets}, market_cap={market_cap})"
        )
    elif not (net_liquid_assets < market_cap):
        failures.append(
            f"Failure in Net Liquid Assets < Market Cap ratio (net_liquid_assets={net_liquid_assets}, market_cap={market_cap})"
        )

    metrics = clean_value({
        "debt_to_total_assets": debt_to_assets,
        "cash_and_st_investments_to_total_assets": cash_to_assets,
        "impure_income_total": impure_income,
        "impure_income_items": snap.get("impure_income_items", []),
        "impure_income_source": impure_source,
        "impure_income_to_total_revenue": impure_inc_ratio,
        "investments_to_total_assets": inv_to_assets,
        "non_liquid_assets_to_total_assets": non_liq_ratio,
        "non_liquid_assets": non_liquid_assets,
        "net_liquid_assets": net_liquid_assets,
        "net_liquid_to_market_cap": net_liquid_to_mcap,
        "market_cap": market_cap,
        "data_gaps": data_gaps,
        "sources": snap.get("sources", {}),
    })

    return len(failures) == 0, failures, metrics


def run_screening_pipeline(
    symbol: str,
    freq: str = "yearly",
    non_compliant_investments: float = 0.0,
    haram_sector_investments: float = 0.0,
    non_compliant_income: float = 0.0,
    haram_sector_income: float = 0.0,
    impure_income_override: float | None = None,
) -> dict[str, Any]:
    cfg = load_config()
    sym = symbol.upper().strip()
    ticker = yf.Ticker(sym)
    info = ticker.info or {}
    name = info.get("longName") or info.get("shortName") or sym
    sector = info.get("sector")
    industry = info.get("industry")
    summary = info.get("longBusinessSummary")
    website = info.get("website")
    etf_flag = is_etf_security(info)

    s1_status, s1_reason, keyword_hits = stage1_sector_screen(
        name,
        sector,
        industry,
        summary=summary,
        is_etf=etf_flag,
        cfg=cfg,
    )
    if s1_status == "fail":
        return {
            "status": "haram",
            "stage_reached": 1,
            "symbol": sym,
            "company_name": name,
            "sector": sector,
            "industry": industry,
            "long_business_summary": summary,
            "website": website,
            "stage1_note": s1_reason,
            "keyword_hits": keyword_hits,
            "record": {
                "company_name": name,
                "sector": sector,
                "industry": industry,
                "stage": 1,
                "reason": s1_reason,
                "stage1_note": s1_reason,
                "keyword_hits": keyword_hits,
                "long_business_summary": summary,
                "website": website,
            },
        }

    snap = fetch_financial_snapshot(
        sym,
        freq=freq,
        impure_income_override=impure_income_override,
        cfg=cfg,
    )
    s2_ok, s2_failures, metrics = stage2_ratio_screen(
        snap,
        non_compliant_investments=non_compliant_investments,
        haram_sector_investments=haram_sector_investments,
        non_compliant_income=non_compliant_income,
        haram_sector_income=haram_sector_income,
        cfg=cfg,
    )
    if not s2_ok:
        return {
            "status": "haram",
            "stage_reached": 2,
            "symbol": sym,
            "company_name": name,
            "sector": sector,
            "industry": industry,
            "long_business_summary": summary,
            "website": website,
            "stage1_note": s1_reason,
            "keyword_hits": keyword_hits,
            "stage2_metrics": metrics,
            "record": {
                "company_name": name,
                "sector": sector,
                "industry": industry,
                "stage": 2,
                "reason": "; ".join(s2_failures),
                "failures": s2_failures,
                "metrics": metrics,
                "stage1_note": s1_reason,
                "keyword_hits": keyword_hits,
                "long_business_summary": summary,
                "website": website,
            },
        }

    stage1_notes = [s1_reason]
    if metrics.get("data_gaps"):
        stage1_notes.append(f"Data gaps: {', '.join(metrics['data_gaps'])}")

    return {
        "status": "pending_human_review",
        "stage_reached": 3,
        "symbol": sym,
        "company_name": name,
        "sector": sector,
        "industry": industry,
        "long_business_summary": summary,
        "website": website,
        "stage1_note": " | ".join(stage1_notes),
        "keyword_hits": keyword_hits,
        "stage2_metrics": metrics,
        "yfinance_review_data": clean_value(snap["raw_review_packet"]),
    }

