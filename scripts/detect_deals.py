"""
価格推移データと定価(MSRP)から、値下げ・お得案件を自動抽出するスクリプト。

判定ルール:
1. 定価比 10% OFF 以上 (discount_rate >= 10.0)
2. 直近30日平均比 5% 以上下落 (drop_from_avg_pct >= 5.0)
3. 履歴上の最安値を更新 (is_all_time_low == True)
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER_PATH = ROOT / "data" / "master" / "products_master.json"
HISTORY_PATH = ROOT / "data" / "generated" / "price_history.json"
DEALS_PATH = ROOT / "data" / "generated" / "deals.json"
JST = timezone(timedelta(hours=9))


def evaluate_product_deal(product: dict, history_entry: dict | None) -> dict:
    """単一商品の割引率・30日平均比・最安値フラグを算出する。"""
    history = list((history_entry or {}).get("history") or [])
    if history_entry and history_entry.get("latest_price_jpy"):
        price = int(history_entry["latest_price_jpy"])
    else:
        price = int(product["price_jpy"])

    msrp = product.get("msrp_jpy")
    msrp_int = int(msrp) if msrp else None

    discount_rate = 0.0
    if msrp_int and msrp_int > price:
        discount_rate = round((msrp_int - price) / msrp_int * 100.0, 1)

    recent_30 = [int(h["price_jpy"]) for h in history[-30:] if "price_jpy" in h]
    all_prices = [int(h["price_jpy"]) for h in history if "price_jpy" in h]

    avg_30d = round(sum(recent_30) / len(recent_30)) if recent_30 else price
    min_hist = min(all_prices) if all_prices else price
    max_hist = max(all_prices) if all_prices else price

    drop_from_avg_pct = 0.0
    if len(recent_30) >= 2 and avg_30d > 0:
        drop_from_avg_pct = round((avg_30d - price) / avg_30d * 100.0, 1)

    is_all_time_low = bool(len(all_prices) >= 2 and price <= min_hist and price < max_hist)

    reasons: list[str] = []
    if is_all_time_low:
        reasons.append("観測最安値")
    if discount_rate >= 10.0:
        reasons.append(f"参考価格比 {discount_rate:.1f}% OFF")
    if drop_from_avg_pct >= 5.0:
        reasons.append(f"30日平均比 {drop_from_avg_pct:.1f}% 安")

    in_stock = bool(product.get("in_stock", True))
    is_deal = bool(in_stock and (discount_rate >= 10.0 or drop_from_avg_pct >= 5.0 or is_all_time_low))
    savings_jpy = max(0, (msrp_int - price) if msrp_int else (avg_30d - price))

    return {
        "id": product["id"],
        "name": product["name"],
        "brand": product["brand"],
        "category": product["category"],
        "price_jpy": price,
        "msrp_jpy": msrp_int,
        "avg_30d_jpy": avg_30d,
        "min_history_jpy": min_hist,
        "discount_rate": discount_rate,
        "drop_from_avg_pct": drop_from_avg_pct,
        "is_all_time_low": is_all_time_low,
        "is_deal": is_deal,
        "savings_jpy": savings_jpy,
        "reasons": reasons,
        "sound_tags": product.get("sound_tags", []),
        "summary": product.get("summary", ""),
    }


def run_detect_deals(
    master_path: Path = MASTER_PATH,
    history_path: Path = HISTORY_PATH,
    deals_path: Path = DEALS_PATH,
) -> dict:
    products = json.loads(master_path.read_text(encoding="utf-8"))
    history_db = (
        json.loads(history_path.read_text(encoding="utf-8"))
        if history_path.exists()
        else {}
    )

    evaluated: list[dict] = []
    deals: list[dict] = []
    for prod in products:
        ev = evaluate_product_deal(prod, history_db.get(prod["id"]))
        evaluated.append(ev)
        if ev["is_deal"]:
            deals.append(ev)

    deals.sort(
        key=lambda d: (
            1 if d["is_all_time_low"] else 0,
            d["discount_rate"],
            d["drop_from_avg_pct"],
            d["savings_jpy"],
        ),
        reverse=True,
    )

    payload = {
        "generated_at": datetime.now(JST).isoformat(timespec="seconds"),
        "total_catalog": len(products),
        "deal_count": len(deals),
        "deals": deals,
        "metrics_by_id": {e["id"]: e for e in evaluated},
    }
    deals_path.parent.mkdir(parents=True, exist_ok=True)
    deals_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[detect_deals] Detected {len(deals)} deals out of {len(products)} models -> {deals_path}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect audio product deals and price drops.")
    parser.add_argument("--master", type=Path, default=MASTER_PATH)
    parser.add_argument("--history", type=Path, default=HISTORY_PATH)
    parser.add_argument("--out", type=Path, default=DEALS_PATH)
    args = parser.parse_args()
    run_detect_deals(master_path=args.master, history_path=args.history, deals_path=args.out)


if __name__ == "__main__":
    main()
