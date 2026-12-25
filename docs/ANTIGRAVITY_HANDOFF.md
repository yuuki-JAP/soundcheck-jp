# プロジェクト引き継ぎ資料：SOUND CHECK

このドキュメントは、イヤホン・ヘッドホン専門データベース＆レビューサイト **「SOUND CHECK」** の開発・運用を Antigravity 上で継続するための引き継ぎ資料です。

---

## 1. プロジェクト概要・ビジネス背景

* **サイト名**: SOUND CHECK（イヤホン・ヘッドホン専門データベース）
* **目的**: 個人事業主としての起業プロジェクト。イヤホン・ヘッドホンの音質バランス・スペック・価格を正確に比較できる専門サイトを立ち上げ、在庫切れ・生産終了品も含めた網羅的データベースでアフィリエイト等での収益化を目指す。
* **重要方針（失敗検証）**:
  * 仮にうまくいかなかった場合でも「集客（流入）の失敗」か「サイト内（クリック率・導線）の失敗」かをデータで切り分けられるよう、初期段階から **Google Analytics 4 (GA4)** と **Google Search Console** を組み込む。

---

## 2. 運用構成・技術スタック（GitHub Pages 統合構成）

* **公開環境**: GitHub Pages（`https://yuuki-jap.github.io/soundcheck-jp/`）＋ GitHub Actions（日次価格・在庫更新＆静的サイト再生成）
* **フロントエンド**: HTML5 / モダンCSS（70:25:5 ライトテーマ） / Vanilla JavaScript
* **フォント**: Inter / Noto Sans JP / JetBrains Mono (Google Fonts)
* **サウンド**: Web Audio API（外部音源ファイル不使用、サイン波による極小マイクロクリック音・デフォルトOFF）
* **データ基盤**: `data/master/products_master.json` → `site/data/products.json`（外部JSON分離・JSON Schema検証済み・在庫切れ `in_stock: false` 対応）

### 主要機能

1. **リアルタイム検索**: 製品名・ブランド・カテゴリー・音の傾向・コーデック・総評を0ms即時フィルタリング（`/` キーで即フォーカス）
2. **段階的フィルター**: カテゴリータブ＋「詳細条件」開閉パネル（価格上限スライダー、ANC/マルチポイント/LDAC/在庫ありのみ、音の傾向、相性ジャンル）
3. **クイック詳細スライドオーバードロワー＆静的個別ページ**: カードクリックで右から滑らかにクイック詳細表示（帯域バランス、良い点/気になる点、在庫状況、Amazon/楽天ボタン、フル詳細ページリンク）
4. **横並び比較**: 最大3製品を選択できるフローティング比較ドック＆比較ページ（AutoEq FRカーブ重ね比較・スペック優位ハイライト）
5. **在庫切れ・生産終了対応**: `in_stock: false` のモデルも「在庫切れ / SOLD OUT」バッジ付きで網羅掲載し、検索流入を逃さず同等・後継モデルへ誘導
6. **計測イベント**: `analytics.js` / `utm.js` による GA4 `affiliate_click`・`search_filter`・`compare_open` イベント送信（UTM流入パラメータ自動引き継ぎ）

---

## 3. UI/UX 設計原則（厳守事項）

今後の機能追加・改修においても、以下のUIルールを維持してください。

* **70:25:5 カラー設計**:
  * **70% Base**: `#F8F9FA` (`canvas`), `#FFFFFF` (`surface`)
  * **25% Main**: `#111827` (`ink`), `#334155` (`slateMain`), `#64748B` (`slateMuted`), `#E2E8F0` (`hairline`)
  * **5% Accent**: `#2563EB` (`accent`) — スコア、主CTA、選択状態のみに限定使用
* **段階的開示（Progressive Disclosure）**:
  * 初期一覧カードにはノイズとなる詳細スペックを詰め込まない。詳細情報はドロワー・詳細条件パネル・個別ページ内に収める。
* **キーボードファースト**:
  * `/` キーで検索バーへ即座にフォーカス
  * `Esc` キーでドロワー・モーダルを閉じる
* **モーション**:
  * イージングは `cubic-bezier(0.22, 1, 0.36, 1)` を基本とする。
* **UIサウンド**:
  * ヘッダーのトグルで ON/OFF 切替（デフォルト OFF）。聴覚疲労を防ぐため極小音量のソフトなサイン波のみ使用する。

---

## 4. Googleサービス・収益化の設定箇所

サイト全体の設定は `site/js/analytics.js` および `scripts/build_site.py` の定数で一元管理しています。

1. **Google Search Console**
   * `site/index.html`・`compare.html`・`deals.html`・`privacy.html`・`about.html` および `scripts/build_site.py` の `GSC_VERIFICATION_CODE` に認証コードを設定。
2. **Google Analytics 4 (GA4)**
   * `site/js/analytics.js` の `GA4_MEASUREMENT_ID`（`G-XXXXXXXXXX`）を実際の測定IDに置換すると全ページに自動反映されます。
3. **アフィリエイトリンク**
   * `data/master/products_master.json` の `links.rakuten_affiliate` / `links.amazon_affiliate` で管理。新規タブ（`target="_blank" rel="nofollow sponsored noopener"`）で開きつつ、`affiliate_click` イベントを自動計測します。
