"""
日次価格取得スクリプト（2026年 楽天ウェブサービス新OpenAPI仕様準拠）。

2026年5月13日に旧 app.rakuten.co.jp が廃止されたため、
新エンドポイント openapi.rakuten.co.jp + applicationId + accessKey + Referer ヘッダを使用する。
環境変数未設定や通信障害時はマスター参考価格・既存履歴を安全に保持してフォールバックする。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import requests

ROOT = Path(__file__).resolve().parent.parent
MASTER_PATH = ROOT / "data" / "master" / "products_master.json"
HISTORY_PATH = ROOT / "data" / "generated" / "price_history.json"
JST = timezone(timedelta(hours=9))

DEFAULT_RAKUTEN_ENDPOINT = (
    "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"
)
DEFAULT_REFERER = "https://yuuki-jap.github.io/soundcheck-jp/"

EXCLUDE_KEYWORDS = (
    "ケースのみ",
    "充電ケース",
    "保護ケース",
    "シリコンケース",
    "カバー",
    "イヤーピース",
    "イヤーチップ",
    "イヤーパッド",
    "交換用",
    "ケーブルのみ",
    "片耳",
    "右耳のみ",
    "左耳のみ",
    "中古",
    "ジャンク",
    "レンタル",
    "訳あり",
    "互換",
    "保護フィルム",
    "スキンシール",
    "カラビナ",
    "ストラップ",
)


def load_rakuten_config() -> dict[str, str]:
    return {
        "endpoint": os.environ.get("RAKUTEN_API_ENDPOINT", DEFAULT_RAKUTEN_ENDPOINT).strip(),
        "app_id": os.environ.get("RAKUTEN_APP_ID", "").strip(),
        "access_key": os.environ.get("RAKUTEN_ACCESS_KEY", "").strip(),
        "affiliate_id": os.environ.get("RAKUTEN_AFFILIATE_ID", "").strip(),
        "referer": os.environ.get("RAKUTEN_REFERER", DEFAULT_REFERER).strip(),
    }


def is_valid_rakuten_item(
    item: dict,
    msrp_jpy: int | None,
    brand: str = "",
) -> bool:
    """アクセサリ・中古品・極端な安値/高値の外れ値を除外する。"""
    title = str(item.get("itemName", ""))
    if not title:
        return False
    lower_title = title.lower()
    for kw in EXCLUDE_KEYWORDS:
        if kw.lower() in lower_title:
            return False

    availability = item.get("availability", 1)
    if availability not in (1, "1", True):
        return False

    try:
        price = int(item.get("itemPrice", 0))
    except (TypeError, ValueError):
        return False

    if price < 1000 or price > 500000:
        return False

    if msrp_jpy and msrp_jpy > 0:
        min_allowed = max(1000, int(msrp_jpy * 0.40))
        max_allowed = int(msrp_jpy * 1.65)
        if price < min_allowed or price > max_allowed:
            return False

    # ブランド名が設定されている場合、主要ブランド名または型番が含まれるのが望ましい
    if brand and len(brand) >= 3:
        brand_l = brand.lower()
        # 日本語表記ゆれ対応（ソニー / アップル / テクニクス / ゼンハイザー 等）
        aliases = {
            "sony": ("sony", "ソニー"),
            "apple": ("apple", "アップル", "airpods"),
            "technics": ("technics", "テクニクス", "eah-"),
            "bose": ("bose", "ボーズ"),
            "sennheiser": ("sennheiser", "ゼンハイザー", "momentum"),
            "jbl": ("jbl",),
            "denon": ("denon", "デノン"),
            "nothing": ("nothing", "ナッシング"),
            "anker": ("anker", "アンカー", "soundcore"),
            "earfun": ("earfun", "イヤーファン"),
            "shokz": ("shokz", "ショックス"),
            "audio-technica": ("audio-technica", "オーディオテクニカ", "ath-"),
            "huawei": ("huawei", "ファーウェイ", "freeclip"),
            "beyer": ("beyerdynamic",),
        }
        tokens = aliases.get(brand_l, (brand_l,))
        if not any(tok in lower_title for tok in tokens):
            return False

    return True


def extract_items_from_response(payload: dict) -> list[dict]:
    """formatVersion=2 / 1 双方のレスポンス配列を正規化する。"""
    raw_items = payload.get("Items") or payload.get("items") or []
    normalized: list[dict] = []
    for entry in raw_items:
        if isinstance(entry, dict) and "Item" in entry and isinstance(entry["Item"], dict):
            normalized.append(entry["Item"])
        elif isinstance(entry, dict):
            normalized.append(entry)
    return normalized


def fetch_rakuten_lowest(
    session: requests.Session,
    keyword: str,
    msrp_jpy: int | None,
    brand: str,
    config: dict[str, str],
    sleep_fn: Callable[[float], None] = time.sleep,
    max_retries: int = 3,
) -> dict | None:
    """楽天OpenAPIから条件一致の最安新品候補を1件返す。"""
    params = {
        "applicationId": config["app_id"],
        "accessKey": config["access_key"],
        "keyword": keyword,
        "hits": 20,
        "sort": "+itemPrice",
        "availability": 1,
        "format": "json",
        "formatVersion": 2,
    }
    if config.get("affiliate_id"):
        params["affiliateId"] = config["affiliate_id"]

    referer = config.get("referer") or DEFAULT_REFERER
    origin = "/".join(referer.split("/")[:3]) if referer.startswith("http") else ""
    headers = {
        "Referer": referer,
        "User-Agent": "SOUNDCHECK-HUB-ETL/1.0 (+https://yuuki-jap.github.io/soundcheck-jp/)",
    }
    if origin:
        headers["Origin"] = origin

    for attempt in range(max_retries):
        try:
            resp = session.get(config["endpoint"], params=params, headers=headers, timeout=15)
        except requests.RequestException as exc:
            if attempt < max_retries - 1:
                sleep_fn(1.5 * (2**attempt))
                continue
            print(f"[fetch_prices] Network error for '{keyword}': {exc}", file=sys.stderr)
            return None

        if resp.status_code == 200:
            try:
                payload = resp.json()
            except ValueError:
                return None
            candidates = [
                it
                for it in extract_items_from_response(payload)
                if is_valid_rakuten_item(it, msrp_jpy=msrp_jpy, brand=brand)
            ]
            if not candidates:
                return None
            candidates.sort(key=lambda x: int(x["itemPrice"]))
            best = candidates[0]
            return {
                "price_jpy": int(best["itemPrice"]),
                "affiliate_url": str(best.get("affiliateUrl") or "").strip(),
                "item_url": str(best.get("itemUrl") or "").strip(),
                "shop_name": str(best.get("shopName") or "").strip(),
                "item_name": str(best.get("itemName") or "").strip(),
                "source": "rakuten_openapi",
            }

        if resp.status_code in (429, 500, 502, 503, 504):
            if attempt < max_retries - 1:
                sleep_fn(1.5 * (2**attempt))
                continue
        print(
            f"[fetch_prices] HTTP {resp.status_code} for '{keyword}': {resp.text[:200]}",
            file=sys.stderr,
        )
        return None
    return None


def append_price_history(
    entry: dict,
    date_str: str,
    price_jpy: int,
    source: str,
    max_days: int = 180,
) -> dict:
    """日別価格履歴を冪等更新し、直近 max_days 日分のみ保持する。"""
    history = list(entry.get("history") or [])
    by_date = {str(h["date"]): h for h in history if isinstance(h, dict) and "date" in h}
    by_date[date_str] = {
        "date": date_str,
        "price_jpy": int(price_jpy),
        "source": source,
    }
    trimmed = [by_date[d] for d in sorted(by_date.keys())[-max_days:]]
    entry["history"] = trimmed
    entry["latest_price_jpy"] = int(price_jpy)
    entry["latest_source"] = source
    return entry


def run_fetch(
    master_path: Path = MASTER_PATH,
    history_path: Path = HISTORY_PATH,
    config: dict[str, str] | None = None,
    session: requests.Session | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    today_str: str | None = None,
) -> dict:
    products = json.loads(master_path.read_text(encoding="utf-8"))
    if history_path.exists():
        history_db = json.loads(history_path.read_text(encoding="utf-8"))
    else:
        history_db = {}

    cfg = config if config is not None else load_rakuten_config()
    api_enabled = bool(cfg.get("app_id") and cfg.get("access_key"))
    now = datetime.now(JST)
    date_str = today_str or now.strftime("%Y-%m-%d")
    now_iso = now.isoformat(timespec="seconds")

    if not api_enabled:
        print(
            "[fetch_prices] RAKUTEN_APP_ID / RAKUTEN_ACCESS_KEY not set. "
            "Running in safe fallback mode (preserving existing history & master reference prices)."
        )

    sess = session or requests.Session()
    api_hits = 0
    fallbacks = 0

    for idx, prod in enumerate(products):
        pid = prod["id"]
        entry = history_db.get(pid) or {
            "history": [],
            "latest_price_jpy": int(prod["price_jpy"]),
            "latest_affiliate_url": prod.get("links", {}).get("rakuten_affiliate", ""),
            "latest_item_url": "",
            "latest_shop_name": "",
            "latest_source": prod.get("price_source", "master_reference"),
            "updated_at": now_iso,
        }

        fetched = None
        if api_enabled:
            if idx > 0:
                sleep_fn(1.1)
            fetched = fetch_rakuten_lowest(
                session=sess,
                keyword=prod.get("search_keyword") or prod["name"],
                msrp_jpy=prod.get("msrp_jpy"),
                brand=prod.get("brand", ""),
                config=cfg,
                sleep_fn=sleep_fn,
            )

        if fetched:
            api_hits += 1
            append_price_history(entry, date_str, fetched["price_jpy"], fetched["source"])
            if fetched.get("affiliate_url"):
                entry["latest_affiliate_url"] = fetched["affiliate_url"]
            entry["latest_item_url"] = fetched.get("item_url", "")
            entry["latest_shop_name"] = fetched.get("shop_name", "")
            entry["updated_at"] = now_iso
        else:
            fallbacks += 1
            # 既存の実API価格があればそれを維持、初回のみマスター参考価格でベースライン記録
            if not entry.get("history"):
                append_price_history(
                    entry,
                    date_str,
                    int(prod["price_jpy"]),
                    "master_reference",
                )
                entry["updated_at"] = now_iso

        history_db[pid] = entry

    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(
        json.dumps(history_db, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(
        f"[fetch_prices] Done: {len(products)} models "
        f"(api_hits={api_hits}, fallbacks={fallbacks}) -> {history_path}"
    )
    return history_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch latest audio gear prices via Rakuten 2026 OpenAPI.")
    parser.add_argument("--master", type=Path, default=MASTER_PATH)
    parser.add_argument("--history", type=Path, default=HISTORY_PATH)
    args = parser.parse_args()
    run_fetch(master_path=args.master, history_path=args.history)


if __name__ == "__main__":
    main()
