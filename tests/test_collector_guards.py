import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from collector import Collector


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


if __name__ == "__main__":
    unittest.main()
