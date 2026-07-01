"""
stock_lookup.py - Stock-to-sector lookup module
Builds mapping from SW index constituents, queries local scores for stock info
"""
import os
import sys
import json
import logging
import time
from pathlib import Path

import yaml
import akshare as ak

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def setup_logging():
    logger = logging.getLogger("stock_lookup")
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


def build_sector_map():
    config = load_config()
    interval = max(config["collector"]["request_interval"], 6.0)

    sw_info = ak.sw_index_first_info()
    sw_codes = sw_info["行业代码"].str.replace(".SI", "", regex=False).tolist()
    sw_names = sw_info["行业名称"].tolist()

    stock_to_sw = {}
    failed = []

    for code, name in zip(sw_codes, sw_names):
        for attempt in range(3):
            try:
                time.sleep(interval)
                df = ak.index_component_sw(symbol=code)
                for _, row in df.iterrows():
                    sc = str(row["证券代码"])
                    stock_to_sw[sc] = name
                logger.info(f"  {name} ({code}): {len(df)} stocks (attempt {attempt+1})")
                break
            except Exception as e:
                if attempt < 2:
                    logger.warning(f"  {name} ({code}) attempt {attempt+1} failed: {e}, retrying...")
                    time.sleep(8)
                else:
                    logger.warning(f"  {name} ({code}) FAILED after 3 attempts: {e}")
                    failed.append(name)

    cache_dir = PROJECT_ROOT / "data" / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    map_file = cache_dir / "stock_sector_map.json"
    with open(map_file, "w", encoding="utf-8") as f:
        json.dump(stock_to_sw, f, ensure_ascii=False, indent=2)

    logger.info(f"Map built: {len(stock_to_sw)} stocks across {len(sw_codes) - len(failed)} SW industries -> {map_file}")
    if failed:
        logger.warning(f"Failed industries: {failed}")
    return stock_to_sw


def load_sector_map():
    map_file = PROJECT_ROOT / "data" / "cache" / "stock_sector_map.json"
    if not map_file.exists():
        return None
    with open(map_file, "r", encoding="utf-8") as f:
        return json.load(f)


def load_scores(date_str=None):
    if date_str is None:
        max_dir = None
        raw_dir = PROJECT_ROOT / "data" / "history"
        for d in raw_dir.iterdir():
            if d.is_dir() and (d / "scores.json").exists():
                if max_dir is None or d.name > max_dir:
                    max_dir = d.name
        date_str = max_dir
    if date_str is None:
        return []
    scores_file = PROJECT_ROOT / "data" / "history" / date_str / "scores.json"
    if not scores_file.exists():
        return []
    with open(scores_file, "r", encoding="utf-8") as f:
        return json.load(f)


def lookup(stock_code, sector_map=None, scores=None):
    stock_code = str(stock_code).zfill(6)

    if sector_map is None:
        sector_map = load_sector_map()
    if scores is None:
        scores = load_scores()

    sw_name = sector_map.get(stock_code)

    if sw_name is None:
        return {"code": stock_code, "found": False, "sw_industry": None, "related_sectors": []}

    sw_keywords = {
        "农林牧渔": ["农业", "林业", "牧业", "渔业"],
        "基础化工": ["化工"],
        "钢铁": ["钢铁"],
        "有色金属": ["有色", "金属"],
        "电子": ["电子", "半导体", "光学", "LED", "芯片", "集成电路"],
        "汽车": ["汽车"],
        "家用电器": ["家电", "电器"],
        "食品饮料": ["食品", "饮料", "白酒", "乳业", "调味"],
        "纺织服饰": ["纺织", "服装", "服饰"],
        "轻工制造": ["轻工"],
        "医药生物": ["医药", "医疗", "药", "生物"],
        "公用事业": ["电力", "燃气", "水务"],
        "交通运输": ["交通", "物流", "港口", "航运", "公路", "铁路", "机场"],
        "房地产": ["房地产"],
        "商贸零售": ["零售", "贸易", "电商"],
        "社会服务": ["旅游", "酒店", "教育", "社会服务"],
        "银行": ["银行"],
        "非银金融": ["金融", "证券", "保险", "多元金融"],
        "综合": ["综合"],
        "建筑材料": ["建材", "建筑"],
        "建筑装饰": ["建筑", "装饰"],
        "电力设备": ["电力", "电池", "光伏", "风电", "电源", "电网"],
        "机械设备": ["设备", "机械", "电机", "自动化", "通用设备", "专用设备", "轨交"],
        "国防军工": ["军工"],
        "计算机": ["计算机", "软件", "IT", "通信", "互联网"],
        "传媒": ["传媒", "影视", "游戏", "文化"],
        "通信": ["通信", "通信设备", "通信服务"],
        "煤炭": ["煤炭"],
        "石油石化": ["石油"],
        "环保": ["环保"],
        "美容护理": ["美容"],
    }

    related = []
    keywords = sw_keywords.get(sw_name, [sw_name[:2]])
    for s in scores:
        s_name = s.get("行业", "")
        for kw in keywords:
            if kw in s_name:
                if s_name not in [r["行业"] for r in related]:
                    related.append({
                        "行业": s_name,
                        "排名": s.get("排名"),
                        "综合得分": s.get("综合得分"),
                        "资金流分": s.get("资金流分"),
                        "动量分": s.get("动量分"),
                        "量价分": s.get("量价分"),
                        "主力净流入率": s.get("主力净流入率"),
                        "短期动量": s.get("短期动量"),
                        "中期动量": s.get("中期动量"),
                        "RSI": s.get("RSI"),
                        "__advice": s.get("__advice"),
                    })
                break

    related.sort(key=lambda x: x.get("综合得分", 0) or 0, reverse=True)

    return {
        "code": stock_code,
        "found": True,
        "sw_industry": sw_name,
        "related_sectors": related,
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build_sector_map()
    elif len(sys.argv) > 1:
        result = lookup(sys.argv[1])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        result = lookup("002371")
        print(json.dumps(result, ensure_ascii=False, indent=2))
