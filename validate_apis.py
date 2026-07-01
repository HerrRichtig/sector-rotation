"""
AKShare 接口可用性验证脚本 v2
逐个测试接口，记录返回字段与预期差异
"""
import sys
import os
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import akshare as ak
import pandas as pd

RESULT_FILE = "validate_results.txt"

def log(msg):
    print(msg)
    with open(RESULT_FILE, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def test_api(name, func, *args, **kwargs):
    log(f"\n{'='*60}")
    log(f"测试接口: {name}")
    log(f"{'='*60}")
    try:
        df = func(*args, **kwargs)
        if isinstance(df, pd.DataFrame):
            log(f"  ✓ 成功 — {len(df)} 行, {len(df.columns)} 列")
            log(f"  列名: {list(df.columns)}")
            log(f"  前3行预览:")
            pd.set_option('display.max_columns', None)
            pd.set_option('display.width', 200)
            pd.set_option('display.max_colwidth', 20)
            log(df.head(3).to_string())
        else:
            log(f"  ✓ 成功 — 返回类型: {type(df)}")
            log(f"  内容: {str(df)[:500]}")
        return df
    except Exception as e:
        log(f"  ✗ 失败: {type(e).__name__}: {e}")
        return None


def main():
    if os.path.exists(RESULT_FILE):
        os.remove(RESULT_FILE)

    log(f"AKShare 接口验证 — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"AKShare 版本: {ak.__version__}")

    # 1. 板块资金流排名（东方财富）
    log("\n\n>>> 接口 1: 板块资金流排名 (东方财富)")
    test_api("stock_sector_fund_flow_rank",
             ak.stock_sector_fund_flow_rank,
             indicator="今日", sector_type="行业资金流")
    time.sleep(3)

    # 2. 申万一级行业分类
    log("\n\n>>> 接口 2: 申万一级行业分类")
    test_api("sw_index_first_info",
             ak.sw_index_first_info)
    time.sleep(3)

    # 3a. 同花顺行业一览表（含行情数据）
    log("\n\n>>> 接口 3a: 同花顺行业一览表")
    test_api("stock_board_industry_summary_ths",
             ak.stock_board_industry_summary_ths)
    time.sleep(3)

    # 3b. 同花顺行业指数（板块行情）
    log("\n\n>>> 接口 3b: 同花顺行业指数")
    test_api("stock_board_industry_index_ths",
             ak.stock_board_industry_index_ths)
    time.sleep(3)

    # 4. 个股资金流
    log("\n\n>>> 接口 4: 个股资金流 (600519 贵州茅台)")
    test_api("stock_individual_fund_flow",
             ak.stock_individual_fund_flow,
             stock="600519", market="sh")

    # 补充: 交易日历校验
    log("\n\n>>> 补充接口: 交易日历 (新浪)")
    test_api("tool_trade_date_hist_sina",
             ak.tool_trade_date_hist_sina)
    time.sleep(3)

    # 补充: 东财行业板块实时行情 (全量)
    log("\n\n>>> 补充接口: 东方财富行业板块名称列表")
    test_api("stock_board_industry_name_em",
             ak.stock_board_industry_name_em)

    log(f"\n\n{'='*60}")
    log(f"验证完成 — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"结果已保存至: {RESULT_FILE}")


if __name__ == "__main__":
    main()
