import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd


logger = logging.getLogger("cycle_trend")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.handlers.clear()
logger.addHandler(handler)

PROJECT_ROOT = Path(__file__).parent.parent


class CycleTrendModel:
    WINDOW_DAYS = 20
    SIGNAL_DAYS = 5
    HOLDING_DAYS = 15
    PROGRESSIVE_WINDOWS = [3, 5, 7, 9]
    STAGE_WEIGHTS = {
        3: {"KDJ": 0.8, "RSI": 0.2},
        5: {"KDJ": 0.7, "RSI": 0.3},
        7: {"KDJ": 0.55, "RSI": 0.45},
        9: {"KDJ": 0.4, "RSI": 0.6},
    }
    STAGE_AGG_WEIGHTS = {3: 0.20, 5: 0.25, 7: 0.25, 9: 0.30}
    TREND_THRESHOLD = 70.0
    STRONG_TREND_THRESHOLD = 80.0
    OBSERVE_THRESHOLD = 55.0

    def __init__(self):
        self.history_dir = PROJECT_ROOT / "data" / "history"
        self.backtest_dir = PROJECT_ROOT / "data" / "backtest"

    @classmethod
    def calc_progressive_trend_score(cls, stage_inputs, price_trend_score=0.0):
        stage_scores = {}
        base_trend_score = 0.0
        for window in cls.PROGRESSIVE_WINDOWS:
            values = stage_inputs.get(window, {})
            weights = cls.STAGE_WEIGHTS[window]
            kdj_score = float(values.get("kdj_score", 0) or 0)
            rsi_score = float(values.get("rsi_score", 0) or 0)
            stage_score = round(kdj_score * weights["KDJ"] + rsi_score * weights["RSI"], 2)
            base_trend_score += stage_score * cls.STAGE_AGG_WEIGHTS[window]
            stage_scores[str(window)] = {
                "kdj_score": round(kdj_score, 2),
                "rsi_score": round(rsi_score, 2),
                "stage_score": stage_score,
                "weights": weights.copy(),
                "aggregate_weight": cls.STAGE_AGG_WEIGHTS[window],
            }
        base_trend_score = round(base_trend_score, 2)
        accumulation_bonus, progression_state = cls.calc_accumulation_bonus(stage_scores)
        risk_adjustment, risk_state = cls.calc_risk_adjustment(stage_inputs)
        price_trend_score = round(float(price_trend_score), 2)
        trend_score = round(min(100.0, max(0.0, base_trend_score + accumulation_bonus + risk_adjustment + price_trend_score)), 2)
        return {
            "stage_scores": stage_scores,
            "base_trend_score": base_trend_score,
            "price_trend_score": price_trend_score,
            "accumulation_bonus": accumulation_bonus,
            "risk_adjustment": risk_adjustment,
            "trend_score": trend_score,
            "trend_state": cls.classify_trend(trend_score),
            "progression_state": progression_state,
            "risk_state": risk_state,
        }

    @classmethod
    def calc_accumulation_bonus(cls, stage_scores):
        scores = [stage_scores[str(w)]["stage_score"] for w in cls.PROGRESSIVE_WINDOWS]
        bonus = 0.0
        increases = 0
        if scores[1] > scores[0]:
            bonus += 3
            increases += 1
        if scores[2] > scores[1]:
            bonus += 4
            increases += 1
        if scores[3] > scores[2]:
            bonus += 5
            increases += 1
        if increases == 3:
            bonus += 5
            state = "持续增强"
        elif scores[3] < scores[0] - 10:
            bonus -= 5
            state = "趋势衰减"
        elif scores[3] > scores[1]:
            state = "后期增强"
        elif increases > 0:
            state = "局部增强"
        else:
            state = "未累加"
        return round(bonus, 2), state

    @classmethod
    def calc_risk_adjustment(cls, stage_inputs):
        latest = stage_inputs.get(cls.PROGRESSIVE_WINDOWS[-1], {})
        rsi = latest.get("rsi")
        k = latest.get("k")
        d = latest.get("d")
        j = latest.get("j")
        adjustment = 0.0
        states = []

        if rsi is not None:
            rsi = float(rsi)
            if 60 <= rsi <= 70:
                adjustment += 3
                states.append("RSI健康强势")
            elif 70 < rsi <= 80:
                states.append("RSI偏热")
            elif rsi > 80:
                adjustment -= 5
                states.append("明显过热")
            elif rsi < 30:
                adjustment -= 3
                states.append("弱势超卖")

        if j is not None and float(j) > 100:
            adjustment -= 3
            states.append("KDJ短期过热")
        elif k is not None and d is not None and float(k) > 80 and float(d) > 80:
            states.append("KDJ高位")
        elif k is not None and d is not None and float(k) < 20 and float(d) < 20:
            states.append("KDJ超卖")

        if not states:
            states.append("健康")
        if "明显过热" in states:
            risk_state = "明显过热"
        elif any("过热" in s or "偏热" in s or "高位" in s for s in states):
            risk_state = "短期过热"
        elif any("超卖" in s for s in states):
            risk_state = "超卖"
        else:
            risk_state = "健康"
        return round(adjustment, 2), risk_state

    @classmethod
    def classify_trend(cls, score):
        if score >= cls.STRONG_TREND_THRESHOLD:
            return "强上涨趋势"
        if score >= cls.TREND_THRESHOLD:
            return "上涨趋势确认"
        if score >= cls.OBSERVE_THRESHOLD:
            return "趋势观察"
        return "趋势不成立"

    @staticmethod
    def calc_threshold_analysis(records, thresholds=None):
        thresholds = thresholds or [70, 75, 80, 85, 90, 95]
        analysis = []
        for threshold in thresholds:
            bucket = [r for r in records if (r.get("trend_score") or 0) >= threshold]
            returns = [r.get("forward_return_pct") for r in bucket if r.get("forward_return_pct") is not None]
            success_count = sum(1 for r in bucket if r.get("success"))
            offsets = []
            for r in bucket:
                if r.get("first_confirm_date") and r.get("window_start"):
                    offsets.append((pd.to_datetime(r["first_confirm_date"]) - pd.to_datetime(r["window_start"])).days)
            analysis.append({
                "threshold": threshold,
                "sample_count": len(bucket),
                "success_count": success_count,
                "success_rate": round(success_count / len(bucket) * 100, 2) if bucket else 0.0,
                "avg_forward_return_pct": round(float(np.mean(returns)), 2) if returns else 0.0,
                "max_loss_pct": round(float(np.min(returns)), 2) if returns else 0.0,
                "avg_confirm_offset_days": round(float(np.mean(offsets)), 2) if offsets else 0.0,
            })
        return analysis

    @staticmethod
    def _sector_from_file(path):
        stem = Path(path).stem
        return stem.split("_", 1)[1] if "_" in stem else stem

    @staticmethod
    def _calc_kdj(df, n=9):
        high = df["最高价"].astype(float).values
        low = df["最低价"].astype(float).values
        close = df["收盘价"].astype(float).values
        k = np.full(len(close), 50.0)
        d = np.full(len(close), 50.0)
        j = np.full(len(close), 50.0)
        if len(close) < n:
            return pd.Series(k), pd.Series(d), pd.Series(j)
        for i in range(n - 1, len(close)):
            h = high[i - n + 1:i + 1].max()
            l = low[i - n + 1:i + 1].min()
            rsv = ((close[i] - l) / (h - l)) * 100 if h != l else 50.0
            k[i] = 2 / 3 * k[i - 1] + 1 / 3 * rsv
            d[i] = 2 / 3 * d[i - 1] + 1 / 3 * k[i]
            j[i] = 3 * k[i] - 2 * d[i]
        return pd.Series(k), pd.Series(d), pd.Series(j)

    @staticmethod
    def _calc_rsi(close, period=14):
        close = pd.Series(close, dtype="float64")
        if len(close) < period + 1:
            return pd.Series([np.nan] * len(close))
        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - 100 / (1 + rs)
        rsi[(avg_loss == 0) & (avg_gain > 0)] = 100
        return rsi

    def calc_kdj_score(self, k, d, j, start_idx=0, end_idx=None):
        end_idx = self.SIGNAL_DAYS if end_idx is None else end_idx
        if len(k) < end_idx or len(d) < end_idx or end_idx <= start_idx:
            return 0.0
        confirm_idx = end_idx - 1
        k_signal = k.iloc[start_idx:end_idx]
        d_signal = d.iloc[start_idx:end_idx]
        j_val = float(j.iloc[confirm_idx])
        score = 0.0
        golden_cross = ((k_signal.shift(1) <= d_signal.shift(1)) & (k_signal > d_signal)).fillna(False).any()
        if golden_cross:
            score += 35
        if k.iloc[confirm_idx] > d.iloc[confirm_idx]:
            score += 25
        if k.iloc[confirm_idx] > k.iloc[start_idx]:
            score += 20
        if j_val < 100:
            score += 20
        return round(score, 2)

    def calc_rsi_score(self, rsi, start_idx=0, end_idx=None):
        end_idx = self.SIGNAL_DAYS if end_idx is None else end_idx
        if len(rsi) < end_idx or end_idx <= start_idx:
            return 0.0
        signal_rsi = rsi.iloc[start_idx:end_idx]
        rsi_val = signal_rsi.iloc[-1]
        if pd.isna(rsi_val):
            return 0.0
        score = 0.0
        if rsi_val > 50:
            score += 30
        if rsi_val > 60:
            score += 25
        first_valid = signal_rsi.dropna().iloc[0] if not signal_rsi.dropna().empty else np.nan
        if not pd.isna(first_valid) and rsi_val > first_valid:
            score += 25
        if rsi_val < 80:
            score += 20
        return round(score, 2)

    @staticmethod
    def calc_price_trend_score(window):
        close = window["收盘价"].astype(float).reset_index(drop=True)
        high = window["最高价"].astype(float).reset_index(drop=True)
        low = window["最低价"].astype(float).reset_index(drop=True)
        volume = window["成交量"].astype(float).reset_index(drop=True) if "成交量" in window.columns else pd.Series([0] * len(window))
        if len(close) < 2 or close.iloc[0] <= 0:
            return 0.0
        ret = (close.iloc[-1] / close.iloc[0] - 1) * 100
        drawdown = ((close.cummax() - close) / close.cummax()).max() * 100
        score = 0.0
        if ret > 3:
            score += 10
        if ret > 8:
            score += 10
        if ret > 15:
            score += 10
        if ret > 25:
            score += 10
        if high.iloc[-1] >= high.max() * 0.98:
            score += 10
        if low.iloc[-1] > low.iloc[0]:
            score += 10
        if drawdown < 8:
            score += 5
        if len(volume) >= 6 and volume.tail(3).mean() > volume.head(3).mean():
            score += 5
        return round(min(score, 50.0), 2)

    def build_stage_inputs(self, k, d, j, rsi, start_idx):
        stage_inputs = {}
        for days in self.PROGRESSIVE_WINDOWS:
            end_idx = start_idx + days
            idx = end_idx - 1
            stage_inputs[days] = {
                "kdj_score": self.calc_kdj_score(k, d, j, start_idx, end_idx),
                "rsi_score": self.calc_rsi_score(rsi, start_idx, end_idx),
                "k": round(float(k.iloc[idx]), 2),
                "d": round(float(d.iloc[idx]), 2),
                "j": round(float(j.iloc[idx]), 2),
                "rsi": None if pd.isna(rsi.iloc[idx]) else round(float(rsi.iloc[idx]), 2),
            }
        return stage_inputs

    def resolve_signal_validation(self, window, best_start_idx, progressive):
        first_observe_idx = None
        first_confirm_idx = None
        for days in self.PROGRESSIVE_WINDOWS:
            stage_score = progressive["stage_scores"][str(days)]["stage_score"]
            signal_idx = best_start_idx + days - 1
            if first_observe_idx is None and stage_score >= self.OBSERVE_THRESHOLD:
                first_observe_idx = signal_idx
            if first_confirm_idx is None and stage_score >= self.TREND_THRESHOLD:
                first_confirm_idx = signal_idx
        if first_confirm_idx is None and progressive["trend_score"] >= self.TREND_THRESHOLD:
            first_confirm_idx = best_start_idx + self.PROGRESSIVE_WINDOWS[-1] - 1
        if first_observe_idx is None and progressive["trend_score"] >= self.OBSERVE_THRESHOLD:
            first_observe_idx = first_confirm_idx if first_confirm_idx is not None else best_start_idx + self.PROGRESSIVE_WINDOWS[-1] - 1
        signal_idx = first_confirm_idx if first_confirm_idx is not None else first_observe_idx
        if signal_idx is None:
            return {
                "first_observe_date": None,
                "first_confirm_date": None,
                "confirm_close": None,
                "window_end_close": round(float(window.loc[self.WINDOW_DAYS - 1, "收盘价"]), 4),
                "forward_return_pct": None,
                "success": False,
            }
        confirm_close = float(window.loc[signal_idx, "收盘价"])
        window_end_close = float(window.loc[self.WINDOW_DAYS - 1, "收盘价"])
        forward_return_pct = round((window_end_close / confirm_close - 1) * 100, 2) if confirm_close > 0 else None
        return {
            "first_observe_date": None if first_observe_idx is None else window.loc[first_observe_idx, "日期"].strftime("%Y-%m-%d"),
            "first_confirm_date": None if first_confirm_idx is None else window.loc[first_confirm_idx, "日期"].strftime("%Y-%m-%d"),
            "confirm_close": None if confirm_close <= 0 else round(confirm_close, 4),
            "window_end_close": round(window_end_close, 4),
            "forward_return_pct": forward_return_pct,
            "success": forward_return_pct is not None and forward_return_pct > 0,
        }

    def evaluate_window(self, hist_file, window, window_index=0, k=None, d=None, j=None, rsi=None):
        window = window.reset_index(drop=True)
        if k is None or d is None or j is None:
            k, d, j = self._calc_kdj(window)
        else:
            k = k.reset_index(drop=True)
            d = d.reset_index(drop=True)
            j = j.reset_index(drop=True)
        if rsi is None:
            rsi = self._calc_rsi(window["收盘价"].astype(float))
        else:
            rsi = rsi.reset_index(drop=True)
        candidates = []
        max_start = self.WINDOW_DAYS - self.PROGRESSIVE_WINDOWS[-1]
        for start_idx in range(0, max_start + 1):
            sub_window = window.iloc[start_idx:].reset_index(drop=True)
            price_trend_score = self.calc_price_trend_score(sub_window)
            progressive = self.calc_progressive_trend_score(
                self.build_stage_inputs(k, d, j, rsi, start_idx),
                price_trend_score=price_trend_score,
            )
            candidates.append((progressive["trend_score"], start_idx, progressive, price_trend_score))
        _, best_start_idx, progressive, price_trend_score = max(candidates, key=lambda x: x[0])
        trend_score = progressive["trend_score"]
        latest_idx = best_start_idx + self.PROGRESSIVE_WINDOWS[-1] - 1
        validation = self.resolve_signal_validation(window, best_start_idx, progressive)
        return {
            "sector": self._sector_from_file(hist_file),
            "window_index": window_index,
            "window_start": window.loc[0, "日期"].strftime("%Y-%m-%d"),
            "window_end": window.loc[self.WINDOW_DAYS - 1, "日期"].strftime("%Y-%m-%d"),
            "best_start_index": best_start_idx,
            "best_start_date": window.loc[best_start_idx, "日期"].strftime("%Y-%m-%d"),
            "stage_scores": progressive["stage_scores"],
            "base_trend_score": progressive["base_trend_score"],
            "price_trend_score": price_trend_score,
            "accumulation_bonus": progressive["accumulation_bonus"],
            "risk_adjustment": progressive["risk_adjustment"],
            "trend_score": trend_score,
            "trend_state": progressive["trend_state"],
            "progression_state": progressive["progression_state"],
            "risk_state": progressive["risk_state"],
            "first_observe_date": validation["first_observe_date"],
            "first_confirm_date": validation["first_confirm_date"],
            "confirm_close": validation["confirm_close"],
            "window_end_close": validation["window_end_close"],
            "forward_return_pct": validation["forward_return_pct"],
            "success": validation["success"],
            "k": round(float(k.iloc[latest_idx]), 2),
            "d": round(float(d.iloc[latest_idx]), 2),
            "j": round(float(j.iloc[latest_idx]), 2),
            "rsi": None if pd.isna(rsi.iloc[latest_idx]) else round(float(rsi.iloc[latest_idx]), 2),
        }

    def evaluate_sector_windows(self, hist_file):
        df = pd.read_csv(hist_file, parse_dates=["日期"])
        df = df.sort_values("日期").reset_index(drop=True)
        if len(df) < self.WINDOW_DAYS:
            return []
        full_k, full_d, full_j = self._calc_kdj(df)
        full_rsi = self._calc_rsi(df["收盘价"].astype(float))
        records = []
        for start in range(0, len(df) - self.WINDOW_DAYS + 1):
            end = start + self.WINDOW_DAYS
            window = df.iloc[start:end].copy()
            records.append(self.evaluate_window(
                hist_file,
                window,
                start,
                full_k.iloc[start:end],
                full_d.iloc[start:end],
                full_j.iloc[start:end],
                full_rsi.iloc[start:end],
            ))
        return records

    def evaluate_sector(self, hist_file):
        records = self.evaluate_sector_windows(hist_file)
        return records[-1] if records else None

    def run(self):
        rolling_records = []
        latest_records = []
        sector_count = 0
        for hist_file in sorted(self.history_dir.glob("*.csv")):
            sector_records = self.evaluate_sector_windows(hist_file)
            if sector_records:
                sector_count += 1
                rolling_records.extend(sector_records)
                latest_records.append(sector_records[-1])
        confirmed_records = [r for r in rolling_records if r["trend_score"] >= self.TREND_THRESHOLD]
        observed_records = [r for r in rolling_records if r["trend_score"] >= self.OBSERVE_THRESHOLD]
        successful_records = [r for r in confirmed_records if r.get("success")]
        success_rate = round(len(successful_records) / len(confirmed_records) * 100, 2) if confirmed_records else 0.0
        avg_forward_return = round(float(np.mean([r["forward_return_pct"] for r in confirmed_records if r.get("forward_return_pct") is not None])), 2) if confirmed_records else 0.0
        output = {
            "window_days": self.WINDOW_DAYS,
            "progressive_windows": self.PROGRESSIVE_WINDOWS,
            "stage_weights": {str(k): v for k, v in self.STAGE_WEIGHTS.items()},
            "stage_aggregate_weights": {str(k): v for k, v in self.STAGE_AGG_WEIGHTS.items()},
            "observe_threshold": self.OBSERVE_THRESHOLD,
            "trend_threshold": self.TREND_THRESHOLD,
            "strong_trend_threshold": self.STRONG_TREND_THRESHOLD,
            "total_sectors": sector_count,
            "total_rolling_windows": len(rolling_records),
            "total_records": len(latest_records),
            "observed_records": len(observed_records),
            "confirmed_records": len(confirmed_records),
            "successful_records": len(successful_records),
            "success_rate": success_rate,
            "avg_forward_return_pct": avg_forward_return,
            "threshold_analysis": self.calc_threshold_analysis(rolling_records),
            "rolling_records": sorted(rolling_records, key=lambda x: x["trend_score"], reverse=True),
            "latest_records": sorted(latest_records, key=lambda x: x["trend_score"], reverse=True),
            "records": sorted(latest_records, key=lambda x: x["trend_score"], reverse=True),
        }
        self.backtest_dir.mkdir(parents=True, exist_ok=True)
        out_file = self.backtest_dir / "cycle_trend_result.json"
        out_file.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info(f"Cycle trend result saved: {out_file}")
        return output


if __name__ == "__main__":
    CycleTrendModel().run()
