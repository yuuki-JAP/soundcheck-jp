"""
JSON Schema および整合性バリデーションスクリプト。
違反があればエラー一覧を出力して終了コード 1 で停止する（CI / 日次ワークフロー品質ゲート）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "data" / "schema" / "product.schema.json"
PRODUCTS_PATH = ROOT / "data" / "generated" / "products.json"
DEALS_PATH = ROOT / "data" / "generated" / "deals.json"


def is_valid_http_url(url: str) -> bool:
    if not url:
        return True
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def validate_dataset(
    schema_path: Path = SCHEMA_PATH,
    products_path: Path = PRODUCTS_PATH,
    deals_path: Path = DEALS_PATH,
) -> list[str]:
    errors: list[str] = []

    if not schema_path.exists():
        return [f"Schema file not found: {schema_path}"]
    if not products_path.exists():
        return [f"Products file not found: {products_path}"]

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    products = json.loads(products_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)

    if not isinstance(products, list) or len(products) == 0:
        return ["products.json must be a non-empty JSON array"]

    seen_ids: set[str] = set()
    for idx, prod in enumerate(products):
        pid = prod.get("id", f"<index:{idx}>")
        for err in validator.iter_errors(prod):
            path = ".".join(str(p) for p in err.path) or "<root>"
            errors.append(f"[{pid}] schema error at {path}: {err.message}")

        if pid in seen_ids:
            errors.append(f"[{pid}] duplicate product id")
        seen_ids.add(pid)

        price = prod.get("price_jpy", 0)
        if not isinstance(price, int) or not (500 <= price <= 500000):
            errors.append(f"[{pid}] price_jpy out of bounds: {price}")

        meas = prod.get("measurements")
        if meas is not None:
            curve = meas.get("fr_curve") or []
            if len(curve) < 24:
                errors.append(f"[{pid}] measurements.fr_curve has too few points ({len(curve)} < 24)")

        links = prod.get("links") or {}
        for k, v in links.items():
            if k.endswith("_label"):
                continue
            if v and not is_valid_http_url(str(v)):
                errors.append(f"[{pid}] invalid URL in links.{k}: {v}")

    if deals_path.exists():
        deals_payload = json.loads(deals_path.read_text(encoding="utf-8"))
        for d in deals_payload.get("deals", []):
            did = d.get("id")
            if did not in seen_ids:
                errors.append(f"[deals.json] unknown product id: {did}")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate generated audio product dataset.")
    parser.add_argument("--schema", type=Path, default=SCHEMA_PATH)
    parser.add_argument("--products", type=Path, default=PRODUCTS_PATH)
    parser.add_argument("--deals", type=Path, default=DEALS_PATH)
    args = parser.parse_args()

    errors = validate_dataset(args.schema, args.products, args.deals)
    if errors:
        print(f"[validate_data] FAILED with {len(errors)} error(s):", file=sys.stderr)
        for e in errors[:50]:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)

    products = json.loads(args.products.read_text(encoding="utf-8"))
    print(f"[validate_data] OK: {len(products)} products passed JSON Schema & integrity checks.")


if __name__ == "__main__":
    main()
