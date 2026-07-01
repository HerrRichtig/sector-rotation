"""
backtest.py - Evaluate scoring reliability by simulating trades
Filters momentum-positive sectors, then selects top-N / bottom-N by score
"""
import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def setup_logging():
    logger = logging.getLogger("backtest")
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.handlers.clear()
    logger.addHandler(handler)
    return logger


logger = setup_logging()
PROJECT_ROOT = Path(__file__).parent.parent


class Backtester:
    def __init__(self):
        self.raw_dir = PROJECT_ROOT / "data" / "raw"
        self.history_dir = PROJECT_ROOT / "data" / "history"
        self.backtest_dir = PROJECT_ROOT / "data" / "backtest"

    @staticmethod
    def has_momentum(s):
        return s.get("动量分") is not None

    def _load_history_return(self, sector_name, score_date, next_date):
        matches = list(self.history_dir.glob(f"*_{sector_name}.csv"))
        if not matches:
            return None
        df = pd.read_csv(matches[0], parse_dates=["日期"])
        df = df.sort_values("日期")
        score_dt = pd.to_datetime(score_date)
        next_dt = pd.to_datetime(next_date)
        score_rows = df[df["日期"] == score_dt]
        next_rows = df[df["日期"] == next_dt]
        if score_rows.empty or next_rows.empty:
            return None
        score_close = float(score_rows.iloc[-1]["收盘价"])
        next_close = float(next_rows.iloc[-1]["收盘价"])
        if score_close <= 0:
            return None
        return round((next_close / score_close - 1) * 100, 6)

    def load_returns_map(self, score_date, next_date):
        ret_map = {}
        for hist_file in self.history_dir.glob("*.csv"):
            sector_name = hist_file.stem.split("_", 1)[1] if "_" in hist_file.stem else hist_file.stem
            value = self._load_history_return(sector_name, score_date, next_date)
            if value is not None:
                ret_map[sector_name] = value
        return ret_map

    def run(self, top_n=5):
        raw_dates = sorted([d.name for d in self.raw_dir.iterdir()
                            if d.is_dir() and (d / "sector_summary.csv").exists()])
        score_dates = sorted([d.name for d in self.history_dir.iterdir()
                              if d.is_dir() and (d / "scores.json").exists()])

        if len(score_dates) < 2:
            logger.error("Need at least 2 scored dates for backtesting")
            return None

        trade_rounds = []
        for i in range(len(score_dates) - 1):
            score_date = score_dates[i]
            next_date = raw_dates[raw_dates.index(score_date) + 1] if score_date in raw_dates else None
            if next_date is None or next_date not in raw_dates:
                continue
            trade_rounds.append((score_date, next_date))

        if len(trade_rounds) < 1:
            logger.error(f"Only {len(trade_rounds)} valid trade rounds, need >= 1")
            return None

        logger.info(f"Backtesting {len(trade_rounds)} rounds (momentum-positive only, from 2026-06-26)")

        top_cum = 1.0
        bot_cum = 1.0
        bench_cum = 1.0

        top_returns = []
        bot_returns = []
        bench_returns = []
        dates_chart = []
        pool_sizes = []

        for score_date, next_date in trade_rounds:
            if next_date < "2026-06-26":
                continue
            if not dates_chart:
                top_returns = [1.0]
                bot_returns = [1.0]
                bench_returns = [1.0]
                dates_chart = [score_date]
            scores_path = self.history_dir / score_date / "scores.json"

            if not scores_path.exists():
                continue

            with open(scores_path, "r", encoding="utf-8") as f:
                scores = json.load(f)

            ret_map = self.load_returns_map(score_date, next_date)
            if not ret_map:
                logger.warning(f"No historical close returns for {score_date} -> {next_date}, skipped")
                continue

            mom_pool = [s for s in scores
                        if s.get("综合得分") is not None
                        and s["行业"] in ret_map
                        and self.has_momentum(s)]

            if len(mom_pool) < top_n * 2:
                continue

            mom_scores = [s.get("动量分", 0) or 0 for s in mom_pool]
            median_mom = np.median(mom_scores)
            mom_pool = [s for s in mom_pool if (s.get("动量分") or 0) > median_mom]

            if len(mom_pool) < top_n * 2:
                continue

            pool_sizes.append(len(mom_pool))
            mom_pool.sort(key=lambda x: x["综合得分"], reverse=True)

            top = mom_pool[:top_n]
            bot = mom_pool[-top_n:]

            top_ret = np.mean([ret_map.get(s["行业"], 0) for s in top])
            bot_ret = np.mean([ret_map.get(s["行业"], 0) for s in bot])
            bench_ret = np.mean([ret_map.get(s["行业"], 0) for s in mom_pool])

            top_cum *= (1 + top_ret / 100)
            bot_cum *= (1 + bot_ret / 100)
            bench_cum *= (1 + bench_ret / 100)

            top_returns.append(round(top_cum, 4))
            bot_returns.append(round(bot_cum, 4))
            bench_returns.append(round(bench_cum, 4))
            dates_chart.append(next_date)

            results = locals().get("_results_collector", None)

        if len(dates_chart) < 2:
            logger.error("Insufficient backtest rounds for chart")
            return None

        final_top = round((top_cum - 1) * 100, 2)
        final_bot = round((bot_cum - 1) * 100, 2)
        final_bench = round((bench_cum - 1) * 100, 2)

        avg_pool = round(np.mean(pool_sizes), 0) if pool_sizes else 0
        logger.info(f"Momentum pool avg {avg_pool} sectors | Top5={final_top}% | Bot5={final_bot}% | Bench={final_bench}%")

        top_rel = [round(t / b - 1, 4) for t, b in zip(top_returns, bench_returns)]
        bot_rel = [round(bt / b - 1, 4) for bt, b in zip(bot_returns, bench_returns)]

        self.backtest_dir.mkdir(parents=True, exist_ok=True)
        output = {
            "top_n": top_n,
            "dates": dates_chart,
            "top_returns": top_returns,
            "bot_returns": bot_returns,
            "bench_returns": bench_returns,
            "top_relative": top_rel,
            "bot_relative": bot_rel,
            "final_top": final_top,
            "final_bot": final_bot,
            "final_bench": final_bench,
            "avg_pool_size": avg_pool,
        }
        out_file = self.backtest_dir / "backtest_result.json"
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        logger.info(f"Backtest saved: {out_file}")

        try:
            from simtrader import SimTrader
            st = SimTrader()
            st.run()
        except Exception as e:
            logger.warning(f"SimTrader failed (non-critical): {e}")

        return output


if __name__ == "__main__":
    bt = Backtester()
    bt.run(top_n=5)
