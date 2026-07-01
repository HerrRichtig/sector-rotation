import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from backtest import Backtester


class BacktesterHistoryReturnTest(unittest.TestCase):
    def test_return_map_uses_history_close_prices_instead_of_raw_snapshot_change(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            raw_dir = root / "raw"
            history_dir = root / "history"
            backtest_dir = root / "backtest"
            (raw_dir / "2026-06-26").mkdir(parents=True)
            (raw_dir / "2026-06-27").mkdir(parents=True)
            (history_dir / "2026-06-26").mkdir(parents=True)
            (history_dir / "2026-06-27").mkdir(parents=True)

            pd.DataFrame({"板块": ["半导体"], "涨跌幅": [99.0]}).to_csv(
                raw_dir / "2026-06-27" / "sector_summary.csv",
                index=False,
                encoding="utf-8-sig",
            )
            pd.DataFrame({"板块": ["半导体"], "涨跌幅": [0.0]}).to_csv(
                raw_dir / "2026-06-26" / "sector_summary.csv",
                index=False,
                encoding="utf-8-sig",
            )
            scores = [{"行业": "半导体", "综合得分": 80, "动量分": 60}]
            (history_dir / "2026-06-26" / "scores.json").write_text(
                json.dumps(scores, ensure_ascii=False),
                encoding="utf-8",
            )
            (history_dir / "2026-06-27" / "scores.json").write_text(
                json.dumps(scores, ensure_ascii=False),
                encoding="utf-8",
            )
            pd.DataFrame({
                "日期": ["2026-06-26", "2026-06-27"],
                "收盘价": [100.0, 110.0],
            }).to_csv(history_dir / "881121_半导体.csv", index=False, encoding="utf-8-sig")

            bt = Backtester()
            bt.raw_dir = raw_dir
            bt.history_dir = history_dir
            bt.backtest_dir = backtest_dir

            ret_map = bt.load_returns_map("2026-06-26", "2026-06-27")

            self.assertEqual(ret_map, {"半导体": 10.0})


if __name__ == "__main__":
    unittest.main()
