# 商品追加・運用・コンプライアンスルール（Contributing Guide）

## 1. 新規モデルを追加する手順

1. `data/master/products_master.json` に新しい商品オブジェクトを追記します（または `scripts/seed_from_autoeq.py` に追加して再生成）。
2. `id` は英小文字とハイフンのみの URL スラッグ（例: `sony-wf-1000xm6`）を使用します。
3. 以下のコマンドで公開データと個別ページを再生成・検証します：
   - `python scripts/detect_deals.py`
   - `python scripts/build_public_json.py`
   - `python scripts/validate_data.py`
   - `python scripts/build_site.py`
4. 完了すると `site/items/<id>/index.html` と `site/sitemap.xml` が自動更新されます。

## 2. アフィリエイトリンクの優先順位と差し替え方法

- `data/master/products_master.json` の `links.rakuten_affiliate` / `links.amazon_affiliate` / `links.rental_affiliate` に手動リンクを設定すると、自動生成リンクより優先されます。
- 関連サービスバナー（Audible / EarFun公式 / レンタル等）は `data/master/bonus_offers.json` を編集し、`build_public_json.py` と `build_site.py` を再実行するだけで全ページに反映されます。

## 3. 法令・コンプライアンス厳守事項

- **ステマ規制（景品表示法）**: サイト最上部および購入ボタン付近の `PR` 表記は絶対に削除しないこと。
- **著作権保護**: メーカー公式の商品写真やブランドロゴを無断保存・再配布しないこと。ビジュアルは AutoEq 数値グラフ・オリジナル SVG のみを使用すること。
- **過度なスクレイピング禁止**: 価格取得は必ず公式API経由とし、1リクエストあたり 1.1秒以上の間隔を守ること。
- **免責事項の維持**: 「価格は更新時点の参考情報」「音質データは AutoEq 公開測定値に基づく -14.0 LUFS シミュレーション（実機録音ではない）」の注記を必ず維持すること。
