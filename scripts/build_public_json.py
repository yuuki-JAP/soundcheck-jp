"""
マスターデータ・価格履歴・ディール情報を統合し、フロントエンド公開用 JSON を生成する。

出力先:
- data/generated/products.json (JSON Schema 厳格準拠)
- site/data/products.json
- site/data/deals.json
- site/data/price_history.json
- site/data/bonus_offers.json
- site/data/meta.json
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER_PATH = ROOT / "data" / "master" / "products_master.json"
BONUS_PATH = ROOT / "data" / "master" / "bonus_offers.json"
HISTORY_PATH = ROOT / "data" / "generated" / "price_history.json"
DEALS_PATH = ROOT / "data" / "generated" / "deals.json"
PUBLIC_PRODUCTS_PATH = ROOT / "data" / "generated" / "products.json"
SITE_DATA_DIR = ROOT / "site" / "data"
JST = timezone(timedelta(hours=9))


def run_build_public(
    master_path: Path = MASTER_PATH,
    history_path: Path = HISTORY_PATH,
    deals_path: Path = DEALS_PATH,
    bonus_path: Path = BONUS_PATH,
    out_products_path: Path = PUBLIC_PRODUCTS_PATH,
    site_data_dir: Path = SITE_DATA_DIR,
) -> list[dict]:
    products = json.loads(master_path.read_text(encoding="utf-8"))
    history_db = (
        json.loads(history_path.read_text(encoding="utf-8"))
        if history_path.exists()
        else {}
    )
    deals_payload = (
        json.loads(deals_path.read_text(encoding="utf-8"))
        if deals_path.exists()
        else {"deals": [], "metrics_by_id": {}}
    )
    metrics_by_id = deals_payload.get("metrics_by_id") or {}
    now_iso = datetime.now(JST).isoformat(timespec="seconds")

    merged: list[dict] = []
    compact_history: dict[str, list[dict]] = {}

    for prod in products:
        pid = prod["id"]
        item = json.loads(json.dumps(prod))  # deep copy
        h_entry = history_db.get(pid) or {}
        metric = metrics_by_id.get(pid) or {}

        if metric:
            item["price_jpy"] = int(metric["price_jpy"])
            item["discount_rate"] = float(metric["discount_rate"])
            item["drop_from_avg_pct"] = float(metric["drop_from_avg_pct"])
            item["is_all_time_low"] = bool(metric["is_all_time_low"])
        elif h_entry.get("latest_price_jpy"):
            item["price_jpy"] = int(h_entry["latest_price_jpy"])

        # 手動設定の短縮アフィリンク（例: https://a.r10.to/TCcBED）を最優先し、未設定ならAPI取得リンクを使用
        links = item.get("links") or {}
        if not links.get("rakuten_affiliate") and h_entry.get("latest_affiliate_url"):
            links["rakuten_affiliate"] = h_entry["latest_affiliate_url"]
        item["links"] = links

        if h_entry.get("latest_source"):
            item["price_source"] = h_entry["latest_source"]
        if h_entry.get("updated_at"):
            item["updated_at"] = h_entry["updated_at"]
        else:
            item["updated_at"] = now_iso

        merged.append(item)
        compact_history[pid] = list(h_entry.get("history") or [])[-30:]

    out_products_path.parent.mkdir(parents=True, exist_ok=True)
    out_products_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    site_data_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_products_path, site_data_dir / "products.json")

    public_deals = {
        "generated_at": deals_payload.get("generated_at", now_iso),
        "total_catalog": len(merged),
        "deal_count": len(deals_payload.get("deals", [])),
        "deals": deals_payload.get("deals", []),
    }
    (site_data_dir / "deals.json").write_text(
        json.dumps(public_deals, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (site_data_dir / "price_history.json").write_text(
        json.dumps(compact_history, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    if bonus_path.exists():
        shutil.copy2(bonus_path, site_data_dir / "bonus_offers.json")
    else:
        (site_data_dir / "bonus_offers.json").write_text("[]", encoding="utf-8")

    # メタ情報（ヘッダ更新日表示・件数統計用）
    categories: dict[str, int] = {}
    in_stock_count = 0
    measured_count = 0
    for p in merged:
        cat = p["category"]
        categories[cat] = categories.get(cat, 0) + 1
        if p.get("in_stock", True):
            in_stock_count += 1
        if p.get("measurements"):
            measured_count += 1
    meta = {
        "site_name": "SOUND CHECK",
        "site_url": "https://yuuki-jap.github.io/soundcheck-jp/",
        "updated_at": now_iso,
        "updated_date": datetime.now(JST).strftime("%Y/%m/%d %H:%M JST"),
        "total_products": len(merged),
        "in_stock_count": in_stock_count,
        "out_of_stock_count": len(merged) - in_stock_count,
        "measured_count": measured_count,
        "deal_count": len(public_deals["deals"]),
        "categories": categories,
    }
    (site_data_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(
        f"[build_public_json] Built {len(merged)} products & synced to {site_data_dir}"
    )
    return merged


def main() -> None:
    parser = argparse.ArgumentParser(description="Build public JSON files for frontend.")
    parser.add_argument("--master", type=Path, default=MASTER_PATH)
    parser.add_argument("--history", type=Path, default=HISTORY_PATH)
    parser.add_argument("--deals", type=Path, default=DEALS_PATH)
    parser.add_argument("--out", type=Path, default=PUBLIC_PRODUCTS_PATH)
    parser.add_argument("--site-data", type=Path, default=SITE_DATA_DIR)
    args = parser.parse_args()
    run_build_public(
        master_path=args.master,
        history_path=args.history,
        deals_path=args.deals,
        out_products_path=args.out,
        site_data_dir=args.site_data,
    )


if __name__ == "__main__":
    main()
