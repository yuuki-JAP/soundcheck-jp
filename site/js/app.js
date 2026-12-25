/**
 * SOUND CHECK — Catalog Search, Progressive Disclosure Filters,
 * Slide-Over Quick Detail Drawer, Keyboard Shortcuts & Compare Tray
 */
(function () {
  const CATEGORY_LABELS = {
    tws: "完全ワイヤレス",
    headphone: "ヘッドホン",
    open_ear: "オープンイヤー",
    iem: "有線IEM",
    dac: "DAC/アンプ",
    speaker: "スピーカー",
  };

  const SOUND_TAG_LABELS = {
    bass_boost: "重低音",
    tight_bass: "締まった低音",
    vocal_forward: "ボーカル重視",
    flat: "フラット",
    v_shape: "ドンシャリ",
    hi_res_detail: "高解像度",
    non_fatigue: "聴き疲れしにくい",
    warm: "温かみ",
    wide_stage: "広い音場",
    open_airy: "開放感",
  };

  const GENRE_LABELS = {
    pop: "J-POP / Pop",
    rock: "Rock",
    edm: "EDM",
    hiphop: "Hip-Hop",
    jazz: "Jazz",
    classical: "Classical",
    funk: "Funk",
    rnb: "R&B",
    acoustic: "Acoustic",
    workout: "Workout",
  };

  const IPHONE_LABELS = {
    best: "iPhone相性 ◎",
    good: "iPhone対応 ○",
    android_best: "Android推奨",
    wired_adapter: "有線(変換推奨)",
  };
  const RARITY_LABELS = {
    mainstream: "王道・定番",
    balanced: "ほどよい知名度",
    unique: "人と被らない",
  };
  const VIBE_LABELS = {
    minimal: "ミニマル・きれいめ",
    street: "ストリート・カジュアル",
    luxury: "ラグジュアリー・大人",
    retro_rock: "レトロ・ロック",
    sport: "スポーツ・アクティブ",
    audiophile: "オーディオ通・ガジェット映え",
  };
  const EASE_LABELS = {
    easy: "初心者OK（つなぐだけ）",
    intermediate: "少しこだわり派",
    enthusiast: "上級者向け（アンプ等推奨）",
  };

  const MAX_PRICE_CAP = 120000;
  const PAGE_SIZE = 24;

  const state = {
    products: [],
    byId: new Map(),
    deals: [],
    bonusOffers: [],
    query: "",
    category: "all",
    persona: "",
    brand: "",
    maxPrice: MAX_PRICE_CAP,
    soundTags: new Set(),
    genres: new Set(),
    features: new Set(),
    episode: "",
    sort: "recommended",
    drawerId: null,
    visibleLimit: PAGE_SIZE,
  };

  const yen = (n) => "¥" + Number(n || 0).toLocaleString("ja-JP");
  const fmtDb = (v) => (v > 0 ? `+${v.toFixed(1)}` : v.toFixed(1)) + " dB";
  const playClick = (freq) => {
    if (window.SoundCheckAnalytics) window.SoundCheckAnalytics.playUiClick(freq);
  };

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderBandRow(label, dbVal) {
    const clamped = Math.max(-7, Math.min(7, Number(dbVal || 0)));
    const pct = (Math.abs(clamped) / 7) * 50;
    const left = clamped >= 0 ? 50 : 50 - pct;
    const color = clamped >= 0.4 ? "#2563EB" : clamped <= -0.4 ? "#64748B" : "#94A3B8";
    const cls = clamped >= 0.4 ? "is-pos" : clamped <= -0.4 ? "is-neg" : "";
    return `
      <div class="band-row">
        <span class="band-name">${label}</span>
        <div class="band-track">
          <span class="band-zero"></span>
          <span class="band-fill" style="left:${left.toFixed(1)}%;width:${Math.max(2, pct).toFixed(1)}%;background:${color};"></span>
        </div>
        <span class="band-val ${cls}">${fmtDb(Number(dbVal || 0))}</span>
      </div>`;
  }

  function getBuyButtonsHtml(p, compact) {
    const inStock = p.in_stock !== false;
    const links = p.links || {};
    const successor = p.successor_id ? state.byId.get(p.successor_id) : null;

    if (!inStock) {
      if (successor) {
        return `<a href="./items/${escapeHtml(successor.id)}/" class="btn btn-primary btn-sm" data-preserve-utm>後継モデル（${escapeHtml(successor.name)}）を見る →</a>`;
      }
      if (links.rakuten_search_url) {
        return `<a href="${escapeHtml(links.rakuten_search_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-sm" data-track-outbound data-product-id="${escapeHtml(p.id)}" data-product-name="${escapeHtml(p.name)}" data-merchant="rakuten_search">中古・流通在庫を楽天で探す</a>`;
      }
      return `<span class="soldout-badge">現在在庫切れ</span>`;
    }

    const parts = [];
    if (links.rakuten_affiliate) {
      parts.push(
        `<a href="${escapeHtml(links.rakuten_affiliate)}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-rakuten btn-sm" data-track-outbound data-product-id="${escapeHtml(p.id)}" data-product-name="${escapeHtml(p.name)}" data-merchant="rakuten_affiliate"><span class="pr-tag" style="font-size:9px;padding:1px 4px;background:#fff;color:#111827;">PR</span> 楽天で価格を見る</a>`
      );
    } else if (links.rakuten_search_url) {
      parts.push(
        `<a href="${escapeHtml(links.rakuten_search_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-rakuten btn-sm" data-track-outbound data-product-id="${escapeHtml(p.id)}" data-product-name="${escapeHtml(p.name)}" data-merchant="rakuten_search">楽天で相場を見る</a>`
      );
    }

    if (!compact) {
      if (links.amazon_affiliate) {
        parts.push(
          `<a href="${escapeHtml(links.amazon_affiliate)}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-accent-outline btn-sm" data-track-outbound data-product-id="${escapeHtml(p.id)}" data-product-name="${escapeHtml(p.name)}" data-merchant="amazon_affiliate"><span class="pr-tag" style="font-size:9px;padding:1px 4px;">PR</span> Amazonで見る</a>`
        );
      } else if (links.amazon_search_url) {
        parts.push(
          `<a href="${escapeHtml(links.amazon_search_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-accent-outline btn-sm" data-track-outbound data-product-id="${escapeHtml(p.id)}" data-product-name="${escapeHtml(p.name)}" data-merchant="amazon_search">Amazonで検索</a>`
        );
      }
    }

    return parts.join("");
  }

  function filterProducts() {
    const bookmarks = new Set(window.SoundCheckHub ? window.SoundCheckHub.getBookmarks() : []);
    const q = state.query.trim().toLowerCase();

    let list = state.products.filter((p) => {
      if (state.category !== "all" && p.category !== state.category) return false;
      if (state.persona && !((p.profile && p.profile.personas) || []).includes(state.persona)) return false;
      if (state.brand && p.brand !== state.brand) return false;
      if (state.maxPrice < MAX_PRICE_CAP && p.price_jpy > state.maxPrice) return false;
      if (state.episode && !(p.episodes || []).includes(state.episode)) return false;

      for (const tag of state.soundTags) {
        if (!(p.sound_tags || []).includes(tag)) return false;
      }
      for (const g of state.genres) {
        if (!(p.genres || []).includes(g)) return false;
      }
      if (state.features.has("in_stock_only") && p.in_stock === false) return false;
      if (state.features.has("measured_only") && !p.measurements) return false;
      if (state.features.has("anc") && !(p.specs && p.specs.anc)) return false;
      if (state.features.has("multipoint") && !(p.specs && p.specs.multipoint)) return false;
      if (state.features.has("ldac") && !(p.specs && (p.specs.codecs || []).includes("LDAC"))) return false;
      if (state.features.has("bookmarked") && !bookmarks.has(p.id)) return false;

      if (q) {
        const tagJa = (p.sound_tags || []).map((t) => SOUND_TAG_LABELS[t] || t).join(" ");
        const catJa = CATEGORY_LABELS[p.category] || p.category;
        const hay = [
          p.name,
          p.brand,
          catJa,
          p.summary,
          p.caveat,
          tagJa,
          (p.specs && p.specs.codecs ? p.specs.codecs.join(" ") : ""),
          (p.specs && p.specs.driver) || "",
          (p.episodes || []).join(" "),
        ]
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      switch (state.sort) {
        case "price_asc":
          return a.price_jpy - b.price_jpy;
        case "price_desc":
          return b.price_jpy - a.price_jpy;
        case "discount_desc":
          return (b.discount_rate || 0) - (a.discount_rate || 0) || a.price_jpy - b.price_jpy;
        case "battery_desc":
          return ((b.specs && b.specs.battery_hours) || 0) - ((a.specs && a.specs.battery_hours) || 0);
        case "weight_asc":
          return ((a.specs && a.specs.weight_g) || 999) - ((b.specs && b.specs.weight_g) || 999);
        case "release_desc":
          return String(b.release_date || "").localeCompare(String(a.release_date || ""));
        default: {
          const stockA = a.in_stock === false ? -40 : 0;
          const stockB = b.in_stock === false ? -40 : 0;
          const scoreA =
            stockA +
            (a.links && a.links.rakuten_affiliate ? 25 : 0) +
            (a.measurements ? 12 : 0) +
            (a.episodes ? a.episodes.length * 6 : 0) +
            (a.discount_rate || 0) * 0.5;
          const scoreB =
            stockB +
            (b.links && b.links.rakuten_affiliate ? 25 : 0) +
            (b.measurements ? 12 : 0) +
            (b.episodes ? b.episodes.length * 6 : 0) +
            (b.discount_rate || 0) * 0.5;
          return scoreB - scoreA;
        }
      }
    });

    return list;
  }

  function renderGrid() {
    const grid = document.getElementById("product-grid");
    const countEl = document.getElementById("results-count");
    const filtered = filterProducts();
    const bookmarks = new Set(window.SoundCheckHub ? window.SoundCheckHub.getBookmarks() : []);
    const compareIds = new Set(window.SoundCheckHub ? window.SoundCheckHub.getCompareList() : []);

    const soldCount = filtered.filter((p) => p.in_stock === false).length;
    countEl.innerHTML =
      `全 ${state.products.length} 機種中 <strong>${filtered.length}</strong> 機種を表示` +
      (soldCount > 0 ? `（うち在庫切れ・生産終了 ${soldCount} 機種）` : "");

    if (!filtered.length) {
      grid.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          <p style="margin:0 0 10px;font-size:15px;font-weight:700;">条件に一致する機種が見つかりませんでした。</p>
          <p style="margin:0 0 16px;font-size:13px;color:var(--slate-muted);">価格上限を広げるか、選択中の条件を少し減らしてみてください。</p>
          <button type="button" class="btn btn-primary btn-sm" id="empty-reset-btn">絞り込み条件をリセット</button>
        </div>`;
      const btn = document.getElementById("empty-reset-btn");
      if (btn) btn.addEventListener("click", resetFilters);
      return;
    }

    const visibleList = filtered.slice(0, state.visibleLimit);
    const loadMoreWrap = document.getElementById("load-more-wrap");
    const loadMoreBtn = document.getElementById("btn-load-more");
    if (loadMoreWrap && loadMoreBtn) {
      const remaining = filtered.length - visibleList.length;
      if (remaining > 0) {
        loadMoreWrap.style.display = "block";
        loadMoreBtn.textContent = `さらに表示する（残り ${remaining} 機種）`;
      } else {
        loadMoreWrap.style.display = "none";
      }
    }

    grid.innerHTML = visibleList
      .map((p) => {
        const inStock = p.in_stock !== false;
        const bands = p.measurements && p.measurements.three_band_db;
        const isComp = compareIds.has(p.id);
        const isBook = bookmarks.has(p.id);
        const statusBadge = !inStock
          ? `<span class="soldout-badge">${p.discontinued ? "生産終了 / 在庫切れ" : "在庫切れ"}</span>`
          : p.discount_rate >= 10
          ? `<span class="deal-badge">-${p.discount_rate.toFixed(0)}% OFF</span>`
          : "";
        const msrpHtml =
          inStock && p.msrp_jpy && p.msrp_jpy > p.price_jpy
            ? `<span class="card-msrp">${yen(p.msrp_jpy)}</span>`
            : "";
        const tagsHtml = (p.sound_tags || [])
          .slice(0, 3)
          .map((t) => `<span class="tag-chip">${escapeHtml(SOUND_TAG_LABELS[t] || t)}</span>`)
          .join("");

        const soundBlock = bands
          ? `<div class="band-bars" aria-label="AutoEq 3帯域バランス">
              ${renderBandRow("LOW", bands.low)}
              ${renderBandRow("VOCAL", bands.vocal)}
              ${renderBandRow("HIGH", bands.high)}
            </div>`
          : `<div class="unmeasured-box">スペック・相場比較対応（AutoEq実測収集中）</div>`;

        const prof = p.profile || {};
        const bPills = [];
        if (prof.iphone_fit) {
          bPills.push(`<span class="b-pill ${prof.iphone_fit === "best" ? "is-accent" : ""}">${escapeHtml(IPHONE_LABELS[prof.iphone_fit] || prof.iphone_fit)}</span>`);
        }
        if (prof.rarity) {
          bPills.push(`<span class="b-pill">${escapeHtml(RARITY_LABELS[prof.rarity] || prof.rarity)}</span>`);
        }
        if (prof.ease_of_use === "easy") {
          bPills.push(`<span class="b-pill">初心者OK</span>`);
        }

        return `
          <article class="product-card ${inStock ? "" : "is-soldout"}" data-product-card="${escapeHtml(p.id)}">
            <div class="card-top-meta">
              <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
                <span class="cat-badge">${escapeHtml(CATEGORY_LABELS[p.category] || p.category)}</span>
                ${bands ? '<span class="measured-badge">AutoEq</span>' : ""}
              </div>
              ${statusBadge}
            </div>

            <div class="card-title-block" data-open-drawer="${escapeHtml(p.id)}">
              <span class="card-brand">${escapeHtml(p.brand)}</span>
              <h3 class="card-name">${escapeHtml(p.name)}</h3>
            </div>

            <div class="card-price-row">
              <span class="card-price">${yen(p.price_jpy)}</span>
              ${msrpHtml}
              ${!inStock ? '<span style="font-size:11.5px;color:var(--slate-muted);">（参考最終相場）</span>' : ""}
            </div>

            ${bPills.length ? `<div class="beginner-meta-row">${bPills.join("")}</div>` : ""}

            ${soundBlock}

            <div class="chip-row">${tagsHtml}</div>

            <p class="card-summary">${escapeHtml(p.summary)}</p>

            <div class="card-buy-row">${getBuyButtonsHtml(p, true)}</div>

            <div class="card-actions">
              <button type="button" class="btn btn-sm btn-grow" data-open-drawer="${escapeHtml(p.id)}">クイック詳細</button>
              <button type="button" class="btn btn-sm ${isComp ? "is-selected" : ""}" data-compare-toggle="${escapeHtml(p.id)}">
                ${isComp ? "✓ 比較中" : "+ 比較"}
              </button>
              <button type="button" class="btn btn-icon ${isBook ? "is-selected" : ""}" data-bookmark-toggle="${escapeHtml(p.id)}" aria-label="お気に入り保存" title="お気に入り保存">
                ${isBook ? "★" : "☆"}
              </button>
            </div>
          </article>`;
      })
      .join("");

    if (window.SoundCheckHub) window.SoundCheckHub.appendUtmToInternalLinks();
  }

  function openDrawer(productId) {
    const p = state.byId.get(productId);
    if (!p) return;
    state.drawerId = productId;
    playClick(580);

    const drawer = document.getElementById("detail-drawer");
    const backdrop = document.getElementById("drawer-backdrop");
    const catEl = document.getElementById("drawer-cat");
    const bodyEl = document.getElementById("drawer-body");
    const footerEl = document.getElementById("drawer-footer");

    const inStock = p.in_stock !== false;
    const specs = p.specs || {};
    const bands = p.measurements && p.measurements.three_band_db;
    const successor = p.successor_id ? state.byId.get(p.successor_id) : null;
    const batteryStr =
      specs.battery_hours > 0
        ? `${specs.battery_hours}時間${specs.battery_total_hours ? `（最大${specs.battery_total_hours}時間）` : ""}`
        : "有線モデル（バッテリー不要）";

    catEl.textContent = `${CATEGORY_LABELS[p.category] || p.category} / ${p.brand}`;

    const soldoutBlock = !inStock
      ? `<div class="successor-callout">
          <strong>${p.discontinued ? "このモデルは生産終了・新品在庫切れです" : "現在在庫切れです"}</strong>
          <span>中古やプレミア価格での購入前に、現行の同等・後継モデルとの比較がおすすめです。</span>
          ${
            successor
              ? `<div style="display:flex;gap:8px;flex-wrap:wrap;">
                  <button type="button" class="btn btn-primary btn-sm" data-open-drawer="${escapeHtml(successor.id)}">後継機 ${escapeHtml(successor.name)} を確認</button>
                  <a href="./compare.html?ids=${escapeHtml(p.id)},${escapeHtml(successor.id)}" class="btn btn-sm" data-preserve-utm>スペック横並び比較 →</a>
                </div>`
              : ""
          }
        </div>`
      : "";

    const bandBlock = bands
      ? `<div>
          <div style="font-size:12px;font-weight:700;color:var(--slate-muted);margin-bottom:6px;">AutoEq 3帯域バランス（-14.0 LUFS基準）</div>
          <div class="band-bars">
            ${renderBandRow("LOW", bands.low)}
            ${renderBandRow("VOCAL", bands.vocal)}
            ${renderBandRow("HIGH", bands.high)}
          </div>
        </div>`
      : `<div class="unmeasured-box">このモデルの AutoEq 周波数測定データは収集中です。スペック・価格・特徴で比較できます。</div>`;

    bodyEl.innerHTML = `
      <div>
        <div class="card-brand">${escapeHtml(p.brand)}</div>
        <h2 id="drawer-title" style="margin:2px 0 8px;font-size:22px;font-weight:800;line-height:1.3;">${escapeHtml(p.name)}</h2>
        <div class="card-price-row">
          <span class="card-price" style="font-size:24px;">${yen(p.price_jpy)}</span>
          ${inStock && p.msrp_jpy && p.msrp_jpy > p.price_jpy ? `<span class="card-msrp">${yen(p.msrp_jpy)}</span>` : ""}
          ${!inStock ? '<span class="soldout-badge">在庫切れ</span>' : ""}
        </div>
      </div>

      ${soldoutBlock}
      ${bandBlock}

      <div>
        <div style="font-size:12px;font-weight:700;color:var(--slate-muted);margin-bottom:4px;">特徴・良い点</div>
        <p style="margin:0;font-size:14px;color:var(--slate-main);">${escapeHtml(p.summary)}</p>
      </div>

      ${
        p.caveat
          ? `<div class="caveat-box"><strong>気になる点・注意点：</strong>${escapeHtml(p.caveat)}</div>`
          : ""
      }

      <div>
        <div style="font-size:12px;font-weight:700;color:var(--slate-muted);margin-bottom:6px;">初心者向け・日常の使いやすさ</div>
        <table class="spec-table">
          <tbody>
            <tr><th>iPhone相性</th><td>${escapeHtml(IPHONE_LABELS[(p.profile && p.profile.iphone_fit) || "good"] || "—")}</td></tr>
            <tr><th>街での被り度</th><td>${escapeHtml(RARITY_LABELS[(p.profile && p.profile.rarity) || "balanced"] || "—")}</td></tr>
            <tr><th>デザイン系統</th><td>${escapeHtml(VIBE_LABELS[(p.profile && p.profile.style_vibe) || "minimal"] || "—")}</td></tr>
            <tr><th>扱いやすさ</th><td>${escapeHtml(EASE_LABELS[(p.profile && p.profile.ease_of_use) || "easy"] || "—")}</td></tr>
            <tr><th>音漏れ</th><td>${escapeHtml((p.profile && p.profile.practical && p.profile.practical.sound_leak) || "—")}</td></tr>
            <tr><th>メガネ併用</th><td>${escapeHtml((p.profile && p.profile.practical && p.profile.practical.glasses_fit) || "—")}</td></tr>
            <tr><th>重さの体感</th><td>${escapeHtml((p.profile && p.profile.practical && p.profile.practical.weight_feel) || "—")}</td></tr>
          </tbody>
        </table>
      </div>

      <div>
        <div style="font-size:12px;font-weight:700;color:var(--slate-muted);margin-bottom:6px;">主要スペック</div>
        <table class="spec-table">
          <tbody>
            <tr><th>形状</th><td>${escapeHtml(specs.form_factor || CATEGORY_LABELS[p.category] || "—")}</td></tr>
            <tr><th>ドライバ</th><td>${escapeHtml(specs.driver || "—")}</td></tr>
            <tr><th>コーデック/接続</th><td style="font-family:var(--font-mono);">${escapeHtml((specs.codecs || []).join(", "))}</td></tr>
            <tr><th>ANC</th><td>${specs.anc ? "搭載 ○" : "非搭載 −"}</td></tr>
            <tr><th>マルチポイント</th><td>${specs.multipoint ? "対応 ○" : "非対応 −"}</td></tr>
            <tr><th>連続再生</th><td style="font-family:var(--font-mono);">${escapeHtml(batteryStr)}</td></tr>
            <tr><th>重量</th><td style="font-family:var(--font-mono);">${specs.weight_g || "—"} g</td></tr>
            <tr><th>防水・防塵</th><td>${escapeHtml(specs.waterproof || "—")}</td></tr>
          </tbody>
        </table>
      </div>
    `;

    footerEl.innerHTML = `
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        ${getBuyButtonsHtml(p, false)}
      </div>
      <div style="display:flex;gap:8px;justify-content:space-between;align-items:center;">
        <a href="./items/${escapeHtml(p.id)}/" class="btn btn-sm" style="flex:1;" data-preserve-utm>フル詳細ページ・FRグラフを見る →</a>
      </div>
    `;

    drawer.classList.add("is-open");
    backdrop.classList.add("is-open");
    drawer.setAttribute("aria-hidden", "false");
    backdrop.setAttribute("aria-hidden", "false");
    if (window.SoundCheckHub) window.SoundCheckHub.appendUtmToInternalLinks();
    if (window.SoundCheckAnalytics) {
      window.SoundCheckAnalytics.trackEvent("product_drawer_open", { product_id: p.id, product_name: p.name });
    }
  }

  function closeDrawer() {
    if (!state.drawerId) return;
    state.drawerId = null;
    playClick(460);
    const drawer = document.getElementById("detail-drawer");
    const backdrop = document.getElementById("drawer-backdrop");
    drawer.classList.remove("is-open");
    backdrop.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    backdrop.setAttribute("aria-hidden", "true");
  }

  function renderDealsSpotlight() {
    const el = document.getElementById("deals-spotlight");
    const topDeals = (state.deals || []).slice(0, 4);
    if (!topDeals.length) {
      el.innerHTML = `<p class="section-sub">現在条件を満たす値下げモデルを監視中です。</p>`;
      return;
    }
    el.innerHTML = topDeals
      .map(
        (d) => `
      <a href="./items/${escapeHtml(d.id)}/" class="deal-mini-card" data-preserve-utm>
        <span class="deal-badge">${d.is_all_time_low ? "観測最安" : `-${d.discount_rate.toFixed(0)}% OFF`}</span>
        <span class="deal-mini-name">${escapeHtml(d.name)}</span>
        <div class="deal-mini-price">
          <span class="price-now">${yen(d.price_jpy)}</span>
          ${d.msrp_jpy ? `<span class="price-old">${yen(d.msrp_jpy)}</span>` : ""}
        </div>
        <span style="font-size:12px;color:var(--emerald);font-weight:700;">参考比 ${yen(d.savings_jpy)} お得 →</span>
      </a>`
      )
      .join("");
  }

  function renderBonusOffers() {
    const el = document.getElementById("bonus-grid");
    if (!el) return;
    el.innerHTML = (state.bonusOffers || [])
      .map((o) => {
        const px = o.pixel_url
          ? `<img border="0" width="1" height="1" src="${escapeHtml(o.pixel_url)}" alt="" style="position:absolute;opacity:0;pointer-events:none;" />`
          : "";
        const btnHtml = o.url
          ? `<a href="${escapeHtml(o.url)}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-accent-outline btn-sm" data-track-outbound data-product-id="${escapeHtml(o.id)}" data-product-name="${escapeHtml(o.title)}" data-merchant="bonus_offer">${escapeHtml(o.cta_label)} →</a>${px}`
          : `<span class="btn btn-sm" style="opacity:0.65;cursor:default;">${escapeHtml(o.cta_label)}</span>`;
        return `
          <div class="bonus-card" style="position:relative;">
            <span class="pr-tag-outline" style="width:fit-content;">${escapeHtml(o.badge || "PR")}</span>
            <h3>${escapeHtml(o.title)}</h3>
            <p>${escapeHtml(o.description)}</p>
            ${btnHtml}
            ${o.note ? `<span class="bonus-note">${escapeHtml(o.note)}</span>` : ""}
          </div>`;
      })
      .join("");
  }

  function renderCompareTray() {
    const tray = document.getElementById("compare-tray");
    const itemsEl = document.getElementById("tray-items");
    const goEl = document.getElementById("tray-go");
    const ids = window.SoundCheckHub ? window.SoundCheckHub.getCompareList() : [];
    const valid = ids.filter((id) => state.byId.has(id));

    if (!valid.length) {
      tray.classList.remove("is-visible");
      return;
    }

    tray.classList.add("is-visible");
    itemsEl.innerHTML = valid
      .map((id) => {
        const p = state.byId.get(id);
        return `<span class="tray-chip">${escapeHtml(p.name)} <button type="button" data-tray-remove="${escapeHtml(id)}" aria-label="比較から外す">×</button></span>`;
      })
      .join("");
    goEl.href = `./compare.html?ids=${encodeURIComponent(valid.join(","))}`;
    goEl.textContent = `${valid.length}機種を比較する →`;
    if (window.SoundCheckHub) window.SoundCheckHub.appendUtmToInternalLinks();
  }

  function buildFilterControls() {
    const soundGroup = document.getElementById("sound-tag-group");
    Object.entries(SOUND_TAG_LABELS).forEach(([key, label]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill";
      btn.dataset.soundTag = key;
      btn.textContent = label;
      soundGroup.appendChild(btn);
    });

    const genreGroup = document.getElementById("genre-group");
    Object.entries(GENRE_LABELS).forEach(([key, label]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill";
      btn.dataset.genre = key;
      btn.textContent = label;
      genreGroup.appendChild(btn);
    });

    const brandCounts = new Map();
    state.products.forEach((p) => brandCounts.set(p.brand, (brandCounts.get(p.brand) || 0) + 1));
    const brandSelect = document.getElementById("brand-select");
    if (brandSelect) {
      Array.from(brandCounts.entries())
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
        .forEach(([brand, cnt]) => {
          const opt = document.createElement("option");
          opt.value = brand;
          opt.textContent = `${brand} (${cnt})`;
          brandSelect.appendChild(opt);
        });
    }

    const eps = new Set();
    state.products.forEach((p) => (p.episodes || []).forEach((e) => eps.add(e)));
    const epSelect = document.getElementById("episode-select");
    Array.from(eps)
      .sort()
      .forEach((ep) => {
        const opt = document.createElement("option");
        opt.value = ep;
        opt.textContent = `SOUND CHECK ${ep.toUpperCase()} 登場機種`;
        epSelect.appendChild(opt);
      });
  }

  function resetFilters() {
    playClick(500);
    state.query = "";
    state.category = "all";
    state.persona = "";
    state.brand = "";
    state.maxPrice = MAX_PRICE_CAP;
    state.soundTags.clear();
    state.genres.clear();
    state.features.clear();
    state.episode = "";
    state.sort = "recommended";
    state.visibleLimit = PAGE_SIZE;

    document.getElementById("search-input").value = "";
    const bs = document.getElementById("brand-select");
    if (bs) bs.value = "";
    document.getElementById("episode-select").value = "";
    document.getElementById("sort-select").value = "recommended";
    document.getElementById("price-slider").value = String(MAX_PRICE_CAP);
    document.getElementById("price-readout").textContent = "上限なし";

    document.querySelectorAll(".persona-card").forEach((el) => el.classList.remove("is-active"));
    document.querySelectorAll(".pill[data-cat]").forEach((el) => {
      el.classList.toggle("is-active", el.dataset.cat === "all");
    });
    document.querySelectorAll(".pill[data-sound-tag], .pill[data-genre], .pill[data-feat]").forEach((el) => {
      el.classList.remove("is-active");
    });
    renderGrid();
  }

  function toggleAdvancedPanel(forceState) {
    const panel = document.getElementById("advanced-filters");
    const btn = document.getElementById("btn-toggle-advanced");
    const open = typeof forceState === "boolean" ? forceState : !panel.classList.contains("is-open");
    panel.classList.toggle("is-open", open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    btn.textContent = open ? "詳細条件 ▲" : "詳細条件 ▼";
    playClick(open ? 560 : 480);
  }

  function bindEvents() {
    document.getElementById("search-input").addEventListener("input", (e) => {
      state.query = e.target.value;
      state.visibleLimit = PAGE_SIZE;
      renderGrid();
    });
    const brandEl = document.getElementById("brand-select");
    if (brandEl) {
      brandEl.addEventListener("change", (e) => {
        state.brand = e.target.value;
        state.visibleLimit = PAGE_SIZE;
        playClick(520);
        renderGrid();
      });
    }
    const loadMoreBtn = document.getElementById("btn-load-more");
    if (loadMoreBtn) {
      loadMoreBtn.addEventListener("click", () => {
        playClick(560);
        state.visibleLimit += PAGE_SIZE;
        renderGrid();
      });
    }
    document.getElementById("episode-select").addEventListener("change", (e) => {
      state.episode = e.target.value;
      renderGrid();
    });
    document.getElementById("sort-select").addEventListener("change", (e) => {
      state.sort = e.target.value;
      playClick(520);
      renderGrid();
    });
    document.getElementById("price-slider").addEventListener("input", (e) => {
      const v = Number(e.target.value);
      state.maxPrice = v;
      document.getElementById("price-readout").textContent = v >= MAX_PRICE_CAP ? "上限なし" : `${yen(v)} 以下`;
      renderGrid();
    });
    document.getElementById("btn-reset-filters").addEventListener("click", resetFilters);
    document.getElementById("btn-toggle-advanced").addEventListener("click", () => toggleAdvancedPanel());
    document.getElementById("drawer-close").addEventListener("click", closeDrawer);
    document.getElementById("drawer-backdrop").addEventListener("click", closeDrawer);

    // Keyboard-first navigation: "/" focuses search, "Esc" closes drawer or advanced panel
    document.addEventListener("keydown", (ev) => {
      const tag = (ev.target && ev.target.tagName) || "";
      const isTyping = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
      if (ev.key === "/" && !isTyping) {
        ev.preventDefault();
        const searchEl = document.getElementById("search-input");
        if (searchEl) {
          searchEl.focus();
          searchEl.select();
          playClick(600);
        }
        return;
      }
      if (ev.key === "Escape") {
        if (state.drawerId) {
          closeDrawer();
        } else {
          const panel = document.getElementById("advanced-filters");
          if (panel && panel.classList.contains("is-open")) {
            toggleAdvancedPanel(false);
          }
        }
      }
    });

    document.addEventListener("click", (ev) => {
      const drawerTrigger = ev.target.closest("[data-open-drawer]");
      if (drawerTrigger) {
        openDrawer(drawerTrigger.dataset.openDrawer);
        return;
      }
      const personaBtn = ev.target.closest(".persona-card[data-persona]");
      if (personaBtn) {
        playClick(580);
        const key = personaBtn.dataset.persona;
        state.persona = state.persona === key ? "" : key;
        state.visibleLimit = PAGE_SIZE;
        document.querySelectorAll(".persona-card").forEach((b) => {
          b.classList.toggle("is-active", b.dataset.persona === state.persona);
        });
        renderGrid();
        return;
      }
      const catBtn = ev.target.closest(".pill[data-cat]");
      if (catBtn) {
        playClick(540);
        state.category = catBtn.dataset.cat;
        document.querySelectorAll(".pill[data-cat]").forEach((b) => b.classList.toggle("is-active", b === catBtn));
        renderGrid();
        return;
      }
      const tagBtn = ev.target.closest(".pill[data-sound-tag]");
      if (tagBtn) {
        playClick(540);
        const key = tagBtn.dataset.soundTag;
        if (state.soundTags.has(key)) state.soundTags.delete(key);
        else state.soundTags.add(key);
        tagBtn.classList.toggle("is-active", state.soundTags.has(key));
        renderGrid();
        return;
      }
      const genreBtn = ev.target.closest(".pill[data-genre]");
      if (genreBtn) {
        playClick(540);
        const key = genreBtn.dataset.genre;
        if (state.genres.has(key)) state.genres.delete(key);
        else state.genres.add(key);
        genreBtn.classList.toggle("is-active", state.genres.has(key));
        renderGrid();
        return;
      }
      const featBtn = ev.target.closest(".pill[data-feat]");
      if (featBtn) {
        playClick(540);
        const key = featBtn.dataset.feat;
        if (state.features.has(key)) state.features.delete(key);
        else state.features.add(key);
        featBtn.classList.toggle("is-active", state.features.has(key));
        renderGrid();
        return;
      }
      const compBtn = ev.target.closest("[data-compare-toggle]");
      if (compBtn && window.SoundCheckHub) {
        playClick(600);
        const id = compBtn.dataset.compareToggle;
        let ids = window.SoundCheckHub.getCompareList();
        if (ids.includes(id)) {
          ids = ids.filter((x) => x !== id);
        } else {
          if (ids.length >= 3) ids = ids.slice(1);
          ids.push(id);
        }
        const saved = window.SoundCheckHub.setCompareList(ids);
        const setIds = new Set(saved);
        document.querySelectorAll("[data-compare-toggle]").forEach((btn) => {
          const active = setIds.has(btn.dataset.compareToggle);
          btn.classList.toggle("is-selected", active);
          btn.textContent = active ? "✓ 比較中" : "+ 比較";
        });
        renderCompareTray();
        return;
      }
      const bookBtn = ev.target.closest("[data-bookmark-toggle]");
      if (bookBtn && window.SoundCheckHub) {
        playClick(620);
        const id = bookBtn.dataset.bookmarkToggle;
        const saved = new Set(window.SoundCheckHub.toggleBookmark(id));
        if (state.features.has("bookmarked")) {
          renderGrid();
        } else {
          const active = saved.has(id);
          bookBtn.classList.toggle("is-selected", active);
          bookBtn.textContent = active ? "★" : "☆";
        }
        return;
      }
      const rmBtn = ev.target.closest("[data-tray-remove]");
      if (rmBtn && window.SoundCheckHub) {
        playClick(460);
        const id = rmBtn.dataset.trayRemove;
        const saved = new Set(
          window.SoundCheckHub.setCompareList(window.SoundCheckHub.getCompareList().filter((x) => x !== id))
        );
        document.querySelectorAll("[data-compare-toggle]").forEach((btn) => {
          const active = saved.has(btn.dataset.compareToggle);
          btn.classList.toggle("is-selected", active);
          btn.textContent = active ? "✓ 比較中" : "+ 比較";
        });
        renderCompareTray();
      }
    });

    document.getElementById("tray-clear").addEventListener("click", () => {
      if (!window.SoundCheckHub) return;
      playClick(460);
      window.SoundCheckHub.setCompareList([]);
      renderCompareTray();
      renderGrid();
    });
  }

  async function init() {
    try {
      const [products, dealsPayload, bonusOffers, meta] = await Promise.all([
        fetch("./data/products.json").then((r) => r.json()),
        fetch("./data/deals.json").then((r) => r.json()),
        fetch("./data/bonus_offers.json").then((r) => r.json()),
        fetch("./data/meta.json").then((r) => r.json()),
      ]);
      state.products = products;
      state.byId = new Map(products.map((p) => [p.id, p]));
      state.deals = dealsPayload.deals || [];
      state.bonusOffers = bonusOffers || [];

      const upd = document.getElementById("meta-updated");
      if (upd && meta.updated_date) upd.textContent = `更新: ${meta.updated_date}`;
      const stTotal = document.getElementById("stat-total");
      if (stTotal) stTotal.textContent = String(products.length);
      const stInStock = document.getElementById("stat-instock");
      if (stInStock) stInStock.textContent = String(meta.in_stock_count ?? products.filter((p) => p.in_stock !== false).length);
      const stMeasured = document.getElementById("stat-measured");
      if (stMeasured) stMeasured.textContent = String(meta.measured_count ?? products.filter((p) => !!p.measurements).length);
      const stDeals = document.getElementById("stat-deals");
      if (stDeals) stDeals.textContent = String(state.deals.length);

      buildFilterControls();
      bindEvents();
      renderDealsSpotlight();
      renderBonusOffers();
      renderCompareTray();
      renderGrid();
    } catch (err) {
      console.error("Failed to load SOUND CHECK data:", err);
      document.getElementById("product-grid").innerHTML =
        `<div class="empty-state" style="grid-column:1/-1;">データの読み込みに失敗しました。ローカル確認時は HTTP サーバー経由で開いてください。</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
