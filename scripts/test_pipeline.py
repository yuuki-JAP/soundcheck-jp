"""
SOUND CHECK HUB 自動テストスイート（unittest / 外部ネットワーク不要）。

検証対象:
1. detect_deals.py: 定価比10% OFF / 30日平均比5%下落 / 観測最安値 / 非ディール境界値
2. fetch_prices.py: 2026楽天OpenAPIモック応答、アクセサリ・中古・極端な安値除外、429リトライ、キー未設定フォールバック
3. validate_data.py & build_site.py: 実データ全30機種のスキーマ合格・個別HTML/OGP/PR表記/sitemap検証
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_site
import detect_deals
import fetch_prices
import validate_data


class TestDetectDeals(unittest.TestCase):
    def _base_product(self, price: int, msrp: int | None) -> dict:
        return {
            "id": "test-model",
            "name": "Test Model",
            "brand": "TestBrand",
            "category": "tws",
            "price_jpy": price,
            "msrp_jpy": msrp,
            "sound_tags": ["flat"],
            "summary": "test",
        }

    def test_discount_rate_boundary_10pct_is_deal(self) -> None:
        prod = self._base_product(price=27000, msrp=30000)
        res = detect_deals.evaluate_product_deal(prod, None)
        self.assertEqual(res["discount_rate"], 10.0)
        self.assertTrue(res["is_deal"])
        self.assertEqual(res["savings_jpy"], 3000)

    def test_non_deal_below_thresholds(self) -> None:
        prod = self._base_product(price=28500, msrp=30000)  # 5% off MSRP
        hist = {
            "latest_price_jpy": 28500,
            "history": [
                {"date": "2026-12-01", "price_jpy": 28500},
                {"date": "2026-12-02", "price_jpy": 28500},
            ],
        }
        res = detect_deals.evaluate_product_deal(prod, hist)
        self.assertEqual(res["discount_rate"], 5.0)
        self.assertFalse(res["is_all_time_low"])
        self.assertFalse(res["is_deal"])

    def test_drop_from_avg_and_all_time_low(self) -> None:
        prod = self._base_product(price=20000, msrp=21000)  # MSRP off < 10%
        hist = {
            "latest_price_jpy": 18000,
            "history": [
                {"date": "2026-12-01", "price_jpy": 20500},
                {"date": "2026-12-02", "price_jpy": 20500},
                {"date": "2026-12-03", "price_jpy": 20000},
                {"date": "2026-12-04", "price_jpy": 18000},
            ],
        }
        res = detect_deals.evaluate_product_deal(prod, hist)
        self.assertTrue(res["is_all_time_low"])
        self.assertGreaterEqual(res["drop_from_avg_pct"], 5.0)
        self.assertTrue(res["is_deal"])
        self.assertIn("観測最安値", res["reasons"])


class TestFetchPrices(unittest.TestCase):
    def test_accessory_and_outlier_filtering(self) -> None:
        # アクセサリ除外
        self.assertFalse(
            fetch_prices.is_valid_rakuten_item(
                {"itemName": "Sony WF-1000XM5 保護ケース シリコン", "itemPrice": 20000, "availability": 1},
                msrp_jpy=41800,
                brand="Sony",
            )
        )
        # 中古除外
        self.assertFalse(
            fetch_prices.is_valid_rakuten_item(
                {"itemName": "【中古】Sony WF-1000XM5 ブラック", "itemPrice": 25000, "availability": 1},
                msrp_jpy=41800,
                brand="Sony",
            )
        )
        # 極端な安値外れ値除外（定価の40%未満）
        self.assertFalse(
            fetch_prices.is_valid_rakuten_item(
                {"itemName": "Sony WF-1000XM5 本体", "itemPrice": 9800, "availability": 1},
                msrp_jpy=41800,
                brand="Sony",
            )
        )
        # 正常な新品本体
        self.assertTrue(
            fetch_prices.is_valid_rakuten_item(
                {"itemName": "ソニー Sony WF-1000XM5 ワイヤレスイヤホン 新品", "itemPrice": 31500, "availability": 1},
                msrp_jpy=41800,
                brand="Sony",
            )
        )

    def test_rakuten_2026_openapi_mock_and_429_retry(self) -> None:
        resp_429 = MagicMock(status_code=429, text="Too Many Requests")
        resp_200 = MagicMock(status_code=200)
        resp_200.json.return_value = {
            "Items": [
                {"itemName": "Sony WF-1000XM5 シリコンカバー", "itemPrice": 1200, "availability": 1},
                {
                    "itemName": "ソニー WF-1000XM5 ブラック 正規品",
                    "itemPrice": 29800,
                    "availability": 1,
                    "affiliateUrl": "https://hb.afl.rakuten.co.jp/mock/xm5",
                    "itemUrl": "https://item.rakuten.co.jp/shop/xm5",
                    "shopName": "テストオーディオ店",
                },
            ]
        }
        mock_session = MagicMock()
        mock_session.get.side_effect = [resp_429, resp_200]
        slept: list[float] = []

        cfg = {
            "endpoint": fetch_prices.DEFAULT_RAKUTEN_ENDPOINT,
            "app_id": "dummy_app",
            "access_key": "dummy_access_key",
            "affiliate_id": "dummy_aff",
            "referer": "https://yuuki-jap.github.io/soundcheck-jp/",
        }
        result = fetch_prices.fetch_rakuten_lowest(
            session=mock_session,
            keyword="Sony WF-1000XM5",
            msrp_jpy=41800,
            brand="Sony",
            config=cfg,
            sleep_fn=slept.append,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["price_jpy"], 29800)
        self.assertEqual(result["affiliate_url"], "https://hb.afl.rakuten.co.jp/mock/xm5")
        self.assertEqual(len(slept), 1)
        # 2026新仕様パラメータ (accessKey + Refererヘッダ) の送信を検証
        _, kwargs = mock_session.get.call_args
        self.assertEqual(kwargs["params"]["accessKey"], "dummy_access_key")
        self.assertEqual(kwargs["headers"]["Referer"], "https://yuuki-jap.github.io/soundcheck-jp/")

    def test_missing_api_keys_graceful_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            master = tmp_dir / "master.json"
            hist = tmp_dir / "history.json"
            master.write_text(
                json.dumps(
                    [
                        {
                            "id": "demo-tws",
                            "name": "Demo TWS",
                            "brand": "Demo",
                            "price_jpy": 15000,
                            "msrp_jpy": 18000,
                            "links": {},
                        }
                    ]
                ),
                encoding="utf-8",
            )
            out = fetch_prices.run_fetch(
                master_path=master,
                history_path=hist,
                config={"endpoint": "", "app_id": "", "access_key": "", "affiliate_id": "", "referer": ""},
                today_str="2026-12-22",
            )
            self.assertIn("demo-tws", out)
            self.assertEqual(out["demo-tws"]["latest_price_jpy"], 15000)
            self.assertEqual(out["demo-tws"]["history"][0]["date"], "2026-12-22")


class TestDatasetAndStaticSite(unittest.TestCase):
    def test_generated_dataset_passes_schema(self) -> None:
        errs = validate_data.validate_dataset()
        self.assertEqual(errs, [], f"Validation errors: {errs}")

    def test_static_site_has_all_30_item_pages_and_ogp(self) -> None:
        errs = build_site.run_check()
        self.assertEqual(errs, [], f"Static site check errors: {errs}")
        products = json.loads((ROOT / "data" / "generated" / "products.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(products), 30)


if __name__ == "__main__":
    unittest.main()
