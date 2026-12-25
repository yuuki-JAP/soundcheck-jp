/**
 * SOUND CHECK HUB — Deals & Price Drop List with Inline Price History Sparklines
 */
(function () {
  const CATEGORY_LABELS = {
    tws: "完全ワイヤレス",
    headphone: "ヘッドホン",
    open_ear: "オープンイヤー",
  };

  let allDeals = [];
  let productsById = new Map();
  let historyById = {};
  let activeCat = "all";

  const yen = (n) => "¥" + Number(n || 0).toLocaleString("ja-JP");

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderSparklineSvg(points, msrp) {
    const W = 260;
    const H = 56;
    const pad = 6;
    const vals = (points || []).map((p) => Number(p.price_jpy));
    if (!vals.length) return "";
    const series = vals.length === 1 ? [msrp || vals[0], vals[0]] : vals;
    const lo = Math.min(...series) * 0.96;
    const hi = Math.max(...series) * 1.04;
    const span = Math.max(1, hi - lo);
    const coords = series.map((v, i) => {
      const x = pad + (i / Math.max(1, series.length - 1)) * (W - pad * 2);
      const y = H - pad - ((v - lo) / span) * (H - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const last = coords[coords.length - 1].split(",");
    return `
      <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:52px;display:block;" role="img" aria-label="価格推移スパークライン">
        <polyline fill="none" stroke="#34D399" stroke-width="2" points="${coords.join(" ")}" />
        <circle cx="${last[0]}" cy="${last[1]}" r="3.5" fill="#34D399" />
      </svg>`;
  }

  function render() {
    const grid = document.getElementById("deals-grid");
    const countEl = document.getElementById("deals-count");
    const list = activeCat === "all" ? allDeals : allDeals.filter((d) => d.category === activeCat);
    countEl.innerHTML = `現在 <strong>${list.length}</strong> 機種のお買い得・値下げ候補を掲載中`;

    if (!list.length) {
      grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">このカテゴリで現在条件を満たす値下げモデルはありません。</div>`;
      return;
    }

    grid.innerHTML = list
      .map((d) => {
        const prod = productsById.get(d.id) || {};
        const hist = historyById[d.id] || [];
        const aff = prod.links && prod.links.rakuten_affiliate;
        const search = prod.links && prod.links.rakuten_search_url;
        const buyBtn = aff
          ? `<a href="${escapeHtml(aff)}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-rakuten btn-sm" data-track-outbound data-product-id="${escapeHtml(d.id)}" data-merchant="rakuten_affiliate"><span class="pr-tag" style="font-size:9px;padding:1px 4px;">PR</span> 楽天で最新価格を見る</a>`
          : `<a href="${escapeHtml(search || "#")}" target="_blank" rel="noopener noreferrer" class="btn btn-sm" data-track-outbound data-product-id="${escapeHtml(d.id)}" data-merchant="rakuten_search">楽天で相場を確認</a>`;

        const reasonBadges = (d.reasons || [])
          .map((r) => `<span class="deal-badge">${escapeHtml(r)}</span>`)
          .join("");

        return `
          <article class="product-card">
            <div class="card-top-meta">
              <span class="cat-badge">${escapeHtml(CATEGORY_LABELS[d.category] || d.category)}</span>
              <div style="display:flex;gap:5px;flex-wrap:wrap;">${reasonBadges}</div>
            </div>
            <div class="card-title-block">
              <span class="card-brand">${escapeHtml(d.brand)}</span>
              <h2 class="card-name"><a href="./items/${escapeHtml(d.id)}/" data-preserve-utm>${escapeHtml(d.name)}</a></h2>
            </div>
            <div class="card-price-row">
              <span class="card-price">${yen(d.price_jpy)}</span>
              ${d.msrp_jpy ? `<span class="card-msrp">${yen(d.msrp_jpy)}</span>` : ""}
              <span style="font-family:var(--font-mono);font-size:12px;color:var(--emerald);font-weight:700;">-${yen(d.savings_jpy)}</span>
            </div>
            <div class="chart-box" style="padding:8px 10px;">
              <div style="font-size:10.5px;color:var(--text-muted);font-family:var(--font-mono);margin-bottom:2px;">${hist.length >= 2 ? `PRICE TREND (${hist.length}日追跡)` : "MSRP → CURRENT (日次追跡開始)"}</div>
              ${renderSparklineSvg(hist, d.msrp_jpy)}
            </div>
            <p class="card-summary">${escapeHtml(d.summary)}</p>
            <div class="card-buy-row">${buyBtn}</div>
            <div class="card-buy-row">
              <a href="./items/${escapeHtml(d.id)}/" class="btn btn-sm" data-preserve-utm>詳細・AutoEq FRグラフを見る →</a>
            </div>
          </article>`;
      })
      .join("");

    if (window.SoundCheckHub) window.SoundCheckHub.appendUtmToInternalLinks();
  }

  async function init() {
    try {
      const [products, dealsPayload, history, meta] = await Promise.all([
        fetch("./data/products.json").then((r) => r.json()),
        fetch("./data/deals.json").then((r) => r.json()),
        fetch("./data/price_history.json").then((r) => r.json()),
        fetch("./data/meta.json").then((r) => r.json()),
      ]);
      productsById = new Map(products.map((p) => [p.id, p]));
      allDeals = dealsPayload.deals || [];
      historyById = history || {};

      const upd = document.getElementById("meta-updated");
      if (upd && meta.updated_date) upd.textContent = `更新: ${meta.updated_date}`;

      document.querySelectorAll("#deal-cat-tabs .pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          activeCat = btn.dataset.dealCat;
          document.querySelectorAll("#deal-cat-tabs .pill").forEach((b) => b.classList.toggle("is-active", b === btn));
          render();
        });
      });

      render();
    } catch (err) {
      console.error("Failed to load deals:", err);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
