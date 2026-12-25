/**
 * SOUND CHECK — Analytics (GA4), Outbound Affiliate Tracking & Soft UI Sound
 *
 * 本番公開時に下の GA4_MEASUREMENT_ID を実際の測定ID（例: "G-ABC1234567"）へ置換してください。
 * プレースホルダー（"G-XXXXXXXXXX"）のままでもエラーにならず、コンソールログで動作確認できます。
 */
(function () {
  const GA4_MEASUREMENT_ID = "G-G2R28Z2G92";
  const SOUND_KEY = "soundcheck_ui_sound";
  const isConfigured = /^G-[A-Z0-9]+$/i.test(GA4_MEASUREMENT_ID) && GA4_MEASUREMENT_ID !== "G-XXXXXXXXXX";

  window.dataLayer = window.dataLayer || [];
  function gtag() {
    window.dataLayer.push(arguments);
  }
  window.gtag = window.gtag || gtag;

  if (isConfigured) {
    const s = document.createElement("script");
    s.async = true;
    s.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(GA4_MEASUREMENT_ID)}`;
    document.head.appendChild(s);
    gtag("js", new Date());
    gtag("config", GA4_MEASUREMENT_ID, { anonymize_ip: true });
  }

  // --- Soft Web Audio API Micro-Click (Default OFF) ---
  let audioCtx = null;

  function isSoundEnabled() {
    try {
      return localStorage.getItem(SOUND_KEY) === "on";
    } catch {
      return false;
    }
  }

  function setSoundEnabled(enabled) {
    try {
      localStorage.setItem(SOUND_KEY, enabled ? "on" : "off");
    } catch {
      /* ignore */
    }
    syncSoundToggleButtons();
  }

  function playUiClick(freq = 540) {
    if (!isSoundEnabled()) return;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!audioCtx) audioCtx = new Ctx();
      if (audioCtx.state === "suspended") audioCtx.resume();
      const now = audioCtx.currentTime;
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now);
      osc.frequency.exponentialRampToValueAtTime(freq * 1.18, now + 0.04);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(0.022, now + 0.008);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.048);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now);
      osc.stop(now + 0.052);
    } catch {
      /* ignore audio context errors */
    }
  }

  function syncSoundToggleButtons() {
    const on = isSoundEnabled();
    document.querySelectorAll("[data-sound-toggle]").forEach((btn) => {
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.classList.toggle("is-active", on);
      btn.innerHTML = on ? "Sound: ON" : "Sound: OFF";
    });
  }

  // --- Toast Notification ---
  let toastTimer = null;
  function showToast(message) {
    let el = document.getElementById("sc-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "sc-toast";
      el.className = "sc-toast";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("is-visible"), 2600);
  }

  // --- GA4 Event Tracking ---
  function trackEvent(eventName, params) {
    const payload = Object.assign({ event: eventName }, params || {});
    window.dataLayer.push(payload);
    if (isConfigured && typeof window.gtag === "function") {
      window.gtag("event", eventName, params || {});
    }
    if (!isConfigured) {
      console.info("[SOUND CHECK Analytics]", eventName, params || {});
    }
  }

  function trackAffiliateClick(productName, store, extra) {
    const params = Object.assign(
      {
        product_name: productName || "",
        store: store || "external",
      },
      extra || {}
    );
    trackEvent("affiliate_click", params);
    showToast(`${store} の販売ページを新しいタブで開いています...`);
  }

  function initControls() {
    syncSoundToggleButtons();
    document.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-sound-toggle]");
      if (!btn) return;
      const next = !isSoundEnabled();
      setSoundEnabled(next);
      if (next) playUiClick(620);
      showToast(next ? "UIサウンドをONにしました" : "UIサウンドをOFFにしました");
    });
  }

  window.SoundCheckAnalytics = {
    GA4_MEASUREMENT_ID,
    isConfigured,
    trackEvent,
    trackAffiliateClick,
    playUiClick,
    isSoundEnabled,
    setSoundEnabled,
    showToast,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initControls);
  } else {
    initControls();
  }
})();
