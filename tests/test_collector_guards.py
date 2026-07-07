import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from collector import Collector
from engine import Engine


class CollectorSnapshotGuardTest(unittest.TestCase):
    def make_collector(self, raw_dir):
        collector = Collector.__new__(Collector)
        collector.data_raw = Path(raw_dir)
        collector.get_latest_trading_day = lambda: date(2026, 7, 1)
        collector._retry_call = lambda func, *args, **kwargs: pd.DataFrame({
            "序号": [1],
            "板块": ["半导体"],
            "涨跌幅": [1.23],
        })
        return collector

    def test_realtime_snapshot_rejects_non_latest_trading_day(self):
        with TemporaryDirectory() as td:
            collector = self.make_collector(td)

            with self.assertRaises(ValueError):
                collector.fetch_daily_summary("2026-06-30")

            self.assertFalse((Path(td) / "2026-06-30" / "sector_summary.csv").exists())

    def test_realtime_snapshot_rejects_duplicate_content_from_other_date(self):
        with TemporaryDirectory() as td:
            old_dir = Path(td) / "2026-06-30"
            old_dir.mkdir(parents=True)
            existing = pd.DataFrame({"序号": [1], "板块": ["半导体"], "涨跌幅": [1.23]})
            existing.to_csv(old_dir / "sector_summary.csv", index=False, encoding="utf-8-sig")
            collector = self.make_collector(td)

            with self.assertRaises(ValueError):
                collector.fetch_daily_summary("2026-07-01")

            self.assertFalse((Path(td) / "2026-07-01" / "sector_summary.csv").exists())

    def test_first_run_backfill_does_not_fetch_realtime_snapshots_for_history_dates(self):
        collector = Collector.__new__(Collector)
        collector._load_trading_calendar = lambda: {date(2026, 6, 26), date(2026, 6, 29), date(2026, 6, 30)}
        calls = []
        collector.fetch_daily_fund_flow = lambda ds: calls.append(("fund_flow", ds))
        collector.fetch_daily_summary = lambda ds: calls.append(("summary", ds))
        collector.fetch_concept_fund_flow = lambda ds: calls.append(("concept", ds))

        collector._backfill_daily_snapshots(count=2)

        self.assertEqual(calls, [])

    def test_concept_fund_flow_deduplicates_same_industry_before_saving(self):
        with TemporaryDirectory() as td:
            collector = Collector.__new__(Collector)
            collector.data_raw = Path(td)
            collector.get_latest_trading_day = lambda: date(2026, 7, 1)
            collector._retry_call = lambda func, *args, **kwargs: pd.DataFrame({
                "序号": [14, 53, 99],
                "行业": ["氟化工概念", "氟化工概念", "黄金概念"],
                "行业指数": [6609.56, 6604.08, 3594.67],
                "行业-涨跌幅": [1.02, 0.94, 1.08],
                "流入资金": [551.24, 553.21, 274.10],
                "流出资金": [542.04, 544.14, 256.05],
                "净额": [9.21, 9.07, 18.05],
            })

            df = collector.fetch_concept_fund_flow("2026-07-01")
            saved = pd.read_csv(Path(td) / "2026-07-01" / "fund_flow_concept.csv")

            self.assertEqual(df["行业"].tolist(), ["氟化工概念", "黄金概念"])
            self.assertEqual(saved["行业"].tolist(), ["氟化工概念", "黄金概念"])
            self.assertEqual(float(saved.loc[0, "净额"]), 9.21)

    def test_composite_score_deduplicates_before_name_based_merge(self):
        engine = make_engine_for_formula_tests()

        df_cf = pd.DataFrame({
            "行业": ["氟化工概念", "氟化工概念"],
            "类型": ["概念", "概念"],
            "资金流分": [60.0, 59.0],
            "主力净流入率": [0.65, 0.64],
            "连续流入天数": [3, 3],
        })
        df_mom = pd.DataFrame({
            "行业": ["氟化工概念"],
            "短期RPS": [80.0],
            "中期RPS": [70.0],
            "加速度位次": [60.0],
            "短期动量": [5.28],
            "中期动量": [22.07],
            "加速度": [-16.79],
        })
        df_tech = pd.DataFrame({
            "行业": ["氟化工概念"],
            "RSI信号": [1],
            "KDJ信号": [0],
            "MACD信号": [1],
            "ADX信号": [1],
            "MA排列信号": [1],
        })
        df_vp = pd.DataFrame({
            "行业": ["氟化工概念", "氟化工概念"],
            "量价配合可用": [True, True],
            "量价分": [93.0, 92.0],
            "涨跌幅": [1.02, 0.94],
            "量比": [1.09, 1.09],
            "价量配合度": [1, 1],
            "成交量异动": [0.2, 0.2],
        })

        scores = engine._calc_composite(df_cf, df_mom, df_tech, df_vp)

        self.assertEqual(scores["行业"].tolist(), ["氟化工概念"])
        self.assertEqual(float(scores.loc[0, "主力净流入率"]), 0.65)
        self.assertEqual(float(scores.loc[0, "涨跌幅"]), 1.02)


class EngineFormulaCorrectnessTest(unittest.TestCase):
    def test_price_momentum_uses_exact_configured_windows(self):
        engine = make_engine_for_formula_tests()
        closes = [100.0] + [105.0] * 14 + [110.0] * 5 + [121.0]
        hist_df = pd.DataFrame({"收盘价": closes})

        result = engine._calc_price_momentum(hist_df)

        self.assertEqual(result["短期动量"], 10.0)
        self.assertEqual(result["中期动量"], 21.0)
        self.assertEqual(result["加速度"], -11.0)
        self.assertTrue(result["数据充足"])

    def test_composite_score_uses_config_weights_once(self):
        engine = make_engine_for_formula_tests()
        df_cf = pd.DataFrame({
            "行业": ["半导体"],
            "类型": ["行业"],
            "资金流分": [60.0],
            "主力净流入率": [1.0],
            "连续流入天数": [2],
        })
        df_mom = pd.DataFrame({
            "行业": ["半导体"],
            "短期RPS": [80.0],
            "中期RPS": [60.0],
            "加速度位次": [40.0],
            "短期动量": [10.0],
            "中期动量": [21.0],
            "加速度": [-11.0],
        })
        df_tech = pd.DataFrame({
            "行业": ["半导体"],
            "RSI信号": [1],
            "KDJ信号": [0],
            "MACD信号": [-1],
            "ADX信号": [1],
            "MA排列信号": [0],
        })
        df_vp = pd.DataFrame({
            "行业": ["半导体"],
            "量价分": [70.0],
            "涨跌幅": [3.0],
            "量比": [1.2],
            "价量配合度": [1],
            "成交量异动": [0.1],
        })

        scores = engine._calc_composite(df_cf, df_mom, df_tech, df_vp)

        self.assertAlmostEqual(float(scores.loc[0, "动量分"]), 57.2, places=6)
        self.assertAlmostEqual(float(scores.loc[0, "综合得分"]), 61.52, places=6)

    def test_composite_score_preserves_missing_volume_price_flags(self):
        engine = make_engine_for_formula_tests()
        df_cf = pd.DataFrame({
            "行业": ["半导体"],
            "类型": ["行业"],
            "资金流分": [60.0],
            "主力净流入率": [1.0],
            "连续流入天数": [2],
        })
        df_mom = pd.DataFrame({
            "行业": ["半导体"],
            "短期RPS": [80.0],
            "中期RPS": [60.0],
            "加速度位次": [40.0],
            "短期动量": [10.0],
            "中期动量": [21.0],
            "加速度": [-11.0],
        })
        df_tech = pd.DataFrame({
            "行业": ["半导体"],
            "RSI信号": [1],
            "KDJ信号": [0],
            "MACD信号": [-1],
            "ADX信号": [1],
            "MA排列信号": [0],
        })
        df_vp = pd.DataFrame({
            "行业": ["半导体"],
            "量价分": [70.0],
            "涨跌幅": [None],
            "涨跌幅可用": [False],
            "量比": [1.2],
            "价量配合度": [None],
            "量价配合可用": [False],
            "成交量异动": [0.1],
        })

        scores = engine._calc_composite(df_cf, df_mom, df_tech, df_vp)

        self.assertFalse(bool(scores.loc[0, "涨跌幅可用"]))
        self.assertFalse(bool(scores.loc[0, "量价配合可用"]))
        self.assertTrue(pd.isna(scores.loc[0, "涨跌幅"]))
        self.assertTrue(pd.isna(scores.loc[0, "价量配合度"]))

    def test_report_template_displays_missing_volume_price_flags(self):
        template = (ROOT / "src" / "templates" / "report.html").read_text(encoding="utf-8")

        self.assertIn('s.get("涨跌幅可用", True)', template)
        self.assertIn('s.get("量价配合可用", True)', template)
        self.assertIn('<span class="alert alert-warning">缺失</span>', template)

    def test_volume_price_keeps_missing_change_blank_instead_of_known_zero(self):
        engine = make_engine_for_formula_tests()
        merged = pd.DataFrame({
            "行业": ["缺失板块"],
            "类型": ["行业"],
            "总成交量": [None],
        })

        result = engine._calc_volume_price(merged, [])

        self.assertTrue(pd.isna(result.loc[0, "涨跌幅"]))
        self.assertFalse(bool(result.loc[0, "涨跌幅可用"]))
        self.assertTrue(pd.isna(result.loc[0, "价量配合度"]))
        self.assertFalse(bool(result.loc[0, "量价配合可用"]))
        self.assertEqual(float(result.loc[0, "配合度归一化"]), 50.0)
        self.assertEqual(float(result.loc[0, "量价分"]), 50.0)


def make_engine_for_formula_tests():
    engine = Engine.__new__(Engine)
    engine.short_win = 5
    engine.medium_win = 20
    engine.vol_ratio_win = 5
    engine.vol_anomaly_win = 20
    engine.w = {"capital_flow": 0.4, "momentum": 0.35, "volume_price": 0.25}
    engine.pmw = {"short_rps": 0.35, "medium_rps": 0.25, "acceleration_rank": 0.4}
    engine.mw = {"price_momentum": 0.55, "tech_confirm": 0.45}
    engine.tcw = {"rsi_signal": 0.2, "kdj_signal": 0.2, "macd_signal": 0.2, "adx_signal": 0.2, "ma_signal": 0.2}
    engine.vpw = {"volume_ratio_rank": 0.4, "coordination_norm": 0.3, "turnover_anomaly_rank": 0.3}
    return engine


if __name__ == "__main__":
    unittest.main()
