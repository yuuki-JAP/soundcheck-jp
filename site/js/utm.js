/**
 * SOUND CHECK HUB — UTM Attribution & Outbound Click Logger
 * Captures utm_source / utm_medium / utm_campaign / utm_content from SNS entry links
 * and preserves attribution across internal navigation in sessionStorage.
 */
(function () {
  const UTM_KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_content"];
  const STORAGE_KEY = "soundcheck_hub_utm";
  const BOOKMARK_KEY = "soundcheck_hub_bookmarks";
  const COMPARE_KEY = "soundcheck_hub_compare";

  function readStoredUtm() {
    try {
      return JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "{}");
    } catch {
      return {};
    }
  }

  function captureUtm() {
    const params = new URLSearchParams(window.location.search);
    const current = readStoredUtm();
    let changed = false;
    UTM_KEYS.forEach((k) => {
      const val = params.get(k);
      if (val) {
        current[k] = val;
        changed = true;
      }
    });
    if (changed) {
      current.landing_path = current.landing_path || window.location.pathname;
      try {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(current));
      } catch {
        /* ignore storage quota */
      }
    }
    return current;
  }

  function appendUtmToInternalLinks(utm) {
    const entries = UTM_KEYS.filter((k) => utm[k]).map((k) => [k, utm[k]]);
    if (!entries.length) return;
    document.querySelectorAll("a[data-preserve-utm]").forEach((a) => {
      try {
        const url = new URL(a.getAttribute("href"), window.location.href);
        if (url.origin !== window.location.origin) return;
        entries.forEach(([k, v]) => {
          if (!url.searchParams.has(k)) url.searchParams.set(k, v);
        });
        a.setAttribute("href", url.pathname + url.search + url.hash);
      } catch {
        /* ignore invalid href */
      }
    });
  }

  function trackOutboundClick(el) {
    const utm = readStoredUtm();
    const productId = el.dataset.productId || "";
    const productName = el.dataset.productName || productId;
    const merchant = el.dataset.merchant || "external";
    const href = el.getAttribute("href") || "";
    const payload = {
      product_id: productId,
      product_name: productName,
      merchant: merchant,
      href: href,
      utm_source: utm.utm_source || "direct",
      utm_medium: utm.utm_medium || "none",
      utm_campaign: utm.utm_campaign || "none",
      ts: new Date().toISOString(),
    };
    if (window.SoundCheckAnalytics && typeof window.SoundCheckAnalytics.trackAffiliateClick === "function") {
      window.SoundCheckAnalytics.trackAffiliateClick(productName, merchant, payload);
    } else {
      window.dataLayer = window.dataLayer || [];
      window.dataLayer.push(Object.assign({ event: "affiliate_click" }, payload));
    }
  }

  function getBookmarks() {
    try {
      return JSON.parse(localStorage.getItem(BOOKMARK_KEY) || "[]");
    } catch {
      return [];
    }
  }

  function toggleBookmark(id) {
    const list = new Set(getBookmarks());
    if (list.has(id)) list.delete(id);
    else list.add(id);
    const arr = Array.from(list);
    try {
      localStorage.setItem(BOOKMARK_KEY, JSON.stringify(arr));
    } catch {
      /* ignore */
    }
    return arr;
  }

  function getCompareList() {
    try {
      return JSON.parse(localStorage.getItem(COMPARE_KEY) || "[]");
    } catch {
      return [];
    }
  }

  function setCompareList(ids) {
    const trimmed = Array.from(new Set(ids)).slice(0, 3);
    try {
      localStorage.setItem(COMPARE_KEY, JSON.stringify(trimmed));
    } catch {
      /* ignore */
    }
    return trimmed;
  }

  const activeUtm = captureUtm();
  document.addEventListener("DOMContentLoaded", () => {
    appendUtmToInternalLinks(activeUtm);
    document.addEventListener("click", (ev) => {
      const target = ev.target.closest("a[data-track-outbound]");
      if (target) trackOutboundClick(target);
    });
  });

  window.SoundCheckHub = {
    getUtm: () => readStoredUtm(),
    appendUtmToInternalLinks: () => appendUtmToInternalLinks(readStoredUtm()),
    getBookmarks,
    toggleBookmark,
    getCompareList,
    setCompareList,
  };
})();
