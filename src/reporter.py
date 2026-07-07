"""
Rendering layer reporter.py
Read indicator data and render HTML daily report using Jinja2 templates
"""
import os
import sys
import json
import webbrowser
import logging
from datetime import datetime, timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
import pandas as pd


def setup_logging():
    logger = logging.getLogger("reporter")
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.handlers.clear()
    logger.addHandler(handler)
    return logger


logger = setup_logging()
PROJECT_ROOT = Path(__file__).parent.parent


class Reporter:
    def __init__(self):
        self.project_root = PROJECT_ROOT
        self.template_dir = Path(__file__).parent / "templates"
        self.output_dir = self.project_root / "reports"
        self.env = Environment(loader=FileSystemLoader(str(self.template_dir)))

    def load_scores(self, date_str):
        scores_path = PROJECT_ROOT / "data" / "history" / date_str / "scores.json"
        if not scores_path.exists():
            logger.error(f"Score file not found: {scores_path}")
            return None
        with open(scores_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.info(f"Loaded score data: {len(data)} records")
        return data

    def load_leader_stocks(self, top_n=3):
        leader_map = {}
        raw_dir = PROJECT_ROOT / "data" / "raw"
        if not raw_dir.exists():
            return {}
        date_dirs = sorted([d for d in raw_dir.iterdir()
                            if d.is_dir() and (d / "sector_summary.csv").exists()])
        for d in date_dirs:
            try:
                df = pd.read_csv(d / "sector_summary.csv")
                for _, row in df.iterrows():
                    sector = row.get("板块")
                    stock = row.get("领涨股")
                    change = row.get("领涨股-涨跌幅")
                    if not sector or pd.isna(stock) or str(stock).strip() == "":
                        continue
                    stock = str(stock).strip()
                    if sector not in leader_map:
                        leader_map[sector] = {}
                    if stock not in leader_map[sector]:
                        leader_map[sector][stock] = {"count": 0, "avg_chg": 0}
                    leader_map[sector][stock]["count"] += 1
                    try:
                        leader_map[sector][stock]["avg_chg"] += float(change) if not pd.isna(change) else 0
                    except (ValueError, TypeError):
                        pass
            except Exception:
                continue

        result = {}
        for sector, stocks in leader_map.items():
            for s in stocks:
                if stocks[s]["count"] > 0:
                    stocks[s]["avg_chg"] = round(stocks[s]["avg_chg"] / stocks[s]["count"], 1)
            sorted_stocks = sorted(stocks.items(), key=lambda x: x[1]["count"], reverse=True)[:top_n]
            result[sector] = [
                {"name": name, "count": info["count"], "avg_chg": info["avg_chg"]}
                for name, info in sorted_stocks
            ]
        return result

    def load_cap_leaders(self, top_n=3):
        cache_file = PROJECT_ROOT / "data" / "cache" / "sector_cap_leaders.json"
        if not cache_file.exists():
            return {}
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def load_cycle_trend_context(self):
        cycle_file = self.project_root / "data" / "backtest" / "cycle_trend_result.json"
        if not cycle_file.exists():
            return {"has_cycle_trend": False}
        with open(cycle_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        latest_records = data.get("latest_records", data.get("records", []))
        rolling_records = data.get("rolling_records", data.get("records", []))
        top_latest_records = sorted(latest_records, key=lambda x: x.get("trend_score", 0) or 0, reverse=True)[:10]
        top_rolling_records = sorted(rolling_records, key=lambda x: x.get("trend_score", 0) or 0, reverse=True)[:10]
        return {
            "has_cycle_trend": True,
            "cycle_window_days": data.get("window_days", 20),
            "cycle_progressive_windows": data.get("progressive_windows", [3, 5, 7, 9]),
            "cycle_stage_weights": data.get("stage_weights", {}),
            "cycle_total_sectors": data.get("total_sectors", len(latest_records)),
            "cycle_total_rolling_windows": data.get("total_rolling_windows", len(rolling_records)),
            "cycle_observed_records": data.get("observed_records", 0),
            "cycle_confirmed_records": data.get("confirmed_records", 0),
            "cycle_successful_records": data.get("successful_records", 0),
            "cycle_success_rate": data.get("success_rate", 0),
            "cycle_avg_forward_return": data.get("avg_forward_return_pct", 0),
            "cycle_top_records": top_latest_records,
            "cycle_top_rolling_records": top_rolling_records,
        }

    def load_trend_data(self, top_n=5):
        history_dir = PROJECT_ROOT / "data" / "history"
        date_dirs = sorted([d for d in history_dir.iterdir()
                            if d.is_dir() and (d / "scores.json").exists()])
        if len(date_dirs) < 2:
            return None

        all_scores = {}
        for d in date_dirs:
            with open(d / "scores.json", "r", encoding="utf-8") as f:
                all_scores[d.name] = json.load(f)

        latest_date = date_dirs[-1].name
        latest = {s["行业"]: s for s in all_scores[latest_date] if s.get("综合得分") is not None}
        sorted_latest = sorted(latest.values(), key=lambda x: x.get("综合得分") or 0, reverse=True)

        top_names = []
        for s in sorted_latest:
            name = s["行业"]
            history_count = 0
            for d in date_dirs:
                day_map = {x["行业"]: x for x in all_scores[d.name]}
                if day_map.get(name) is not None:
                    history_count += 1
            if history_count >= max(2, len(date_dirs) * 0.4):
                top_names.append(name)
            if len(top_names) >= top_n:
                break

        dates = []
        series = {name: [] for name in top_names}
        series_flow = {name: [] for name in top_names}
        details = {}

        for d in date_dirs:
            dates.append(d.name)
            day_map = {s["行业"]: s for s in all_scores[d.name]}
            for name in top_names:
                s = day_map.get(name)
                series[name].append(round(s.get("综合得分") or 0, 1) if s else None)
                series_flow[name].append(round(s.get("主力净流入率") or 0, 2) if s else None)
                if s:
                    key = f"{name}|{d.name}"
                    details[key] = {
                        "score": round(s.get("综合得分") or 0, 1),
                        "flow_score": round(s.get("资金流分") or 0, 1),
                        "momentum_score": round(s.get("动量分") or 0, 1),
                        "vol_score": round(s.get("量价分") or 0, 1),
                        "inflow_rate": round(s.get("主力净流入率") or 0, 2),
                        "inflow_days": s.get("连续流入天数"),
                        "short_mom": round(s.get("短期动量"), 1) if s.get("短期动量") is not None else None,
                        "medium_mom": round(s.get("中期动量"), 1) if s.get("中期动量") is not None else None,
                        "rsi": round(s.get("RSI"), 1) if s.get("RSI") is not None else None,
                        "k": round(s.get("K"), 1) if s.get("K") is not None else None,
                        "d": round(s.get("D"), 1) if s.get("D") is not None else None,
                        "j": round(s.get("J"), 1) if s.get("J") is not None else None,
                        "kdj_cross": "金叉" if s.get("KDJ金叉") else ("死叉" if s.get("KDJ死叉") else None),
                        "macd_cross": "金叉" if s.get("MACD金叉") else ("死叉" if s.get("MACD死叉") else None),
                        "adx": round(s.get("ADX"), 1) if s.get("ADX") is not None else None,
                        "ma_align": s.get("均线排列"),
                        "cci": round(s.get("CCI"), 1) if s.get("CCI") is not None else None,
                        "vol_ratio": round(s.get("量比"), 2) if s.get("量比") is not None else None,
                        "chg": round(s.get("涨跌幅"), 2) if s.get("涨跌幅") is not None else None,
                    }

        return {
            "dates": json.dumps(dates, ensure_ascii=False),
            "top_names": json.dumps(top_names, ensure_ascii=False),
            "score_series": json.dumps(series, ensure_ascii=False),
            "flow_series": json.dumps(series_flow, ensure_ascii=False),
            "details": json.dumps(details, ensure_ascii=False),
        }

    @staticmethod
    def _fmt(v, fmt_str=".1f", default="-"):
        if v is None:
            return default
        return format(v, fmt_str)

    @staticmethod
    def _fmt_html(v, fmt_str=".1f", cls="", default="-"):
        if v is None:
            return f'<span class="sb-val">{default}</span>'
        s = format(v, fmt_str)
        if cls:
            return f'<span class="sb-val {cls}">{s}</span>'
        return f'<span class="sb-val">{s}</span>'

    @staticmethod
    def _generate_advice(s):
        html_parts = []

        cf = s.get("资金流分", 50)
        inflow_rate = s.get("主力净流入率")
        inflow_days = s.get("连续流入天数", 0)
        big_order = s.get("大单占比")
        inflow_cls = "num-up" if (inflow_rate or 0) > 0 else "num-down"
        inflow_display = (f"+{inflow_rate:.2f}%" if (inflow_rate or 0) >= 0 else f"{inflow_rate:.2f}%") if inflow_rate is not None else "-"

        html_parts.append(f'<div class="sb-section"><div class="sb-section-title">资金流 · 权重 40% · 得分 {Reporter._fmt(cf)}</div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">主力净流入率</span><span class="sb-val {inflow_cls}">{inflow_display}</span></div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">连续流入</span><span class="sb-val">{inflow_days} 天</span></div>')
        if big_order is not None:
            html_parts.append(f'<div class="sb-row"><span class="sb-label">大单占比</span><span class="sb-val">{Reporter._fmt(big_order, ".1f")}%</span></div>')
        if s.get("主力净流入额") is not None:
            html_parts.append(f'<div class="sb-row"><span class="sb-label">净流入额</span><span class="sb-val">{Reporter._fmt(s.get("主力净流入额"), ".2f")}亿</span></div>')
        html_parts.append('</div>')

        mom = s.get("动量分", 50)
        sm = s.get("短期动量")
        mm = s.get("中期动量")
        accel = s.get("加速度")
        sm_cls = "num-up" if (sm or 0) > 0 else "num-down"
        mm_cls = "num-up" if (mm or 0) > 0 else "num-down"
        accel_cls = "num-up" if (accel or 0) > 0 else "num-down"

        html_parts.append(f'<div class="sb-section"><div class="sb-section-title">动量 · 权重 35% · 得分 {Reporter._fmt(mom)}</div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">短期动量 (5日)</span><span class="sb-val {sm_cls}">{"%+.1f" % sm + "%" if sm is not None else "-"}</span></div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">中期动量 (20日)</span><span class="sb-val {mm_cls}">{"%+.1f" % mm + "%" if mm is not None else "-"}</span></div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">加速度</span><span class="sb-val {accel_cls}">{"%+.1f" % accel if accel is not None else "-"}</span></div>')
        html_parts.append('</div>')

        vp = s.get("量价分", 50)
        vol_ratio = s.get("量比")
        coord = s.get("价量配合度")

        html_parts.append(f'<div class="sb-section"><div class="sb-section-title">量价 · 权重 25% · 得分 {Reporter._fmt(vp)}</div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">量比</span><span class="sb-val">{Reporter._fmt(vol_ratio, ".2f")}</span></div>')
        if coord is not None:
            if coord > 0:
                coord_html = '<span style="color:#e0887a;">配合</span>'
            elif coord < 0:
                coord_html = '<span style="color:#c4943a;">背离</span>'
            else:
                coord_html = '<span style="color:#8a8070;">中性</span>'
        else:
            coord_html = "-"
        html_parts.append(f'<div class="sb-row"><span class="sb-label">价量配合度</span><span class="sb-val">{coord_html}</span></div>')
        html_parts.append('</div>')

        rsi = s.get("RSI")
        k_val = s.get("K")
        d_val = s.get("D")
        j_val = s.get("J")
        dif_val = s.get("DIF")
        dea_val = s.get("DEA")
        kdj_cross_str = "金叉" if s.get("KDJ金叉") else ("死叉" if s.get("KDJ死叉") else "")
        macd_cross_str = "金叉" if s.get("MACD金叉") else ("死叉" if s.get("MACD死叉") else "")
        adx_val = s.get("ADX")
        ma_align = s.get("均线排列")

        rsi_cls = "num-up" if (rsi is not None and rsi > 70) else ("num-down" if (rsi is not None and rsi < 30) else "")
        adx_cls = "num-up" if (adx_val is not None and adx_val > 25) else ""
        ma_cls = "num-up" if ma_align == "多头排列" else ("num-down" if ma_align == "空头排列" else "")

        html_parts.append('<div class="sb-section"><div class="sb-section-title">技术面</div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">RSI(14)</span><span class="sb-val {rsi_cls}">{Reporter._fmt(rsi)}</span></div>')

        kdj_display = f"K{Reporter._fmt(k_val)}/D{Reporter._fmt(d_val)}/J{Reporter._fmt(j_val)}"
        if kdj_cross_str:
            kdj_display += f' <span class="badge {"badge-up" if kdj_cross_str == "金叉" else "badge-down"}">{kdj_cross_str}</span>'
        html_parts.append(f'<div class="sb-row"><span class="sb-label">KDJ</span><span class="sb-val">{kdj_display}</span></div>')

        macd_display = f"DIF{Reporter._fmt(dif_val, '.2f')}/DEA{Reporter._fmt(dea_val, '.2f')}"
        if macd_cross_str:
            macd_display += f' <span class="badge {"badge-up" if macd_cross_str == "金叉" else "badge-down"}">{macd_cross_str}</span>'
        html_parts.append(f'<div class="sb-row"><span class="sb-label">MACD</span><span class="sb-val">{macd_display}</span></div>')

        html_parts.append(f'<div class="sb-row"><span class="sb-label">ADX</span><span class="sb-val {adx_cls}">{Reporter._fmt(adx_val)}</span></div>')
        html_parts.append(f'<div class="sb-row"><span class="sb-label">均线排列</span><span class="sb-val {ma_cls}">{ma_align or "-"}</span></div>')
        html_parts.append('</div>')

        pos = 0
        neg = 0
        factors = []

        if (s.get("主力净流入率") or 0) > 0:
            pos += 1
            factors.append({"text": "资金净流入", "positive": True})
        else:
            neg += 1
            factors.append({"text": "资金净流出", "positive": False})

        if (sm or 0) > 0:
            pos += 1
            factors.append({"text": "短期动量向上", "positive": True})
        else:
            neg += 1
            factors.append({"text": "短期动量向下", "positive": False})

        if (accel or 0) > 0:
            pos += 1
            factors.append({"text": "加速上行", "positive": True})
        else:
            neg += 1
            factors.append({"text": "减速下行", "positive": False})

        if rsi is not None:
            if 40 < rsi < 70:
                pos += 1
                factors.append({"text": f"RSI({Reporter._fmt(rsi)})处于健康区间", "positive": True})
            elif rsi > 70:
                neg += 1
                factors.append({"text": f"RSI({Reporter._fmt(rsi)})超买，短期可能回调", "positive": False})
            elif rsi < 30:
                pos += 1
                factors.append({"text": f"RSI({Reporter._fmt(rsi)})超卖，短期可能反弹", "positive": True})

        kdj_sig = s.get("KDJ信号")
        if kdj_sig == 1:
            pos += 1
            factors.append({"text": "KDJ金叉/偏多", "positive": True})
        elif kdj_sig == -1:
            neg += 1
            factors.append({"text": "KDJ死叉/偏空", "positive": False})

        macd_sig = s.get("MACD信号")
        if macd_sig == 1:
            pos += 1
            factors.append({"text": "MACD偏多", "positive": True})
        elif macd_sig == -1:
            neg += 1
            factors.append({"text": "MACD偏空", "positive": False})

        if (coord or 0) > 0:
            pos += 1
            factors.append({"text": "价量配合良好", "positive": True})
        elif (coord or 0) < 0:
            neg += 1
            factors.append({"text": "价量背离，需警惕", "positive": False})

        if adx_val is not None:
            if adx_val > 25:
                pos += 1
                factors.append({"text": f"ADX({Reporter._fmt(adx_val)})强趋势", "positive": True})
            elif adx_val < 20:
                factors.append({"text": f"ADX({Reporter._fmt(adx_val)})趋势较弱", "positive": False})

        if ma_align == "多头排列":
            pos += 1
            factors.append({"text": "均线多头排列", "positive": True})
        elif ma_align == "空头排列":
            neg += 1
            factors.append({"text": "均线空头排列", "positive": False})

        if s.get("KDJ金叉"):
            factors.append({"text": "今日KDJ金叉信号", "positive": True})
        if s.get("MACD金叉"):
            factors.append({"text": "今日MACD金叉信号", "positive": True})

        score = s.get("综合得分", 50)

        if score >= 70:
            outlook = "强烈看多"
            label = "up"
            detail = "多项指标共振向上，短期动量强劲，资金持续流入。未来5日大概率延续强势。"
        elif score >= 57:
            if pos >= neg + 1:
                outlook = "偏多"
                label = "up"
                detail = "多数指标偏乐观，短期有上行动能。未来5日可关注逢低机会。"
            elif pos == neg:
                outlook = "中性偏多"
                label = "neutral"
                detail = "多空信号交织，短期或以震荡为主。建议观望等待更明确方向。"
            else:
                outlook = "中性偏空"
                label = "neutral"
                detail = "部分指标走弱但仍未确认反转。未来5日关注是否跌破支撑位。"
        elif score >= 43:
            if pos >= neg + 1:
                outlook = "震荡偏多"
                label = "neutral"
                detail = "得分中等但部分指标偏多，短期可能小幅反弹。建议小仓位试探。"
            elif pos == neg:
                outlook = "震荡"
                label = "neutral"
                detail = "多空均衡，无明显方向信号。未来5日大概率横盘整理，观望为主。"
            else:
                outlook = "震荡偏空"
                label = "neutral"
                detail = "弱势信号略多，短期下行压力存在。未来5日注意控制风险。"
        else:
            if neg >= pos + 2:
                outlook = "偏空"
                label = "down"
                detail = "多数指标偏空，资金流出明显。未来5日以规避为主，不宜追高。"
            else:
                outlook = "弱势"
                label = "down"
                detail = "整体评分偏低，动量及资金面均不乐观。未来5日建议回避。"

        outlook_class = {
            "up": "badge-up", "neutral": "badge-neutral", "down": "badge-down"
        }.get(label, "badge-neutral")

        return {
            "advice_summary": outlook,
            "advice_label": label,
            "advice_class": outlook_class,
            "advice_detail": detail,
            "score_breakdown": "\n".join(html_parts),
            "factors": factors,
            "positive_count": pos,
            "negative_count": neg,
        }

    def _enrich_advice(self, scores):
        for s in scores:
            s["__advice"] = self._generate_advice(s)
        return scores

    def _prepare_context(self, scores, date_str):
        scores = self._enrich_advice(scores)

        sector_map = {}
        map_file = PROJECT_ROOT / "data" / "cache" / "stock_sector_map.json"
        if map_file.exists():
            with open(map_file, "r", encoding="utf-8") as f:
                sector_map = json.load(f)

        top5 = [s for s in scores if s.get("综合得分") is not None][:5]
        bot5 = [s for s in scores if s.get("综合得分") is not None][-5:]

        fund_inflow_top = sorted(scores, key=lambda x: x.get("主力净流入率", -999), reverse=True)[:5]
        fund_outflow_top = sorted(scores, key=lambda x: x.get("主力净流入率", 999))[:5]

        golden_cross_KDJ = [s for s in scores if s.get("KDJ金叉")]
        golden_cross_MACD = [s for s in scores if s.get("MACD金叉")]
        dead_cross = [s for s in scores if s.get("KDJ死叉") or s.get("MACD死叉")]

        rsi_overbought = [s for s in scores if s.get("RSI") is not None and s["RSI"] > 70]
        rsi_oversold = [s for s in scores if s.get("RSI") is not None and s["RSI"] < 30]

        anomaly = [s for s in scores
                   if (s.get("价量配合度") is not None and s["价量配合度"] < 0)
                   or (s.get("成交量异动") is not None and abs(s["成交量异动"]) > 1.0)]

        scatter_data = []
        for s in scores:
            if s.get("短期动量") is not None and s.get("中期动量") is not None:
                scatter_data.append({
                    "name": s["行业"],
                    "short": s["短期动量"],
                    "medium": s["中期动量"],
                    "accel": s.get("加速度", 0),
                    "score": s.get("综合得分", 0),
                })

        bar_data = []
        for s in scores[:20]:
            bar_data.append({"name": s["行业"], "score": round(s.get("综合得分", 0), 1)})

        momentum_detail_map = {}
        for s in scores:
            if s.get("动量分") is None:
                continue
            name = s["行业"]
            short_rps_rank = s.get("短期RPS排名")
            medium_rps_rank = s.get("中期RPS排名")
            total = len(scores) if short_rps_rank is not None or medium_rps_rank is not None else 0
            momentum_detail_map[name] = {
                "sector": name,
                "momentum_score": round(s.get("动量分", 0), 1),
                "short_mom": round(s["短期动量"], 1) if s.get("短期动量") is not None else None,
                "medium_mom": round(s["中期动量"], 1) if s.get("中期动量") is not None else None,
                "accel": round(s.get("加速度", 0), 1) if s.get("加速度") is not None else None,
                "short_rps": short_rps_rank,
                "medium_rps": medium_rps_rank,
                "total": total,
                "rsi": round(s["RSI"], 1) if s.get("RSI") is not None else None,
                "k": round(s["K"], 1) if s.get("K") is not None else None,
                "d": round(s["D"], 1) if s.get("D") is not None else None,
                "j": round(s["J"], 1) if s.get("J") is not None else None,
                "kdj_cross": "金叉" if s.get("KDJ金叉") else ("死叉" if s.get("KDJ死叉") else "无"),
                "macd_cross": "金叉" if s.get("MACD金叉") else ("死叉" if s.get("MACD死叉") else "无"),
                "dif": round(s["DIF"], 2) if s.get("DIF") is not None else None,
                "dea": round(s["DEA"], 2) if s.get("DEA") is not None else None,
                "adx": round(s["ADX"], 1) if s.get("ADX") is not None else None,
                "ma_align": s.get("均线排列"),
                "chg": round(s["涨跌幅"], 2) if s.get("涨跌幅") is not None else None,
            }

        result = {
            "date": date_str,
            "scores": scores,
            **self.load_cycle_trend_context(),
            "sector_map": json.dumps(sector_map, ensure_ascii=False),
            "top5": top5,
            "bot5": bot5,
            "fund_inflow_top": fund_inflow_top,
            "fund_outflow_top": fund_outflow_top,
            "golden_cross_KDJ": golden_cross_KDJ,
            "golden_cross_MACD": golden_cross_MACD,
            "dead_cross": dead_cross,
            "rsi_overbought": rsi_overbought,
            "rsi_oversold": rsi_oversold,
            "anomaly": anomaly,
            "scatter_data": json.dumps(scatter_data, ensure_ascii=False),
            "bar_data": json.dumps(bar_data, ensure_ascii=False),
            "total_sectors": len(scores),
            "sufficient_data": sum(1 for s in scores if s.get("数据充足")),
        }

        raw_dirs = sorted([d for d in (PROJECT_ROOT / "data" / "raw").iterdir()
                           if d.is_dir() and (d / "sector_summary.csv").exists()])
        result["dates_count"] = len(raw_dirs)

        trend = self.load_trend_data(top_n=5)
        if trend:
            result["has_trend"] = True
            result["trend_dates"] = trend["dates"]
            result["trend_names"] = trend["top_names"]
            result["trend_scores"] = trend["score_series"]
            result["trend_flows"] = trend["flow_series"]
            result["trend_details"] = trend["details"]
        else:
            result["has_trend"] = False

        bt_file = PROJECT_ROOT / "data" / "backtest" / "backtest_result.json"
        if bt_file.exists():
            with open(bt_file, "r", encoding="utf-8") as f:
                bt = json.load(f)
            result["has_backtest"] = True
            result["bt_dates"] = json.dumps(bt["dates"], ensure_ascii=False)
            result["bt_top"] = json.dumps(bt["top_returns"])
            result["bt_bot"] = json.dumps(bt["bot_returns"])
            result["bt_bench"] = json.dumps(bt["bench_returns"])
            result["bt_top_rel"] = json.dumps(bt["top_relative"])
            result["bt_bot_rel"] = json.dumps(bt["bot_relative"])
            result["bt_final_top"] = bt["final_top"]
            result["bt_final_bot"] = bt["final_bot"]
            result["bt_final_bench"] = bt["final_bench"]
            result["bt_pool_size"] = int(bt.get("avg_pool_size", 0))
        else:
            result["has_backtest"] = False

        st_file = PROJECT_ROOT / "data" / "backtest" / "simtrade_result.json"
        if st_file.exists():
            with open(st_file, "r", encoding="utf-8") as f:
                st = json.load(f)
            result["has_simtrade"] = True
            result["st_dates"] = json.dumps(st["dates"], ensure_ascii=False)
            result["st_nav"] = json.dumps(st["nav_series"])
            result["st_cred"] = json.dumps(st["cred_series"])
            result["st_return_pct"] = st["total_return_pct"]
            result["st_credibility"] = st["final_credibility"]
            result["st_total_stops"] = st["total_stops"]
            result["st_total_trims"] = st.get("total_trims", 0)
            result["st_dates_count"] = len(st["dates"])
            result["st_last_date"] = st["dates"][-1] if st["dates"] else ""
            if st["trade_log"]:
                last_day = st["trade_log"][-1]
                all_trade_dates = st.get("dates", [])
                last_trade_date = all_trade_dates[-1] if all_trade_dates else ""
                for h in last_day.get("holdings", []):
                    entry_date = h.get("entry_date", last_trade_date)
                    holding_days = sum(1 for d in all_trade_dates if entry_date <= d <= last_trade_date)
                    h["holding_days"] = holding_days
                result["st_holdings"] = last_day["holdings"]
                result["st_missing_returns"] = last_day.get("missing_returns", [])
                result["st_return_data_complete"] = last_day.get("return_data_complete", True)
                result["st_missing_returns_count"] = len(result["st_missing_returns"])
                result["st_last_nav"] = last_day.get("nav", 0)
                result["st_last_pnl_pct"] = last_day.get("pnl_pct", 0)
                result["st_last_credibility"] = last_day.get("credibility", 0)
                result["st_last_positions"] = last_day.get("positions", 0)
            result["st_stop_events"] = st["stop_loss_events"]
            result["st_trim_events"] = st.get("trim_events", [])
            result["st_nav_series"] = json.dumps(st["nav_series"])
            result["st_cred_series"] = json.dumps(st["cred_series"])
            result["st_stop_events_json"] = json.dumps(st["stop_loss_events"], ensure_ascii=False)

            holding_history = {}
            for day_log in st.get("trade_log", []):
                d = day_log["date"]
                for h in day_log.get("holdings", []):
                    name = h["sector"]
                    if name not in holding_history:
                        holding_history[name] = {
                            "sector": name,
                            "etf": h["etf"],
                            "etf_name": h["etf_name"],
                            "entry_date": h.get("entry_date", h.get("strategy", "")),
                            "daily": [],
                        }
                    holding_history[name]["daily"].append({
                        "date": d,
                        "pnl_pct": h["pnl_pct"],
                        "invested": h["invested"],
                        "cost_basis": h.get("cost_basis", h["invested"]),
                        "market_value": h.get("market_value", h["invested"]),
                        "market_peak": h.get("market_peak", h["invested"]),
                        "pct_from_market_peak": h.get("pct_from_market_peak", 0),
                        "daily_return_pct": h.get("daily_return_pct"),
                        "return_available": h.get("return_available", True),
                        "odds": h["odds"],
                    })
            for name in holding_history:
                holding_history[name]["daily"].sort(key=lambda x: x["date"])
            result["st_holding_history"] = json.dumps(holding_history, ensure_ascii=False)
        else:
            result["has_simtrade"] = False

        leader = self.load_leader_stocks(top_n=3)
        cap_leaders = self.load_cap_leaders(top_n=3)
        result["leaders"] = {"surge": leader, "cap": cap_leaders}

        sector_detail_map = {}
        for s in scores:
            adv = s.get("__advice", {})
            name = s["行业"]
            sector_detail_map[name] = {
                "advice_summary": adv.get("advice_summary", ""),
                "advice_label": adv.get("advice_label", "neutral"),
                "advice_class": adv.get("advice_class", "badge-neutral"),
                "advice_detail": adv.get("advice_detail", ""),
                "score_breakdown": adv.get("score_breakdown", ""),
                "factors": adv.get("factors", []),
                "surge_leaders": leader.get(name, []),
                "cap_leaders": cap_leaders.get(name, []),
            }
        result["sector_detail_map"] = json.dumps(sector_detail_map, ensure_ascii=False)
        result["momentum_detail_map"] = json.dumps(momentum_detail_map, ensure_ascii=False)

        return result

    def render(self, date_str=None):
        if date_str is None:
            date_str = datetime.now().strftime("%Y-%m-%d")

        scores = self.load_scores(date_str)
        if scores is None:
            return None

        ctx = self._prepare_context(scores, date_str)
        template = self.env.get_template("report.html")
        html = template.render(**ctx)

        self.output_dir.mkdir(parents=True, exist_ok=True)
        out_file = self.output_dir / f"{date_str}.html"
        with open(out_file, "w", encoding="utf-8") as f:
            f.write(html)
        logger.info(f"Report generated: {out_file}")

        self._cleanup_old_reports()
        return out_file

    def open_report(self, filepath):
        if os.environ.get("CI") or os.environ.get("TRAE_RUNTIME"):
            logger.info("Report auto-open skipped in non-interactive environment")
            return
        if filepath and filepath.exists():
            webbrowser.open(f"file://{filepath.resolve()}")
            logger.info("Report opened in browser")

    def _cleanup_old_reports(self, keep_days=90):
        cutoff = datetime.now() - timedelta(days=keep_days)
        for f in self.output_dir.glob("*.html"):
            mtime = datetime.fromtimestamp(f.stat().st_mtime)
            if mtime < cutoff:
                f.unlink()
                logger.info(f"Cleaned up expired report: {f.name}")


if __name__ == "__main__":
    r = Reporter()
    path = r.render()
    if path:
        r.open_report(path)
