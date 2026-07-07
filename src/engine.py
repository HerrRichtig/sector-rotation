"""
Computation layer engine.py
Responsible for calculating capital flow, momentum, technical indicators,
volume-price signals, and composite scores for each sector.
"""
import os
import sys
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import numpy as np
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def setup_logging():
    logger = logging.getLogger("engine")
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.handlers.clear()
    logger.addHandler(handler)
    return logger


logger = setup_logging()
PROJECT_ROOT = Path(__file__).parent.parent


def load_config():
    with open(Path(__file__).parent / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class Engine:
    @staticmethod
    def _deduplicate_by_industry(df):
        if df is None or len(df) == 0 or "行业" not in df.columns:
            return df
        before = len(df)
        deduped = df.drop_duplicates(subset=["行业"], keep="first").copy()
        removed = before - len(deduped)
        if removed > 0:
            duplicated = df.loc[df["行业"].duplicated(keep=False), "行业"].dropna().astype(str).unique().tolist()
            logger.warning(f"Removed {removed} duplicate industry rows before scoring: {duplicated}")
        return deduped

    def __init__(self, config=None):
        self.config = config or load_config()
        e = self.config["engine"]
        self.min_history = e["min_history_days"]
        self.short_win = e["short_momentum_window"]
        self.medium_win = e["medium_momentum_window"]
        self.rsi_period = e["rsi"]["period"]
        self.kdj_n = e["kdj"]["n"]
        self.kdj_kp = e["kdj"]["k_period"]
        self.kdj_dp = e["kdj"]["d_period"]
        self.macd_fast = e["macd"]["fast"]
        self.macd_slow = e["macd"]["slow"]
        self.macd_signal = e["macd"]["signal"]
        self.sig = e["signals"]
        self.vol_ratio_win = e["volume"]["volume_ratio_window"]
        self.vol_anomaly_win = e["volume"]["turnover_ma_window"]
        self.vol_anomaly_thresh = e["volume"]["turnover_anomaly_threshold"]
        self.w = e["weights"]
        self.cfw = e["capital_flow_weights"]
        self.mw = e["momentum_weights"]
        self.pmw = e["price_momentum_weights"]
        self.tcw = e["tech_confirm_weights"]
        self.vpw = e["volume_price_weights"]
        self.ma_periods = e["ma_periods"]
        self.boll_period = e["boll"]["period"]
        self.boll_std = e["boll"]["std_multiplier"]

        self.data_raw = PROJECT_ROOT / "data" / "raw"
        self.data_history = PROJECT_ROOT / "data" / "history"
        self.sector_list = self._load_sector_list()

    def _load_sector_list(self):
        industry_cache = PROJECT_ROOT / "data" / "cache" / "ths_industry.json"
        with open(industry_cache, "r", encoding="utf-8") as f:
            industries = json.load(f)

        concept_cache = PROJECT_ROOT / "data" / "cache" / "ths_concept.json"
        concepts = []
        if concept_cache.exists():
            with open(concept_cache, "r", encoding="utf-8") as f:
                concepts = json.load(f)

        result = []
        for ind in industries:
            result.append({"name": ind["name"], "code": ind["code"], "类型": "行业"})
        for c in concepts:
            result.append({"name": c["name"], "code": c["code"], "类型": "概念"})
        return result

    # ==========================================
    # 2.1 历史数据加载
    # ==========================================
    def load_daily_data(self, date_str):
        ff_path = self.data_raw / date_str / "fund_flow.csv"
        ss_path = self.data_raw / date_str / "sector_summary.csv"
        if not ff_path.exists() or not ss_path.exists():
            raise FileNotFoundError(f"Missing raw data for {date_str}, please run collector first")

        ff = pd.read_csv(ff_path)
        ss = pd.read_csv(ss_path)
        merged = ff.merge(ss, left_on="行业", right_on="板块", how="outer", suffixes=("_ff", "_ss"))
        merged = merged.drop(columns=["板块"], errors="ignore")
        merged["类型"] = "行业"

        cf_path = self.data_raw / date_str / "fund_flow_concept.csv"
        if cf_path.exists():
            cf = pd.read_csv(cf_path)
            cf = self._deduplicate_by_industry(cf)
            cf["类型"] = "概念"
            merged = pd.concat([merged, cf], ignore_index=True)

        return self._deduplicate_by_industry(merged)

    def load_sector_history(self, industry_name, code, lookback_days=60, target_date=None):
        hist_file = self.data_history / f"{code}_{industry_name}.csv"
        if not hist_file.exists():
            logger.warning(f"Missing history file: {hist_file}")
            return None
        df = pd.read_csv(hist_file, parse_dates=["日期"])
        df = df.sort_values("日期")
        if target_date:
            target = pd.to_datetime(target_date)
            df = df[df["日期"] <= target]
        if len(df) == 0:
            return None
        cutoff = df["日期"].max() - timedelta(days=lookback_days)
        return df[df["日期"] >= cutoff].reset_index(drop=True)

    def load_past_fund_flows(self, target_date_str, lookback=30):
        target = datetime.strptime(target_date_str, "%Y-%m-%d")
        flows = []
        for d in range(lookback, -1, -1):
            dt = target - timedelta(days=d)
            ds = dt.strftime("%Y-%m-%d")
            fp = self.data_raw / ds / "fund_flow.csv"
            if fp.exists():
                df = pd.read_csv(fp)
                df["data_date"] = ds
                flows.append(df)
            cp = self.data_raw / ds / "fund_flow_concept.csv"
            if cp.exists():
                df = pd.read_csv(cp)
                df["data_date"] = ds
                flows.append(df)
        if not flows:
            return pd.DataFrame()
        return pd.concat(flows, ignore_index=True)

    # ==========================================
    # 2.2 资金流指标
    # ==========================================
    def _calc_capital_flow(self, merged, past_flows):
        results = []
        for _, row in merged.iterrows():
            name = row.get("行业", row.get("板块", ""))
            net_flow = float(row.get("净额", 0) or 0)
            total_turnover = float(row.get("总成交额", 0) or 0)

            main_inflow_rate = (net_flow / total_turnover * 100) if total_turnover > 0 else 0

            consecutive = 0
            if past_flows is not None and len(past_flows) > 0:
                pf = past_flows[past_flows["行业"] == name].sort_values("data_date", ascending=False)
                for _, pr in pf.iterrows():
                    nf = float(pr.get("净额", 0) or 0)
                    if nf > 0:
                        consecutive += 1
                    else:
                        break

            results.append({
                "行业": name,
                "净额": round(net_flow, 2),
                "总成交额": round(total_turnover, 2),
                "主力净流入率": round(main_inflow_rate, 2),
                "连续流入天数": consecutive,
                "类型": row.get("类型", "行业"),
            })
        df = pd.DataFrame(results)
        n = len(df)
        if n > 1:
            df["流入率排名分"] = df["主力净流入率"].rank(pct=True) * 100
            df["连续流入排名分"] = df["连续流入天数"].rank(pct=True) * 100
        else:
            df["流入率排名分"] = 50.0
            df["连续流入排名分"] = 50.0

        df["资金流分"] = (
            df["流入率排名分"] * self.cfw["main_net_inflow_rank"]
            + df["连续流入排名分"] * self.cfw["consecutive_inflow_rank"]
        )
        return df

    # ==========================================
    # 2.3 价格动量指标
    # ==========================================
    def _calc_price_momentum(self, hist_df):
        if hist_df is None or len(hist_df) < self.medium_win + 1:
            return {
                "短期动量": None, "中期动量": None,
                "短期RPS": None, "中期RPS": None,
                "加速度": None, "数据充足": False,
            }
        close = hist_df["收盘价"].values
        latest = close[-1]
        short_ago = close[-(self.short_win + 1)] if len(close) >= self.short_win + 1 else close[0]
        medium_ago = close[-(self.medium_win + 1)] if len(close) >= self.medium_win + 1 else close[0]

        short_mom = (latest / short_ago - 1) * 100
        medium_mom = (latest / medium_ago - 1) * 100

        return {
            "短期动量": round(short_mom, 2),
            "中期动量": round(medium_mom, 2),
            "加速度": round(short_mom - medium_mom, 2),
            "数据充足": True,
        }

    def _calc_momentum_for_all(self, sector_histories):
        results = []
        for hist in sector_histories:
            name = hist["name"]
            code = hist["code"]
            df = hist.get("data")
            mom = self._calc_price_momentum(df)
            results.append({
                "行业": name,
                "代码": code,
                **mom,
            })
        df = pd.DataFrame(results)
        df["短期RPS"] = np.nan
        df["中期RPS"] = np.nan
        df["加速度位次"] = np.nan
        valid = df[df["数据充足"]].copy()
        if len(valid) > 1:
            valid["短期RPS"] = valid["短期动量"].rank(pct=True, na_option="bottom") * 100
            valid["中期RPS"] = valid["中期动量"].rank(pct=True, na_option="bottom") * 100
            valid["加速度位次"] = valid["加速度"].rank(pct=True, na_option="bottom") * 100
            for col in ["短期RPS", "中期RPS", "加速度位次"]:
                mapping = valid.set_index("行业")[col]
                df[col] = df["行业"].map(mapping)
        df["短期RPS"] = df["短期RPS"].fillna(50)
        df["中期RPS"] = df["中期RPS"].fillna(50)
        df["加速度位次"] = df["加速度位次"].fillna(50)
        return df

    # ==========================================
    # 2.4 技术指标
    # ==========================================
    def _calc_rsi(self, close, period=14):
        if len(close) < period + 1:
            return pd.Series([np.nan] * len(close)), None
        delta = np.diff(close)
        gain = np.where(delta > 0, delta, 0.0)
        loss = np.where(delta < 0, -delta, 0.0)
        avg_gain = np.full(len(close), np.nan)
        avg_loss = np.full(len(close), np.nan)
        avg_gain[period] = gain[:period].mean()
        avg_loss[period] = loss[:period].mean()
        for i in range(period + 1, len(close)):
            avg_gain[i] = (avg_gain[i - 1] * (period - 1) + gain[i - 1]) / period
            avg_loss[i] = (avg_loss[i - 1] * (period - 1) + loss[i - 1]) / period
        rs = np.full(len(close), np.nan)
        valid = avg_loss > 0
        rs[valid] = avg_gain[valid] / avg_loss[valid]
        rs[~valid & (avg_gain > 0)] = 100
        rsi = 100 - 100 / (1 + rs)
        rsi_val = rsi[-1] if not np.isnan(rsi[-1]) else None

        rsi_overbought = self.sig["rsi_overbought"]
        rsi_oversold = self.sig["rsi_oversold"]
        rsi_strong = self.sig["rsi_strong"]
        rsi_weak = self.sig["rsi_weak"]

        if rsi_val is not None:
            rsi_sig = 1 if rsi_val > rsi_strong else (-1 if rsi_val < rsi_weak else 0)
        else:
            rsi_sig = 0
        return pd.Series(rsi), {"value": round(rsi_val, 1) if rsi_val is not None else None, "signal": rsi_sig}

    def _calc_kdj(self, high, low, close, n=9):
        if len(close) < n + 1:
            return None, None, None, {"k": None, "d": None, "j": None, "signal": 0}

        k = np.full(len(close), 50.0)
        d = np.full(len(close), 50.0)
        j = np.full(len(close), 50.0)

        for i in range(n - 1, len(close)):
            h = high[i - n + 1:i + 1].max()
            l = low[i - n + 1:i + 1].min()
            rsv = ((close[i] - l) / (h - l)) * 100 if h != l else 50
            k[i] = 2 / 3 * k[i - 1] + 1 / 3 * rsv
            d[i] = 2 / 3 * d[i - 1] + 1 / 3 * k[i]
            j[i] = 3 * k[i] - 2 * d[i]

        k_val, d_val, j_val = k[-1], d[-1], j[-1]

        kdj_overbought = self.sig["kdj_overbought"]
        kdj_oversold = self.sig["kdj_oversold"]
        if k_val > d_val and k_val < kdj_overbought:
            kdj_sig = 1
        elif k_val < d_val and k_val > kdj_oversold:
            kdj_sig = -1
        else:
            kdj_sig = 0

        return (
            pd.Series(k), pd.Series(d), pd.Series(j),
            {"k": round(k_val, 1), "d": round(d_val, 1), "j": round(j_val, 1),
             "golden_cross": (k[-2] < d[-2] and k[-1] > d[-1]) if len(k) > 1 else False,
             "dead_cross": (k[-2] > d[-2] and k[-1] < d[-1]) if len(k) > 1 else False,
             "signal": kdj_sig},
        )

    def _calc_macd(self, close, fast=12, slow=26, signal=9):
        if len(close) < slow + signal:
            return None, None, None, {"dif": None, "dea": None, "histogram": None, "signal": 0}

        ema_fast = self._ema(close, fast)
        ema_slow = self._ema(close, slow)
        dif = ema_fast - ema_slow
        dea = self._ema(pd.Series(dif), signal)
        histogram = 2 * (dif - dea)

        dif_val, dea_val, hist_val = dif.iloc[-1], dea.iloc[-1], histogram.iloc[-1]

        if dif_val > dea_val and hist_val > 0:
            macd_sig = 1
        elif dif_val < dea_val:
            macd_sig = -1
        else:
            macd_sig = 0

        return (
            pd.Series(dif), pd.Series(dea), pd.Series(histogram),
            {"dif": round(dif_val, 2), "dea": round(dea_val, 2),
             "histogram": round(hist_val, 2),
             "golden_cross": (dif.iloc[-2] < dea.iloc[-2] and dif.iloc[-1] > dea.iloc[-1]) if len(dif) > 1 else False,
             "dead_cross": (dif.iloc[-2] > dea.iloc[-2] and dif.iloc[-1] < dea.iloc[-1]) if len(dif) > 1 else False,
             "signal": macd_sig},
        )

    @staticmethod
    def _ema(series, span):
        import pandas as pd
        if isinstance(series, np.ndarray):
            series = pd.Series(series)
        return series.ewm(span=span, adjust=False).mean()

    def _calc_adx(self, high, low, close, period=14):
        if len(close) < period * 2:
            return {"value": None, "signal": 0}
        tr = np.zeros(len(close))
        plus_dm = np.zeros(len(close))
        minus_dm = np.zeros(len(close))
        for i in range(1, len(close)):
            tr[i] = max(high[i] - low[i],
                        abs(high[i] - close[i - 1]),
                        abs(low[i] - close[i - 1]))
            up = high[i] - high[i - 1]
            down = low[i - 1] - low[i]
            plus_dm[i] = up if up > down and up > 0 else 0
            minus_dm[i] = down if down > up and down > 0 else 0

        atr = np.full(len(close), np.nan)
        atr[period] = tr[1:period + 1].mean()
        sm_plus = np.full(len(close), np.nan)
        sm_minus = np.full(len(close), np.nan)
        sm_plus[period] = plus_dm[1:period + 1].sum()
        sm_minus[period] = minus_dm[1:period + 1].sum()

        for i in range(period + 1, len(close)):
            atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period
            sm_plus[i] = (sm_plus[i - 1] * (period - 1) + plus_dm[i]) / period
            sm_minus[i] = (sm_minus[i - 1] * (period - 1) + minus_dm[i]) / period

        di_plus = np.where(atr > 0, sm_plus / atr * 100, 0)
        di_minus = np.where(atr > 0, sm_minus / atr * 100, 0)
        di_sum = di_plus + di_minus
        with np.errstate(invalid="ignore"):
            dx = np.where(di_sum > 0, np.abs(di_plus - di_minus) / di_sum * 100, 0)

        adx = np.full(len(close), np.nan)
        adx[period * 2 - 1] = dx[period:period * 2].mean()
        for i in range(period * 2, len(close)):
            adx[i] = (adx[i - 1] * (period - 1) + dx[i]) / period

        adx_val = round(adx[-1], 1) if not np.isnan(adx[-1]) else None
        di_p = round(di_plus[-1], 1) if di_plus[-1] is not None else None
        di_m = round(di_minus[-1], 1) if di_minus[-1] is not None else None

        if adx_val is not None:
            if adx_val > self.sig["adx_strong"]:
                sig = 1 if di_p > di_m else -1
            elif adx_val < self.sig["adx_weak"]:
                sig = 0
            else:
                sig = 1 if di_p > di_m else -1
        else:
            sig = 0

        return {"value": adx_val, "di_plus": di_p, "di_minus": di_m, "signal": sig}

    def _calc_ma_alignment(self, close):
        periods = self.ma_periods
        mas = {}
        for p in periods:
            if len(close) >= p:
                mas[f"MA{p}"] = round(np.mean(close[-p:]), 2)
            else:
                mas[f"MA{p}"] = None

        ma_vals = [mas[f"MA{p}"] for p in periods if mas[f"MA{p}"] is not None]
        if len(ma_vals) < 2:
            return {"alignment": "数据不足", "signal": 0}

        bull = all(ma_vals[i] > ma_vals[i + 1] for i in range(len(ma_vals) - 1))
        bear = all(ma_vals[i] < ma_vals[i + 1] for i in range(len(ma_vals) - 1))

        if bull:
            return {"alignment": "多头排列", "signal": 1, **mas}
        elif bear:
            return {"alignment": "空头排列", "signal": -1, **mas}
        else:
            return {"alignment": "缠绕", "signal": 0, **mas}

    def _calc_bollinger(self, close, period=20, std_mult=2.0):
        if len(close) < period:
            return {"position": None, "signal": 0}
        ma = np.mean(close[-period:])
        std = np.std(close[-period:])
        upper = ma + std_mult * std
        lower = ma - std_mult * std
        latest = close[-1]
        bandwidth = (upper - lower) / ma * 100 if ma > 0 else 0

        if latest >= upper:
            pos, sig = "上轨上方", -1
        elif latest <= lower:
            pos, sig = "下轨下方", 1
        elif latest > ma:
            pos, sig = "中轨上方", 0
        else:
            pos, sig = "中轨下方", 0

        return {
            "upper": round(upper, 2), "middle": round(ma, 2),
            "lower": round(lower, 2), "position": pos,
            "bandwidth": round(bandwidth, 1), "signal": sig,
        }

    def _calc_obv(self, close, volume):
        if len(close) < 20:
            return {"trend": "数据不足", "signal": 0}
        obv = np.zeros(len(close))
        for i in range(1, len(close)):
            if close[i] > close[i - 1]:
                obv[i] = obv[i - 1] + volume[i]
            elif close[i] < close[i - 1]:
                obv[i] = obv[i - 1] - volume[i]
            else:
                obv[i] = obv[i - 1]

        obv_ma = np.mean(obv[-5:])
        obv_ma20 = np.mean(obv[-20:])
        if obv_ma > obv_ma20:
            return {"trend": "OBV上行", "signal": 1}
        elif obv_ma < obv_ma20:
            return {"trend": "OBV下行", "signal": -1}
        return {"trend": "OBV持平", "signal": 0}

    def _calc_cci(self, high, low, close, period=14):
        if len(close) < period:
            return {"value": None, "signal": 0}
        tp = np.array([(high[i] + low[i] + close[i]) / 3 for i in range(len(close))])
        ma = np.array([np.mean(tp[max(0, i - period + 1):i + 1])
                       for i in range(len(close))])
        md = np.array([np.mean(np.abs(tp[max(0, i - period + 1):i + 1] - ma[i]))
                       for i in range(len(close))])
        with np.errstate(invalid="ignore"):
            cci = np.where(md > 0, (tp - ma) / (0.015 * md), 0)
        cci_val = round(cci[-1], 1)

        if cci_val > self.sig["cci_overbought"]:
            sig = -1
        elif cci_val < self.sig["cci_oversold"]:
            sig = 1
        else:
            sig = 0
        return {"value": cci_val, "signal": sig}

    def _calc_tech_indicators(self, hist_df):
        if hist_df is None or len(hist_df) < self.macd_slow + self.macd_signal:
            return {"rsi_signal": 0, "kdj_signal": 0, "macd_signal": 0,
                    "adx_signal": 0, "ma_signal": 0, "tech_score": 50, "数据充足": False}

        close = hist_df["收盘价"].values
        high = hist_df["最高价"].values
        low = hist_df["最低价"].values
        volume = hist_df["成交量"].values

        _, rsi_info = self._calc_rsi(close, self.rsi_period)
        _, _, _, kdj_info = self._calc_kdj(high, low, close, self.kdj_n)
        _, _, _, macd_info = self._calc_macd(close, self.macd_fast, self.macd_slow, self.macd_signal)
        adx_info = self._calc_adx(high, low, close)
        ma_info = self._calc_ma_alignment(close)
        boll_info = self._calc_bollinger(close, self.boll_period, self.boll_std)
        obv_info = self._calc_obv(close, volume)
        cci_info = self._calc_cci(high, low, close)

        return {
            "RSI": rsi_info["value"],
            "RSI信号": rsi_info["signal"],
            "K": kdj_info["k"], "D": kdj_info["d"], "J": kdj_info["j"],
            "KDJ信号": kdj_info["signal"],
            "KDJ金叉": kdj_info["golden_cross"],
            "KDJ死叉": kdj_info["dead_cross"],
            "DIF": macd_info["dif"], "DEA": macd_info["dea"],
            "MACD柱": macd_info["histogram"],
            "MACD信号": macd_info["signal"],
            "MACD金叉": macd_info["golden_cross"],
            "MACD死叉": macd_info["dead_cross"],
            "ADX": adx_info["value"],
            "ADX信号": adx_info["signal"],
            "DI+": adx_info["di_plus"],
            "DI-": adx_info["di_minus"],
            "均线排列": ma_info["alignment"],
            "MA5": ma_info.get("MA5"),
            "MA10": ma_info.get("MA10"),
            "MA20": ma_info.get("MA20"),
            "MA60": ma_info.get("MA60"),
            "MA排列信号": ma_info["signal"],
            "BOLL位置": boll_info["position"],
            "BOLL上轨": boll_info["upper"],
            "BOLL中轨": boll_info["middle"],
            "BOLL下轨": boll_info["lower"],
            "BOLL带宽": boll_info["bandwidth"],
            "OBV趋势": obv_info["trend"],
            "OBV信号": obv_info["signal"],
            "CCI": cci_info["value"],
            "CCI信号": cci_info["signal"],
            "数据充足": True,
        }

    # ==========================================
    # 2.5 量价信号
    # ==========================================
    def _calc_volume_price(self, merged, sector_histories):
        hist_lookup = {h["name"]: h for h in sector_histories}
        results = []
        for _, row in merged.iterrows():
            name = row.get("行业", row.get("板块", ""))
            chg_raw = row.get("涨跌幅")
            if pd.isna(chg_raw) or chg_raw is None:
                chg_raw = row.get("行业-涨跌幅", np.nan)
            chg = np.nan if pd.isna(chg_raw) else float(chg_raw)
            chg_available = not pd.isna(chg)
            vol_today = float(row.get("总成交量", 0) or 0) * 1_000_000

            vol_ratio = None
            vol_anomaly = None

            hist_info = hist_lookup.get(name)
            if hist_info and hist_info.get("data") is not None:
                hdf = hist_info["data"]
                if len(hdf) >= self.vol_ratio_win:
                    avg_vol_5 = hdf["成交量"].tail(self.vol_ratio_win).mean()
                    vol_ratio = vol_today / avg_vol_5 if avg_vol_5 > 0 else 1.0
                if len(hdf) >= self.vol_anomaly_win:
                    avg_vol_20 = hdf["成交量"].tail(self.vol_anomaly_win).mean()
                    vol_anomaly = (vol_today - avg_vol_20) / avg_vol_20 if avg_vol_20 > 0 else 0

            if not chg_available:
                coordination = np.nan
            elif chg > 0 and (vol_ratio is not None and vol_ratio > 1):
                coordination = 1
            elif chg > 0:
                coordination = -0.5
            elif chg < 0 and (vol_ratio is not None and vol_ratio > 1):
                coordination = -1
            else:
                coordination = 0

            results.append({
                "行业": name,
                "涨跌幅": chg,
                "涨跌幅可用": chg_available,
                "量比": round(vol_ratio, 2) if vol_ratio is not None else None,
                "价量配合度": coordination,
                "量价配合可用": not pd.isna(coordination),
                "成交量异动": round(vol_anomaly, 2) if vol_anomaly is not None else None,
                "类型": row.get("类型", "行业"),
            })
        df = pd.DataFrame(results)
        n = len(df)
        for col in ["量比", "成交量异动"]:
            if df[col].notna().sum() > 1:
                df[f"{col}_位次"] = df[col].rank(pct=True, na_option="bottom") * 100
            else:
                df[f"{col}_位次"] = 50.0

        valid_coord = df["价量配合度"].dropna()
        if len(valid_coord) > 0:
            coord_min, coord_max = valid_coord.min(), valid_coord.max()
            if coord_max - coord_min > 0:
                df["配合度归一化"] = (df["价量配合度"] - coord_min) / (coord_max - coord_min) * 100
                df["配合度归一化"] = df["配合度归一化"].fillna(50.0)
            else:
                df["配合度归一化"] = 50.0
        else:
            df["配合度归一化"] = 50.0

        df["量价分"] = (
            df["量比_位次"] * self.vpw["volume_ratio_rank"]
            + df["配合度归一化"] * self.vpw["coordination_norm"]
            + df["成交量异动_位次"] * self.vpw["turnover_anomaly_rank"]
        )
        return df

    # ==========================================
    # 2.6 综合评分
    # ==========================================
    def _calc_composite(self, df_cf, df_mom, df_tech, df_vp):
        df_cf = self._deduplicate_by_industry(df_cf)
        df_mom = self._deduplicate_by_industry(df_mom)
        df_tech = self._deduplicate_by_industry(df_tech)
        df_vp = self._deduplicate_by_industry(df_vp)
        df_mom_merge = df_mom[["行业", "短期RPS", "中期RPS", "加速度位次",
                                "短期动量", "中期动量", "加速度"]].copy()
        merged = df_cf.merge(df_mom_merge, on="行业", how="left")
        merged = merged.merge(df_tech, on="行业", how="left")
        for col, default in [("涨跌幅可用", True), ("量价配合可用", True)]:
            if col not in df_vp.columns:
                df_vp[col] = default
        df_vp_merge = df_vp[["行业", "量价分", "涨跌幅", "涨跌幅可用", "量比", "价量配合度", "量价配合可用", "成交量异动"]].copy()
        merged = merged.merge(df_vp_merge, on="行业", how="left",
                              suffixes=("", "_vp"))

        for col in ["短期RPS", "中期RPS", "加速度位次"]:
            merged[col] = merged[col].fillna(50.0)

        price_momentum = (
            merged["短期RPS"] * self.pmw["short_rps"]
            + merged["中期RPS"] * self.pmw["medium_rps"]
            + merged["加速度位次"] * self.pmw["acceleration_rank"]
        )

        for col in ["RSI信号", "KDJ信号", "MACD信号", "ADX信号", "MA排列信号"]:
            if col in merged.columns:
                merged[col] = merged[col].fillna(0)
            else:
                merged[col] = 0

        tech_confirm = (
            merged["RSI信号"] * 25 + 50
        ) * self.tcw["rsi_signal"] + (
            merged["KDJ信号"] * 25 + 50
        ) * self.tcw["kdj_signal"] + (
            merged["MACD信号"] * 25 + 50
        ) * self.tcw["macd_signal"] + (
            merged["ADX信号"] * 25 + 50
        ) * self.tcw["adx_signal"] + (
            merged["MA排列信号"] * 25 + 50
        ) * self.tcw["ma_signal"]

        merged["动量分"] = price_momentum * self.mw["price_momentum"] + tech_confirm * self.mw["tech_confirm"]

        merged["量价分"] = merged.get("量价分", merged.get("量比分", 50.0))
        merged["量价分"] = merged["量价分"].fillna(50)

        merged["综合得分"] = (
            merged["资金流分"] * self.w["capital_flow"]
            + merged["动量分"] * self.w["momentum"]
            + merged["量价分"] * self.w["volume_price"]
        )

        merged = merged.sort_values("综合得分", ascending=False).reset_index(drop=True)
        merged["排名"] = range(1, len(merged) + 1)
        return merged

    # ==========================================
    # 2.7 Backfill scores for all existing dates
    # ==========================================
    def backfill_all(self):
        raw_dates = sorted([d.name for d in self.data_raw.iterdir()
                            if d.is_dir() and (d / "fund_flow.csv").exists()])
        score_dates = set(d.name for d in self.data_history.iterdir()
                          if d.is_dir() and (d / "scores.json").exists())

        todo = [d for d in raw_dates if d not in score_dates]
        if not todo:
            logger.info("All dates already scored, nothing to backfill")
            return []

        logger.info(f"Backfilling scores for {len(todo)} dates: {todo[0]} ... {todo[-1]}")
        results = []
        for i, ds in enumerate(todo):
            df = self.run(ds)
            results.append(ds)
            if (i + 1) % 5 == 0:
                logger.info(f"  Backfill progress: {i+1}/{len(todo)}")
        logger.info(f"Backfill complete: {len(results)} dates scored")
        return results

    # ==========================================
    # 2.8 Main pipeline
    # ==========================================
    def run(self, date_str=None):
        if date_str is None:
            today = datetime.now()
            date_str = today.strftime("%Y-%m-%d")

        raw_dir = self.data_raw / date_str
        if not raw_dir.exists():
            logger.error(f"Missing raw data for {date_str}, please run collector first")
            return None

        logger.info(f"=== Computation started: {date_str} ===")

        merged = self.load_daily_data(date_str)

        tracked_names = {s["name"] for s in self.sector_list}
        merged = merged[merged["行业"].isin(tracked_names)].copy()
        logger.info(f"Loaded daily data: {len(merged)} sectors (filtered to tracked)")

        past_flows = self.load_past_fund_flows(date_str, lookback=30)

        sector_histories = []
        skipped_insufficient = 0
        for s in self.sector_list:
            name = s["name"]
            code = s["code"]
            hdf = self.load_sector_history(name, code, lookback_days=80, target_date=date_str)
            if hdf is not None and len(hdf) >= self.min_history:
                sector_histories.append({"name": name, "code": code, "data": hdf, "类型": s["类型"]})
            else:
                skipped_insufficient += 1
                sector_histories.append({"name": name, "code": code, "data": None, "类型": s["类型"]})

        if skipped_insufficient > 0:
            logger.info(f"{skipped_insufficient} sectors with insufficient history (< {self.min_history} days), marked")

        for hist in sector_histories:
            name = hist["name"]
            hdf = hist.get("data")
            if hdf is not None and len(hdf) > 0:
                last = hdf.iloc[-1]
                mask_v = (merged["行业"] == name) & merged["总成交量"].isna()
                if mask_v.any():
                    merged.loc[mask_v, "总成交量"] = float(last["成交量"]) / 1_000_000
                mask_t = (merged["行业"] == name) & merged["总成交额"].isna()
                if mask_t.any():
                    merged.loc[mask_t, "总成交额"] = float(last["成交额"]) / 100_000_000
            mask_c = (merged["行业"] == name) & merged["涨跌幅"].isna()
            if mask_c.any() and "行业-涨跌幅" in merged.columns:
                merged.loc[mask_c, "涨跌幅"] = pd.to_numeric(merged.loc[mask_c, "行业-涨跌幅"], errors="coerce")

        logger.info("Calculating capital flow indicators...")
        df_cf = self._calc_capital_flow(merged, past_flows)

        logger.info("Calculating price momentum...")
        df_mom = self._calc_momentum_for_all(sector_histories)

        logger.info("Calculating technical indicators...")
        tech_results = []
        for hist in sector_histories:
            tech = self._calc_tech_indicators(hist.get("data"))
            tech["行业"] = hist["name"]
            tech_results.append(tech)
        df_tech = pd.DataFrame(tech_results)

        logger.info("Calculating volume-price signals...")
        df_vp = self._calc_volume_price(merged, sector_histories)

        logger.info("Calculating composite scores...")
        df_scores = self._calc_composite(df_cf, df_mom, df_tech, df_vp)

        out_dir = self.data_history / date_str
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "scores.json"
        output_cols = [
            "排名", "行业", "类型", "综合得分", "资金流分", "动量分", "量价分",
            "主力净流入率", "连续流入天数",
            "短期动量", "中期动量", "加速度", "短期RPS", "中期RPS",
            "RSI", "RSI信号", "K", "D", "J", "KDJ信号", "KDJ金叉", "KDJ死叉",
            "DIF", "DEA", "MACD柱", "MACD信号", "MACD金叉", "MACD死叉",
            "ADX", "ADX信号", "DI+", "DI-",
            "均线排列", "MA5", "MA10", "MA20", "MA60", "MA排列信号",
            "BOLL位置", "BOLL上轨", "BOLL中轨", "BOLL下轨", "BOLL带宽",
            "OBV趋势", "OBV信号", "CCI", "CCI信号",
            "涨跌幅", "涨跌幅可用", "量比", "价量配合度", "量价配合可用", "成交量异动",
            "数据充足",
        ]
        available_cols = [c for c in output_cols if c in df_scores.columns]
        df_scores[available_cols].to_json(out_file, orient="records", force_ascii=False, indent=2)
        logger.info(f"Scores saved: {out_file} ({len(df_scores)} rows)")

        top5 = df_scores.head(5)[["排名", "行业", "综合得分"]].to_string(index=False)
        logger.info(f"\n=== Top 5 ===\n{top5}")

        return df_scores


if __name__ == "__main__":
    engine = Engine()
    df = engine.run()
    if df is not None:
        today = datetime.now().strftime("%Y-%m-%d")
        logger.info(f"=== {today}: scored {len(df)} sectors ===")
    else:
        logger.error("Engine run returned no data — collector may need to run first")
