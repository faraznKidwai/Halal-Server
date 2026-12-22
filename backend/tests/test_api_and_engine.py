from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import backend.cache as cache_mod
import backend.config_store as cfg_mod
import backend.database as db_mod
import backend.screening_engine as eng_mod
from backend.main import (
    BatchScreenRequest,
    FormulaConfigUpdate,
    Stage3DecisionRequest,
    get_company_raw,
    get_database,
    get_formula_config,
    health,
    screen_batch,
    screen_company,
    submit_stage3_review,
    sync_to_cloudflare_d1,
    update_formula_config,
)
from fastapi import HTTPException


class FakeTicker:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.info = {
            "longName": f"{symbol} Corp",
            "sector": "Technology",
            "industry": "Semiconductors",
            "longBusinessSummary": "Designs semiconductors and computing hardware.",
            "website": "https://example.com",
            "marketCap": 1_000_000_000.0,
            "totalOtherIncomeExpenseNet": 500_000.0,
        }
        cols = [pd.Timestamp("2025-12-31"), pd.Timestamp("2024-12-31")]
        self.balance_sheet = pd.DataFrame(
            {
                cols[0]: [100_000_000.0, 40_000_000.0, 20_000_000.0, 10_000_000.0, 10_000_000.0, 5_000_000.0, 30_000_000.0],
                cols[1]: [90_000_000.0, 35_000_000.0, 18_000_000.0, 9_000_000.0, 9_000_000.0, 4_000_000.0, 25_000_000.0],
            },
            index=[
                "Total Assets",
                "Current Assets",
                "Current Liabilities",
                "Total Debt",
                "Cash Cash Equivalents And Short Term Investments",
                "Inventory",
                "Net PPE",
            ],
        )
        self.income_stmt = pd.DataFrame(
            {
                cols[0]: [50_000_000.0, 10_000_000.0, 250_000.0],
                cols[1]: [45_000_000.0, 9_000_000.0, 200_000.0],
            },
            index=["Total Revenue", "Net Income", "Interest Income"],
        )
        self.cashflow = pd.DataFrame(
            {cols[0]: [12_000_000.0], cols[1]: [10_000_000.0]},
            index=["Operating Cash Flow"],
        )
        self.quarterly_balance_sheet = self.balance_sheet
        self.quarterly_income_stmt = self.income_stmt
        self.quarterly_cashflow = self.cashflow


class BackendSuiteTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        tmp = Path(self.tmpdir.name)
        self.orig_cfg_path = cfg_mod.CONFIG_PATH
        self.orig_db_path = db_mod.SQLITE_DB_PATH
        cfg_mod.CONFIG_PATH = tmp / "screening_config.json"
        db_mod.SQLITE_DB_PATH = tmp / "screening.db"
        cache_mod.cache_clear()
        db_mod.init_db()

    def tearDown(self):
        cfg_mod.CONFIG_PATH = self.orig_cfg_path
        db_mod.SQLITE_DB_PATH = self.orig_db_path
        cache_mod.cache_clear()
        self.tmpdir.cleanup()

    def test_config_persistence_and_cache_invalidation(self):
        default_cfg = get_formula_config()
        self.assertEqual(default_cfg["MAX_DEBT_TO_ASSETS"], 0.33)
        self.assertTrue(default_cfg["impure_income_pending"])

        cache_mod.cache_set("test_key", {"v": 1})
        self.assertIsNotNone(cache_mod.cache_get("test_key"))

        res = update_formula_config(
            FormulaConfigUpdate(
                MAX_DEBT_TO_ASSETS=0.25,
                blank_industries_policy="haram",
                IMPURE_INCOME_KEYS=["Interest Income", "Other Income Expense"],
            )
        )
        self.assertEqual(res["config"]["MAX_DEBT_TO_ASSETS"], 0.25)
        self.assertEqual(res["config"]["blank_industries_policy"], "haram")
        self.assertIsNone(cache_mod.cache_get("test_key"))

    def test_compute_impure_income_modes(self):
        inc = FakeTicker("AAPL").income_stmt
        info = {"totalOtherIncomeExpenseNet": 500_000.0}

        b1 = eng_mod.compute_impure_income(inc, info)
        self.assertEqual(b1["source"], "statement_array_sum")
        self.assertEqual(b1["total"], 250_000.0)
        self.assertEqual(len(b1["items"]), 1)

        b2 = eng_mod.compute_impure_income(pd.DataFrame(), info)
        self.assertEqual(b2["source"], "info_fallback")
        self.assertEqual(b2["total"], 500_000.0)

        b3 = eng_mod.compute_impure_income(pd.DataFrame(), {})
        self.assertEqual(b3["source"], "missing_assumed_0")
        self.assertEqual(b3["total"], 0.0)

    @patch("backend.screening_engine.yf.Ticker", side_effect=FakeTicker)
    def test_screening_stage3_review_raw_and_sync_gate(self, _mock_yf):
        h = health()
        self.assertEqual(h["status"], "ok")
        self.assertFalse(h["sync_enabled"])

        res = screen_company(
            "NVDA",
            freq="yearly",
            non_compliant_investments=0.0,
            haram_sector_investments=0.0,
            non_compliant_income=0.0,
            haram_sector_income=0.0,
        )
        self.assertEqual(res["status"], "pending_human_review")
        self.assertEqual(res["stage_reached"], 3)
        self.assertEqual(res["stored"]["decision"], "pending")

        batch = screen_batch(BatchScreenRequest(symbols=["NVDA", "AMD"], freq="yearly"))
        self.assertEqual(batch["screened_count"], 2)

        with self.assertRaises(HTTPException) as ctx:
            submit_stage3_review(
                Stage3DecisionRequest(
                    symbol="NVDA",
                    classification="halal",
                    reason="   ",
                )
            )
        self.assertEqual(ctx.exception.status_code, 400)

        saved = submit_stage3_review(
            Stage3DecisionRequest(
                symbol="NVDA",
                classification="halal",
                reason="Verified core semiconductor business and ratios.",
                reviewed_by="scholar_1",
            )
        )
        self.assertEqual(saved["stored"]["decision"], "halal")
        self.assertEqual(saved["stored"]["reviewed_by"], "scholar_1")

        db = get_database()
        self.assertIn("NVDA", db["halal"])
        self.assertIn("AMD", db["pending"])
        self.assertGreaterEqual(db["counts"]["halal"], 1)

        raw = get_company_raw("NVDA", freq="quarterly")
        self.assertEqual(raw["symbol"], "NVDA")
        self.assertIn("Total Assets", raw["balance_sheet"]["rows"])
        self.assertIn("Operating Cash Flow", raw["cashflow"]["rows"])

        os.environ["SYNC_ENABLED"] = "false"
        with self.assertRaises(HTTPException) as sync_ctx:
            sync_to_cloudflare_d1()
        self.assertEqual(sync_ctx.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
