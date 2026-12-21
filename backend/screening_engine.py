from __future__ import annotations

from typing import Any, Literal
import yfinance as yf

from backend.cache import cache_get, cache_set
from backend.serializers import clean_value, latest_statement_value, safe_float

# ==============================================================================
# EDITABLE ARRAYS (loaded from yahoo_finance_sectors_industries.xlsx)
# Add more sectors/industries here anytime.
# ==============================================================================
EXTRA_HARAM_SECTORS: list[str] = []
EXTRA_HALAL_SECTORS: list[str] = []
EXTRA_HARAM_INDUSTRIES: list[str] = []
EXTRA_HALAL_INDUSTRIES: list[str] = []

# How to handle the 17 industries left blank in the Excel file:
# "stage3_review" (default), "haram", or "halal"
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

# Ratio thresholds
MAX_DEBT_TO_ASSETS = 0.33
MAX_NON_COMPLIANT_INV_TO_ASSETS = 0.33
MAX_NON_COMPLIANT_INC_TO_REVENUE = 0.05
MIN_NON_LIQUID_TO_ASSETS = 0.20

# yfinance statement key fallbacks
TOTAL_ASSETS_KEYS = ["Total Assets"]
CURRENT_ASSETS_KEYS = ["Current Assets"]
CURRENT_LIABILITIES_KEYS = ["Current Liabilities"]
TOTAL_DEBT_KEYS = ["Total Debt", "Long Term Debt And Capital Lease Obligation"]
REVENUE_KEYS = ["Total Revenue", "Operating Revenue"]
NET_INCOME_KEYS = ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"]
INTEREST_INCOME_KEYS = ["Interest Income", "Net Interest Income"]


def _first_float(info: dict[str, Any], keys: list[str]) -> float | None:
    for key in keys:
        val = safe_float(info.get(key))
        if val is not None:
            return val
    return None


def stage1_sector_screen(
    company_name: str | None,
    sector: str | None,
    industry: str | None,
) -> tuple[Literal["pass", "fail", "review"], str]:
    sec = (sector or "").strip().lower()
    ind = (industry or "").strip().lower()

    extra_haram_sec = {s.strip().lower() for s in EXTRA_HARAM_SECTORS if s.strip()}
    extra_halal_sec = {s.strip().lower() for s in EXTRA_HALAL_SECTORS if s.strip()}
    haram_ind = {i.strip().lower() for i in (NON_HALAL_INDUSTRIES + EXTRA_HARAM_INDUSTRIES) if i.strip()}
    halal_ind = {i.strip().lower() for i in (HALAL_INDUSTRIES + EXTRA_HALAL_INDUSTRIES) if i.strip()}
    blank_ind = {i.strip().lower() for i in BLANK_EXCEL_INDUSTRIES if i.strip()}

    if sec in extra_haram_sec:
        return "fail", f"Stage 1 failed: sector '{sector}' is in EXTRA_HARAM_SECTORS"
    if ind in haram_ind:
        return "fail", f"Stage 1 failed: industry '{industry}' is listed as Non-Halal"
    if sec in extra_halal_sec or ind in halal_ind:
        return "pass", f"Stage 1 passed ({company_name} - {sector} / {industry})"
    if ind in blank_ind or not ind:
        if BLANK_INDUSTRIES_POLICY == "haram":
            return "fail", f"Stage 1 failed: blank/unclassified industry '{industry}' set to Haram"
        if BLANK_INDUSTRIES_POLICY == "halal":
            return "pass", f"Stage 1 passed via blank policy ({industry})"
        return "review", f"Stage 1 flagged for human review: industry '{industry}' is blank in Excel"

    return "review", f"Stage 1 flagged for human review: unrecognized industry '{industry}'"


def fetch_financial_snapshot(symbol: str, freq: str = "yearly", ttl: int = 120) -> dict[str, Any]:
    sym = symbol.upper().strip()
    cache_key = f"snap:{sym}:{freq}"
    if ttl > 0 and (cached := cache_get(cache_key, ttl_seconds=ttl)) is not None:
        return cached

    ticker = yf.Ticker(sym)
    info = ticker.info or {}
    if not info:
        raise ValueError(f"No Yahoo Finance data found for {sym}")

    bs = ticker.quarterly_balance_sheet if freq == "quarterly" else ticker.balance_sheet
    inc = ticker.quarterly_income_stmt if freq == "quarterly" else ticker.income_stmt
    cf = ticker.quarterly_cashflow if freq == "quarterly" else ticker.cashflow

    total_assets, _ = latest_statement_value(bs, TOTAL_ASSETS_KEYS)
    if total_assets is None:
        total_assets = _first_float(info, ["totalAssets"])

    current_assets, _ = latest_statement_value(bs, CURRENT_ASSETS_KEYS)
    current_liabilities, _ = latest_statement_value(bs, CURRENT_LIABILITIES_KEYS)
    total_debt, _ = latest_statement_value(bs, TOTAL_DEBT_KEYS)
    if total_debt is None:
        total_debt = _first_float(info, ["totalDebt"])

    total_revenue, _ = latest_statement_value(inc, REVENUE_KEYS)
    if total_revenue is None:
        total_revenue = _first_float(info, ["totalRevenue"])

    net_income, _ = latest_statement_value(inc, NET_INCOME_KEYS)
    interest_income, _ = latest_statement_value(inc, INTEREST_INCOME_KEYS)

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
        "currency": info.get("currency", "USD"),
        "total_assets": total_assets,
        "current_assets": current_assets,
        "current_liabilities": current_liabilities,
        "total_debt": total_debt,
        "total_revenue": total_revenue,
        "net_income": net_income,
        "market_cap": market_cap,
        "interest_income_hint": interest_income,
        "raw_review_packet": {
            "info": info,
            "balance_sheet": bs.to_dict() if bs is not None and not bs.empty else {},
            "income_stmt": inc.to_dict() if inc is not None and not inc.empty else {},
            "cashflow": cf.to_dict() if cf is not None and not cf.empty else {},
        },
    }

    if ttl > 0:
        cache_set(cache_key, snapshot)
    return snapshot


def stage2_ratio_screen(
    snap: dict[str, Any],
    non_compliant_investments: float = 0.0,
    haram_sector_investments: float = 0.0,
    non_compliant_income: float = 0.0,
    haram_sector_income: float = 0.0,
) -> tuple[bool, list[str], dict[str, Any]]:
    failures: list[str] = []

    total_assets = safe_float(snap.get("total_assets"))
    current_assets = safe_float(snap.get("current_assets"))
    current_liabilities = safe_float(snap.get("current_liabilities"))
    total_debt = safe_float(snap.get("total_debt"))
    total_revenue = safe_float(snap.get("total_revenue"))
    market_cap = safe_float(snap.get("market_cap"))

    non_liquid_assets = (
        (total_assets - current_assets)
        if (total_assets is not None and current_assets is not None)
        else None
    )

    total_non_compliant_inv = float(non_compliant_investments or 0.0) + float(haram_sector_investments or 0.0)
    total_non_compliant_inc = float(non_compliant_income or 0.0) + float(haram_sector_income or 0.0)

    # 1. Debt / Total Assets < 33%
    debt_to_assets = (
        (total_debt / total_assets)
        if (total_debt is not None and total_assets not in (None, 0))
        else None
    )
    if debt_to_assets is None or debt_to_assets >= MAX_DEBT_TO_ASSETS:
        failures.append(f"Failure in Debt / Total Assets ratio ({debt_to_assets})")

    # 2. Non-Compliant Investments / Total Assets < 33%
    nc_inv_ratio = (
        (total_non_compliant_inv / total_assets)
        if total_assets not in (None, 0)
        else None
    )
    if nc_inv_ratio is None or nc_inv_ratio >= MAX_NON_COMPLIANT_INV_TO_ASSETS:
        failures.append(f"Failure in Non-Compliant Investments / Total Assets ratio ({nc_inv_ratio})")

    # 3. Non-Compliant Income / Total Revenue < 5%
    nc_inc_ratio = (
        (total_non_compliant_inc / total_revenue)
        if total_revenue not in (None, 0)
        else None
    )
    if nc_inc_ratio is None or nc_inc_ratio >= MAX_NON_COMPLIANT_INC_TO_REVENUE:
        failures.append(f"Failure in Non-Compliant Income / Total Revenue ratio ({nc_inc_ratio})")

    # 4. Non-Liquid Assets / Total Assets >= 20%
    non_liq_ratio = (
        (non_liquid_assets / total_assets)
        if (non_liquid_assets is not None and total_assets not in (None, 0))
        else None
    )
    if non_liq_ratio is None or non_liq_ratio < MIN_NON_LIQUID_TO_ASSETS:
        failures.append(f"Failure in Non-Liquid Assets / Total Assets ratio ({non_liq_ratio})")

    # 5. Net Liquid Assets (Total Assets - Non-Liquid Assets - Current Liabilities) < Market Cap
    net_liquid_assets = (
        (total_assets - non_liquid_assets - current_liabilities)
        if (
            total_assets is not None
            and non_liquid_assets is not None
            and current_liabilities is not None
        )
        else None
    )
    if net_liquid_assets is None or market_cap is None or not (net_liquid_assets < market_cap):
        failures.append(
            f"Failure in Net Liquid Assets < Market Cap ratio (net_liquid_assets={net_liquid_assets}, market_cap={market_cap})"
        )

    metrics = clean_value({
        "debt_to_total_assets": debt_to_assets,
        "non_compliant_investments_to_total_assets": nc_inv_ratio,
        "non_compliant_income_to_total_revenue": nc_inc_ratio,
        "non_liquid_assets_to_total_assets": non_liq_ratio,
        "non_liquid_assets": non_liquid_assets,
        "net_liquid_assets": net_liquid_assets,
        "market_cap": market_cap,
    })

    return len(failures) == 0, failures, metrics


def run_screening_pipeline(
    symbol: str,
    freq: str = "yearly",
    non_compliant_investments: float = 0.0,
    haram_sector_investments: float = 0.0,
    non_compliant_income: float = 0.0,
    haram_sector_income: float = 0.0,
) -> dict[str, Any]:
    sym = symbol.upper().strip()
    ticker = yf.Ticker(sym)
    info = ticker.info or {}
    name = info.get("longName") or info.get("shortName") or sym
    sector = info.get("sector")
    industry = info.get("industry")

    s1_status, s1_reason = stage1_sector_screen(name, sector, industry)
    if s1_status == "fail":
        return {
            "status": "haram",
            "stage_reached": 1,
            "record": {
                "company_name": name,
                "sector": sector,
                "industry": industry,
                "stage": 1,
                "reason": s1_reason,
            },
        }

    snap = fetch_financial_snapshot(sym, freq=freq)
    s2_ok, s2_failures, metrics = stage2_ratio_screen(
        snap,
        non_compliant_investments=non_compliant_investments,
        haram_sector_investments=haram_sector_investments,
        non_compliant_income=non_compliant_income,
        haram_sector_income=haram_sector_income,
    )
    if not s2_ok:
        return {
            "status": "haram",
            "stage_reached": 2,
            "record": {
                "company_name": name,
                "sector": sector,
                "industry": industry,
                "stage": 2,
                "reason": "; ".join(s2_failures),
                "failures": s2_failures,
                "metrics": metrics,
            },
        }

    return {
        "status": "pending_human_review",
        "stage_reached": 3,
        "symbol": sym,
        "company_name": name,
        "sector": sector,
        "industry": industry,
        "stage1_note": s1_reason,
        "stage2_metrics": metrics,
        "yfinance_review_data": clean_value(snap["raw_review_packet"]),
    }
