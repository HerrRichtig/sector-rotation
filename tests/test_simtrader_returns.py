import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from simtrader import SimTrader


class SimTraderHistoryReturnTest(unittest.TestCase):
    def test_return_map_uses_history_close_prices_instead_of_raw_snapshot_change(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            raw_dir = root / "raw"
            history_dir = root / "history"
            backtest_dir = root / "backtest"
            backtest_dir.mkdir(parents=True)
            (raw_dir / "2026-06-27").mkdir(parents=True)
            history_dir.mkdir(parents=True)
            pd.DataFrame({"板块": ["半导体"], "涨跌幅": [99.0]}).to_csv(
                raw_dir / "2026-06-27" / "sector_summary.csv",
                index=False,
                encoding="utf-8-sig",
            )
            pd.DataFrame({
                "日期": ["2026-06-26", "2026-06-27"],
                "收盘价": [100.0, 110.0],
            }).to_csv(history_dir / "881121_半导体.csv", index=False, encoding="utf-8-sig")

            st = SimTrader()
            st.raw_dir = raw_dir
            st.history_dir = history_dir
            st.backtest_dir = backtest_dir

            ret_map = st.load_returns_map("2026-06-26", "2026-06-27")

            self.assertEqual(ret_map, {"半导体": 10.0})

    def test_holding_pnl_uses_market_value_over_cost_basis(self):
        st = SimTrader()
        holding = {
            "market_value": 120.0,
            "cost_basis": 100.0,
            "invested": 90.0,
        }

        self.assertEqual(st.calc_holding_pnl_pct(holding), 20.0)

    def test_holding_detail_period_chart_uses_daily_return_not_cumulative_pnl(self):
        template = (ROOT / "src" / "templates" / "report.html").read_text(encoding="utf-8")

        self.assertIn("var periodPcts = entries.map(function(e) { return e.daily_return_pct", template)
        self.assertIn("data: d.periodPcts", template)
        self.assertNotIn("var pnlPcts = entries.map(function(e) { return e.pnl_pct", template)

    def test_run_falls_back_to_raw_summary_when_history_current_date_is_missing(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            raw_dir = root / "raw"
            history_dir = root / "history"
            backtest_dir = root / "backtest"
            backtest_dir.mkdir(parents=True)
            for d, chg in [("2026-06-26", 0.0), ("2026-06-29", 5.5)]:
                (raw_dir / d).mkdir(parents=True)
                (history_dir / d).mkdir(parents=True)
                pd.DataFrame({"板块": ["半导体"], "涨跌幅": [chg]}).to_csv(
                    raw_dir / d / "sector_summary.csv",
                    index=False,
                    encoding="utf-8-sig",
                )
                scores = [{
                    "行业": "半导体",
                    "综合得分": 80,
                    "动量分": 80,
                    "ADX": 30,
                    "RSI": 50,
                    "资金流分": 70,
                }]
                (history_dir / d / "scores.json").write_text(
                    __import__("json").dumps(scores, ensure_ascii=False),
                    encoding="utf-8",
                )
            pd.DataFrame({
                "日期": ["2026-06-26"],
                "收盘价": [100.0],
            }).to_csv(history_dir / "881121_半导体.csv", index=False, encoding="utf-8-sig")

            st = SimTrader()
            st.raw_dir = raw_dir
            st.history_dir = history_dir
            st.backtest_dir = backtest_dir
            result = st.run()
            latest_holding = result["trade_log"][-1]["holdings"][0]

            self.assertTrue(latest_holding["return_available"])
            self.assertEqual(latest_holding["daily_return_pct"], 5.5)
            self.assertEqual(result["trade_log"][-1]["missing_returns"], [])
            self.assertTrue(result["trade_log"][-1]["used_raw_return_fallback"])

    def test_run_marks_missing_daily_return_when_history_and_raw_fallback_are_missing(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            raw_dir = root / "raw"
            history_dir = root / "history"
            backtest_dir = root / "backtest"
            backtest_dir.mkdir(parents=True)
            for d in ["2026-06-26", "2026-06-29"]:
                (raw_dir / d).mkdir(parents=True)
                (history_dir / d).mkdir(parents=True)
                pd.DataFrame({"板块": [], "涨跌幅": []}).to_csv(
                    raw_dir / d / "sector_summary.csv",
                    index=False,
                    encoding="utf-8-sig",
                )
                scores = [{
                    "行业": "半导体",
                    "综合得分": 80,
                    "动量分": 80,
                    "ADX": 30,
                    "RSI": 50,
                    "资金流分": 70,
                }]
                (history_dir / d / "scores.json").write_text(
                    __import__("json").dumps(scores, ensure_ascii=False),
                    encoding="utf-8",
                )
            pd.DataFrame({
                "日期": ["2026-06-26"],
                "收盘价": [100.0],
            }).to_csv(history_dir / "881121_半导体.csv", index=False, encoding="utf-8-sig")

            st = SimTrader()
            st.raw_dir = raw_dir
            st.history_dir = history_dir
            st.backtest_dir = backtest_dir
            result = st.run()
            latest_holding = result["trade_log"][-1]["holdings"][0]

            self.assertFalse(latest_holding["return_available"])
            self.assertIsNone(latest_holding["daily_return_pct"])
            self.assertIn("半导体", result["trade_log"][-1]["missing_returns"])


if __name__ == "__main__":
    unittest.main()
