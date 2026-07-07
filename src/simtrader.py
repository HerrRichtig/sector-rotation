"""
simtrader.py - ETF Simulated Trading Engine (价值投资)
Unified 20-position cap, day-1 3-entry, daily ≤2 new entries,
tiered trailing stop with progressive credibility scoring.
"""
import json
import logging
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from etf_map import SECTOR_ETF_MAP


def setup_logging():
    logger = logging.getLogger("simtrader")
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.handlers.clear()
    logger.addHandler(handler)
    return logger


logger = setup_logging()
PROJECT_ROOT = Path(__file__).parent.parent


def get_etf_for_sector(sector_name):
    etfs = SECTOR_ETF_MAP.get(sector_name, [])
    if etfs:
        return etfs[0]
    return None


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))


class SimTrader:
    MAX_POSITION = 1_000_000
    MAX_POSITIONS = 20
    DAY1_ENTRY_COUNT = 3
    MAX_DAILY_NEW_POSITIONS = 2
    ENTRY_RATIO = 0.30
    MAX_DAILY_ADJUST_RATIO = 0.10
    STOP_LOSS_RATIO = 0.90
    HIGH_TIER_STOP_RATIO = 0.85
    TRIM_RATIO = 0.50
    PROFIT_TIER_LOW = 0.30
    PROFIT_TIER_HIGH = 0.80
    CRED_STOP_PENALTY = 10
    CRED_FIRST_PROFIT_BONUS = 5
    CRED_EXTRA_PROFIT_BONUS = 1
    CRED_PROFIT_STEP = 0.05
    ODDS_FLOOR = 0.3
    ODDS_CAP = 3.0

    def __init__(self):
        self.history_dir = PROJECT_ROOT / "data" / "history"
        self.raw_dir = PROJECT_ROOT / "data" / "raw"
        self.backtest_dir = PROJECT_ROOT / "data" / "backtest"
        self.initial_capital = self.MAX_POSITION * self.MAX_POSITIONS

    def load_scores_for_date(self, date_str):
        scores_path = self.history_dir / date_str / "scores.json"
        if not scores_path.exists():
            return []
        with open(scores_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _load_history_return(self, sector_name, prev_date, date_str):
        matches = list(self.history_dir.glob(f"*_{sector_name}.csv"))
        if not matches:
            return None
        df = pd.read_csv(matches[0], parse_dates=["日期"])
        df = df.sort_values("日期")
        prev_dt = pd.to_datetime(prev_date)
        current_dt = pd.to_datetime(date_str)
        prev_rows = df[df["日期"] == prev_dt]
        current_rows = df[df["日期"] == current_dt]
        if prev_rows.empty or current_rows.empty:
            return None
        prev_close = float(prev_rows.iloc[-1]["收盘价"])
        current_close = float(current_rows.iloc[-1]["收盘价"])
        if prev_close <= 0:
            return None
        return round((current_close / prev_close - 1) * 100, 6)

    def load_raw_summary_return_map(self, date_str):
        ret_map = {}
        for filename in ["sector_summary.csv", "fund_flow_concept.csv"]:
            raw_file = self.raw_dir / date_str / filename
            if not raw_file.exists():
                continue
            df = pd.read_csv(raw_file)
            name_col = "板块" if "板块" in df.columns else "行业" if "行业" in df.columns else None
            if name_col is None or "涨跌幅" not in df.columns:
                continue
            for _, row in df.iterrows():
                name = str(row.get(name_col, "")).strip()
                if not name:
                    continue
                try:
                    ret_map[name] = round(float(row.get("涨跌幅")), 6)
                except (TypeError, ValueError):
                    continue
        return ret_map

    def load_returns_map(self, prev_date, date_str):
        ret_map = {}
        raw_map = self.load_raw_summary_return_map(date_str)
        self.raw_return_fallbacks = set()
        for hist_file in self.history_dir.glob("*.csv"):
            sector_name = hist_file.stem.split("_", 1)[1] if "_" in hist_file.stem else hist_file.stem
            value = self._load_history_return(sector_name, prev_date, date_str)
            if value is None and sector_name in raw_map:
                value = raw_map[sector_name]
                self.raw_return_fallbacks.add(sector_name)
            if value is not None:
                ret_map[sector_name] = value
        return ret_map

    def select_candidates(self, scores, held_names, n):
        candidates = []
        for s in scores:
            name = s["行业"]
            if name in held_names:
                continue
            if get_etf_for_sector(name) is None:
                continue
            composite = s.get("综合得分") or 0
            mom = s.get("动量分") or 0
            short_rps = s.get("短期RPS排名") or 999
            rps_norm = max(0, 1 - short_rps / max(len(scores), 1))
            unified_score = composite * 0.4 + mom * 0.3 + rps_norm * 100 * 0.3
            candidates.append((name, unified_score, s))
        candidates.sort(key=lambda x: x[1], reverse=True)
        return candidates[:n]

    def calc_odds(self, s):
        composite = (s.get("综合得分") or 0) / 100
        mom = (s.get("动量分") or 0) / 100
        adx = (s.get("ADX") or 20) / 50
        rsi = s.get("RSI") or 50
        cf = (s.get("资金流分") or 0) / 100
        odds = composite * 0.3 + mom * 0.25 + adx * 0.25 + ((100 - rsi) / 50) * cf * 0.2
        return _clamp(odds, self.ODDS_FLOOR, self.ODDS_CAP)

    @staticmethod
    def calc_holding_pnl_pct(holding):
        cost_basis = float(holding.get("cost_basis", 0) or 0)
        if cost_basis <= 0:
            return 0.0
        market_value = float(holding.get("market_value", holding.get("invested", 0)) or 0)
        return round((market_value / cost_basis - 1) * 100, 2)

    def run(self):
        score_dates = sorted([d.name for d in self.history_dir.iterdir()
                              if d.is_dir() and (d / "scores.json").exists()])
        raw_dates = sorted([d.name for d in self.raw_dir.iterdir()
                            if d.is_dir() and (d / "sector_summary.csv").exists()])

        trade_dates = [d for d in score_dates if d in raw_dates and d >= "2026-06-26"]
        if len(trade_dates) < 2:
            logger.error(f"Need >= 2 valid trade dates, got {len(trade_dates)}")
            return None

        logger.info(f"Simulated trading from {trade_dates[0]} to {trade_dates[-1]} ({len(trade_dates)} days)")

        holdings = {}
        cash = float(self.initial_capital)
        total_invested = 0.0
        credibility = 100
        nav_series = []
        cred_series = []
        dates_series = []
        stop_loss_events = []
        trim_events = []
        trade_log = []

        for i, date_str in enumerate(trade_dates):
            scores = self.load_scores_for_date(date_str)
            if not scores:
                continue

            name_set = {s["行业"] for s in scores}

            today_return = 0.0
            missing_returns = []
            raw_return_fallbacks = set()
            ret_map = self.load_returns_map(trade_dates[i - 1], date_str) if i > 0 else {}
            if i > 0:
                raw_return_fallbacks = set(getattr(self, "raw_return_fallbacks", set()))
            for name in list(holdings.keys()):
                h = holdings[name]
                if i > 0 and name not in ret_map:
                    chg_pct = 0
                    h["return_available"] = False
                    h["daily_return_pct"] = None
                    missing_returns.append(name)
                else:
                    chg_pct = ret_map.get(name, 0)
                    h["return_available"] = True
                    h["daily_return_pct"] = round(chg_pct, 6)

                h["market_value"] *= (1 + chg_pct / 100)
                h["market_peak"] = max(h["market_peak"], h["market_value"])
                h["invested"] *= (1 + chg_pct / 100)
                today_return += h["invested"] * (chg_pct / 100)

            held_set = set(holdings.keys())

            if i == 0:
                new_positions = self.DAY1_ENTRY_COUNT
            else:
                new_positions = self.MAX_DAILY_NEW_POSITIONS

            if len(holdings) < self.MAX_POSITIONS:
                slots_needed = min(new_positions, self.MAX_POSITIONS - len(holdings))
                if slots_needed > 0:
                    candidates = self.select_candidates(scores, held_set, slots_needed)
                    for name, _, s in candidates:
                        etf = get_etf_for_sector(name)
                        if etf is None:
                            continue
                        odds = self.calc_odds(s)
                        invest = self.MAX_POSITION * odds * self.ENTRY_RATIO
                        invest = min(invest, self.MAX_POSITION)
                        holdings[name] = {
                            "sector": name,
                            "etf_code": etf["code"],
                            "etf_name": etf["name"],
                            "invested": invest,
                            "cost_basis": invest,
                            "market_value": invest,
                            "market_peak": invest,
                            "entry_market_value": invest,
                            "entry_date": date_str,
                            "odds": round(odds, 2),
                            "return_available": True,
                            "daily_return_pct": 0.0,
                        }
                        cash -= invest
                        held_set.add(name)
                        logger.info(f"  ENTRY: {name} via {etf['code']} invest={invest:.0f} odds={odds:.2f}")

            for name, h in list(holdings.items()):
                match = [s for s in scores if s["行业"] == name]
                if match:
                    s = match[0]
                    new_odds = self.calc_odds(s)
                    prev_odds = h.get("odds", 1.0)
                    odds_delta = new_odds - prev_odds
                    adjust = _clamp(odds_delta * self.MAX_POSITION * 0.2,
                                    -self.MAX_POSITION * self.MAX_DAILY_ADJUST_RATIO,
                                    self.MAX_POSITION * self.MAX_DAILY_ADJUST_RATIO)
                    new_invest = _clamp(h["invested"] + adjust, 0, self.MAX_POSITION)
                    actual_adjust = new_invest - h["invested"]
                    cash -= actual_adjust
                    h["invested"] = new_invest
                    h["cost_basis"] += actual_adjust
                    h["odds"] = round(new_odds, 2)

            for name in list(holdings.keys()):
                h = holdings[name]
                profit_rate = h["market_value"] / h["entry_market_value"] - 1
                pct_from_peak = (h["market_value"] / h["market_peak"] - 1) * 100

                if profit_rate >= self.PROFIT_TIER_HIGH:
                    if h["market_value"] < h["market_peak"] * self.HIGH_TIER_STOP_RATIO:
                        loss_pct = (h["market_value"] / h["market_peak"] - 1) * 100
                        loss_amount = h["invested"] - h["cost_basis"]
                        stop_loss_events.append({
                            "date": date_str,
                            "sector": name,
                            "etf": h["etf_code"],
                            "type": "full",
                            "reason": "高盈利区 −15%回撤清仓",
                            "profit_rate": round(profit_rate * 100, 2),
                            "loss_pct": round(loss_pct, 2),
                            "loss_amount": round(loss_amount, 2),
                            "market_peak": round(h["market_peak"], 2),
                            "cost_basis": round(h["cost_basis"], 2),
                            "remaining_value": 0,
                        })
                        credibility = max(0, credibility - self.CRED_STOP_PENALTY)
                        cash += h["invested"]
                        del holdings[name]
                        logger.info(f"  HIGH STOP: {name} at {date_str}, profit={profit_rate*100:.1f}%, loss={loss_pct:.1f}%")
                    else:
                        h["pct_from_market_peak"] = round(pct_from_peak, 2)
                elif profit_rate >= self.PROFIT_TIER_LOW:
                    if h["market_value"] < h["market_peak"] * self.STOP_LOSS_RATIO:
                        trim_amount = h["invested"] * self.TRIM_RATIO
                        cash += trim_amount
                        h["invested"] -= trim_amount
                        h["cost_basis"] *= (1 - self.TRIM_RATIO)
                        h["market_peak"] = h["market_value"]
                        trim_events.append({
                            "date": date_str,
                            "sector": name,
                            "etf": h["etf_code"],
                            "type": "trim",
                            "reason": f"中盈利区 −10%回撤减仓50%",
                            "profit_rate": round(profit_rate * 100, 2),
                            "trim_amount": round(trim_amount, 2),
                            "remaining_value": round(h["invested"], 2),
                        })
                        logger.info(f"  TRIM 50%: {name} at {date_str}, profit={profit_rate*100:.1f}%, trim={trim_amount:.0f}, remain={h['invested']:.0f}")
                        h["pct_from_market_peak"] = 0
                    else:
                        h["pct_from_market_peak"] = round(pct_from_peak, 2)
                else:
                    if h["market_value"] < h["market_peak"] * self.STOP_LOSS_RATIO:
                        loss_pct = (h["market_value"] / h["market_peak"] - 1) * 100
                        loss_amount = h["invested"] - h["cost_basis"]
                        stop_loss_events.append({
                            "date": date_str,
                            "sector": name,
                            "etf": h["etf_code"],
                            "type": "full",
                            "reason": "低盈利区 −10%回撤清仓",
                            "profit_rate": round(profit_rate * 100, 2),
                            "loss_pct": round(loss_pct, 2),
                            "loss_amount": round(loss_amount, 2),
                            "market_peak": round(h["market_peak"], 2),
                            "cost_basis": round(h["cost_basis"], 2),
                            "remaining_value": 0,
                        })
                        credibility = max(0, credibility - self.CRED_STOP_PENALTY)
                        cash += h["invested"]
                        del holdings[name]
                        logger.info(f"  STOP LOSS: {name} at {date_str}, profit={profit_rate*100:.1f}%, loss={loss_pct:.1f}%")
                    else:
                        h["pct_from_market_peak"] = round(pct_from_peak, 2)

            total_invested = sum(h["invested"] for h in holdings.values())
            nav = total_invested + cash
            if total_invested > 0:
                today_pnl_pct = today_return / max(total_invested - today_return, 1) * 100
            else:
                today_pnl_pct = 0
            nav_series.append(round(nav, 2))
            cred_series.append(credibility)
            dates_series.append(date_str)

            if total_invested > 0:
                for name in list(holdings.keys()):
                    h = holdings[name]
                    prof_pct = (h["market_value"] / h["entry_market_value"] - 1) * 100
                    current_threshold = int(prof_pct / (self.CRED_PROFIT_STEP * 100))
                    last_threshold = h.get("last_bonus_threshold", 0)
                    if current_threshold >= 1 and last_threshold < 1:
                        credibility = min(100, credibility + self.CRED_FIRST_PROFIT_BONUS)
                        h["last_bonus_threshold"] = 1
                        logger.info(f"  PROFIT BONUS: {name} +{prof_pct:.1f}%, first +5, cred now {credibility}")
                    elif current_threshold > last_threshold and last_threshold >= 1:
                        steps = current_threshold - last_threshold
                        credibility = min(100, credibility + self.CRED_EXTRA_PROFIT_BONUS * steps)
                        h["last_bonus_threshold"] = current_threshold
                        logger.info(f"  PROFIT BONUS: {name} +{prof_pct:.1f}%, +{steps} step(s), cred now {credibility}")

            trade_log.append({
                "date": date_str,
                "nav": round(nav, 2),
                "pnl_pct": round(today_pnl_pct, 2),
                "credibility": credibility,
                "positions": len(holdings),
                "missing_returns": missing_returns,
                "return_data_complete": len(missing_returns) == 0,
                "raw_return_fallbacks": sorted(raw_return_fallbacks),
                "used_raw_return_fallback": len(raw_return_fallbacks) > 0,
                "holdings": [
                    {
                        "sector": h["sector"],
                        "etf": h["etf_code"],
                        "etf_name": h["etf_name"],
                        "entry_date": h["entry_date"],
                        "invested": round(h["invested"], 2),
                        "cost_basis": round(h["cost_basis"], 2),
                        "market_value": round(h["market_value"], 2),
                        "market_peak": round(h["market_peak"], 2),
                        "pct_from_market_peak": h.get("pct_from_market_peak", 0),
                        "pnl_pct": self.calc_holding_pnl_pct(h),
                        "daily_return_pct": h.get("daily_return_pct"),
                        "return_available": h.get("return_available", True),
                        "odds": h["odds"],
                    }
                    for h in holdings.values()
                ],
            })

        final_nav = nav_series[-1] if nav_series else 0
        initial_nav = float(self.initial_capital)
        total_return = round((final_nav / initial_nav - 1) * 100, 2)

        output = {
            "dates": dates_series,
            "nav_series": nav_series,
            "cred_series": cred_series,
            "stop_loss_events": stop_loss_events,
            "trim_events": trim_events,
            "trade_log": trade_log,
            "final_credibility": credibility,
            "total_return_pct": total_return,
            "final_nav": final_nav,
            "total_stops": len(stop_loss_events),
            "total_trims": len(trim_events),
        }

        out_file = self.backtest_dir / "simtrade_result.json"
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"SimTrade saved: {out_file}")
        logger.info(f"Final NAV: {final_nav:.2f}, Return: {total_return:+.2f}%, Credibility: {credibility}, Stops: {len(stop_loss_events)}, Trims: {len(trim_events)}")

        return output


if __name__ == "__main__":
    st = SimTrader()
    st.run()
