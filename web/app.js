(() => {
  const FAVORITES_KEY = "piyasa_takip_favorites_v1";
  const SUMMARY_SYMBOLS = ["XU100", "XU030", "GAU/TRY", "USD/TRY", "EUR/TRY", "BTC"];
  const FOREIGN_SUMMARY_SYMBOLS = ["SPX", "NDX", "DAX", "FTSE", "N225", "HSI"];
  const DONUT_COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ef4444", "#06b6d4", "#ec4899", "#84cc16"];

  const CAT_LABELS = {
    all: "Tümü", bist30: "BIST 30", bist100: "BIST 100", coin: "Coin",
    altin: "Altın & Maden", doviz: "Döviz", abd: "ABD", endeks: "Endeks",
    yabanci: "Yabancı Borsa", yb_endeks: "Endeksler", yb_abd: "ABD", yb_avrupa: "Avrupa", yb_asya: "Asya",
    fav: "Favoriler",
  };

  const state = {
    view: "markets",
    tabs: [],
    allAssets: [],
    category: "all", query: "", sortBy: "default", sortDir: "asc",
    fCat: "yabanci", fQuery: "",
    aCategory: "all", aQuery: "", aSignal: "all", aSortBy: "score", aSortDir: "desc",
    coinAction: "all",
    coinTf: "1h",
    newsCat: "all",
    lastPrices: new Map(),
    dataVersion: 0, analysisVersion: 0, alarmVersion: 0, crosscheckVersion: 0, coinScanVersion: 0, alertSeq: 0,
    soundEnabled: true,
    autoEnabled: true, nextFullInSec: null, fullIntervalSec: 60,
    favorites: loadFavorites(),
    livePollTimer: null, countdownTimer: null,
  };

  const el = {
    navTabs: document.querySelectorAll(".nav-tab, .mnav-btn"),
    navAlarmBadge: document.getElementById("navAlarmBadge"),
    verifyDot: document.getElementById("verifyDot"),
    verifyBtnText: document.getElementById("verifyBtnText"),
    openVerifyBtn: document.getElementById("openVerifyBtn"),
    openMobileBtn: document.getElementById("openMobileBtn"),
    verifyModal: document.getElementById("verifyModal"),
    mobileModal: document.getElementById("mobileModal"),
    runVerifyNowBtn: document.getElementById("runVerifyNowBtn"),
    verifyMetaText: document.getElementById("verifyMetaText"),
    verifyKpis: document.getElementById("verifyKpis"),
    verifyTbody: document.getElementById("verifyTbody"),
    mobileUrlsBox: document.getElementById("mobileUrlsBox"),
    summaryStrip: document.getElementById("summaryStrip"),
    tickerTrack: document.getElementById("tickerTrack"),
    moversBar: document.getElementById("moversBar"),
    btcRegimeBadge: document.getElementById("btcRegimeBadge"),
    filterBar: document.getElementById("filterBar"),
    scopeBadge: document.getElementById("scopeBadge"),
    searchInput: document.getElementById("searchInput"),
    clearSearchBtn: document.getElementById("clearSearchBtn"),
    resultCountText: document.getElementById("resultCountText"),
    marketTbody: document.getElementById("marketTbody"),
    foreignSummaryStrip: document.getElementById("foreignSummaryStrip"),
    foreignRegionBar: document.getElementById("foreignRegionBar"),
    foreignScopeBadge: document.getElementById("foreignScopeBadge"),
    foreignSearchInput: document.getElementById("foreignSearchInput"),
    foreignClearBtn: document.getElementById("foreignClearBtn"),
    foreignCountText: document.getElementById("foreignCountText"),
    foreignTbody: document.getElementById("foreignTbody"),
    analysisMetaText: document.getElementById("analysisMetaText"),
    analysisStats: document.getElementById("analysisStats"),
    backtestStrip: document.getElementById("backtestStrip"),
    analysisFilterBar: document.getElementById("analysisFilterBar"),
    analysisScopeBadge: document.getElementById("analysisScopeBadge"),
    analysisSearchInput: document.getElementById("analysisSearchInput"),
    analysisClearBtn: document.getElementById("analysisClearBtn"),
    signalChips: document.getElementById("signalChips"),
    analysisTbody: document.getElementById("analysisTbody"),
    coinScanMeta: document.getElementById("coinScanMeta"),
    coinActionChips: document.getElementById("coinActionChips"),
    coinTfChips: document.getElementById("coinTfChips"),
    coinSignalGrid: document.getElementById("coinSignalGrid"),
    pfKpis: document.getElementById("portfolioKpis"),
    pfForm: document.getElementById("portfolioForm"),
    pfSymbolSelect: document.getElementById("pfSymbolSelect"),
    pfQtyInput: document.getElementById("pfQtyInput"),
    pfCostInput: document.getElementById("pfCostInput"),
    pfNoteInput: document.getElementById("pfNoteInput"),
    pfDonut: document.getElementById("portfolioDonut"),
    pfLegend: document.getElementById("portfolioLegend"),
    pfTbody: document.getElementById("portfolioTbody"),
    alForm: document.getElementById("alarmForm"),
    alSymbolSelect: document.getElementById("alSymbolSelect"),
    alCondSelect: document.getElementById("alCondSelect"),
    alTargetInput: document.getElementById("alTargetInput"),
    alNoteInput: document.getElementById("alNoteInput"),
    alarmsTbody: document.getElementById("alarmsTbody"),
    setForm: document.getElementById("settingsForm"),
    setWinToast: document.getElementById("setWinToast"),
    setSound: document.getElementById("setSound"),
    setTgEnabled: document.getElementById("setTgEnabled"),
    setTgToken: document.getElementById("setTgToken"),
    setTgChatId: document.getElementById("setTgChatId"),
    tgTestBtn: document.getElementById("tgTestBtn"),
    securityPwForm: document.getElementById("securityPwForm"),
    secCurPw: document.getElementById("secCurPw"),
    secNewPw: document.getElementById("secNewPw"),
    logoutBtn: document.getElementById("logoutBtn"),
    revokeAllBtn: document.getElementById("revokeAllBtn"),
    totpStatusBadge: document.getElementById("totpStatusBadge"),
    totpPrepareBtn: document.getElementById("totpPrepareBtn"),
    totpDisableBtn: document.getElementById("totpDisableBtn"),
    totpSetupBox: document.getElementById("totpSetupBox"),
    totpSecretText: document.getElementById("totpSecretText"),
    totpCopyBtn: document.getElementById("totpCopyBtn"),
    totpVerifyInput: document.getElementById("totpVerifyInput"),
    totpEnableBtn: document.getElementById("totpEnableBtn"),
    auditTbody: document.getElementById("auditTbody"),
    backtestForm: document.getElementById("backtestForm"),
    btSymbolSelect: document.getElementById("btSymbolSelect"),
    btStrategySelect: document.getElementById("btStrategySelect"),
    btRangeSelect: document.getElementById("btRangeSelect"),
    btCapitalInput: document.getElementById("btCapitalInput"),
    btKpis: document.getElementById("btKpis"),
    btChartWrap: document.getElementById("btChartWrap"),
    newsCatChips: document.getElementById("newsCatChips"),
    newsList: document.getElementById("newsList"),
    calendarList: document.getElementById("calendarList"),
    lastUpdateText: document.getElementById("lastUpdateText"),
    clockBadge: document.getElementById("clockBadge"),
    liveClockTime: document.getElementById("liveClockTime"),
    liveClockDate: document.getElementById("liveClockDate"),
    statusDot: document.getElementById("statusDot"),
    autoIntervalSelect: document.getElementById("autoIntervalSelect"),
    countdownText: document.getElementById("countdownText"),
    toast: document.getElementById("toast"),
  };

  function loadFavorites() {
    try { return new Set(JSON.parse(localStorage.getItem(FAVORITES_KEY) || "[]")); } catch { return new Set(); }
  }
  function saveFavorites() {
    try { localStorage.setItem(FAVORITES_KEY, JSON.stringify([...state.favorites])); } catch {}
  }

  function showToast(msg) {
    el.toast.textContent = msg;
    el.toast.classList.remove("hidden");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.toast.classList.add("hidden"), 3400);
  }

  function playAlertChime() {
    if (!state.soundEnabled) return;
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator(), gain = ctx.createGain();
      osc.type = "sine"; osc.frequency.setValueAtTime(880, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(1174, ctx.currentTime + 0.14);
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
      osc.connect(gain); gain.connect(ctx.destination);
      osc.start(); osc.stop(ctx.currentTime + 0.35);
    } catch {}
  }

  function esc(s) {
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function fmtNum(val, curr = "TRY") {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const n = Number(val);
    let maxF = 2;
    if (Math.abs(n) > 0 && Math.abs(n) < 0.001) maxF = 8;
    else if (Math.abs(n) > 0 && Math.abs(n) < 0.1) maxF = 5;
    else if (Math.abs(n) > 0 && Math.abs(n) < 5 && curr === "TRY") maxF = 4;
    else if (Math.abs(n) > 0 && Math.abs(n) < 10 && curr === "USD") maxF = 4;
    return n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: maxF });
  }

  function currSym(curr) {
    if (curr === "TRY") return "₺";
    if (curr === "USD") return "$";
    if (curr === "EUR") return "€";
    if (curr === "GBP") return "£";
    if (curr === "PTS") return "";
    return curr ? ` ${curr}` : "";
  }

  function fmtPrice(val, curr) {
    if (val === null || val === undefined) return "—";
    const s = fmtNum(val, curr);
    if (curr === "USD") return `$${s}`;
    if (curr === "EUR") return `€${s}`;
    if (curr === "GBP") return `£${s}`;
    if (curr === "TRY") return `${s} ₺`;
    return `${s}${currSym(curr)}`;
  }

  function fmtPct(pct) {
    if (pct === null || pct === undefined) return "—";
    const n = Number(pct);
    return `${n > 0 ? "+" : ""}%${n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }
  function chgCls(pct) { return pct > 0.0001 ? "up" : pct < -0.0001 ? "down" : "flat"; }
  function fmtTime(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? iso : d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }
  function fmtCountdown(sec) {
    if (sec === null || sec === undefined) return "—";
    const s = Math.max(0, Math.floor(sec));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }
  function normTr(text) {
    const map = { "İ": "i", "I": "i", "ı": "i", "Ş": "s", "ş": "s", "Ğ": "g", "ğ": "g", "Ü": "u", "ü": "u", "Ö": "o", "ö": "o", "Ç": "c", "ç": "c" };
    return String(text || "").replace(/[İIıŞşĞğÜüÖöÇç]/g, (c) => map[c] || c).toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "").trim();
  }

  function sparkSvg(vals, pct) {
    if (!Array.isArray(vals) || vals.length < 2) return `<span style="color:var(--text-dim)">—</span>`;
    const w = 86, h = 22, p = 2, mn = Math.min(...vals), mx = Math.max(...vals), sp = mx - mn || 1;
    const pts = vals.map((v, i) => `${(p + (i / (vals.length - 1)) * (w - p * 2)).toFixed(1)},${(h - p - ((v - mn) / sp) * (h - p * 2)).toFixed(1)}`).join(" ");
    const col = pct > 0.001 ? "#10b981" : pct < -0.001 ? "#ef4444" : "#64748b";
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><polyline fill="none" stroke="${col}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/></svg>`;
  }

  function populateAssetSelects() {
    const opts = state.allAssets.map((a) => `<option value="${esc(a.symbol)}">${esc(a.symbol)} — ${esc(a.name)}</option>`).join("");
    if (el.pfSymbolSelect && el.pfSymbolSelect.innerHTML !== opts) el.pfSymbolSelect.innerHTML = opts;
    if (el.alSymbolSelect && el.alSymbolSelect.innerHTML !== opts) el.alSymbolSelect.innerHTML = opts;
    if (el.btSymbolSelect && el.btSymbolSelect.innerHTML !== opts) { el.btSymbolSelect.innerHTML = opts; el.btSymbolSelect.value = "BTC"; }
  }

  function switchView(v, symForStudio = null) {
    state.view = v;
    el.navTabs.forEach((b) => b.classList.toggle("active", b.dataset.view === v));
    ["markets", "foreign", "analysis", "studio", "portfolio", "alarms", "news"].forEach((name) => {
      document.getElementById(`view-${name}`).classList.toggle("hidden", name !== v);
    });
    if (v === "foreign") fetchForeign();
    else if (v === "analysis") { fetchAnalysis(); fetchCoinSignals(); }
    else if (v === "studio") symForStudio ? window.ChartStudio.openSymbol(symForStudio, state.allAssets) : window.ChartStudio.init(state.allAssets);
    else if (v === "portfolio") fetchPortfolio();
    else if (v === "alarms") { fetchAlarms(); fetchSecurityInfo(); }
    else if (v === "news") fetchNews();
  }

  function applyAutoUi(auto, busy = false) {
    if (!auto) return;
    state.autoEnabled = Boolean(auto.enabled);
    state.fullIntervalSec = Number(auto.full_interval_sec) || 60;
    state.nextFullInSec = auto.next_full_in_sec;
    if (el.autoIntervalSelect) {
      const tv = state.autoEnabled ? String(state.fullIntervalSec) : "0";
      if ([...el.autoIntervalSelect.options].some((o) => o.value === tv)) el.autoIntervalSelect.value = tv;
    }
    if (el.countdownText) {
      el.countdownText.textContent = state.autoEnabled ? (busy ? "…" : fmtCountdown(state.nextFullInSec)) : "—";
    }
    if (el.statusDot) {
      el.statusDot.classList.toggle("busy", busy);
      el.statusDot.classList.toggle("paused", !state.autoEnabled && !busy);
    }
  }

  function applyVerifyBadge(cc) {
    if (!el.verifyDot || !el.verifyBtnText) return;
    if (!cc || !cc.total) {
      el.verifyDot.className = "v-dot";
      el.verifyBtnText.textContent = "Doğrulama";
      return;
    }
    if (cc.divergent > 0) {
      el.verifyDot.className = "v-dot err";
      el.verifyBtnText.textContent = `Sapma (${cc.divergent})`;
    } else if (cc.warning > 0) {
      el.verifyDot.className = "v-dot warn";
      el.verifyBtnText.textContent = `${cc.verified}/${cc.total} OK`;
    } else {
      el.verifyDot.className = "v-dot ok";
      el.verifyBtnText.textContent = `${cc.verified}/${cc.total} Doğrulandı`;
    }
  }

  async function fetchMeta() {
    const res = await fetch("/api/meta");
    if (!res.ok) return;
    const d = await res.json();
    state.tabs = d.tabs || [];
    state.dataVersion = d.data_version || state.dataVersion;
    state.analysisVersion = d.analysis_version || state.analysisVersion;
    state.alarmVersion = d.alarm_version || state.alarmVersion;
    state.crosscheckVersion = d.crosscheck_version || state.crosscheckVersion;
    if (el.lastUpdateText) el.lastUpdateText.textContent = fmtTime(d.last_updated);
    if (el.clockBadge && d.last_updated) {
      el.clockBadge.title = `Canlı akış aktif · Son veri güncelleme: ${fmtTime(d.last_updated)}`;
    }
    const ac = d.active_alarm_count || 0;
    el.navAlarmBadge.textContent = ac;
    el.navAlarmBadge.classList.toggle("hidden", ac === 0);
    applyVerifyBadge(d.crosscheck_summary);
    applyAutoUi(d.auto, Boolean(d.refreshing || d.crypto_running || d.analysis_running));
    renderFilterBars();
    updateScopes();
  }

  async function fetchSummaryStrip() {
    const res = await fetch("/api/assets?category=all&q=");
    if (!res.ok) return;
    const d = await res.json();
    state.allAssets = d.items || [];
    populateAssetSelects();
    const map = new Map(state.allAssets.map((x) => [x.symbol, x]));
    el.summaryStrip.innerHTML = SUMMARY_SYMBOLS.map((s) => map.get(s)).filter(Boolean).map((c) => {
      const dir = c.change_pct > 0.0001 ? "is-up" : c.change_pct < -0.0001 ? "is-down" : "";
      return `
      <button type="button" class="summary-card ${dir}" data-symbol="${esc(c.symbol)}">
        <div class="sum-top"><span class="sum-label">${esc(c.name)}</span><span class="sum-chg ${chgCls(c.change_pct)}">${fmtPct(c.change_pct)}</span></div>
        <div class="sum-price">${fmtPrice(c.price, c.currency)}</div>
      </button>`;
    }).join("");
    el.summaryStrip.querySelectorAll(".summary-card").forEach((b) => b.addEventListener("click", () => switchView("studio", b.dataset.symbol)));

    // Canlı kayan TradingView şeridi (2 kopya = kesintisiz sonsuz döngü)
    if (el.tickerTrack) {
      const tapeSyms = ["XU100", "XU030", "USD/TRY", "EUR/TRY", "GAU/TRY", "BTC", "ETH", "SOL", "SPX", "NDX", "DAX", "N225", "NVDA", "AAPL"];
      const tapeItems = tapeSyms.map((s) => map.get(s)).filter(Boolean);
      const htmlOne = tapeItems.map((c) => {
        const up = c.change_pct >= 0;
        return `<button type="button" class="tape-item" data-tape="${esc(c.symbol)}"><span class="tape-sym">${esc(c.symbol)}</span><span class="tape-price">${fmtPrice(c.price, c.currency)}</span><span class="tape-chg ${up ? "up" : "down"}">${fmtPct(c.change_pct)}</span></button>`;
      }).join("");
      el.tickerTrack.innerHTML = htmlOne + htmlOne;
      el.tickerTrack.querySelectorAll(".tape-item").forEach((b) => b.addEventListener("click", () => switchView("studio", b.dataset.tape)));
    }

    el.foreignSummaryStrip.innerHTML = FOREIGN_SUMMARY_SYMBOLS.map((s) => map.get(s)).filter(Boolean).map((c) => {
      const dir = c.change_pct > 0.0001 ? "is-up" : c.change_pct < -0.0001 ? "is-down" : "";
      return `
      <button type="button" class="summary-card ${dir}" data-symbol="${esc(c.symbol)}">
        <div class="sum-top"><span class="sum-label">${esc(c.name)}</span><span class="sum-chg ${chgCls(c.change_pct)}">${fmtPct(c.change_pct)}</span></div>
        <div class="sum-price">${fmtPrice(c.price, c.currency)}</div>
      </button>`;
    }).join("");
    el.foreignSummaryStrip.querySelectorAll(".summary-card").forEach((b) => b.addEventListener("click", () => switchView("studio", b.dataset.symbol)));

    // Günün En Çok Yükselen / Düşen şeridi
    if (el.moversBar) {
      const valid = state.allAssets.filter((x) => x.change_pct !== null && !Number.isNaN(Number(x.change_pct)));
      const gainers = [...valid].sort((a, b) => b.change_pct - a.change_pct).slice(0, 3);
      const losers = [...valid].sort((a, b) => a.change_pct - b.change_pct).slice(0, 3);
      const pill = (x, isUp) => `<button type="button" class="mover-pill" data-mv="${esc(x.symbol)}"><b>${esc(x.symbol)}</b><span class="${isUp ? "up-t" : "dn-t"}">${fmtPct(x.change_pct)}</span></button>`;
      el.moversBar.innerHTML = `
        <div class="movers-group"><span class="movers-label">▲ Yükselen</span>${gainers.map((x) => pill(x, true)).join("")}</div>
        <div class="movers-group"><span class="movers-label">▼ Düşen</span>${losers.map((x) => pill(x, false)).join("")}</div>`;
      el.moversBar.querySelectorAll(".mover-pill").forEach((b) => b.addEventListener("click", () => switchView("studio", b.dataset.mv)));
    }
  }

  function renderFilterBars() {
    const mTabs = [...state.tabs, { id: "fav", label: "★ Favoriler", count: state.favorites.size, placeholder: "Favorilerde ara…" }];
    el.filterBar.innerHTML = mTabs.map((t) => `<button type="button" class="filter-btn ${t.id === state.category ? "active" : ""}" data-cat="${esc(t.id)}"><span>${esc(t.label)}</span><span class="count-badge">${t.count ?? 0}</span></button>`).join("");
    el.filterBar.querySelectorAll(".filter-btn").forEach((b) => b.addEventListener("click", () => { state.category = b.dataset.cat; renderFilterBars(); updateScopes(); fetchAssets(); }));

    el.analysisFilterBar.innerHTML = state.tabs.map((t) => `<button type="button" class="filter-btn ${t.id === state.aCategory ? "active" : ""}" data-cat="${esc(t.id)}"><span>${esc(t.label)}</span><span class="count-badge">${t.count ?? 0}</span></button>`).join("");
    el.analysisFilterBar.querySelectorAll(".filter-btn").forEach((b) => b.addEventListener("click", () => { state.aCategory = b.dataset.cat; renderFilterBars(); updateScopes(); fetchAnalysis(); }));
  }

  function updateScopes() {
    const ml = CAT_LABELS[state.category] || state.category;
    el.scopeBadge.textContent = ml;
    el.searchInput.placeholder = state.tabs.find((t) => t.id === state.category)?.placeholder || `${ml} içinde ara…`;
    el.clearSearchBtn.classList.toggle("hidden", !state.query);
    const al = CAT_LABELS[state.aCategory] || state.aCategory;
    el.analysisScopeBadge.textContent = al;
    el.analysisSearchInput.placeholder = `${al} içinde ara…`;
    el.analysisClearBtn.classList.toggle("hidden", !state.aQuery);
    el.foreignScopeBadge.textContent = CAT_LABELS[state.fCat] || "Yabancı";
    el.foreignClearBtn.classList.toggle("hidden", !state.fQuery);
  }

  function renderAssetRows(tbody, items, emptyText) {
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="8" class="table-message"><div class="empty-state"><div class="empty-title">${esc(emptyText)}</div><div class="empty-desc">Arama yalnızca seçili kategori içinde yapılır.</div></div></td></tr>`;
      return;
    }
    tbody.innerHTML = items.map((it) => {
      const isFav = state.favorites.has(it.symbol);
      const prev = state.lastPrices.get(it.symbol);
      let flash = "";
      if (prev !== undefined && it.price !== null) flash = it.price > prev + 1e-9 ? "flash-up" : it.price < prev - 1e-9 ? "flash-down" : "";
      if (it.price !== null) state.lastPrices.set(it.symbol, it.price);
      const tryCell = it.currency === "TRY" ? `${fmtNum(it.price, "TRY")} ₺` : it.price_try != null ? `${fmtNum(it.price_try, "TRY")} ₺` : "—";
      const rng = it.day_low != null && it.day_high != null ? `${fmtNum(it.day_low, it.currency)} – ${fmtNum(it.day_high, it.currency)}` : "—";
      const regionTag = (it.categories || []).includes("yb_avrupa") ? "Avrupa" : (it.categories || []).includes("yb_asya") ? "Asya" : (it.categories || []).includes("yb_abd") ? "ABD" : (CAT_LABELS[it.primary_category] || it.primary_category);
      return `
        <tr data-symbol="${esc(it.symbol)}" class="${flash}">
          <td class="col-fav"><button type="button" class="fav-btn ${isFav ? "active" : ""}" data-fav="${esc(it.symbol)}">${isFav ? "★" : "☆"}</button></td>
          <td><div class="asset-cell"><div class="asset-top"><span class="asset-symbol">${esc(it.symbol)}</span><span class="cat-dot">${esc(regionTag)}</span></div><span class="asset-name">${esc(it.name)}</span></div></td>
          <td class="num"><span class="price-main">${fmtNum(it.price, it.currency)}</span><span class="price-curr">${esc(currSym(it.currency))}</span></td>
          <td class="num hide-sm" style="color:var(--text-muted)">${tryCell}</td>
          <td class="num"><span class="change-pill ${chgCls(it.change_pct)}">${fmtPct(it.change_pct)}</span></td>
          <td class="num range-cell hide-md">${rng}</td>
          <td class="col-spark hide-md">${sparkSvg(it.sparkline, it.change_pct)}</td>
          <td class="col-action"><button type="button" class="mini-chart-btn">Grafik →</button></td>
        </tr>`;
    }).join("");
    tbody.querySelectorAll("tr[data-symbol]").forEach((tr) => tr.addEventListener("click", (e) => { if (!e.target.closest(".fav-btn")) switchView("studio", tr.dataset.symbol); }));
    tbody.querySelectorAll(".fav-btn").forEach((b) => b.addEventListener("click", (e) => { e.stopPropagation(); const s = b.dataset.fav; state.favorites.has(s) ? state.favorites.delete(s) : state.favorites.add(s); saveFavorites(); renderFilterBars(); if (state.view === "foreign") fetchForeign(); else fetchAssets(); }));
  }

  async function fetchAssets() {
    const reqCat = state.category === "fav" ? "all" : state.category;
    const p = new URLSearchParams({ category: reqCat, q: state.category === "fav" ? "" : state.query, sort: state.sortBy, dir: state.sortDir });
    const res = await fetch(`/api/assets?${p}`);
    if (!res.ok) return;
    let items = (await res.json()).items || [];
    if (state.category === "fav") {
      items = items.filter((it) => state.favorites.has(it.symbol));
      const qn = normTr(state.query);
      if (qn) items = items.filter((it) => qn.split(/\s+/).every((t) => normTr(`${it.symbol} ${it.name}`).includes(t)));
    }
    const label = CAT_LABELS[state.category] || state.category;
    el.resultCountText.textContent = state.query.trim() ? `${label} · ${items.length} sonuç` : `${items.length} varlık`;
    document.querySelectorAll(".data-table th.sortable").forEach((th) => {
      const ind = th.querySelector(".sort-ind");
      if (ind) ind.textContent = th.dataset.sort === state.sortBy ? (state.sortDir === "asc" ? "▲" : "▼") : "";
    });
    renderAssetRows(el.marketTbody, items, state.query.trim() ? `"${label}" içinde "${state.query.trim()}" bulunamadı` : "Kayıt yok");
  }

  async function fetchForeign() {
    const p = new URLSearchParams({ category: state.fCat, q: state.fQuery, sort: "default", dir: "asc" });
    const res = await fetch(`/api/assets?${p}`);
    if (!res.ok) return;
    const items = (await res.json()).items || [];
    el.foreignCountText.textContent = `${items.length} yabancı varlık`;
    renderAssetRows(el.foreignTbody, items, state.fQuery.trim() ? `Bu bölgede "${state.fQuery.trim()}" bulunamadı` : "Kayıt yok");
  }

  async function fetchCoinSignals() {
    if (!el.coinSignalGrid) return;
    const res = await fetch(`/api/coin-signals?tf=${encodeURIComponent(state.coinTf)}&action=${encodeURIComponent(state.coinAction)}`);
    if (!res.ok) return;
    const d = await res.json();
    const s = d.summary || {};
    const tfLabel = state.coinTf === "1d" ? "Orta Vade (5–10 Gün)" : "Kısa Vade (Saatlik)";
    if (el.coinScanMeta) {
      const timeTxt = s.scan_at ? `Son tarama: ${fmtTime(s.scan_at)}` : (d.running ? "Taranıyor…" : "İlk tarama bekleniyor");
      el.coinScanMeta.textContent = `${tfLabel} · ${timeTxt} · ${s.total ?? 0} coin · ALINIR: ${s.buy ?? 0} · SATILIR: ${s.sell ?? 0} · BEKLE: ${s.wait ?? 0} (YTD).`;
    }
    const allCheck = state.coinAction === "all" ? (d.items || []) : null;
    if (el.btcRegimeBadge) {
      let btcItem = (d.items || []).find((x) => x.symbol === "BTC");
      if (!btcItem && allCheck === null) {
        try {
          const br = await fetch(`/api/coin-signals?tf=${encodeURIComponent(state.coinTf)}&action=all`);
          if (br.ok) btcItem = ((await br.json()).items || []).find((x) => x.symbol === "BTC");
        } catch {}
      }
      if (btcItem) {
        const cls = btcItem.action === "buy" ? "buy" : btcItem.action === "sell" ? "sell" : "neutral";
        const lbl = btcItem.supertrend_dir === 1 ? "Boğa (Yükseliş)" : btcItem.supertrend_dir === -1 ? "Ayı (Düşüş)" : "Nötr";
        el.btcRegimeBadge.className = `btc-regime ${cls}`;
        el.btcRegimeBadge.textContent = `BTC Rejimi: ${lbl} · ${Math.round(btcItem.score ?? 50)}`;
      }
    }
    const items = (d.items || []).slice(0, state.coinAction === "all" ? 12 : 40);
    if (!items.length) {
      el.coinSignalGrid.innerHTML = `<div style="grid-column:1/-1;color:var(--text-dim);font-size:12.5px;padding:10px 2px">Bu filtrede henüz coin sinyali yok.</div>`;
      return;
    }
    const badgeTf = state.coinTf === "1d" ? "5-10G" : "1S";
    el.coinSignalGrid.innerHTML = items.map((c) => {
      const tagsHtml = (c.tags || []).map((t) => `<span class="cs-tag ${esc(t.tone)}">${esc(t.label)}</span>`).join("");
      return `
        <div class="cs-card ${esc(c.action)}" data-symbol="${esc(c.symbol)}" title="Grafikte aç">
          <div class="cs-top">
            <div class="cs-sym-wrap">
              <span class="cs-sym">${esc(c.symbol)}</span>
              <span class="cat-dot">${badgeTf}</span>
              <span class="cs-price">${fmtPrice(c.price, "USD")}</span>
            </div>
            <span class="cs-badge ${esc(c.action)}">${esc(c.verdict)} · ${Math.round(c.score ?? 50)}</span>
          </div>
          <div class="cs-tags">${tagsHtml}</div>
          <div class="cs-levels">
            <span>Hedef: <b>${fmtPrice(c.target_price, "USD")}</b></span>
            <span>Stop: <b>${fmtPrice(c.stop_price, "USD")}</b></span>
          </div>
          <div class="cs-reason">${esc(c.reasons || "")}</div>
        </div>`;
    }).join("");
    el.coinSignalGrid.querySelectorAll(".cs-card").forEach((card) => card.addEventListener("click", () => switchView("studio", card.dataset.symbol)));
  }

  async function fetchAnalysis() {
    const p = new URLSearchParams({ category: state.aCategory, q: state.aQuery, signal: state.aSignal, sort: state.aSortBy, dir: state.aSortDir });
    const res = await fetch(`/api/analysis?${p}`);
    if (!res.ok) return;
    const d = await res.json();
    if (d.analysis_date) el.analysisMetaText.textContent = `Tarih: ${d.analysis_date} · Her sabah 09:00'da otomatik yenilenir · Teknik gösterge referansıdır (yatırım tavsiyesi değildir).`;
    const s = d.summary || {};
    el.analysisStats.innerHTML = `
      <div class="stat-chip"><span>Toplam</span><strong>${s.total ?? 0}</strong></div>
      <div class="stat-chip"><span>Alım</span><strong class="text-green">${s.buy_watch ?? 0}</strong></div>
      <div class="stat-chip"><span>Pozitif</span><strong style="color:#60a5fa">${s.positive ?? 0}</strong></div>
      <div class="stat-chip"><span>Nötr</span><strong>${s.neutral ?? 0}</strong></div>
      <div class="stat-chip"><span>Dikkat</span><strong style="color:#fbbf24">${s.caution ?? 0}</strong></div>`;
    const bt = d.backtest || {};
    el.backtestStrip.innerHTML = `
      <div class="kpi-card"><span>Takip Günü</span><strong>${bt.days_tracked ?? 0} gün</strong><small>${esc(bt.note || "")}</small></div>
      <div class="kpi-card"><span>İsabet Oranı</span><strong class="${bt.hit_rate >= 50 ? "text-green" : ""}">${bt.hit_rate != null ? `%${bt.hit_rate}` : "—"}</strong><small>${bt.evaluated ?? 0} sinyal</small></div>
      <div class="kpi-card"><span>Ort. Getiri</span><strong class="${bt.avg_return_pct >= 0 ? "text-green" : "text-red"}">${bt.avg_return_pct != null ? fmtPct(bt.avg_return_pct) : "—"}</strong><small>Pozitif sinyaller</small></div>
      <div class="kpi-card"><span>Destek / Direnç</span><strong>${bt.support_hits ?? 0} / ${bt.resistance_hits ?? 0}</strong><small>Gün içi temas</small></div>`;
    document.querySelectorAll(".data-table th.sortable-a").forEach((th) => {
      const ind = th.querySelector(".sort-ind");
      if (ind) ind.textContent = th.dataset.sort === state.aSortBy ? (state.aSortDir === "asc" ? "▲" : "▼") : "";
    });
    const items = d.items || [];
    if (!items.length) {
      el.analysisTbody.innerHTML = `<tr><td colspan="10" class="table-message"><div class="empty-state"><div class="empty-title">Sonuç bulunamadı</div></div></td></tr>`;
      return;
    }
    el.analysisTbody.innerHTML = items.map((a) => {
      const sc = Number(a.score ?? 50);
      const col = sc >= 68 ? "#10b981" : sc >= 55 ? "#3b82f6" : sc <= 38 ? "#f59e0b" : "#64748b";
      return `<tr data-symbol="${esc(a.symbol)}" title="${esc(a.summary_tr || "")}">
        <td><div class="asset-cell"><div class="asset-top"><span class="asset-symbol">${esc(a.symbol)}</span><span class="cat-dot">${esc(CAT_LABELS[a.primary_category] || a.primary_category)}</span></div><span class="asset-name">${esc(a.name)}</span></div></td>
        <td class="num"><span class="price-main">${fmtPrice(a.price, a.currency)}</span></td>
        <td><div class="score-cell"><span class="score-num" style="color:${col}">${sc.toFixed(0)}</span><div class="score-track"><div class="score-fill" style="width:${sc}%;background:${col}"></div></div></div></td>
        <td><span class="signal-badge ${esc(a.signal_key)}">${esc(a.signal)}</span></td>
        <td class="num">${a.rsi14 != null ? Number(a.rsi14).toFixed(1) : "—"}</td>
        <td class="num band-buy">${fmtNum(a.support_low, a.currency)} – ${fmtNum(a.support_high, a.currency)}</td>
        <td class="num band-sell">${fmtNum(a.resistance_low, a.currency)} – ${fmtNum(a.resistance_high, a.currency)}</td>
        <td class="num band-stop hide-md">${fmtNum(a.stop_ref, a.currency)}</td>
        <td class="num hide-lg" style="color:var(--text-muted)">${a.rr_ratio != null ? `${Number(a.rr_ratio).toFixed(2)}x` : "—"}</td>
        <td class="col-action"><button type="button" class="mini-chart-btn">Grafik →</button></td>
      </tr>`;
    }).join("");
    el.analysisTbody.querySelectorAll("tr[data-symbol]").forEach((tr) => tr.addEventListener("click", () => switchView("studio", tr.dataset.symbol)));
  }

  async function fetchPortfolio() {
    const res = await fetch("/api/portfolio");
    if (!res.ok) return;
    const d = await res.json();
    el.pfKpis.innerHTML = `
      <div class="kpi-card"><span>Toplam Değer</span><strong>${fmtPrice(d.total_value_try, "TRY")}</strong><small>${d.position_count} pozisyon</small></div>
      <div class="kpi-card"><span>Toplam K / Z</span><strong class="${d.total_pnl_try >= 0 ? "text-green" : "text-red"}">${d.total_pnl_try >= 0 ? "+" : ""}${fmtPrice(d.total_pnl_try, "TRY")}</strong><small>${fmtPct(d.total_pnl_pct)}</small></div>
      <div class="kpi-card"><span>Günlük K / Z</span><strong class="${d.daily_pnl_try >= 0 ? "text-green" : "text-red"}">${d.daily_pnl_try >= 0 ? "+" : ""}${fmtPrice(d.daily_pnl_try, "TRY")}</strong><small>USD/TRY: ${fmtNum(d.usd_try, "TRY")}</small></div>
      <div class="kpi-card"><span>En İyi</span><strong class="text-green">${d.best ? `${esc(d.best.symbol)} (${fmtPct(d.best.pnl_pct)})` : "—"}</strong><small>${d.worst ? `En zayıf: ${esc(d.worst.symbol)} (${fmtPct(d.worst.pnl_pct)})` : "—"}</small></div>`;
    drawPortfolioDonut(d.positions || []);
    if (!(d.positions || []).length) {
      el.pfTbody.innerHTML = `<tr><td colspan="9" class="table-message"><div class="empty-state"><div class="empty-title">Portföy boş</div><div class="empty-desc">Yukarıdan pozisyon ekleyerek canlı K/Z takibi yapabilirsin.</div></div></td></tr>`;
      return;
    }
    el.pfTbody.innerHTML = d.positions.map((p) => `
      <tr>
        <td><div class="asset-cell"><span class="asset-symbol">${esc(p.symbol)}</span><span class="asset-name">${esc(p.asset_name)}</span></div></td>
        <td class="num">${p.quantity}</td>
        <td class="num">${fmtPrice(p.avg_cost, p.currency)}</td>
        <td class="num">${fmtPrice(p.live_price, p.currency)}</td>
        <td class="num"><strong>${fmtPrice(p.live_value_try, "TRY")}</strong></td>
        <td class="num ${p.pnl_try >= 0 ? "text-green" : "text-red"}">${p.pnl_try >= 0 ? "+" : ""}${fmtPrice(p.pnl_try, "TRY")}</td>
        <td class="num"><span class="change-pill ${chgCls(p.pnl_pct)}">${fmtPct(p.pnl_pct)}</span></td>
        <td class="num hide-md">%${p.weight_pct.toFixed(1)}</td>
        <td class="col-action"><button type="button" class="ghost-btn danger" data-del-pf="${p.id}">Sil</button></td>
      </tr>`).join("");
    el.pfTbody.querySelectorAll("[data-del-pf]").forEach((b) => b.addEventListener("click", async () => { await fetch(`/api/portfolio/${b.dataset.delPf}`, { method: "DELETE" }); fetchPortfolio(); }));
  }

  function drawPortfolioDonut(positions) {
    const ctx = el.pfDonut.getContext("2d");
    const w = el.pfDonut.width, h = el.pfDonut.height, cx = w / 2, cy = h / 2, r = 66, inner = 42;
    ctx.clearRect(0, 0, w, h);
    if (!positions.length) {
      ctx.strokeStyle = "rgba(255,255,255,0.08)"; ctx.lineWidth = r - inner;
      ctx.beginPath(); ctx.arc(cx, cy, (r + inner) / 2, 0, Math.PI * 2); ctx.stroke();
      el.pfLegend.innerHTML = `<span style="color:var(--text-dim);font-size:12px">Dağılım yok.</span>`;
      return;
    }
    let angle = -Math.PI / 2;
    positions.slice(0, 8).forEach((p, i) => {
      const slice = (p.weight_pct / 100) * Math.PI * 2;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, r, angle, angle + slice); ctx.closePath();
      ctx.fillStyle = DONUT_COLORS[i % DONUT_COLORS.length]; ctx.fill();
      angle += slice;
    });
    ctx.beginPath(); ctx.arc(cx, cy, inner, 0, Math.PI * 2); ctx.fillStyle = "#0f141d"; ctx.fill();
    el.pfLegend.innerHTML = positions.slice(0, 8).map((p, i) => `<div class="legend-item"><div class="legend-left"><span class="legend-swatch" style="background:${DONUT_COLORS[i % DONUT_COLORS.length]}"></span><strong>${esc(p.symbol)}</strong></div><span style="color:var(--text-muted)">%${p.weight_pct.toFixed(1)}</span></div>`).join("");
  }

  async function fetchAlarms() {
    const res = await fetch("/api/alarms");
    if (!res.ok) return;
    const d = await res.json();
    const s = d.settings || {};
    state.soundEnabled = Boolean(s.sound_enabled);
    el.setWinToast.checked = Boolean(s.windows_toast);
    el.setSound.checked = Boolean(s.sound_enabled);
    el.setTgEnabled.checked = Boolean(s.telegram_enabled);
    el.setTgToken.value = "";
    el.setTgToken.placeholder = s.telegram_token_set ? `Şifreli kayıtlı (${s.telegram_token_masked})` : "123456:ABC...";
    el.setTgChatId.value = "";
    el.setTgChatId.placeholder = s.telegram_chat_id_masked ? `Şifreli kayıtlı (${s.telegram_chat_id_masked})` : "987654321";
    const condLabels = { above: "Fiyat ≥", below: "Fiyat ≤", pct_up: "Günlük ≥ +%", pct_down: "Günlük ≤ -%" };
    const items = d.items || [];
    if (!items.length) {
      el.alarmsTbody.innerHTML = `<tr><td colspan="7" class="table-message"><div class="empty-state"><div class="empty-title">Aktif alarm yok</div></div></td></tr>`;
      return;
    }
    el.alarmsTbody.innerHTML = items.map((a) => `
      <tr>
        <td><span class="signal-badge ${a.active ? "buy_watch" : "neutral"}">${a.active ? "Aktif" : "Tetiklendi"}</span></td>
        <td><strong>${esc(a.symbol)}</strong></td>
        <td>${condLabels[a.condition] || a.condition}</td>
        <td class="num">${fmtNum(a.target_value, a.asset_currency || "TRY")}</td>
        <td class="num">${fmtPrice(a.current_price, a.asset_currency)}</td>
        <td style="color:var(--text-muted)">${esc(a.note || "—")}</td>
        <td class="col-action">${a.active ? "" : `<button type="button" class="ghost-btn" data-reset-al="${a.id}">Yenile</button>`}<button type="button" class="ghost-btn danger" data-del-al="${a.id}">Sil</button></td>
      </tr>`).join("");
    el.alarmsTbody.querySelectorAll("[data-del-al]").forEach((b) => b.addEventListener("click", async () => { await fetch(`/api/alarms/${b.dataset.delAl}`, { method: "DELETE" }); fetchAlarms(); fetchMeta(); }));
    el.alarmsTbody.querySelectorAll("[data-reset-al]").forEach((b) => b.addEventListener("click", async () => { await fetch(`/api/alarms/${b.dataset.resetAl}/reset`, { method: "POST" }); fetchAlarms(); fetchMeta(); }));
  }

  async function fetchSecurityInfo() {
    if (!el.auditTbody) return;
    const res = await fetch("/api/auth/security-info");
    if (!res.ok) return;
    const d = await res.json();
    const enabled = Boolean(d.totp_enabled);
    if (el.totpStatusBadge) {
      el.totpStatusBadge.textContent = enabled ? "Aktif" : "Kapalı";
      el.totpStatusBadge.className = `signal-badge ${enabled ? "buy_watch" : "neutral"}`;
    }
    if (el.totpPrepareBtn) el.totpPrepareBtn.classList.toggle("hidden", enabled);
    if (el.totpDisableBtn) el.totpDisableBtn.classList.toggle("hidden", !enabled);
    if (enabled && el.totpSetupBox) el.totpSetupBox.classList.add("hidden");

    const evLabels = { setup: "İlk Kurulum", login: "Giriş", login_2fa: "2FA Giriş", lockout: "IP Kilit", revoke_all: "Tüm Çıkış", "2fa_enable": "2FA Açıldı", "2fa_disable": "2FA Kapandı" };
    el.auditTbody.innerHTML = (d.audit_logs || []).map((l) => `
      <tr>
        <td style="font-size:11px;color:var(--text-dim);white-space:nowrap">${fmtTime(l.created_at)}</td>
        <td>${esc(evLabels[l.event] || l.event)}</td>
        <td style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted)">${esc(l.ip || "—")}</td>
        <td><span class="signal-badge ${l.status === "ok" ? "buy_watch" : "caution"}">${esc(l.status)}</span></td>
      </tr>`).join("") || `<tr><td colspan="4" class="table-message">Henüz kayıt yok.</td></tr>`;
  }

  async function runBacktestUi() {
    if (!el.btChartWrap || !el.btSymbolSelect) return;
    el.btChartWrap.innerHTML = `<span style="color:var(--text-muted);font-size:12px">Simülasyon hesaplanıyor…</span>`;
    const p = new URLSearchParams({
      symbol: el.btSymbolSelect.value || "BTC",
      strategy: el.btStrategySelect.value,
      range: el.btRangeSelect.value,
      capital: el.btCapitalInput.value || "10000",
    });
    const res = await fetch(`/api/backtest?${p}`);
    const d = await res.json().catch(() => ({}));
    if (!res.ok || d.error) {
      el.btChartWrap.innerHTML = `<span style="color:var(--red);font-size:12px">${esc(d.error || "Simülasyon hatası")}</span>`;
      return;
    }
    el.btKpis.innerHTML = `
      <div class="kpi-card"><span>Strateji Sonuç</span><strong class="${d.net_return_pct >= 0 ? "text-green" : "text-red"}">${fmtPct(d.net_return_pct)}</strong><small>${fmtNum(d.initial_capital, "TRY")} → ${fmtNum(d.final_equity, "TRY")}</small></div>
      <div class="kpi-card"><span>Al-Tut (Karşılaştırma)</span><strong class="${d.buy_hold_return_pct >= 0 ? "text-green" : "text-red"}">${fmtPct(d.buy_hold_return_pct)}</strong><small>Fark: ${fmtPct(d.outperformance_pct)}</small></div>
      <div class="kpi-card"><span>Kazanma Oranı</span><strong>%${d.win_rate_pct}</strong><small>${d.win_count}/${d.trade_count} işlem</small></div>
      <div class="kpi-card"><span>Maks. Düşüş (DD)</span><strong class="text-red">-%${d.max_drawdown_pct}</strong><small>${d.candles_used} günlük veri</small></div>`;

    const curve = d.curve || [];
    if (curve.length < 2) { el.btChartWrap.innerHTML = "Yeterli eğri verisi yok."; return; }
    const w = 820, h = 190, pl = 12, pr = 12, pt = 14, pb = 22;
    const allV = curve.flatMap((c) => [c.equity, c.buy_hold]);
    const mn = Math.min(...allV), mx = Math.max(...allV), sp = mx - mn || 1;
    const xAt = (i) => pl + (i / (curve.length - 1)) * (w - pl - pr);
    const yAt = (v) => h - pb - ((v - mn) / sp) * (h - pt - pb);
    const ptsEq = curve.map((c, i) => `${xAt(i).toFixed(1)},${yAt(c.equity).toFixed(1)}`).join(" ");
    const ptsBh = curve.map((c, i) => `${xAt(i).toFixed(1)},${yAt(c.buy_hold).toFixed(1)}`).join(" ");
    el.btChartWrap.innerHTML = `
      <div style="width:100%">
        <div style="display:flex;gap:14px;font-size:11px;margin-bottom:6px;color:var(--text-muted)">
          <span style="color:#26a69a;font-weight:700">● Strateji (${esc(d.strategy_label)})</span>
          <span style="color:#787b86;font-weight:700">-- Al-Tut</span>
          <span style="margin-left:auto">${esc(curve[0].date)} → ${esc(curve[curve.length - 1].date)}</span>
        </div>
        <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:190px;display:block">
          <polyline fill="none" stroke="#787b86" stroke-width="1.4" stroke-dasharray="4,3" points="${ptsBh}"/>
          <polyline fill="none" stroke="#26a69a" stroke-width="2.2" stroke-linejoin="round" points="${ptsEq}"/>
        </svg>
      </div>`;
  }

  async function fetchNews() {
    el.newsList.innerHTML = `<div style="color:var(--text-dim);padding:16px 0">Yükleniyor…</div>`;
    const res = await fetch(`/api/news?category=${encodeURIComponent(state.newsCat)}`);
    if (!res.ok) return;
    const d = await res.json();
    el.newsList.innerHTML = (d.items || []).map((n) => `
      <a class="news-item" href="${esc(n.link)}" target="_blank" rel="noopener noreferrer">
        <div class="news-item-top"><span class="news-src ${n.category === "coin" ? "coin" : ""}">${esc(n.source)}</span><span>${esc(n.pub_date ? n.pub_date.slice(0, 22) : "")}</span></div>
        <div class="news-title">${esc(n.title)}</div>
      </a>`).join("") || `<div style="color:var(--text-dim)">Haber alınamadı.</div>`;
    el.calendarList.innerHTML = (d.calendar || []).map((c) => `
      <div class="cal-item"><div class="cal-top"><span class="cal-tag">${esc(c.tag)}</span><span class="cal-imp">${esc(c.impact)}</span></div><div class="cal-title">${esc(c.title)}</div><div class="cal-date">${esc(c.cadence)}</div></div>`).join("");
  }

  async function openVerifyModal() {
    el.verifyModal.classList.remove("hidden");
    const res = await fetch("/api/crosscheck");
    if (!res.ok) return;
    const d = await res.json();
    const s = d.summary || {};
    applyVerifyBadge(s);
    el.verifyMetaText.textContent = s.checked_at ? `Son kontrol: ${fmtTime(s.checked_at)} · Binance ↔ CoinGecko · Yahoo ↔ Truncgil TR` : "Henüz çapraz kontrol çalışmadı.";
    el.verifyKpis.innerHTML = `
      <div class="kpi-card"><span>Kontrol Edilen</span><strong>${s.total ?? 0}</strong></div>
      <div class="kpi-card"><span>Doğrulandı</span><strong class="text-green">${s.verified ?? 0}</strong></div>
      <div class="kpi-card"><span>Küçük Fark</span><strong style="color:#fbbf24">${s.warning ?? 0}</strong></div>
      <div class="kpi-card"><span>Yüksek Sapma</span><strong class="text-red">${s.divergent ?? 0}</strong></div>`;
    const stLabels = { verified: ["buy_watch", "Doğrulandı"], warning: ["caution", "Fark"], divergent: ["caution", "Sapma"], unavailable: ["neutral", "Yok"] };
    el.verifyTbody.innerHTML = (d.items || []).map((it) => {
      const [cls, lbl] = stLabels[it.status] || ["neutral", it.status];
      return `<tr>
        <td><strong>${esc(it.symbol)}</strong></td>
        <td style="color:var(--text-muted)">${esc(it.source_a)}</td>
        <td class="num">${fmtPrice(it.price_a, it.currency)}</td>
        <td style="color:var(--text-muted)">${esc(it.source_b)}</td>
        <td class="num">${it.price_b != null ? fmtPrice(it.price_b, it.currency) : "—"}</td>
        <td class="num">${it.diff_pct != null ? `${it.diff_pct > 0 ? "+" : ""}%${it.diff_pct.toFixed(2)}` : "—"}</td>
        <td><span class="signal-badge ${cls}">${lbl}</span></td>
      </tr>`;
    }).join("") || `<tr><td colspan="7" class="table-message">Henüz veri yok. "Şimdi Kontrol"e basabilirsin.</td></tr>`;
  }

  async function openMobileModal() {
    el.mobileModal.classList.remove("hidden");
    const res = await fetch("/api/network");
    if (!res.ok) { el.mobileUrlsBox.textContent = "Ağ bilgisi alınamadı."; return; }
    const d = await res.json();
    const urls = d.mobile_urls || [];
    if (!urls.length) {
      el.mobileUrlsBox.innerHTML = `<div class="url-copy-row"><code>${esc(d.local_url)}</code></div>`;
      return;
    }
    el.mobileUrlsBox.innerHTML = urls.map((u) => `
      <div class="url-copy-row">
        <code>${esc(u)}</code>
        <button type="button" class="ghost-btn" data-copy-url="${esc(u)}">Kopyala</button>
      </div>`).join("");
    el.mobileUrlsBox.querySelectorAll("[data-copy-url]").forEach((b) => b.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(b.dataset.copyUrl); showToast("Adres kopyalandı!"); } catch { showToast(b.dataset.copyUrl); }
    }));
  }

  function updateLiveClock() {
    if (!el.liveClockTime || !el.liveClockDate) return;
    const now = new Date();
    el.liveClockTime.textContent = now.toLocaleTimeString("tr-TR", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
    const datePart = now.toLocaleDateString("tr-TR", {
      day: "2-digit",
      month: "short",
      weekday: "short",
    });
    el.liveClockDate.textContent = `${datePart} · TSİ`;
  }

  function startLiveLoops() {
    updateLiveClock();
    clearInterval(state.countdownTimer);
    state.countdownTimer = setInterval(() => {
      updateLiveClock();
      if (!state.autoEnabled || state.nextFullInSec === null || state.nextFullInSec <= 0) return;
      state.nextFullInSec -= 1;
      if (el.countdownText) el.countdownText.textContent = fmtCountdown(state.nextFullInSec);
    }, 1000);

    clearInterval(state.livePollTimer);
    state.livePollTimer = setInterval(async () => {
      try {
        const res = await fetch(`/api/refresh-status?alert_seq=${state.alertSeq}`);
        if (res.status === 401) { window.location.replace("/login.html"); return; }
        if (!res.ok) return;
        const st = await res.json();
        applyAutoUi(st.auto, Boolean(st.running || st.crypto_running || st.analysis_running));
        if (st.latest_alert_seq > state.alertSeq) state.alertSeq = st.latest_alert_seq;
        if (Array.isArray(st.new_alerts) && st.new_alerts.length) {
          playAlertChime();
          st.new_alerts.forEach((ev) => showToast(`🔔 ${ev.title}: ${ev.message}`));
          fetchMeta();
          if (state.view === "alarms") fetchAlarms();
        }
        if (st.crosscheck_version && st.crosscheck_version !== state.crosscheckVersion) {
          state.crosscheckVersion = st.crosscheck_version;
          fetchMeta();
          if (!el.verifyModal.classList.contains("hidden")) openVerifyModal();
        }
        if (st.data_version && st.data_version !== state.dataVersion) {
          state.dataVersion = st.data_version;
          await Promise.all([fetchMeta(), fetchSummaryStrip()]);
          if (state.view === "markets") await fetchAssets();
          else if (state.view === "foreign") await fetchForeign();
          else if (state.view === "portfolio") await fetchPortfolio();
        }
        if (st.analysis_version && st.analysis_version !== state.analysisVersion) {
          state.analysisVersion = st.analysis_version;
          if (state.view === "analysis") await fetchAnalysis();
        }
        if (st.coin_scan_version && st.coin_scan_version !== state.coinScanVersion) {
          state.coinScanVersion = st.coin_scan_version;
          if (state.view === "analysis") await fetchCoinSignals();
        }
      } catch {}
    }, 3000);
  }

  // Events
  el.navTabs.forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
  if (el.openVerifyBtn) el.openVerifyBtn.addEventListener("click", openVerifyModal);
  if (el.openMobileBtn) el.openMobileBtn.addEventListener("click", openMobileModal);
  if (el.runVerifyNowBtn) el.runVerifyNowBtn.addEventListener("click", async () => {
    showToast("Çapraz sorgulama başlatıldı…");
    await fetch("/api/crosscheck/run", { method: "POST" });
    setTimeout(openVerifyModal, 2200);
  });
  document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => document.getElementById(b.dataset.close).classList.add("hidden")));
  [el.verifyModal, el.mobileModal].filter(Boolean).forEach((m) => m.addEventListener("click", (e) => { if (e.target === m) m.classList.add("hidden"); }));

  if (el.autoIntervalSelect) el.autoIntervalSelect.addEventListener("change", async (e) => {
    const num = Number(e.target.value);
    const res = await fetch("/api/auto-config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(num <= 0 ? { enabled: false } : { enabled: true, full_interval_sec: num }) });
    if (res.ok) { const st = await res.json(); applyAutoUi(st.auto, Boolean(st.running)); showToast(num <= 0 ? "Duraklatıldı." : `Canlı: Coin 6 sn · Piyasa ${num / 60} dk`); }
  });

  let mDeb = null;
  el.searchInput.addEventListener("input", (e) => { state.query = e.target.value; el.clearSearchBtn.classList.toggle("hidden", !state.query); clearTimeout(mDeb); mDeb = setTimeout(fetchAssets, 100); });
  el.clearSearchBtn.addEventListener("click", () => { state.query = ""; el.searchInput.value = ""; el.clearSearchBtn.classList.add("hidden"); fetchAssets(); });

  el.foreignRegionBar.querySelectorAll(".filter-btn").forEach((b) => b.addEventListener("click", () => {
    el.foreignRegionBar.querySelectorAll(".filter-btn").forEach((x) => x.classList.remove("active")); b.classList.add("active");
    state.fCat = b.dataset.fcat; updateScopes(); fetchForeign();
  }));
  let fDeb = null;
  el.foreignSearchInput.addEventListener("input", (e) => { state.fQuery = e.target.value; el.foreignClearBtn.classList.toggle("hidden", !state.fQuery); clearTimeout(fDeb); fDeb = setTimeout(fetchForeign, 100); });
  el.foreignClearBtn.addEventListener("click", () => { state.fQuery = ""; el.foreignSearchInput.value = ""; el.foreignClearBtn.classList.add("hidden"); fetchForeign(); });

  let aDeb = null;
  el.analysisSearchInput.addEventListener("input", (e) => { state.aQuery = e.target.value; el.analysisClearBtn.classList.toggle("hidden", !state.aQuery); clearTimeout(aDeb); aDeb = setTimeout(fetchAnalysis, 100); });
  el.analysisClearBtn.addEventListener("click", () => { state.aQuery = ""; el.analysisSearchInput.value = ""; el.analysisClearBtn.classList.add("hidden"); fetchAnalysis(); });

  el.signalChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.signalChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.aSignal = c.dataset.sig; fetchAnalysis(); }));
  if (el.coinTfChips) el.coinTfChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.coinTfChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.coinTf = c.dataset.ctf; fetchCoinSignals(); }));
  if (el.coinActionChips) el.coinActionChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.coinActionChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.coinAction = c.dataset.cact; fetchCoinSignals(); }));
  el.newsCatChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.newsCatChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.newsCat = c.dataset.ncat; fetchNews(); }));

  document.querySelectorAll(".data-table th.sortable").forEach((th) => th.addEventListener("click", () => { const c = th.dataset.sort; state.sortDir = state.sortBy === c ? (state.sortDir === "asc" ? "desc" : "asc") : (c === "price" || c === "change_pct" ? "desc" : "asc"); state.sortBy = c; fetchAssets(); }));
  document.querySelectorAll(".data-table th.sortable-a").forEach((th) => th.addEventListener("click", () => { const c = th.dataset.sort; state.aSortDir = state.aSortBy === c ? (state.aSortDir === "asc" ? "desc" : "asc") : (c === "symbol" ? "asc" : "desc"); state.aSortBy = c; fetchAnalysis(); }));

  el.pfForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/portfolio", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ symbol: el.pfSymbolSelect.value, quantity: Number(el.pfQtyInput.value), avg_cost: Number(el.pfCostInput.value), note: el.pfNoteInput.value }) });
    if (res.ok) { el.pfQtyInput.value = ""; el.pfCostInput.value = ""; el.pfNoteInput.value = ""; showToast("Pozisyon eklendi."); fetchPortfolio(); }
    else showToast("Geçerli değer gir.");
  });
  el.alForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/alarms", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ symbol: el.alSymbolSelect.value, condition: el.alCondSelect.value, target_value: Number(el.alTargetInput.value), note: el.alNoteInput.value }) });
    if (res.ok) { el.alTargetInput.value = ""; el.alNoteInput.value = ""; showToast("Alarm kuruldu."); fetchAlarms(); fetchMeta(); }
    else showToast("Geçerli hedef gir.");
  });
  el.setForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ windows_toast: el.setWinToast.checked, sound_enabled: el.setSound.checked, telegram_enabled: el.setTgEnabled.checked, telegram_token: el.setTgToken.value, telegram_chat_id: el.setTgChatId.value }) });
    if (res.ok) { state.soundEnabled = el.setSound.checked; showToast("Kaydedildi."); }
  });
  el.tgTestBtn.addEventListener("click", async () => {
    await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ telegram_token: el.setTgToken.value, telegram_chat_id: el.setTgChatId.value, telegram_enabled: el.setTgEnabled.checked }) });
    const res = await fetch("/api/telegram/test", { method: "POST" });
    const d = await res.json();
    showToast(d.ok ? "Telegram test gönderildi!" : `Hata: ${d.message}`);
  });

  if (el.securityPwForm) el.securityPwForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/auth/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Requested-With": "PiyasaAnaliz" },
      body: JSON.stringify({ current_password: el.secCurPw.value, new_password: el.secNewPw.value }),
    });
    const d = await res.json().catch(() => ({}));
    if (res.ok) { el.secCurPw.value = ""; el.secNewPw.value = ""; showToast("Şifre güncellendi, diğer oturumlar kapatıldı."); }
    else showToast(d.error || "Şifre güncellenemedi.");
  });
  if (el.logoutBtn) el.logoutBtn.addEventListener("click", async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    window.location.replace("/login.html");
  });
  if (el.revokeAllBtn) el.revokeAllBtn.addEventListener("click", async () => {
    await fetch("/api/auth/revoke-all", { method: "POST" });
    window.location.replace("/login.html");
  });
  if (el.totpPrepareBtn) el.totpPrepareBtn.addEventListener("click", async () => {
    const res = await fetch("/api/auth/2fa/prepare", { method: "POST" });
    const d = await res.json();
    if (res.ok && d.secret) {
      el.totpSecretText.textContent = d.secret;
      el.totpSetupBox.classList.remove("hidden");
    }
  });
  if (el.totpCopyBtn) el.totpCopyBtn.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(el.totpSecretText.textContent); showToast("2FA anahtarı kopyalandı."); } catch {}
  });
  if (el.totpEnableBtn) el.totpEnableBtn.addEventListener("click", async () => {
    const res = await fetch("/api/auth/2fa/enable", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: el.totpVerifyInput.value.trim() }),
    });
    const d = await res.json();
    if (res.ok) { el.totpVerifyInput.value = ""; showToast("2FA etkinleştirildi!"); fetchSecurityInfo(); }
    else showToast(d.error || "Kod doğrulanamadı.");
  });
  if (el.totpDisableBtn) el.totpDisableBtn.addEventListener("click", async () => {
    const pw = prompt("2FA'yı kapatmak için mevcut şifreni gir:");
    if (!pw) return;
    const res = await fetch("/api/auth/2fa/disable", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: pw }),
    });
    const d = await res.json();
    showToast(res.ok ? "2FA kapatıldı." : (d.error || "İşlem başarısız."));
    if (res.ok) fetchSecurityInfo();
  });
  if (el.backtestForm) el.backtestForm.addEventListener("submit", (e) => { e.preventDefault(); runBacktestUi(); });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      el.verifyModal.classList.add("hidden");
      el.mobileModal.classList.add("hidden");
      if (state.view === "markets" && state.query) { state.query = ""; el.searchInput.value = ""; el.clearSearchBtn.classList.add("hidden"); fetchAssets(); }
      else if (state.view === "foreign" && state.fQuery) { state.fQuery = ""; el.foreignSearchInput.value = ""; el.foreignClearBtn.classList.add("hidden"); fetchForeign(); }
      else if (state.view === "analysis" && state.aQuery) { state.aQuery = ""; el.analysisSearchInput.value = ""; el.analysisClearBtn.classList.add("hidden"); fetchAnalysis(); }
    } else if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      if (state.view === "markets") { e.preventDefault(); el.searchInput.focus(); }
      else if (state.view === "foreign") { e.preventDefault(); el.foreignSearchInput.focus(); }
      else if (state.view === "analysis") { e.preventDefault(); el.analysisSearchInput.focus(); }
    }
  });

  // Eski Service Worker önbelleği varsa temizle (her zaman canlı sürüm gelsin)
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.getRegistrations().then((regs) => {
      regs.forEach((r) => r.unregister().catch(() => {}));
    }).catch(() => {});
  }
  if ("caches" in window) {
    caches.keys().then((keys) => keys.forEach((k) => caches.delete(k))).catch(() => {});
  }

  async function init() {
    await fetchMeta();
    await Promise.all([fetchSummaryStrip(), fetchAssets(), fetchCoinSignals()]);
    startLiveLoops();
  }
  init().catch((err) => showToast(`Başlatma hatası: ${err.message}`));
})();
