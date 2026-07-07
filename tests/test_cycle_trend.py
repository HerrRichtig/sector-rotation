import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cycle_trend import CycleTrendModel


class CycleTrendModelTest(unittest.TestCase):
    def make_model(self, history_dir, backtest_dir):
        model = CycleTrendModel()
        model.history_dir = Path(history_dir)
        model.backtest_dir = Path(backtest_dir)
        return model

    def test_window_evaluation_confirms_trend_without_trade_timing(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            history_dir = root / "history"
            backtest_dir = root / "backtest"
            history_dir.mkdir()
            prices = [100, 102, 104, 106, 110] + [111] * 14 + [121]
            pd.DataFrame({
                "日期": pd.date_range("2026-01-01", periods=20, freq="D").strftime("%Y-%m-%d"),
                "开盘价": prices,
                "收盘价": prices,
                "最高价": [p + 1 for p in prices],
                "最低价": [p - 1 for p in prices],
                "成交量": [1000] * 20,
            }).to_csv(history_dir / "881121_半导体.csv", index=False, encoding="utf-8-sig")

            model = self.make_model(history_dir, backtest_dir)
            result = model.evaluate_sector(history_dir / "881121_半导体.csv")

            self.assertEqual(result["window_start"], "2026-01-01")
            self.assertEqual(result["window_end"], "2026-01-20")
            self.assertEqual(result["stage_scores"].keys(), {"3", "5", "7", "9"})
            self.assertIn("trend_score", result)
            self.assertIn("trend_state", result)
            self.assertNotIn("entry_close", result)
            self.assertNotIn("exit_close", result)
            self.assertNotIn("holding_return_pct", result)

    def test_progressive_trend_score_uses_expanding_windows_and_dynamic_weights(self):
        model = CycleTrendModel()

        progressive = model.calc_progressive_trend_score({
            3: {"kdj_score": 80, "rsi_score": 40},
            5: {"kdj_score": 70, "rsi_score": 50},
            7: {"kdj_score": 60, "rsi_score": 70},
            9: {"kdj_score": 50, "rsi_score": 90, "rsi": 85},
        })

        self.assertEqual(progressive["stage_scores"]["3"]["stage_score"], 72.0)
        self.assertEqual(progressive["stage_scores"]["5"]["stage_score"], 64.0)
        self.assertEqual(progressive["stage_scores"]["7"]["stage_score"], 64.5)
        self.assertEqual(progressive["stage_scores"]["9"]["stage_score"], 74.0)
        self.assertEqual(progressive["base_trend_score"], 68.72)
        self.assertEqual(progressive["accumulation_bonus"], 9.0)
        self.assertEqual(progressive["risk_adjustment"], -5.0)
        self.assertEqual(progressive["trend_score"], 72.72)
        self.assertEqual(progressive["progression_state"], "后期增强")
        self.assertEqual(progressive["risk_state"], "明显过热")
        self.assertEqual(progressive["stage_scores"]["3"]["weights"], {"KDJ": 0.8, "RSI": 0.2})
        self.assertEqual(progressive["stage_scores"]["9"]["weights"], {"KDJ": 0.4, "RSI": 0.6})
        self.assertEqual(model.classify_trend(82), "强上涨趋势")
        self.assertEqual(model.classify_trend(72), "上涨趋势确认")
        self.assertEqual(model.classify_trend(60), "趋势观察")
        self.assertEqual(model.classify_trend(54.9), "趋势不成立")

    def test_reporter_loads_cycle_trend_context(self):
        from reporter import Reporter

        with TemporaryDirectory() as td:
            root = Path(td)
            backtest_dir = root / "data" / "backtest"
            backtest_dir.mkdir(parents=True)
            (backtest_dir / "cycle_trend_result.json").write_text(json.dumps({
                "window_days": 20,
                "progressive_windows": [3, 5, 7, 9],
                "stage_weights": {"3": {"KDJ": 0.8, "RSI": 0.2}, "5": {"KDJ": 0.7, "RSI": 0.3}, "7": {"KDJ": 0.55, "RSI": 0.45}, "9": {"KDJ": 0.4, "RSI": 0.6}},
                "confirmed_records": 1,
                "observed_records": 1,
                "records": [{
                    "sector": "半导体",
                    "base_trend_score": 67,
                    "accumulation_bonus": 10,
                    "risk_adjustment": -2,
                    "trend_score": 75,
                    "trend_state": "上涨趋势确认",
                    "progression_state": "持续增强",
                    "risk_state": "短期过热",
                    "stage_scores": {"3": {"stage_score": 70}, "5": {"stage_score": 72}, "7": {"stage_score": 73}, "9": {"stage_score": 74}}, 
                }],
            }, ensure_ascii=False), encoding="utf-8")

            reporter = Reporter()
            reporter.project_root = root
            ctx = reporter.load_cycle_trend_context()

            self.assertTrue(ctx["has_cycle_trend"])
            self.assertEqual(ctx["cycle_window_days"], 20)
            self.assertEqual(ctx["cycle_progressive_windows"], [3, 5, 7, 9])
            self.assertEqual(ctx["cycle_confirmed_records"], 1)
            self.assertEqual(ctx["cycle_observed_records"], 1)
            self.assertEqual(ctx["cycle_top_records"][0]["sector"], "半导体")

    def test_report_template_has_cycle_trend_panel(self):
        template = (ROOT / "src" / "templates" / "report.html").read_text(encoding="utf-8")

        self.assertIn("20日周期趋势模型", template)
        self.assertIn("cycle_top_records", template)
        self.assertIn("has_cycle_trend", template)

    def test_rolling_scan_creates_all_twenty_day_windows_and_latest_record(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            history_dir = root / "history"
            backtest_dir = root / "backtest"
            history_dir.mkdir()
            prices = [100 + i for i in range(47)]
            pd.DataFrame({
                "日期": pd.date_range("2026-01-01", periods=47, freq="D").strftime("%Y-%m-%d"),
                "开盘价": prices,
                "收盘价": prices,
                "最高价": [p + 1 for p in prices],
                "最低价": [p - 1 for p in prices],
                "成交量": [1000] * 47,
            }).to_csv(history_dir / "881121_半导体.csv", index=False, encoding="utf-8-sig")

            model = self.make_model(history_dir, backtest_dir)
            output = model.run()

            self.assertEqual(output["total_sectors"], 1)
            self.assertEqual(output["total_rolling_windows"], 28)
            self.assertEqual(len(output["rolling_records"]), 28)
            self.assertEqual(len(output["latest_records"]), 1)
            self.assertEqual(output["rolling_records"][0]["window_start"], "2026-01-01")
            self.assertEqual(output["rolling_records"][0]["window_end"], "2026-01-20")
            self.assertEqual(output["rolling_records"][-1]["window_start"], "2026-01-28")
            self.assertEqual(output["rolling_records"][-1]["window_end"], "2026-02-16")
            self.assertEqual(output["latest_records"][0]["window_end"], "2026-02-16")
            self.assertIn("trend_score", output["rolling_records"][0])
            self.assertNotIn("holding_return_pct", output["rolling_records"][0])

    def test_semiconductor_june_labeled_trend_is_confirmed(self):
        model = CycleTrendModel()
        record = model.evaluate_sector_windows(ROOT / "data" / "history" / "881121_半导体.csv")
        matching = [
            r for r in record
            if r["window_start"] <= "2026-06-08" and r["window_end"] >= "2026-06-29"
        ]

        self.assertTrue(matching)
        best = max(matching, key=lambda x: x["trend_score"])
        self.assertGreaterEqual(best["trend_score"], 70)
        self.assertIn(best["trend_state"], {"上涨趋势确认", "强上涨趋势"})
        self.assertGreaterEqual(best["price_trend_score"], 30)
        self.assertLessEqual(best["best_start_date"], "2026-06-08")
        self.assertGreaterEqual(best["window_end"], "2026-06-29")
        self.assertTrue(any(r["stage_scores"]["9"]["rsi_score"] >= 50 for r in matching if r["success"]))
        self.assertIn("first_observe_date", best)
        self.assertIn("first_confirm_date", best)
        self.assertIn("forward_return_pct", best)
        self.assertIn("success", best)
        self.assertGreater(best["forward_return_pct"], 0)
        self.assertTrue(best["success"])
        self.assertGreaterEqual(best["first_confirm_date"], best["best_start_date"])
        self.assertLessEqual(best["first_confirm_date"], best["window_end"])

    def test_threshold_analysis_groups_signal_quality_by_score_floor(self):
        records = [
            {"trend_score": 72, "success": True, "forward_return_pct": 3.0, "first_confirm_date": "2026-01-05", "window_start": "2026-01-01"},
            {"trend_score": 82, "success": False, "forward_return_pct": -2.0, "first_confirm_date": "2026-01-06", "window_start": "2026-01-01"},
            {"trend_score": 91, "success": True, "forward_return_pct": 5.0, "first_confirm_date": "2026-01-04", "window_start": "2026-01-01"},
        ]

        analysis = CycleTrendModel.calc_threshold_analysis(records, thresholds=[70, 80, 90])

        self.assertEqual(analysis[0]["threshold"], 70)
        self.assertEqual(analysis[0]["sample_count"], 3)
        self.assertEqual(analysis[0]["success_count"], 2)
        self.assertEqual(analysis[0]["success_rate"], 66.67)
        self.assertEqual(analysis[0]["avg_forward_return_pct"], 2.0)
        self.assertEqual(analysis[0]["max_loss_pct"], -2.0)
        self.assertEqual(analysis[0]["avg_confirm_offset_days"], 4.0)
        self.assertEqual(analysis[2]["threshold"], 90)
        self.assertEqual(analysis[2]["sample_count"], 1)
        self.assertEqual(analysis[2]["success_rate"], 100.0)

    def test_run_writes_cycle_trend_result_without_touching_old_outputs(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            history_dir = root / "history"
            backtest_dir = root / "backtest"
            history_dir.mkdir()
            backtest_dir.mkdir()
            old_backtest = backtest_dir / "backtest_result.json"
            old_simtrade = backtest_dir / "simtrade_result.json"
            old_backtest.write_text('{"old": true}', encoding="utf-8")
            old_simtrade.write_text('{"old": true}', encoding="utf-8")
            prices = [100 + i for i in range(20)]
            pd.DataFrame({
                "日期": pd.date_range("2026-01-01", periods=20, freq="D").strftime("%Y-%m-%d"),
                "开盘价": prices,
                "收盘价": prices,
                "最高价": [p + 1 for p in prices],
                "最低价": [p - 1 for p in prices],
                "成交量": [1000] * 20,
            }).to_csv(history_dir / "881121_半导体.csv", index=False, encoding="utf-8-sig")

            model = self.make_model(history_dir, backtest_dir)
            output = model.run()

            result_path = backtest_dir / "cycle_trend_result.json"
            self.assertTrue(result_path.exists())
            saved = json.loads(result_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["window_days"], 20)
            self.assertEqual(saved["progressive_windows"], [3, 5, 7, 9])
            self.assertEqual(saved["stage_weights"], {"3": {"KDJ": 0.8, "RSI": 0.2}, "5": {"KDJ": 0.7, "RSI": 0.3}, "7": {"KDJ": 0.55, "RSI": 0.45}, "9": {"KDJ": 0.4, "RSI": 0.6}})
            self.assertIn("trend_score", output["records"][0])
            self.assertNotIn("holding_return_pct", output["records"][0])
            self.assertEqual(len(output["records"]), 1)
            self.assertEqual(old_backtest.read_text(encoding="utf-8"), '{"old": true}')
            self.assertEqual(old_simtrade.read_text(encoding="utf-8"), '{"old": true}')


if __name__ == "__main__":
    unittest.main()
