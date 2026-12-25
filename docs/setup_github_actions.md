# SOUND CHECK HUB — GitHub Pages & GitHub Actions 運用セットアップガイド

本プロジェクトは **完全無料（GitHub Pages + GitHub Actions + 無料API）** で毎日自動更新される静的サイトです。

---

## 1. GitHub Pages のデプロイ設定（初回のみ）

1. リポジトリ `https://github.com/yuuki-JAP/soundcheck-jp` に `music-gear-hub/` の中身をプッシュまたはアップロードします。
2. リポジトリの **Settings → Pages → Build and deployment** で、Source を **`GitHub Actions`** に切り替えます。
3. **Actions** タブから **`Daily Price Update & Deploy Pages`** を選択し、**Run workflow** を1回実行すると、`https://yuuki-jap.github.io/soundcheck-jp/` が最新の SOUND CHECK HUB に切り替わります。

---

## 2. 楽天ウェブサービス 2026年新OpenAPI キーの設定（任意・設定すると毎日自動価格更新）

> **重要（2026年仕様変更対応済み）:** 2026年5月13日に旧 `app.rakuten.co.jp` は廃止されたため、本システムは新エンドポイント `https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701` と **`accessKey` + `Referer` ヘッダ** に対応しています。キー未設定でもエラーにならず、マスター価格を保持して正常稼働します。

### 設定する GitHub Repository Secrets（Settings → Secrets and variables → Actions → Secrets）

| Secret 名 | 値 | 備考 |
| --- | --- | --- |
| `RAKUTEN_APP_ID` | 楽天アプリID（UUID形式） | 楽天デベロッパーポータルで取得 |
| `RAKUTEN_ACCESS_KEY` | 楽天アクセスキー | **2026年新OpenAPIで必須** |
| `RAKUTEN_AFFILIATE_ID` | `5b46dfa5.af93ea47.5b46dfa6.1c776060` | 楽天公式アフィリエイトID（取得済） |

### 設定する GitHub Repository Variables（任意・初期値あり）

| Variable 名 | 初期値 |
| --- | --- |
| `RAKUTEN_API_ENDPOINT` | `https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701` |
| `RAKUTEN_REFERER` | `https://yuuki-jap.github.io/soundcheck-jp/` |

※ 楽天アプリ登録画面の「許可ドメイン / Referer」に `yuuki-jap.github.io` を登録してください。

---

## 3. ローカルでの手動実行・テストコマンド（Windows PowerShell）

```powershell
cd "c:\Users\ookura\OneDrive\ドキュメント\個人タスク_AI\music-gear-hub"

# 1. 価格取得 → 値下げ判定 → 公開JSON生成 → スキーマ検証 → 静的HTML生成
uv run --no-project --isolated --link-mode=copy --with requests --with jsonschema python scripts/fetch_prices.py
uv run --no-project --isolated --link-mode=copy --with requests --with jsonschema python scripts/detect_deals.py
uv run --no-project --isolated --link-mode=copy --with requests --with jsonschema python scripts/build_public_json.py
uv run --no-project --isolated --link-mode=copy --with requests --with jsonschema python scripts/validate_data.py
uv run --no-project --isolated --link-mode=copy --with requests --with jsonschema python scripts/build_site.py

# 2. 自動テスト実行
uv run --no-project --isolated --link-mode=copy --with requests --with jsonschema python -m unittest discover -s scripts -p "test_*.py" -v

# 3. ローカルプレビュー
python -m http.server 8765 --directory site
```
