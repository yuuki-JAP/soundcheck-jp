# SOUND CHECK HUB — Audio Gear Database & AutoEq Comparison Hub

SNS動画シリーズ **「SOUND CHECK（イヤホン・ヘッドホン音質比較）」** と連携する、完全無料・自動更新型のオーディオデータベースサイトです。

- **公開URL:** https://yuuki-jap.github.io/soundcheck-jp/
- **初期収録モデル:** 30機種（完全ワイヤレス 16 / ヘッドホン 10 / オープンイヤー 4）
- **音質基準:** AutoEq 公開測定データに基づく `-14.0 LUFS` 基準EQシミュレーション（48点FRカーブ＋3帯域dB表示）

## 主な機能

1. **マルチ条件 AND 検索＆ソート (`site/index.html`)**
   - カテゴリ・価格上限スライダー・音の傾向タグ・相性ジャンル・ANC/マルチポイント/LDAC・SOUND CHECK動画エピソードでリアルタイム絞り込み
   - お気に入り保存 (`localStorage`) ＋ 最大3機種比較トレイ
2. **最大3機種 AutoEq FRカーブ重ね比較 (`site/compare.html`)**
   - 20Hz–20kHz 対数FRカーブを3機種重ね表示（全帯域 / LOW / VOCAL / HIGH フォーカス切替対応）
   - 価格・バッテリー・重量の優位項目ハイライト付きマトリクス＆URL共有
3. **日次自動価格追跡＆値下げ検知 (`site/deals.html`)**
   - 2026年新楽天OpenAPI（`openapi.rakuten.co.jp` + `accessKey` + `Referer`）対応＋キー未設定時セーフフォールバック
   - 参考定価比 10% OFF 以上 / 30日平均比 5% 下落 / 観測最安値更新を自動抽出
4. **全30機種の静的個別ページ (`site/items/<id>/index.html`)**
   - 機種ごとの固有OGP・`Product` JSON-LD・AutoEq FRカーブ・価格推移スパークライン・ライバル3機種自動推薦・UTM流入パラメータ引き継ぎ

## ディレクトリ構成

```text
music-gear-hub/
├── .github/workflows/       # daily-update.yml (毎日06:00 JST) / ci-validate.yml
├── data/
│   ├── schema/              # product.schema.json (JSON Schema Draft 2020-12)
│   ├── master/              # products_master.json / bonus_offers.json
│   └── generated/           # products.json / deals.json / price_history.json
├── docs/                    # setup_github_actions.md / contributing.md
├── scripts/                 # ETL・検証・静的サイト生成・自動テスト
└── site/                    # GitHub Pages 公開ディレクトリ
```

## ドキュメント

- [GitHub Pages / Actions & 2026楽天OpenAPI 設定ガイド](./docs/setup_github_actions.md)
- [商品追加・アフィリエイト運用・コンプライアンスルール](./docs/contributing.md)
