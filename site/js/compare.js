/**
 * SOUND CHECK HUB — 3-Model Overlapping AutoEq FR Curve & Spec Comparison Matrix
 */
(function () {
  const COLORS = ["#2563EB", "#059669", "#D97706"];
  const DEFAULT_IDS = ["sony-wf-1000xm5", "apple-airpods-pro-2", "sennheiser-momentum-tw-4"];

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

  const state = {
    products: [],
    byId: new Map(),
    selectedIds: [...DEFAULT_IDS],
    bandFocus: "full",
  };

  const yen = (n) => "¥" + Number(n || 0).toLocaleString("ja-JP");
  const fmtDb = (v) => (v > 0 ? `+${Number(v).toFixed(1)}` : Number(v).toFixed(1)) + " dB";

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function syncUrl() {
    const valid = state.selectedIds.filter((id) => id && state.byId.has(id));
    if (window.SoundCheckHub) window.SoundCheckHub.setCompareList(valid);
    const params = new URLSearchParams(window.location.search);
    if (valid.length) params.set("ids", valid.join(","));
    const nextUrl = `${window.location.pathname}?${params.toString()}`;
    window.history.replaceState(null, "", nextUrl);
  }

  function renderSelectors() {
    const wrap = document.getElementById("compare-selectors");
    const optionsHtml = (selectedId, allowEmpty) => {
      const empty = allowEmpty ? `<option value="">（比較枠を空にする）</option>` : "";
      const opts = state.products
        .map(
          (p) =>
            `<option value="${escapeHtml(p.id)}" ${p.id === selectedId ? "selected" : ""}>${escapeHtml(p.name)} (${yen(p.price_jpy)})</option>`
        )
        .join("");
      return empty + opts;
    };

    wrap.innerHTML = [0, 1, 2]
      .map(
        (idx) => `
      <div class="selector-card">
        <div class="selector-head">
          <span class="legend-dot" style="background:${COLORS[idx]};"></span>
          <span>MODEL 0${idx + 1}</span>
        </div>
        <select class="select-field" data-slot="${idx}" aria-label="比較モデル${idx + 1}">
          ${optionsHtml(state.selectedIds[idx] || "", idx === 2)}
        </select>
      </div>`
      )
      .join("");

    wrap.querySelectorAll("select[data-slot]").forEach((sel) => {
      sel.addEventListener("change", (e) => {
        const slot = Number(e.target.dataset.slot);
        state.selectedIds[slot] = e.target.value;
        syncUrl();
        renderChart();
        renderTable();
      });
    });
  }

  function renderChart() {
    const box = document.getElementById("fr-chart-box");
    const legend = document.getElementById("fr-chart-legend");
    const models = state.selectedIds
      .map((id, idx) => ({ product: state.byId.get(id), color: COLORS[idx] }))
      .filter((x) => x.product);

    const W = 820;
    const H = 310;
    const padL = 52;
    const padR = 24;
    const padT = 22;
    const padB = 38;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const minF = 20;
    const maxF = 20000;
    const minDb = -9;
    const maxDb = 9;

    const xOf = (f) => padL + (Math.log10(Math.max(minF, Math.min(maxF, f)) / minF) / Math.log10(maxF / minF)) * plotW;
    const yOf = (db) => padT + ((maxDb - Math.max(minDb, Math.min(maxDb, db))) / (maxDb - minDb)) * plotH;

    const bandZones = {
      low: { lo: 20, hi: 250, label: "LOW 20–250Hz" },
      vocal: { lo: 1000, hi: 4000, label: "VOCAL 1–4kHz" },
      high: { lo: 6000, hi: 16000, label: "HIGH 6–16kHz" },
    };

    let focusRect = "";
    if (bandZones[state.bandFocus]) {
      const z = bandZones[state.bandFocus];
      const x1 = xOf(z.lo);
      const x2 = xOf(z.hi);
      focusRect = `<rect x="${x1.toFixed(1)}" y="${padT}" width="${(x2 - x1).toFixed(1)}" height="${plotH}" fill="rgba(37,99,235,0.08)" stroke="rgba(37,99,235,0.32)" stroke-dasharray="4 4" />
        <text x="${((x1 + x2) / 2).toFixed(1)}" y="${padT + 16}" fill="#2563EB" font-size="11" font-family="JetBrains Mono, monospace" text-anchor="middle">${z.label}</text>`;
    }

    const dbTicks = [-8, -4, 0, 4, 8];
    const gridY = dbTicks
      .map((db) => {
        const y = yOf(db).toFixed(1);
        const stroke = db === 0 ? "#94A3B8" : "#E2E8F0";
        const dash = db === 0 ? "" : 'stroke-dasharray="3 4"';
        return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="${stroke}" ${dash} />
          <text x="${padL - 8}" y="${Number(y) + 4}" fill="#64748B" font-size="11" font-family="JetBrains Mono, monospace" text-anchor="end">${db > 0 ? "+" + db : db}dB</text>`;
      })
      .join("");

    const freqTicks = [
      [20, "20Hz"],
      [50, "50"],
      [100, "100"],
      [250, "250"],
      [500, "500"],
      [1000, "1k"],
      [2000, "2k"],
      [4000, "4k"],
      [8000, "8k"],
      [16000, "16k"],
    ];
    const gridX = freqTicks
      .map(([f, lbl]) => {
        const x = xOf(f).toFixed(1);
        return `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}" stroke="#E2E8F0" />
          <text x="${x}" y="${H - 12}" fill="#64748B" font-size="11" font-family="JetBrains Mono, monospace" text-anchor="middle">${lbl}</text>`;
      })
      .join("");

    const paths = models
      .map(({ product, color }) => {
        const pts = (product.measurements && product.measurements.fr_curve) || [];
        if (!pts.length) return "";
        const d = pts
          .map((pt, i) => `${i === 0 ? "M" : "L"}${xOf(pt.freq).toFixed(1)},${yOf(pt.db).toFixed(1)}`)
          .join(" ");
        return `<path d="${d}" fill="none" stroke="${color}" stroke-width="2.75" stroke-linecap="round" stroke-linejoin="round" />`;
      })
      .join("");

    box.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="AutoEq 周波数特性重ね比較グラフ">
        ${focusRect}
        ${gridY}
        ${gridX}
        ${paths}
      </svg>`;

    legend.innerHTML = models
      .map(({ product, color }) => {
        const b = (product.measurements && product.measurements.three_band_db) || { low: 0, vocal: 0, high: 0 };
        return `<span class="legend-item"><span class="legend-dot" style="background:${color};"></span><strong>${escapeHtml(product.name)}</strong> <span style="font-family:var(--font-mono);color:var(--text-muted);">(L ${fmtDb(b.low)} / V ${fmtDb(b.vocal)} / H ${fmtDb(b.high)})</span></span>`;
      })
      .join("");
  }

  function renderTable() {
    const table = document.getElementById("compare-table");
    const models = state.selectedIds
      .map((id, idx) => ({ product: state.byId.get(id), color: COLORS[idx] }))
      .filter((x) => x.product);

    if (!models.length) {
      table.innerHTML = `<tbody><tr><td>比較する機種を選択してください。</td></tr></tbody>`;
      return;
    }

    const minPrice = Math.min(...models.map((m) => m.product.price_jpy));
    const maxBattery = Math.max(...models.map((m) => (m.product.specs && m.product.specs.battery_hours) || 0));
    const minWeight = Math.min(...models.map((m) => (m.product.specs && m.product.specs.weight_g) || 9999));
    const maxDisc = Math.max(...models.map((m) => m.product.discount_rate || 0));

    const headRow = `
      <thead>
        <tr>
          <th class="row-label">比較項目</th>
          ${models
            .map(
              ({ product, color }) => `
            <th>
              <div style="display:flex;align-items:center;gap:7px;margin-bottom:4px;">
                <span class="legend-dot" style="background:${color};"></span>
                <span style="font-size:11px;color:var(--text-muted);text-transform:uppercase;">${escapeHtml(product.brand)}</span>
              </div>
              <a href="./items/${escapeHtml(product.id)}/" style="font-size:15.5px;color:var(--text-primary);" data-preserve-utm>${escapeHtml(product.name)}</a>
            </th>`
            )
            .join("")}
        </tr>
      </thead>`;

    const row = (label, fn) => `<tr><th class="row-label">${label}</th>${models.map(fn).join("")}</tr>`;

    const bodyRows = [
      row("現在価格（参考）", ({ product }) => {
        const best = product.price_jpy === minPrice ? "is-best-cell" : "";
        return `<td class="${best}" style="font-family:var(--font-mono);font-size:17px;">${yen(product.price_jpy)}${product.msrp_jpy > product.price_jpy ? `<div style="font-size:11.5px;color:var(--text-muted);text-decoration:line-through;font-weight:400;">参考定価 ${yen(product.msrp_jpy)}</div>` : ""}</td>`;
      }),
      row("参考定価比 割引率", ({ product }) => {
        const best = product.discount_rate > 0 && product.discount_rate === maxDisc ? "is-best-cell" : "";
        return `<td class="${best}" style="font-family:var(--font-mono);">${product.discount_rate > 0 ? `-${product.discount_rate.toFixed(1)}% OFF` : "定価圏"}</td>`;
      }),
      row("LOW (20–250Hz)", ({ product }) => `<td style="font-family:var(--font-mono);">${fmtDb(product.measurements.three_band_db.low)}</td>`),
      row("VOCAL (1–4kHz)", ({ product }) => `<td style="font-family:var(--font-mono);">${fmtDb(product.measurements.three_band_db.vocal)}</td>`),
      row("HIGH (6–16kHz)", ({ product }) => `<td style="font-family:var(--font-mono);">${fmtDb(product.measurements.three_band_db.high)}</td>`),
      row("音の傾向タグ", ({ product }) => `<td><div class="chip-row">${(product.sound_tags || []).map((t) => `<span class="tag-chip">${escapeHtml(SOUND_TAG_LABELS[t] || t)}</span>`).join("")}</div></td>`),
      row("ANC / ノイキャン", ({ product }) => `<td>${product.specs.anc ? "搭載 ○" : "非搭載 −"}</td>`),
      row("マルチポイント", ({ product }) => `<td>${product.specs.multipoint ? "対応 ○" : "非対応 −"}</td>`),
      row("対応コーデック", ({ product }) => `<td style="font-family:var(--font-mono);font-size:12.5px;">${escapeHtml((product.specs.codecs || []).join(", "))}</td>`),
      row("連続再生時間", ({ product }) => {
        const best = product.specs.battery_hours === maxBattery ? "is-best-cell" : "";
        const tot = product.specs.battery_total_hours ? `（ケース込 ${product.specs.battery_total_hours}h）` : "";
        return `<td class="${best}" style="font-family:var(--font-mono);">${product.specs.battery_hours}h${tot}</td>`;
      }),
      row("重量", ({ product }) => {
        const best = product.specs.weight_g === minWeight ? "is-best-cell" : "";
        return `<td class="${best}" style="font-family:var(--font-mono);">${product.specs.weight_g}g</td>`;
      }),
      row("防水・ドライバ", ({ product }) => `<td>${escapeHtml(product.specs.waterproof || "—")}<div style="font-size:12px;color:var(--text-muted);margin-top:3px;">${escapeHtml(product.specs.driver)}</div></td>`),
      row("特徴まとめ", ({ product }) => `<td style="font-size:13px;color:var(--text-secondary);">${escapeHtml(product.summary)}</td>`),
      row("購入前の注意点", ({ product }) => `<td style="font-size:12.5px;color:#fecdd3;">${escapeHtml(product.caveat || "—")}</td>`),
      row("詳細・ショップ (PR)", ({ product }) => {
        const aff = product.links && product.links.rakuten_affiliate;
        const search = product.links && product.links.rakuten_search_url;
        const buyBtn = aff
          ? `<a href="${escapeHtml(aff)}" target="_blank" rel="nofollow sponsored noopener" class="btn btn-rakuten btn-sm" data-track-outbound data-product-id="${escapeHtml(product.id)}" data-merchant="rakuten_affiliate"><span class="pr-tag" style="font-size:9px;padding:1px 4px;">PR</span> 楽天で見る</a>`
          : `<a href="${escapeHtml(search)}" target="_blank" rel="noopener noreferrer" class="btn btn-sm" data-track-outbound data-product-id="${escapeHtml(product.id)}" data-merchant="rakuten_search">楽天で相場を見る</a>`;
        return `<td><div style="display:flex;flex-direction:column;gap:7px;">${buyBtn}<a href="./items/${escapeHtml(product.id)}/" class="btn btn-sm" data-preserve-utm>個別ページ詳細 →</a></div></td>`;
      }),
    ].join("");

    table.innerHTML = `${headRow}<tbody>${bodyRows}</tbody>`;
    if (window.SoundCheckHub) window.SoundCheckHub.appendUtmToInternalLinks();
  }

  async function init() {
    try {
      const [products, meta] = await Promise.all([
        fetch("./data/products.json").then((r) => r.json()),
        fetch("./data/meta.json").then((r) => r.json()),
      ]);
      state.products = products;
      state.byId = new Map(products.map((p) => [p.id, p]));

      const upd = document.getElementById("meta-updated");
      if (upd && meta.updated_date) upd.textContent = `更新: ${meta.updated_date}`;

      const params = new URLSearchParams(window.location.search);
      const fromQuery = (params.get("ids") || "")
        .split(",")
        .map((s) => s.trim())
        .filter((id) => state.byId.has(id));
      const fromStorage = (window.SoundCheckHub ? window.SoundCheckHub.getCompareList() : []).filter((id) =>
        state.byId.has(id)
      );

      if (fromQuery.length) {
        state.selectedIds = [
          fromQuery[0] || DEFAULT_IDS[0],
          fromQuery[1] || (DEFAULT_IDS.find((x) => x !== fromQuery[0]) || products[0].id),
          fromQuery[2] || "",
        ];
      } else if (fromStorage.length) {
        state.selectedIds = [
          fromStorage[0] || DEFAULT_IDS[0],
          fromStorage[1] || (DEFAULT_IDS.find((x) => x !== fromStorage[0]) || products[0].id),
          fromStorage[2] || "",
        ];
      }

      document.querySelectorAll("#band-focus-controls .pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.bandFocus = btn.dataset.focus;
          document.querySelectorAll("#band-focus-controls .pill").forEach((b) => b.classList.toggle("is-active", b === btn));
          renderChart();
        });
      });

      document.getElementById("btn-copy-url").addEventListener("click", async (e) => {
        try {
          await navigator.clipboard.writeText(window.location.href);
          e.target.textContent = "✓ URLをコピーしました";
          setTimeout(() => (e.target.textContent = "比較URLをコピー"), 1800);
        } catch {
          e.target.textContent = "コピー失敗（URLバーから取得）";
        }
      });

      renderSelectors();
      renderChart();
      renderTable();
    } catch (err) {
      console.error("Failed to initialize compare page:", err);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
