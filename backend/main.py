from typing import Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import yfinance as yf

from backend.cache import cache_get, cache_set
from backend.serializers import clean_value, latest_statement_value, safe_float

app = FastAPI(
    title="US Equities Fundamental Analyzer API",
    version="1.0.0",
    description="Prototype FastAPI backend using yfinance for US equity fundamental metrics.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten to your Vite/Codespaces origin if needed
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# US GAAP fallback line-item lists for yfinance DataFrames
TOTAL_ASSETS_KEYS = ["Total Assets"]
CURRENT_ASSETS_KEYS = ["Current Assets"]
CURRENT_LIABILITIES_KEYS = ["Current Liabilities"]

TOTAL_DEBT_KEYS = ["Total Debt", "Long Term Debt And Capital Lease Obligation"]
SHORT_TERM_DEBT_KEYS = [
    "Current Debt",
    "Current Debt And Capital Lease Obligation",
    "Other Short Term Borrowings",
]

CASH_AND_ST_INV_KEYS = [
    "Cash Cash Equivalents And Short Term Investments",
    "Cash And Cash Equivalents",
]
SHORT_TERM_INV_KEYS = [
    "Other Short Term Investments",
    "Available For Sale Securities Current",
]
LONG_TERM_INV_KEYS = [
    "Investments And Advances",
    "Long Term Equity Investment",
    "Investmentin Financial Assets",
]
NON_CURRENT_FALLBACK_KEYS = [
    "Net PPE",
    "Goodwill And Other Intangible Assets",
    "Investments And Advances",
    "Other Non Current Assets",
]

REVENUE_KEYS = ["Total Revenue", "Operating Revenue"]
NET_INCOME_KEYS = ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"]

CAPEX_KEYS = ["Capital Expenditure", "Capital Expenditures"]
ACQUISITIONS_KEYS = ["Purchase Of Business", "Net Business Purchase And Sale"]
INVESTING_CF_KEYS = ["Investing Cash Flow", "Cash Flows Fromused In Investing Activities Direct"]
PURCHASE_INV_KEYS = ["Purchase Of Investment", "Net Investment Purchase And Sale"]


def _first_valid_float(info: dict[str, Any], keys: list[str]) -> float | None:
    for k in keys:
        v = safe_float(info.get(k))
        if v is not None:
            return v
    return None


def _sum_present(values: list[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return float(sum(present)) if present else None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/company/{symbol}")
def analyze_us_equity(
    symbol: str,
    freq: str = Query("yearly", pattern="^(yearly|quarterly)$"),
    ttl: int = Query(120, ge=0, le=3600),
):
    sym = symbol.upper().strip()
    if not sym:
        raise HTTPException(status_code=400, detail="Symbol is required")

    cache_key = f"us_eq:{sym}:{freq}"
    if ttl > 0 and (cached := cache_get(cache_key, ttl_seconds=ttl)) is not None:
        return cached

    try:
        ticker = yf.Ticker(sym)
        info = ticker.info or {}
        if not info:
            raise HTTPException(status_code=404, detail=f"No Yahoo Finance data found for {sym}")

        if freq == "quarterly":
            bs = ticker.quarterly_balance_sheet
            inc = ticker.quarterly_income_stmt
            cf = ticker.quarterly_cashflow
        else:
            bs = ticker.balance_sheet
            inc = ticker.income_stmt
            cf = ticker.cashflow

        # 1) Business (Sector / Industry)
        sector = info.get("sector")
        industry = info.get("industry")

        # 4) Total Assets
        total_assets, total_assets_src = latest_statement_value(bs, TOTAL_ASSETS_KEYS)
        if total_assets is None:
            total_assets = _first_valid_float(info, ["totalAssets"])
            total_assets_src = "info.totalAssets" if total_assets is not None else None

        # Debt for 2) Debt / Total Assets & 8) Net Liquid Assets
        total_debt, total_debt_src = latest_statement_value(bs, TOTAL_DEBT_KEYS)
        if total_debt is None:
            total_debt = _first_valid_float(info, ["totalDebt"])
            total_debt_src = "info.totalDebt" if total_debt is not None else None

        short_term_debt, st_debt_src = latest_statement_value(bs, SHORT_TERM_DEBT_KEYS)
        if short_term_debt is None:
            short_term_debt = _first_valid_float(info, ["shortTermDebt"])
            st_debt_src = "info.shortTermDebt" if short_term_debt is not None else None

        # 2) Debt / Total Assets
        debt_to_total_assets = (
            total_debt / total_assets
            if (total_debt is not None and total_assets not in (None, 0))
            else None
        )

        # 5) Income (Net Income) & 6) Total Revenue
        net_income, income_src = latest_statement_value(inc, NET_INCOME_KEYS)
        if net_income is None:
            net_income = _first_valid_float(info, ["netIncomeToCommon"])
            income_src = "info.netIncomeToCommon" if net_income is not None else None

        total_revenue, rev_src = latest_statement_value(inc, REVENUE_KEYS)
        if total_revenue is None:
            total_revenue = _first_valid_float(info, ["totalRevenue"])
            rev_src = "info.totalRevenue" if total_revenue is not None else None

        # 7) Non-Liquid Assets (US GAAP: Total Assets - Current Assets, fallback to non-current lines)
        current_assets, curr_assets_src = latest_statement_value(bs, CURRENT_ASSETS_KEYS)
        current_liabilities, curr_liab_src = latest_statement_value(bs, CURRENT_LIABILITIES_KEYS)

        if total_assets is not None and current_assets is not None:
            non_liquid_assets = total_assets - current_assets
            non_liquid_method = "total_assets - current_assets"
        else:
            fallback_parts = [
                latest_statement_value(bs, [k])[0] for k in NON_CURRENT_FALLBACK_KEYS
            ]
            non_liquid_assets = _sum_present(fallback_parts)
            non_liquid_method = "fallback_non_current_sum"

        # 8) Net Liquid Assets (Cash & Short-Term Investments - Short-Term Debt)
        cash_and_st_inv, cash_src = latest_statement_value(bs, CASH_AND_ST_INV_KEYS)
        if cash_and_st_inv is None:
            cash_and_st_inv = _first_valid_float(info, ["totalCash"])
            cash_src = "info.totalCash" if cash_and_st_inv is not None else None

        net_liquid_assets = (
            cash_and_st_inv - (short_term_debt or 0.0)
            if cash_and_st_inv is not None
            else None
        )
        working_capital = (
            current_assets - current_liabilities
            if (current_assets is not None and current_liabilities is not None)
            else None
        )

        # 3) Investments Made (split into Balance Sheet Holdings & Cash Flow Activity)
        st_inv, _ = latest_statement_value(bs, SHORT_TERM_INV_KEYS)
        lt_inv, _ = latest_statement_value(bs, LONG_TERM_INV_KEYS)
        capex, _ = latest_statement_value(cf, CAPEX_KEYS)
        acquisitions, _ = latest_statement_value(cf, ACQUISITIONS_KEYS)
        inv_purchases, _ = latest_statement_value(cf, PURCHASE_INV_KEYS)
        investing_cf, _ = latest_statement_value(cf, INVESTING_CF_KEYS)

        # 9) Market Cap (reported + calculated share price * shares outstanding)
        share_price = _first_valid_float(info, ["currentPrice", "regularMarketPrice", "previousClose"])
        shares_outstanding = _first_valid_float(info, ["sharesOutstanding", "impliedSharesOutstanding"])
        reported_market_cap = _first_valid_float(info, ["marketCap"])
        calculated_market_cap = (
            share_price * shares_outstanding
            if (share_price is not None and shares_outstanding is not None)
            else None
        )

        payload = {
            "symbol": sym,
            "frequency": freq,
            "currency": info.get("currency", "USD"),
            "1_company_business": {
                "name": info.get("longName") or info.get("shortName"),
                "sector": sector,
                "industry": industry,
            },
            "2_debt_to_total_assets": {
                "value": clean_value(debt_to_total_assets),
                "total_debt": clean_value(total_debt),
                "debt_source": total_debt_src,
            },
            "3_investments_made": {
                "balance_sheet_holdings": {
                    "short_term_investments": clean_value(st_inv),
                    "long_term_investments": clean_value(lt_inv),
                    "total_reported_holdings": clean_value(_sum_present([st_inv, lt_inv])),
                },
                "cash_flow_activity": {
                    "capital_expenditure": clean_value(capex),
                    "acquisitions": clean_value(acquisitions),
                    "investment_purchases_or_net": clean_value(inv_purchases),
                    "investing_cash_flow": clean_value(investing_cf),
                },
            },
            "4_total_assets": {
                "value": clean_value(total_assets),
                "source": total_assets_src,
            },
            "5_income": {
                "net_income": clean_value(net_income),
                "source": income_src,
            },
            "6_total_revenue": {
                "value": clean_value(total_revenue),
                "source": rev_src,
            },
            "7_non_liquid_assets": {
                "value": clean_value(non_liquid_assets),
                "method": non_liquid_method,
                "current_assets": clean_value(current_assets),
                "current_assets_source": curr_assets_src,
            },
            "8_net_liquid_assets": {
                "value": clean_value(net_liquid_assets),
                "method": "cash_and_st_investments - short_term_debt",
                "cash_and_st_investments": clean_value(cash_and_st_inv),
                "cash_source": cash_src,
                "short_term_debt": clean_value(short_term_debt),
                "short_term_debt_source": st_debt_src,
                "working_capital_check": {
                    "value": clean_value(working_capital),
                    "current_liabilities": clean_value(current_liabilities),
                    "current_liabilities_source": curr_liab_src,
                },
            },
            "9_market_cap": {
                "reported": clean_value(reported_market_cap),
                "calculated": clean_value(calculated_market_cap),
                "share_price": clean_value(share_price),
                "shares_outstanding": clean_value(shares_outstanding),
            },
        }

        if ttl > 0:
            cache_set(cache_key, payload)
        return payload

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to analyze {sym}: {exc}")
