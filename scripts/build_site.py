"""
静的サイトジェネレーター（Pure Python・Node不要）。

以下を自動生成・検証する:
1. site/items/<id>/index.html（全30機種の個別ページ・固有OGP・JSON-LD・FRカーブSVG・価格スパークライン・ライバル3機種）
2. site/assets/ogp-default.svg（ブランドロゴ不使用のオリジナルOGPベクター）
3. site/sitemap.xml & site/robots.txt
4. --check オプションで全生成ページの OGP / PR表記 / 免責事項 / リンク整合性を自動検査
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_PATH = ROOT / "data" / "generated" / "products.json"
HISTORY_PATH = ROOT / "site" / "data" / "price_history.json"
BONUS_PATH = ROOT / "site" / "data" / "bonus_offers.json"
SITE_DIR = ROOT / "site"
BASE_URL = "https://yuuki-jap.github.io/soundcheck-jp"
JST = timezone(timedelta(hours=9))

CATEGORY_LABELS = {
    "tws": "完全ワイヤレスイヤホン",
    "headphone": "ワイヤレスヘッドホン",
    "open_ear": "オープンイヤーイヤホン",
    "iem": "有線イヤホン (IEM)",
    "dac": "DAC / アンプ",
    "speaker": "スピーカー",
}

SOUND_TAG_LABELS = {
    "bass_boost": "重低音",
    "tight_bass": "締まった低音",
    "vocal_forward": "ボーカル重視",
    "flat": "フラット",
    "v_shape": "ドンシャリ",
    "hi_res_detail": "高解像度",
    "non_fatigue": "聴き疲れしにくい",
    "warm": "温かみ",
    "wide_stage": "広い音場",
    "open_airy": "開放感",
}

GENRE_LABELS = {
    "pop": "J-POP / Pop",
    "rock": "Rock",
    "edm": "EDM",
    "hiphop": "Hip-Hop",
    "jazz": "Jazz",
    "classical": "Classical",
    "funk": "Funk",
    "rnb": "R&B",
    "acoustic": "Acoustic",
    "workout": "Workout",
}

IPHONE_LABELS = {
    "best": "iPhone相性 ◎（Apple/Beats系・接続スムーズ）",
    "good": "iPhone対応 ○（普段使い快適）",
    "android_best": "Android推奨（LDAC / aptX Lossless等で本領発揮）",
    "wired_adapter": "有線接続（iPhoneはUSB-C/Lightning変換アダプタ推奨）",
}

RARITY_LABELS = {
    "mainstream": "王道・定番（みんな持っている安心感）",
    "balanced": "ほどよい知名度（定番すぎず通好み）",
    "unique": "人と被らない（街で被りにくいセンス系）",
}

VIBE_LABELS = {
    "minimal": "ミニマル・きれいめ",
    "street": "ストリート・カジュアル",
    "luxury": "ラグジュアリー・大人",
    "retro_rock": "レトロ・ロック",
    "sport": "スポーツ・アクティブ",
    "audiophile": "オーディオ通・ガジェット映え",
}

EASE_LABELS = {
    "easy": "初心者OK（つなぐだけですぐ使える）",
    "intermediate": "少しこだわり派（リケーブル・有線等）",
    "enthusiast": "上級者向け（高インピーダンス・アンプ推奨）",
}


def yen(n: int | float | None) -> str:
    return f"¥{int(n or 0):,}"


def fmt_db(v: float) -> str:
    return f"+{v:.1f} dB" if v > 0 else f"{v:.1f} dB"


def render_fr_svg(curve: list[dict], title: str) -> str:
    w, h = 680, 260
    pad_l, pad_r, pad_t, pad_b = 46, 20, 18, 34
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    min_f, max_f = 20.0, 20000.0
    min_db, max_db = -9.0, 9.0

    def x_of(f: float) -> float:
        fc = max(min_f, min(max_f, float(f)))
        return pad_l + (math.log10(fc / min_f) / math.log10(max_f / min_f)) * plot_w

    def y_of(db: float) -> float:
        dc = max(min_db, min(max_db, float(db)))
        return pad_t + ((max_db - dc) / (max_db - min_db)) * plot_h

    grid_y = []
    for db in (-8, -4, 0, 4, 8):
        y = y_of(db)
        stroke = "#94A3B8" if db == 0 else "#E2E8F0"
        dash = "" if db == 0 else 'stroke-dasharray="3 4"'
        lbl = f"+{db}dB" if db > 0 else f"{db}dB"
        grid_y.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" stroke="{stroke}" {dash} />'
            f'<text x="{pad_l - 8}" y="{y + 4:.1f}" fill="#64748B" font-size="10.5" font-family="JetBrains Mono, monospace" text-anchor="end">{lbl}</text>'
        )

    grid_x = []
    for f, lbl in (
        (20, "20Hz"),
        (60, "60"),
        (125, "125"),
        (250, "250"),
        (500, "500"),
        (1000, "1k"),
        (2000, "2k"),
        (4000, "4k"),
        (8000, "8k"),
        (16000, "16k"),
    ):
        x = x_of(f)
        grid_x.append(
            f'<line x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{h - pad_b}" stroke="#E2E8F0" />'
            f'<text x="{x:.1f}" y="{h - 10}" fill="#64748B" font-size="10.5" font-family="JetBrains Mono, monospace" text-anchor="middle">{lbl}</text>'
        )

    coords = [(x_of(pt["freq"]), y_of(pt["db"])) for pt in curve]
    line_d = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(coords))
    zero_y = y_of(0.0)
    area_d = (
        f"{line_d} L{coords[-1][0]:.1f},{zero_y:.1f} L{coords[0][0]:.1f},{zero_y:.1f} Z"
        if coords
        else ""
    )

    return f"""<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(title)} 周波数特性カーブ">
  <defs>
    <linearGradient id="frFill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#2563EB" stop-opacity="0.20" />
      <stop offset="100%" stop-color="#2563EB" stop-opacity="0.01" />
    </linearGradient>
  </defs>
  {''.join(grid_y)}
  {''.join(grid_x)}
  <path d="{area_d}" fill="url(#frFill)" />
  <path d="{line_d}" fill="none" stroke="#2563EB" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
</svg>"""


def render_price_sparkline(history: list[dict], price_jpy: int, msrp_jpy: int | None) -> str:
    w, h = 560, 120
    pad_l, pad_r, pad_t, pad_b = 14, 14, 16, 24
    pts = [int(x["price_jpy"]) for x in history if "price_jpy" in x]
    dates = [str(x.get("date", "")) for x in history if "price_jpy" in x]
    if not pts:
        pts = [msrp_jpy or price_jpy, price_jpy]
        dates = ["参考定価", "現在"]
    elif len(pts) == 1:
        pts = [msrp_jpy or pts[0], pts[0]]
        dates = ["参考定価", dates[0]]

    lo = min(pts) * 0.94
    hi = max(pts) * 1.05
    span = max(1.0, hi - lo)
    xy = []
    for i, v in enumerate(pts):
        x = pad_l + (i / max(1, len(pts) - 1)) * (w - pad_l - pad_r)
        y = h - pad_b - ((v - lo) / span) * (h - pad_t - pad_b)
        xy.append((x, y))

    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    lx, ly = xy[-1]
    return f"""<svg viewBox="0 0 {w} {h}" role="img" aria-label="価格推移グラフ">
  <line x1="{pad_l}" y1="{h - pad_b}" x2="{w - pad_r}" y2="{h - pad_b}" stroke="#E2E8F0" />
  <polyline fill="none" stroke="#059669" stroke-width="2.5" points="{poly}" />
  <circle cx="{lx:.1f}" cy="{ly:.1f}" r="4.5" fill="#059669" />
  <text x="{pad_l}" y="{h - 6}" fill="#64748B" font-size="11" font-family="JetBrains Mono, monospace">{html.escape(dates[0])}</text>
  <text x="{w - pad_r}" y="{h - 6}" fill="#059669" font-size="11" font-family="JetBrains Mono, monospace" text-anchor="end">{html.escape(dates[-1])} : {yen(pts[-1])}</text>
</svg>"""


def render_band_bars(bands: dict) -> str:
    rows = []
    for label, key in (("LOW", "low"), ("VOCAL", "vocal"), ("HIGH", "high")):
        v = float(bands.get(key, 0.0))
        clamped = max(-7.0, min(7.0, v))
        pct = (abs(clamped) / 7.0) * 50.0
        left = 50.0 if clamped >= 0 else 50.0 - pct
        color = "#2563EB" if clamped >= 0.4 else ("#64748B" if clamped <= -0.4 else "#94A3B8")
        cls = "is-pos" if clamped >= 0.4 else ("is-neg" if clamped <= -0.4 else "")
        rows.append(
            f"""<div class="band-row">
              <span class="band-name">{label}</span>
              <div class="band-track">
                <span class="band-zero"></span>
                <span class="band-fill" style="left:{left:.1f}%;width:{max(2.0, pct):.1f}%;background:{color};"></span>
              </div>
              <span class="band-val {cls}">{fmt_db(v)}</span>
            </div>"""
        )
    return f'<div class="band-bars">{"".join(rows)}</div>'


def pick_rivals(product: dict, all_products: list[dict], limit: int = 3) -> list[dict]:
    """同カテゴリ・近価格帯からライバル3機種を自動選定する。"""
    same_cat = [p for p in all_products if p["id"] != product["id"] and p["category"] == product["category"]]
    others = [p for p in all_products if p["id"] != product["id"] and p["category"] != product["category"]]
    target_price = product["price_jpy"]
    same_cat.sort(key=lambda p: abs(p["price_jpy"] - target_price))
    rivals = same_cat[:limit]
    if len(rivals) < limit:
        others.sort(key=lambda p: abs(p["price_jpy"] - target_price))
        rivals.extend(others[: limit - len(rivals)])
    return rivals


def build_product_page(
    product: dict,
    all_products: list[dict],
    history: list[dict],
    rental_offer: dict | None,
    updated_date: str,
) -> str:
    pid = product["id"]
    name = product["name"]
    brand = product["brand"]
    cat_ja = CATEGORY_LABELS.get(product["category"], product["category"])
    price = product["price_jpy"]
    msrp = product.get("msrp_jpy")
    disc = float(product.get("discount_rate") or 0.0)
    savings = max(0, (msrp - price) if msrp else 0)
    bands = (product.get("measurements") or {}).get("three_band_db")
    curve = (product.get("measurements") or {}).get("fr_curve") or []
    in_stock = bool(product.get("in_stock", True))
    discontinued = bool(product.get("discontinued", False))
    successor_id = product.get("successor_id")
    successor = next((p for p in all_products if p["id"] == successor_id), None) if successor_id else None
    specs = product.get("specs") or {}
    links = product.get("links") or {}
    rivals = pick_rivals(product, all_products, limit=3)

    page_url = f"{BASE_URL}/items/{pid}/"
    og_title = f"{name} 音質データ・相場・比較 | SOUND CHECK"
    if bands:
        og_desc = (
            f"{name}（{brand}）のAutoEq公開測定FRカーブ（LOW {fmt_db(bands['low'])} / VOCAL {fmt_db(bands['vocal'])} / HIGH {fmt_db(bands['high'])}）・"
            f"参考価格{yen(price)}・ライバル機種比較まとめ。"
        )
    else:
        og_desc = f"{name}（{brand}）のスペック・参考価格{yen(price)}・在庫状況・ライバル機種比較まとめ。"

    # JSON-LD Product Schema
    json_ld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": name,
        "brand": {"@type": "Brand", "name": brand},
        "category": cat_ja,
        "description": product.get("summary", og_desc),
        "url": page_url,
        "offers": {
            "@type": "Offer",
            "priceCurrency": "JPY",
            "price": price,
            "availability": "https://schema.org/InStock" if product.get("in_stock", True) else "https://schema.org/OutOfStock",
            "url": links.get("rakuten_affiliate") or links.get("rakuten_search_url") or page_url,
        },
    }

    # Purchase CTA buttons (mobile-first above the fold)
    cta_buttons = []
    if links.get("official_affiliate"):
        off_lbl = links.get("official_affiliate_label") or f"{brand} 公式ストアで見る"
        off_px = (
            f'<img border="0" width="1" height="1" src="{html.escape(links["official_affiliate_pixel"])}" alt="" style="position:absolute;opacity:0;pointer-events:none;" />'
            if links.get("official_affiliate_pixel")
            else ""
        )
        cta_buttons.append(
            f'<a href="{html.escape(links["official_affiliate"])}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-primary" data-track-outbound data-product-id="{html.escape(pid)}" data-merchant="official_affiliate"><span class="pr-tag" style="font-size:10px;padding:1px 5px;background:#0f1115;color:#ffb37b;">PR</span> {html.escape(off_lbl)} →</a>{off_px}'
        )

    if links.get("rakuten_affiliate"):
        rk_px = (
            f'<img border="0" width="1" height="1" src="{html.escape(links["rakuten_affiliate_pixel"])}" alt="" style="position:absolute;opacity:0;pointer-events:none;" />'
            if links.get("rakuten_affiliate_pixel")
            else ""
        )
        cta_buttons.append(
            f'<a href="{html.escape(links["rakuten_affiliate"])}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-rakuten" data-track-outbound data-product-id="{html.escape(pid)}" data-merchant="rakuten_affiliate"><span class="pr-tag" style="font-size:10px;padding:1px 5px;">PR</span> 楽天市場で最新価格・ポイント還元を見る →</a>{rk_px}'
        )
    elif links.get("rakuten_search_url"):
        cta_buttons.append(
            f'<a href="{html.escape(links["rakuten_search_url"])}" target="_blank" rel="noopener noreferrer" class="btn btn-rakuten" data-track-outbound data-product-id="{html.escape(pid)}" data-merchant="rakuten_search">楽天市場で {html.escape(name)} の相場を検索 →</a>'
        )

    if links.get("amazon_affiliate"):
        cta_buttons.append(
            f'<a href="{html.escape(links["amazon_affiliate"])}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-accent-outline" data-track-outbound data-product-id="{html.escape(pid)}" data-merchant="amazon_affiliate"><span class="pr-tag" style="font-size:10px;padding:1px 5px;">PR</span> Amazonで在庫・価格を見る →</a>'
        )

    rental_url = links.get("rental_affiliate") or (rental_offer.get("url") if rental_offer else "")
    if rental_url:
        cta_buttons.append(
            f'<a href="{html.escape(rental_url)}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-accent-outline" data-track-outbound data-product-id="{html.escape(pid)}" data-merchant="rental_affiliate"><span class="pr-tag" style="font-size:10px;padding:1px 5px;">PR</span> 買う前に自宅で試聴レンタルする →</a>'
        )

    compare_pair_ids = ",".join([pid] + [r["id"] for r in rivals[:2]])
    cta_buttons.append(
        f'<a href="../../compare.html?ids={html.escape(compare_pair_ids)}" class="btn btn-primary" data-preserve-utm>ライバル2機種とFRカーブを重ね比較する →</a>'
    )

    if links.get("official"):
        cta_buttons.append(
            f'<a href="{html.escape(links["official"])}" target="_blank" rel="noopener noreferrer" class="btn btn-sm">メーカー公式製品ページ</a>'
        )

    sound_chips = "".join(
        f'<span class="tag-chip">{html.escape(SOUND_TAG_LABELS.get(t, t))}</span>'
        for t in product.get("sound_tags", [])
    )
    genre_chips = "".join(
        f'<span class="tag-chip">{html.escape(GENRE_LABELS.get(g, g))}</span>'
        for g in product.get("genres", [])
    )
    ep_chips = "".join(
        f'<span class="ep-badge">SOUND CHECK {html.escape(ep.upper())} 登場</span>'
        for ep in product.get("episodes", [])
    )

    rival_cards_html = "".join(
        f"""<article class="product-card">
          <div class="card-top-meta">
            <span class="cat-badge">{html.escape(CATEGORY_LABELS.get(r["category"], r["category"]))}</span>
            {f'<span class="deal-badge">-{r["discount_rate"]:.0f}% OFF</span>' if r.get("discount_rate", 0) >= 10 else ''}
          </div>
          <div class="card-title-block">
            <span class="card-brand">{html.escape(r["brand"])}</span>
            <h3 class="card-name"><a href="../{html.escape(r["id"])}/" data-preserve-utm>{html.escape(r["name"])}</a></h3>
          </div>
          <div class="card-price-row">
            <span class="card-price">{yen(r["price_jpy"])}</span>
          </div>
          {render_band_bars((r.get("measurements") or {}).get("three_band_db")) if (r.get("measurements") or {}).get("three_band_db") else '<div class="unmeasured-box">スペック・相場比較対応</div>'}
          <p class="card-summary">{html.escape(r.get("summary", ""))}</p>
          <div class="card-buy-row">
            <a href="../../compare.html?ids={html.escape(pid)},{html.escape(r["id"])}" class="btn btn-accent-outline btn-sm" data-preserve-utm>この機種と比較</a>
            <a href="../{html.escape(r["id"])}/" class="btn btn-sm" data-preserve-utm>詳細 →</a>
          </div>
        </article>"""
        for r in rivals
    )

    soldout_badge = (
        '<span class="soldout-badge">生産終了 / 在庫切れ</span>'
        if not in_stock and discontinued
        else ('<span class="soldout-badge">在庫切れ</span>' if not in_stock else "")
    )
    successor_banner = ""
    if not in_stock:
        succ_btn = (
            f'<div style="display:flex;gap:8px;flex-wrap:wrap;"><a href="../{html.escape(successor["id"])}/" class="btn btn-primary btn-sm" data-preserve-utm>後継モデル {html.escape(successor["name"])} を見る →</a>'
            f'<a href="../../compare.html?ids={html.escape(pid)},{html.escape(successor["id"])}" class="btn btn-sm" data-preserve-utm>スペックを比較</a></div>'
            if successor
            else ""
        )
        successor_banner = (
            f'<div class="successor-callout" style="margin-bottom:14px;">'
            f'<strong>{"このモデルは生産終了・新品在庫切れです" if discontinued else "現在在庫切れです"}</strong>'
            f'<span>検索や過去モデル比較のためにデータを残しています。購入を検討中の方は現行の後継モデルや同等機種も比較してみてください。</span>'
            f'{succ_btn}</div>'
        )
    band_section_html = (
        render_band_bars(bands)
        if bands
        else '<div class="unmeasured-box">AutoEq 周波数測定データは収集中です（捏造ゼロ方針のため推測値は表示していません）。</div>'
    )
    fr_chart_html = (
        render_fr_svg(curve, name)
        if curve
        else '<div style="padding:36px 16px;text-align:center;color:#64748B;font-size:13px;">AutoEq 公開測定データを収集中です。データ公開後に自動でFRカーブが表示されます。</div>'
    )
    disc_badge = f'<span class="deal-badge">参考価格比 -{disc:.1f}% OFF（{yen(savings)} お得）</span>' if (in_stock and disc >= 10.0) else ""
    msrp_html = f'<span class="card-msrp">参考定価 {yen(msrp)}</span>' if (in_stock and msrp and msrp > price) else ""
    raw_bh = specs.get("battery_hours", 0)
    battery_str = (
        "有線モデル（バッテリー不要）"
        if raw_bh == 0
        else f'{raw_bh}時間' + (f'（ケース込 最大{specs["battery_total_hours"]}時間）' if specs.get("battery_total_hours") else "")
    )

    prof = product.get("profile") or {}
    practical = prof.get("practical") or {}
    iphone_ja = IPHONE_LABELS.get(prof.get("iphone_fit", "good"), "iPhone対応 ○")
    rarity_ja = RARITY_LABELS.get(prof.get("rarity", "balanced"), "ほどよい知名度")
    vibe_ja = VIBE_LABELS.get(prof.get("style_vibe", "minimal"), "ミニマル")
    ease_ja = EASE_LABELS.get(prof.get("ease_of_use", "easy"), "初心者OK")

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="google-site-verification" content="VdZFZMi7k6__9YteEYvCcLy8Jue6YmK_NNMEVsXJgZ8" />
  <title>{html.escape(og_title)}</title>
  <meta name="description" content="{html.escape(og_desc)}" />
  <meta property="og:type" content="product" />
  <meta property="og:site_name" content="SOUND CHECK HUB" />
  <meta property="og:title" content="{html.escape(og_title)}" />
  <meta property="og:description" content="{html.escape(og_desc)}" />
  <meta property="og:url" content="{html.escape(page_url)}" />
  <meta property="og:image" content="{BASE_URL}/assets/ogp-default.svg" />
  <meta name="twitter:card" content="summary_large_image" />
  <link rel="canonical" href="{html.escape(page_url)}" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&family=Noto+Sans+JP:wght@400;500;700;800&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="../../assets/styles.css" />
  <script src="../../js/analytics.js" defer></script>
  <script src="../../js/utm.js" defer></script>
  <script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>
</head>
<body>
  <header class="site-header">
    <div class="container header-inner">
      <a href="../../" class="brand-link" data-preserve-utm>
        <span class="brand-mark">SC</span>
        <span>SOUND CHECK</span>
        <span class="brand-sub">HUB</span>
      </a>
      <nav class="site-nav" aria-label="メインナビゲーション">
        <a href="../../" class="nav-link" data-preserve-utm>カタログ</a>
        <a href="../../compare.html" class="nav-link" data-preserve-utm>3機種比較</a>
        <a href="../../deals.html" class="nav-link" data-preserve-utm>値下げ・お得</a>
        <a href="../../about.html" class="nav-link" data-preserve-utm>基準・運営</a>
      </nav>
      <div class="header-right">
        <button type="button" class="sound-toggle-btn" data-sound-toggle aria-pressed="false">Sound: OFF</button>
        <span class="updated-pill">更新: {html.escape(updated_date)}</span>
      </div>
    </div>
  </header>

  <div class="pr-notice-bar">
    <div class="container pr-notice-inner">
      <span class="pr-tag">PR</span>
      <span>本ページはアフィリエイト広告を利用しています。価格・在庫は更新時点の参考値です。音質データは AutoEq 公開測定値に基づく -14.0 LUFS シミュレーションです。</span>
    </div>
  </div>

  <main class="container">
    <nav class="breadcrumb" aria-label="パンくずリスト">
      <a href="../../" data-preserve-utm>ホーム</a>
      <span>/</span>
      <a href="../../#catalog" data-preserve-utm>{html.escape(cat_ja)}</a>
      <span>/</span>
      <span>{html.escape(name)}</span>
    </nav>

    <section class="detail-hero">
      <div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px;">
          <span class="cat-badge">{html.escape(cat_ja)}</span>
          {soldout_badge}
          {ep_chips}
          {disc_badge}
        </div>
        <div class="card-brand" style="margin-bottom:4px;">{html.escape(brand)}</div>
        <h1 class="hero-title" style="font-size:clamp(24px,3.6vw,38px);margin-bottom:10px;">{html.escape(name)}</h1>
        {successor_banner}
        <p style="margin:0 0 16px;color:var(--text-secondary);font-size:15px;">{html.escape(product.get("summary", ""))}</p>

        <div class="chip-row" style="margin-bottom:14px;">{sound_chips}</div>

        {band_section_html}

        {f'<div class="caveat-box" style="margin-top:14px;"><strong>購入前のチェックポイント：</strong>{html.escape(product["caveat"])}</div>' if product.get("caveat") else ''}
      </div>

      <aside class="detail-cta-box" aria-label="価格・購入リンク">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <span style="font-size:12px;color:var(--text-muted);font-weight:600;">参考実売価格</span>
          <span class="pr-tag-outline">PR / 広告リンクあり</span>
        </div>
        <div class="card-price-row">
          <span class="card-price" style="font-size:30px;">{yen(price)}</span>
          {msrp_html}
        </div>
        <div style="font-size:12px;color:var(--text-muted);">
          最終確認: {html.escape(updated_date)}（最新価格・ポイント還元はリンク先でご確認ください）
        </div>
        <div style="display:flex;flex-direction:column;gap:9px;margin-top:4px;">
          {"".join(cta_buttons)}
        </div>
      </aside>
    </section>

    <section class="detail-grid-2">
      <div class="panel-card">
        <h2>AutoEq 周波数特性（FRカーブ / -14.0 LUFS基準）</h2>
        <div class="chart-box">
          {fr_chart_html}
        </div>
        <p style="margin:10px 0 0;font-size:12px;color:var(--text-muted);">
          データソース: {html.escape(str((product.get("measurements") or {}).get("source") or "AutoEq"))} / 0 dB基準に対する相対周波数特性（実機録音ではなく公開測定データによるシミュレーション値です）。
        </p>
      </div>

      <div class="panel-card">
        <h2>価格推移＆相性ジャンル</h2>
        <div class="chart-box" style="margin-bottom:14px;">
          {render_price_sparkline(history, price, msrp)}
        </div>
        <div style="font-size:12.5px;color:var(--text-muted);margin-bottom:8px;">この機種と相性の良い音楽ジャンル</div>
        <div class="chip-row" style="margin-bottom:14px;">{genre_chips}</div>
        <p style="margin:0;font-size:12px;color:var(--text-muted);">
          日次バッチにより実売価格を追跡し、定価比10% OFF以上または30日平均比5%下落時に自動で「値下げ・お得」へ掲載されます。
        </p>
      </div>
    </section>

    <section class="panel-card" style="margin-top:20px;">
      <h2>初心者向け・日常の使いやすさ＆所持感ガイド</h2>
      <table class="spec-table">
        <tbody>
          <tr><th>iPhoneとの相性</th><td>{html.escape(iphone_ja)}</td></tr>
          <tr><th>街での被り度</th><td>{html.escape(rarity_ja)}</td></tr>
          <tr><th>ファッション・系統</th><td>{html.escape(vibe_ja)}</td></tr>
          <tr><th>扱いやすさ</th><td>{html.escape(ease_ja)}</td></tr>
          <tr><th>音漏れしにくさ</th><td>{html.escape(str(practical.get("sound_leak", "—")))}</td></tr>
          <tr><th>メガネとの相性</th><td>{html.escape(str(practical.get("glasses_fit", "—")))}</td></tr>
          <tr><th>重さの体感目安</th><td>{html.escape(str(practical.get("weight_feel", "—")))}</td></tr>
        </tbody>
      </table>
    </section>

    <section class="panel-card" style="margin-top:20px;">
      <h2>詳細スペック一覧</h2>
      <table class="spec-table">
        <tbody>
          <tr><th>形状・タイプ</th><td>{html.escape(str(specs.get("form_factor", cat_ja)))}</td></tr>
          <tr><th>ドライバ構成</th><td>{html.escape(str(specs.get("driver", "—")))}</td></tr>
          <tr><th>対応コーデック</th><td style="font-family:var(--font-mono);">{html.escape(", ".join(specs.get("codecs", [])))}</td></tr>
          <tr><th>ノイズキャンセリング (ANC)</th><td>{"搭載 ○" if specs.get("anc") else "非搭載 −"}</td></tr>
          <tr><th>マルチポイント接続</th><td>{"対応 ○" if specs.get("multipoint") else "非対応 −"}</td></tr>
          <tr><th>連続再生時間</th><td style="font-family:var(--font-mono);">{html.escape(battery_str)}</td></tr>
          <tr><th>重量</th><td style="font-family:var(--font-mono);">{specs.get("weight_g", "—")} g</td></tr>
          <tr><th>防水・防塵</th><td>{html.escape(str(specs.get("waterproof", "—")))}</td></tr>
          <tr><th>発売日</th><td style="font-family:var(--font-mono);">{html.escape(str(product.get("release_date") or "—"))}</td></tr>
        </tbody>
      </table>
    </section>

    <section class="section">
      <div class="section-head">
        <div>
          <h2 class="section-title">同価格帯・同カテゴリのライバル3機種</h2>
          <p class="section-sub">{html.escape(name)} を検討中の方がよく比較するモデル</p>
        </div>
        <a href="../../compare.html?ids={html.escape(compare_pair_ids)}" class="btn btn-accent-outline btn-sm" data-preserve-utm>まとめて3機種比較 →</a>
      </div>
      <div class="product-grid">{rival_cards_html}</div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container footer-grid">
      <div class="footer-col">
        <h3>音質シミュレーション注記</h3>
        <p>本ページのFRカーブ・3帯域数値は AutoEq 公開測定データを用いた -14.0 LUFS 基準シミュレーションであり、個人の耳型・イヤーピース装着状態により実際の聴こえ方は異なります。</p>
      </div>
      <div class="footer-col">
        <h3>アフィリエイト（PR）・免責事項</h3>
        <p>当サイトはアフィリエイト広告を利用しています。掲載価格・在庫状況は更新時点の参考情報であり、最終的な購入条件はリンク先ショップの表記をご確認ください。</p>
      </div>
      <div class="footer-col">
        <h3>サイト情報・法務</h3>
        <div class="footer-links">
          <a href="../../" data-preserve-utm>全機種カタログ</a>
          <a href="../../deals.html" data-preserve-utm>値下げ・お得</a>
          <a href="../../about.html" data-preserve-utm>運営者情報・評価基準</a>
          <a href="../../privacy.html" data-preserve-utm>プライバシーポリシー</a>
        </div>
      </div>
    </div>
  </footer>
</body>
</html>
"""


def write_ogp_svg(site_dir: Path) -> None:
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <rect width="1200" height="630" fill="#F8F9FA" />
  <rect x="44" y="44" width="1112" height="542" rx="24" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="2" />
  <g stroke="#E2E8F0" stroke-width="1">
    <line x1="90" y1="340" x2="1110" y2="340" />
    <line x1="90" y1="420" x2="1110" y2="420" />
    <line x1="90" y1="500" x2="1110" y2="500" />
  </g>
  <path d="M90 450 C230 390, 340 460, 490 420 C650 380, 770 470, 930 370 C1020 320, 1070 350, 1110 385" fill="none" stroke="#2563EB" stroke-width="6" stroke-linecap="round" />
  <rect x="90" y="96" width="210" height="36" rx="18" fill="rgba(37,99,235,0.08)" stroke="rgba(37,99,235,0.35)" />
  <text x="195" y="120" fill="#2563EB" font-family="Inter, sans-serif" font-size="15" font-weight="700" text-anchor="middle" letter-spacing="1.5">AUTOEQ // -14 LUFS</text>
  <text x="90" y="218" fill="#111827" font-family="Inter, Noto Sans JP, sans-serif" font-size="64" font-weight="800">SOUND CHECK</text>
  <text x="90" y="276" fill="#334155" font-family="Inter, Noto Sans JP, sans-serif" font-size="28" font-weight="500">データで選ぶ、イヤホン・ヘッドホン専門比較データベース</text>
  <text x="90" y="548" fill="#64748B" font-family="JetBrains Mono, monospace" font-size="18">yuuki-jap.github.io/soundcheck-jp</text>
</svg>
"""
    out = site_dir / "assets" / "ogp-default.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")


def write_sitemap_and_robots(products: list[dict], site_dir: Path, today_iso: str) -> None:
    urls = [
        f"{BASE_URL}/",
        f"{BASE_URL}/compare.html",
        f"{BASE_URL}/deals.html",
        f"{BASE_URL}/about.html",
        f"{BASE_URL}/privacy.html",
    ] + [f"{BASE_URL}/items/{p['id']}/" for p in products]

    entries = "\n".join(
        f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{today_iso}</lastmod>\n  </url>"
        for u in urls
    )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )
    (site_dir / "sitemap.xml").write_text(sitemap, encoding="utf-8")

    robots = f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n"
    (site_dir / "robots.txt").write_text(robots, encoding="utf-8")


def run_build_site(
    products_path: Path = PRODUCTS_PATH,
    history_path: Path = HISTORY_PATH,
    bonus_path: Path = BONUS_PATH,
    site_dir: Path = SITE_DIR,
) -> int:
    products = json.loads(products_path.read_text(encoding="utf-8"))
    history_db = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else {}
    bonus_offers = json.loads(bonus_path.read_text(encoding="utf-8")) if bonus_path.exists() else []
    rental_offer = next((b for b in bonus_offers if b.get("category") == "rental" and b.get("url")), None)

    now = datetime.now(JST)
    updated_date = now.strftime("%Y/%m/%d %H:%M JST")
    today_iso = now.strftime("%Y-%m-%d")

    items_root = site_dir / "items"
    items_root.mkdir(parents=True, exist_ok=True)

    for prod in products:
        page_dir = items_root / prod["id"]
        page_dir.mkdir(parents=True, exist_ok=True)
        html_str = build_product_page(
            product=prod,
            all_products=products,
            history=history_db.get(prod["id"], []),
            rental_offer=rental_offer,
            updated_date=updated_date,
        )
        (page_dir / "index.html").write_text(html_str, encoding="utf-8")

    write_ogp_svg(site_dir)
    write_sitemap_and_robots(products, site_dir, today_iso)
    print(f"[build_site] Generated {len(products)} item pages + sitemap.xml + robots.txt in {site_dir}")
    return len(products)


def run_check(products_path: Path = PRODUCTS_PATH, site_dir: Path = SITE_DIR) -> list[str]:
    errors: list[str] = []
    products = json.loads(products_path.read_text(encoding="utf-8"))

    for req in ("index.html", "compare.html", "deals.html", "about.html", "privacy.html", "sitemap.xml", "robots.txt", "assets/styles.css", "assets/ogp-default.svg", "js/analytics.js"):
        if not (site_dir / req).exists():
            errors.append(f"Missing core file: {req}")

    for prod in products:
        pid = prod["id"]
        fp = site_dir / "items" / pid / "index.html"
        if not fp.exists():
            errors.append(f"Missing item page: items/{pid}/index.html")
            continue
        text = fp.read_text(encoding="utf-8")
        for needle in ('property="og:title"', 'property="og:description"', 'property="og:url"', "PR", "アフィリエイト", "AutoEq"):
            if needle not in text:
                errors.append(f"[items/{pid}] missing required content: {needle}")

    sitemap = (site_dir / "sitemap.xml").read_text(encoding="utf-8") if (site_dir / "sitemap.xml").exists() else ""
    for prod in products:
        expected_loc = f"{BASE_URL}/items/{prod['id']}/"
        if expected_loc not in sitemap:
            errors.append(f"sitemap.xml missing {expected_loc}")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate static item pages, sitemap, and OGP assets.")
    parser.add_argument("--products", type=Path, default=PRODUCTS_PATH)
    parser.add_argument("--history", type=Path, default=HISTORY_PATH)
    parser.add_argument("--bonus", type=Path, default=BONUS_PATH)
    parser.add_argument("--site", type=Path, default=SITE_DIR)
    parser.add_argument("--check", action="store_true", help="Verify generated pages & SEO/compliance markers.")
    args = parser.parse_args()

    if not args.check:
        run_build_site(args.products, args.history, args.bonus, args.site)

    errs = run_check(args.products, args.site)
    if errs:
        print(f"[build_site] CHECK FAILED ({len(errs)} issues):", file=sys.stderr)
        for e in errs[:30]:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[build_site] CHECK OK: All {len(json.loads(args.products.read_text(encoding='utf-8')))} item pages, OGP tags, PR disclosures, legal pages, and sitemap verified.")


if __name__ == "__main__":
    main()
