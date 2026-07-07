"""
collector.py - Data collection layer
Fetches data from AKShare and caches locally

Data source: 同花顺 (THS) APIs
- Industry list: stock_board_industry_name_ths
- History K-line: stock_board_industry_index_ths
- Daily fund flow: stock_fund_flow_industry
- Daily summary: stock_board_industry_summary_ths
- Trading calendar: tool_trade_date_hist_sina
"""
import os
import sys
import time
import json
import logging
import hashlib
from datetime import datetime, timedelta, date
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import akshare as ak


def setup_logging():
    logger = logging.getLogger("collector")
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.handlers.clear()
    logger.addHandler(handler)
    return logger


logger = setup_logging()
PROJECT_ROOT = Path(__file__).parent.parent


def load_config():
    config_path = Path(__file__).parent / "config.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class Collector:
    def __init__(self, config=None):
        self.config = config or load_config()
        c = self.config["collector"]
        self.retry_times = c["retry_times"]
        self.backoff_base = c["retry_backoff_base"]
        self.request_interval = c["request_interval"]
        self.timeout = c["timeout"]
        self.data_raw = PROJECT_ROOT / "data" / "raw"
        self.data_cache = PROJECT_ROOT / "data" / "cache"
        self.data_history = PROJECT_ROOT / "data" / "history"
        self._trading_calendar = None

    def _retry_call(self, func, *args, **kwargs):
        last_exc = None
        for attempt in range(self.retry_times):
            try:
                time.sleep(self.request_interval)
                return func(*args, **kwargs)
            except Exception as e:
                last_exc = e
                wait = self.backoff_base ** attempt
                logger.warning(f"Attempt {attempt+1} failed: {e}, retrying in {wait}s...")
                time.sleep(wait)
        raise last_exc

    # ==========================================
    # 1.1 Trading day validation
    # ==========================================
    def _load_trading_calendar(self):
        if self._trading_calendar is not None:
            return self._trading_calendar
        df = self._retry_call(ak.tool_trade_date_hist_sina)
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        self._trading_calendar = set(df["trade_date"].dt.date)
        logger.info(f"Trading calendar loaded: {len(self._trading_calendar)} trading days")
        return self._trading_calendar

    def is_trading_day(self, dt=None):
        if dt is None:
            dt = date.today()
        if isinstance(dt, datetime):
            dt = dt.date()
        cal = self._load_trading_calendar()
        return dt in cal

    def get_latest_trading_day(self):
        cal = self._load_trading_calendar()
        today = date.today()
        while today >= date(2020, 1, 1):
            if today in cal:
                return today
            today -= timedelta(days=1)
        raise RuntimeError("No recent trading day found")

    def _validate_realtime_snapshot_date(self, date_str):
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        latest_date = self.get_latest_trading_day()
        if target_date != latest_date:
            raise ValueError(
                f"Realtime snapshot APIs can only write latest trading day {latest_date:%Y-%m-%d}, got {date_str}"
            )

    def _save_realtime_snapshot(self, df, date_str, filename):
        self._validate_realtime_snapshot_date(date_str)
        csv_bytes = df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        new_hash = hashlib.md5(csv_bytes).hexdigest()
        if self.data_raw.exists():
            for existing in self.data_raw.glob(f"*/{filename}"):
                if existing.parent.name == date_str:
                    continue
                existing_hash = hashlib.md5(existing.read_bytes()).hexdigest()
                if existing_hash == new_hash:
                    raise ValueError(
                        f"Realtime snapshot {filename} for {date_str} duplicates existing {existing.parent.name}"
                    )
        out_dir = self.data_raw / date_str
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / filename
        out_file.write_bytes(csv_bytes)
        return out_file

    # ==========================================
    # 1.2 Industry list
    # ==========================================
    def fetch_industry_list(self, force_refresh=False):
        cache_file = self.data_cache / "ths_industry.json"
        if cache_file.exists() and not force_refresh:
            mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
            if (datetime.now() - mtime).days < self.config["collector"].get("shenwan_cache_days", 7):
                with open(cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                logger.info(f"Loaded industry list from cache: {len(data)} sectors")
                return data

        df = self._retry_call(ak.stock_board_industry_name_ths)
        industry_list = []
        for _, row in df.iterrows():
            industry_list.append({"name": str(row["name"]), "code": str(row["code"])})
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(industry_list, f, ensure_ascii=False, indent=2)
        logger.info(f"Industry list cached: {len(industry_list)} sectors -> {cache_file}")
        return industry_list

    def fetch_concept_list(self, force_refresh=False):
        target_names = set(self.config.get("concept_sectors", []))
        if not target_names:
            logger.warning("No concept_sectors configured, skipping concept data")
            return []

        cache_file = self.data_cache / "ths_concept.json"
        if cache_file.exists() and not force_refresh:
            mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
            if (datetime.now() - mtime).days < self.config["collector"].get("shenwan_cache_days", 7):
                with open(cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                logger.info(f"Loaded concept list from cache: {len(data)} sectors")
                return data

        df = self._retry_call(ak.stock_board_concept_name_ths)
        concept_list = []
        for _, row in df.iterrows():
            name = str(row["name"])
            if name in target_names:
                concept_list.append({"name": name, "code": str(row["code"])})

        found = len(concept_list)
        missing = target_names - {c["name"] for c in concept_list}
        logger.info(f"Concept list: {found}/{len(target_names)} matched, missing: {missing}")

        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(concept_list, f, ensure_ascii=False, indent=2)
        logger.info(f"Concept list cached: {len(concept_list)} sectors -> {cache_file}")
        return concept_list

    # ==========================================
    # 1.3 Fund flow collection
    # ==========================================
    def fetch_daily_fund_flow(self, date_str=None):
        if date_str is None:
            date_str = self.get_latest_trading_day().strftime("%Y-%m-%d")

        logger.info(f"Fetching fund flow: stock_fund_flow_industry")
        df = self._retry_call(ak.stock_fund_flow_industry, symbol="即时")

        out_file = self._save_realtime_snapshot(df, date_str, "fund_flow.csv")
        logger.info(f"Fund flow saved: {out_file} ({len(df)} rows)")
        return df

    # ==========================================
    # 1.4 Sector summary + history update
    # ==========================================
    def fetch_daily_summary(self, date_str=None):
        if date_str is None:
            date_str = self.get_latest_trading_day().strftime("%Y-%m-%d")

        logger.info(f"Fetching sector summary: stock_board_industry_summary_ths")
        df = self._retry_call(ak.stock_board_industry_summary_ths)

        out_file = self._save_realtime_snapshot(df, date_str, "sector_summary.csv")
        logger.info(f"Sector summary saved: {out_file} ({len(df)} rows)")
        return df

    @staticmethod
    def _deduplicate_by_industry(df):
        if df is None or len(df) == 0 or "行业" not in df.columns:
            return df
        before = len(df)
        deduped = df.drop_duplicates(subset=["行业"], keep="first").copy()
        removed = before - len(deduped)
        if removed > 0:
            duplicated = df.loc[df["行业"].duplicated(keep=False), "行业"].dropna().astype(str).unique().tolist()
            logger.warning(f"Removed {removed} duplicate industry rows: {duplicated}")
        return deduped

    def fetch_concept_fund_flow(self, date_str=None):
        if date_str is None:
            date_str = self.get_latest_trading_day().strftime("%Y-%m-%d")

        logger.info(f"Fetching concept fund flow: stock_fund_flow_concept")
        df = self._retry_call(ak.stock_fund_flow_concept)
        df = self._deduplicate_by_industry(df)

        out_file = self._save_realtime_snapshot(df, date_str, "fund_flow_concept.csv")
        logger.info(f"Concept fund flow saved: {out_file} ({len(df)} rows)")
        return df

    def fetch_industry_history(self, industry_name, start_date, end_date):
        df = self._retry_call(
            ak.stock_board_industry_index_ths,
            symbol=industry_name,
            start_date=start_date,
            end_date=end_date,
        )
        if df is not None and len(df) > 0:
            df["日期"] = pd.to_datetime(df["日期"])
        return df

    def fetch_concept_history(self, concept_name, start_date, end_date):
        df = self._retry_call(
            ak.stock_board_concept_index_ths,
            symbol=concept_name,
            start_date=start_date,
            end_date=end_date,
        )
        if df is not None and len(df) > 0:
            df["日期"] = pd.to_datetime(df["日期"])
        return df

    def update_all_history(self, lookback_days=60, sector_type="industry"):
        if sector_type == "industry":
            sectors = self.fetch_industry_list()
            fetch_func = self.fetch_industry_history
            label = "industry"
        elif sector_type == "concept":
            sectors = self.fetch_concept_list()
            fetch_func = self.fetch_concept_history
            label = "concept"
        else:
            raise ValueError(f"Unknown sector_type: {sector_type}")

        if not sectors:
            logger.warning(f"No {label} sectors to update")
            return 0, 0, []

        end_date = self.get_latest_trading_day().strftime("%Y%m%d")
        start_date = (self.get_latest_trading_day() - timedelta(days=lookback_days + 10)).strftime("%Y%m%d")

        logger.info(f"Updating history for {len(sectors)} {label} sectors ({start_date} ~ {end_date})")
        updated = 0
        skipped = 0
        failed = []

        for i, s in enumerate(sectors):
            name = s["name"]
            code = s["code"]
            hist_file = self.data_history / f"{code}_{name}.csv"

            need_fetch = True
            if hist_file.exists():
                existing = pd.read_csv(hist_file, parse_dates=["日期"])
                if len(existing) > 0:
                    last_date = existing["日期"].max().date()
                    if self.get_latest_trading_day() <= last_date:
                        need_fetch = False

            if not need_fetch:
                skipped += 1
                if (i + 1) % 20 == 0:
                    logger.info(f"  Progress: {i+1}/{len(sectors)} (skipped {skipped} up-to-date)")
                continue

            try:
                df = fetch_func(name, start_date, end_date)
                if df is not None and len(df) > 0:
                    df.to_csv(hist_file, index=False, encoding="utf-8-sig")
                    updated += 1
                else:
                    failed.append(name)
            except Exception as e:
                logger.warning(f"  {name} history fetch failed: {e}")
                failed.append(name)

            if (i + 1) % 10 == 0:
                logger.info(f"  Progress: {i+1}/{len(sectors)} (updated {updated})")

        logger.info(f"History update complete ({label}): updated {updated}, skipped {skipped}, failed {len(failed)}")
        if failed:
            logger.warning(f"Failed sectors: {failed}")
        return updated, skipped, failed

    def collect_cap_leaders(self, top_n=3):
        cache_file = self.data_cache / "sector_cap_leaders.json"
        if cache_file.exists():
            mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
            if (datetime.now() - mtime).days < self.config["collector"].get("shenwan_cache_days", 7):
                with open(cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                logger.info(f"Loaded cap leaders from cache: {len(data)} sectors")
                return data

        import akshare as ak
        industries = self.fetch_industry_list()
        cap_leaders = {}
        for i, ind in enumerate(industries):
            name = ind["name"]
            code = ind["code"]
            try:
                df = ak.stock_board_industry_cons_ths(symbol=name)
                if df is not None and len(df) > 0:
                    leaders = []
                    for _, row in df.head(top_n).iterrows():
                        leaders.append({
                            "code": str(row.get("代码", "")),
                            "name": str(row.get("名称", "")),
                            "price": float(row.get("最新价", 0)) if row.get("最新价") else 0,
                        })
                    cap_leaders[name] = leaders
            except Exception as e:
                logger.debug(f"Cap leaders fetch failed for {name}: {e}")
                continue
            if (i + 1) % 15 == 0:
                logger.info(f"  Cap leaders progress: {i+1}/{len(industries)}")

        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(cap_leaders, f, ensure_ascii=False, indent=2)
        logger.info(f"Cap leaders cached: {len(cap_leaders)} sectors -> {cache_file}")
        return cap_leaders

    # ==========================================
    # 1.5 Backfill for first run
    # ==========================================
    def _count_existing_data_days(self):
        if not self.data_raw.exists():
            return 0
        return len([d for d in self.data_raw.iterdir()
                    if d.is_dir() and (d / "fund_flow.csv").exists()])

    def _backfill_daily_snapshots(self, count=10):
        logger.warning("Raw snapshot backfill skipped: realtime APIs cannot fetch historical daily snapshots")
        return []

    # ==========================================
    # 1.6 Main pipeline
    # ==========================================
    def run(self, date_str=None):
        if date_str is None:
            target_date = self.get_latest_trading_day()
            date_str = target_date.strftime("%Y-%m-%d")
        else:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()

        if not self.is_trading_day(target_date):
            logger.warning(f"{date_str} is not a trading day, exiting")
            return False

        logger.info(f"=== Collection started: {date_str} ===")
        errors = []

        try:
            self.fetch_industry_list()
        except Exception as e:
            errors.append(f"Industry list: {e}")
            logger.error(f"Industry list fetch failed: {e}")

        try:
            self.fetch_daily_fund_flow(date_str)
        except Exception as e:
            errors.append(f"Fund flow: {e}")
            logger.error(f"Fund flow fetch failed: {e}")

        try:
            self.fetch_daily_summary(date_str)
        except Exception as e:
            errors.append(f"Sector summary: {e}")
            logger.error(f"Sector summary fetch failed: {e}")

        try:
            self.fetch_concept_fund_flow(date_str)
        except Exception as e:
            errors.append(f"Concept fund flow: {e}")
            logger.error(f"Concept fund flow fetch failed: {e}")

        existing_days = self._count_existing_data_days()
        if existing_days <= 1:
            try:
                self._backfill_daily_snapshots(count=10)
            except Exception as e:
                errors.append(f"Backfill: {e}")
                logger.error(f"Backfill failed: {e}")

        map_file = self.data_cache / "stock_sector_map.json"
        if not map_file.exists() or existing_days <= 1:
            try:
                from stock_lookup import build_sector_map
                logger.info("Building stock-to-sector map (one-time, ~2 min)...")
                build_sector_map()
            except Exception as e:
                errors.append(f"Stock map: {e}")
                logger.warning(f"Stock map build failed (non-critical): {e}")

        try:
            self.update_all_history(lookback_days=60, sector_type="industry")
        except Exception as e:
            errors.append(f"History: {e}")
            logger.error(f"Industry history update failed: {e}")

        try:
            self.update_all_history(lookback_days=60, sector_type="concept")
        except Exception as e:
            errors.append(f"Concept history: {e}")
            logger.error(f"Concept history update failed: {e}")

        try:
            self.collect_cap_leaders()
        except Exception as e:
            errors.append(f"Cap leaders: {e}")
            logger.warning(f"Cap leaders collection failed (non-critical): {e}")

        if errors:
            logger.error(f"Collection finished with {len(errors)} errors: {date_str}")
        else:
            logger.info(f"=== Collection complete: {date_str} ===")

        return len(errors) == 0


if __name__ == "__main__":
    collector = Collector()
    collector.run()
