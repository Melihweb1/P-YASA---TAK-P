(() => {
  const FAVORITES_KEY = "piyasa_takip_favorites_v1";
  const SUMMARY_SYMBOLS = ["XU100", "XU030", "GAU/TRY", "USD/TRY", "EUR/TRY", "BTC"];
  const DONUT_COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ef4444", "#06b6d4", "#ec4899", "#84cc16"];

  const CAT_LABELS = {
    all: "Tümü", bist30: "BIST 30", bist100: "BIST 100", coin: "Coin",
    altin: "Altın & Maden", doviz: "Döviz", abd: "ABD", endeks: "Endeks",
    yabanci: "Yabancı Borsa", yb_endeks: "Endeksler", yb_abd: "ABD", yb_avrupa: "Avrupa", yb_asya: "Asya",
    fav: "Favoriler",
  };

  const FUND_CAT_LABELS = {
    all: "Fonlar Tümü", hisse: "Hisse Senedi", yabanci_tek: "Teknoloji / Yabancı",
    altin_maden: "Altın / Maden", para_piyasasi: "Para Piyasası",
    degisken: "Değişken / Karma", borclanma: "Tahvil / Eurobond",
    katilim: "Katılım", serbest: "Serbest",
  };

  const FUND_CMP_COLORS = ["#2962ff", "#26a69a", "#f59e0b"];
  const state = {
    view: "markets",
    tabs: [],
    allAssets: [],
    category: "all", query: "", sortBy: "default", sortDir: "asc",
    fCat: "yabanci", fQuery: "",
    fundCat: "all", fundQuery: "", fundSortBy: "investor_count", fundSortDir: "desc",
    fundItems: [], fundLimit: 100,
    fundCompareCodes: ["MAC", "TI2"],
    currentFundCode: null, fundsVersion: 0, fundsCount: 0,
    aCategory: "all", aQuery: "", aSignal: "all", aSortBy: "score", aSortDir: "desc",
    coinAction: "all",
    coinTf: "1h",
    marketMode: "table",
    marketLimit: 50,
    lastMarketCount: 0,
    tableDensity: (() => { try { return localStorage.getItem("piyasa_density_v1") || "cozy"; } catch { return "cozy"; } })(),
    drawerSymbol: null,
    newsCat: "all",
    calRegion: "all",
    newsCalendar: [],
    lastPrices: new Map(),
    lastPaperPrices: new Map(),
    dataVersion: 0, analysisVersion: 0, alarmVersion: 0, crosscheckVersion: 0, coinScanVersion: 0, alertSeq: 0,
    soundEnabled: true,
    autoEnabled: true, nextFullInSec: null, fullIntervalSec: 60,
    favorites: loadFavorites(),
    livePollTimer: null, countdownTimer: null, paperLiveTimer: null, paperFetchInFlight: false,
    pointerActive: false, lastPointerAt: 0,
    allFundsCache: null, allFundsCacheVer: -1, lastBgMetaAt: 0, lastBgStripAt: 0, lastBgPortfolioAt: 0,
    paperSummary: null, paperOrderSide: "BUY", paperOrderType: "MARKET",
    paperOrderLivePrice: null, paperOrderLiveSym: "", paperPriceTimer: null,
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
    marketSearchRow: document.getElementById("marketSearchRow"),
    marketTableCard: document.getElementById("marketTableCard"),
    marketFundsControls: document.getElementById("marketFundsControls"),
    marketFundsTableCard: document.getElementById("marketFundsTableCard"),
    unifiedFundsCard: document.getElementById("unifiedFundsCard"),
    unifiedFundsMeta: document.getElementById("unifiedFundsMeta"),
    unifiedFundsTbody: document.getElementById("unifiedFundsTbody"),
    jumpToAllFundsBtn: document.getElementById("jumpToAllFundsBtn"),
    marketTbody: document.getElementById("marketTbody"),
    marketHeatmapCard: document.getElementById("marketHeatmapCard"),
    marketHeatmapBody: document.getElementById("marketHeatmapBody"),
    heatmapMeta: document.getElementById("heatmapMeta"),
    aiMarketPulseBar: document.getElementById("aiMarketPulseBar"),
    paperRiskDoctor: document.getElementById("paperRiskDoctor"),
    aiDailyBriefCard: document.getElementById("aiDailyBriefCard"),
    calRegionChips: document.getElementById("calRegionChips"),
    fundsMetaText: document.getElementById("fundsMetaText"),
    fundsRefreshBtn: document.getElementById("fundsRefreshBtn"),
    fundsCategoryBar: document.getElementById("fundsCategoryBar"),
    fundsScopeBadge: document.getElementById("fundsScopeBadge"),
    fundsSearchInput: document.getElementById("fundsSearchInput"),
    fundsClearBtn: document.getElementById("fundsClearBtn"),
    fundLookupBtn: document.getElementById("fundLookupBtn"),
    fundsCountText: document.getElementById("fundsCountText"),
    fundsTbody: document.getElementById("fundsTbody"),
    fundsMoreWrap: document.getElementById("fundsMoreWrap"),
    fundsMoreBtn: document.getElementById("fundsMoreBtn"),
    fundModal: document.getElementById("fundModal"),
    fmCode: document.getElementById("fmCode"),
    fmCategory: document.getElementById("fmCategory"),
    fmRiskBadge: document.getElementById("fmRiskBadge"),
    fmName: document.getElementById("fmName"),
    fmFounder: document.getElementById("fmFounder"),
    fmRefreshLiveBtn: document.getElementById("fmRefreshLiveBtn"),
    fmPrice: document.getElementById("fmPrice"),
    fmReturnsStrip: document.getElementById("fmReturnsStrip"),
    fmStatsGrid: document.getElementById("fmStatsGrid"),
    fmAssetDate: document.getElementById("fmAssetDate"),
    fmAllocDonut: document.getElementById("fmAllocDonut"),
    fmAllocBars: document.getElementById("fmAllocBars"),
    fmHoldingsCard: document.getElementById("fmHoldingsCard"),
    fmHoldingsDate: document.getElementById("fmHoldingsDate"),
    fmHoldingsGrid: document.getElementById("fmHoldingsGrid"),
    fmTaxNote: document.getElementById("fmTaxNote"),
    fmAddCompareBtn: document.getElementById("fmAddCompareBtn"),
    openFundCompareBtn: document.getElementById("openFundCompareBtn"),
    fundCompareBadge: document.getElementById("fundCompareBadge"),
    fundCompareModal: document.getElementById("fundCompareModal"),
    fcClearBtn: document.getElementById("fcClearBtn"),
    fcAddForm: document.getElementById("fcAddForm"),
    fcCodeInput: document.getElementById("fcCodeInput"),
    fcSelectedBar: document.getElementById("fcSelectedBar"),
    fcBody: document.getElementById("fcBody"),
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
    adminSettingsCard: document.getElementById("adminSettingsCard"),
    auditLogCard: document.getElementById("auditLogCard"),
    adminUsersCard: document.getElementById("adminUsersCard"),
    addUserForm: document.getElementById("addUserForm"),
    newUserName: document.getElementById("newUserName"),
    newUserPw: document.getElementById("newUserPw"),
    usersTbody: document.getElementById("usersTbody"),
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
    // Favoriler sekmesindeki sayacı anlık güncelle (sunucu beklemeden)
    if (el.filterBar) {
      el.filterBar._lastHtml = null;
      const favBadge = el.filterBar.querySelector('.filter-btn[data-cat="fav"] .count-badge');
      if (favBadge) favBadge.textContent = String(state.favorites.size);
    }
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

  function switchView(v, symForStudio = null, autoAi = false) {
    state.view = v;
    el.navTabs.forEach((b) => b.classList.toggle("active", b.dataset.view === v));
    ["markets", "analysis", "studio", "portfolio", "alarms", "users", "news", "edu"].forEach((name) => {
      const pane = document.getElementById(`view-${name}`);
      if (pane) pane.classList.toggle("hidden", name !== v);
    });
    if (v === "analysis") { fetchAnalysis(); fetchCoinSignals(); }
    else if (v === "studio") symForStudio ? window.ChartStudio.openSymbol(symForStudio, state.allAssets, { autoAi }) : window.ChartStudio.init(state.allAssets);
    else if (v === "portfolio") {
      if (state.paperSummary) renderPaperTrading(state.paperSummary, true);
      fetchPaperTrading(!state.paperSummary);
      fetchPortfolio();
      if (typeof window._fetchCoinOpportunities === "function") window._fetchCoinOpportunities();
      if (typeof window._syncBrowserNotifButton === "function") window._syncBrowserNotifButton();
    }
    else if (v === "alarms") { fetchAlarms(); fetchSecurityInfo(); }
    else if (v === "users") { fetchAdminUsers(); }
    else if (v === "news") { fetchNews(); updateConverter(); updateAiDailyBrief(); }
    else if (v === "edu") { if (typeof updateEduCalc === "function") updateEduCalc(); }
  }

  function syncMarketFundsMode() {
    const isFunds = state.category === "funds";
    const isHeat = !isFunds && state.marketMode === "heatmap";
    if (el.marketSearchRow) el.marketSearchRow.classList.toggle("hidden", isFunds);
    const smartChips = document.getElementById("smartChipsRow");
    if (smartChips) smartChips.classList.toggle("hidden", isFunds);
    if (el.marketTableCard) el.marketTableCard.classList.toggle("hidden", isFunds || isHeat);
    if (el.marketHeatmapCard) el.marketHeatmapCard.classList.toggle("hidden", !isHeat);
    if (el.marketFundsControls) el.marketFundsControls.classList.toggle("hidden", !isFunds);
    if (el.marketFundsTableCard) el.marketFundsTableCard.classList.toggle("hidden", !isFunds);
    if (el.unifiedFundsCard && (isHeat || state.category !== "all")) el.unifiedFundsCard.classList.add("hidden");
    const fSubBar = document.getElementById("marketForeignSubBar");
    if (fSubBar) fSubBar.classList.toggle("hidden", state.category !== "yabanci");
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

  function applyMetaPayload(d) {
    if (!d) return false;
    state.tabs = d.tabs || [];
    state.dataVersion = d.data_version || state.dataVersion;
    state.analysisVersion = d.analysis_version || state.analysisVersion;
    state.alarmVersion = d.alarm_version || state.alarmVersion;
    state.crosscheckVersion = d.crosscheck_version || state.crosscheckVersion;
    if (typeof d.funds_count === "number") state.fundsCount = d.funds_count;
    if (el.lastUpdateText) el.lastUpdateText.textContent = fmtTime(d.last_updated);
    if (el.clockBadge && d.last_updated) {
      el.clockBadge.title = `Canlı akış aktif · Son veri güncelleme: ${fmtTime(d.last_updated)}`;
    }
    const isAdm = d.role === "admin";
    state.isAdmin = isAdm;
    const navUsersTab = document.getElementById("navUsersTab");
    if (navUsersTab) navUsersTab.classList.toggle("hidden", !isAdm);
    const mnavUsersTab = document.getElementById("mnavUsersTab");
    if (mnavUsersTab) mnavUsersTab.classList.toggle("hidden", !isAdm);
    const dhPill = document.getElementById("dataHealthBtn");
    if (dhPill) dhPill.classList.toggle("hidden", !isAdm);
    const ac = d.active_alarm_count || 0;
    el.navAlarmBadge.textContent = ac;
    el.navAlarmBadge.classList.toggle("hidden", ac === 0);
    applyVerifyBadge(d.crosscheck_summary);
    applyAutoUi(d.auto, Boolean(d.refreshing || d.crypto_running || d.analysis_running));
    renderFilterBars();
    updateScopes();
    return true;
  }

  async function fetchMeta() {
    const res = await apiFetch("/api/meta", {}, 4);
    if (!res || !res.ok || !isJsonResponse(res)) return false;
    const d = await res.json();
    return applyMetaPayload(d);
  }

  async function fetchSummaryStrip() {
    const res = await apiFetch("/api/assets?category=all&q=", {}, 4);
    if (!res || !res.ok || !isJsonResponse(res)) return false;
    const d = await res.json();
    return applySummaryPayload(d);
  }

  function applySummaryPayload(d) {
    if (!d) return false;
    state.allAssets = d.items || [];
    populateAssetSelects();
    const map = new Map(state.allAssets.map((x) => [x.symbol, x]));
    function miniBenchSpark(values, chg) {
      const sp = Array.isArray(values) ? values.map(Number).filter((v) => Number.isFinite(v)) : [];
      if (sp.length < 2) return "";
      const W = 54, H = 20, pad = 2;
      const mn = Math.min(...sp), mx = Math.max(...sp), span = Math.max(1e-9, mx - mn);
      const pts = sp.map((v, i) => {
        const x = pad + (i / (sp.length - 1)) * (W - pad * 2);
        const y = H - pad - ((v - mn) / span) * (H - pad * 2);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      }).join(" ");
      const col = Number(chg || 0) >= 0 ? "#0ecb81" : "#f6465d";
      return `<svg class="sum-spark" viewBox="0 0 ${W} ${H}" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="${col}" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
    }

    el.summaryStrip.innerHTML = SUMMARY_SYMBOLS.map((s) => map.get(s)).filter(Boolean).map((c) => {
      const dir = c.change_pct > 0.0001 ? "is-up" : c.change_pct < -0.0001 ? "is-down" : "";
      return `
      <button type="button" class="summary-card ${dir}" data-symbol="${esc(c.symbol)}">
        <div class="sum-top">
          <div class="sum-title-wrap">
            <span class="sum-sym">${esc(displayShortSymbol(c))}</span>
            <span class="sum-label">${esc(c.name)}</span>
          </div>
          <span class="sum-chg ${chgCls(c.change_pct)}">${fmtPct(c.change_pct)}</span>
        </div>
        <div class="sum-bottom">
          <div class="sum-price">${fmtPrice(c.price, c.currency)}</div>
          ${miniBenchSpark(c.sparkline, c.change_pct)}
        </div>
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

    // Günün En Çok Yükselen / Düşen kompakt paneli
    if (el.moversBar) {
      const valid = state.allAssets.filter((x) => x.change_pct !== null && !Number.isNaN(Number(x.change_pct)));
      const gainers = [...valid].sort((a, b) => b.change_pct - a.change_pct).slice(0, 3);
      const losers = [...valid].sort((a, b) => a.change_pct - b.change_pct).slice(0, 3);
      const moverRow = (x, isUp) => {
        const lbl = displayShortSymbol(x);
        return `<button type="button" class="mover-pill mkt-mover-item" data-mv="${esc(x.symbol)}" title="${esc(x.name || x.symbol)} · ${fmtPrice(x.price, x.currency)}">
          <span class="mv-sym">${esc(lbl)}</span>
          <span class="mv-pct ${isUp ? "up-t" : "dn-t"}">${fmtPct(x.change_pct)}</span>
        </button>`;
      };
      el.moversBar.innerHTML = `
        <div class="movers-group mkt-mover-col">
          <div class="movers-label up-t">▲ En Çok Yükselen</div>
          <div class="mkt-mover-list">${gainers.map((x) => moverRow(x, true)).join("")}</div>
        </div>
        <div class="movers-group mkt-mover-col">
          <div class="movers-label dn-t">▼ En Çok Düşen</div>
          <div class="mkt-mover-list">${losers.map((x) => moverRow(x, false)).join("")}</div>
        </div>`;
      el.moversBar.querySelectorAll(".mover-pill").forEach((b) => b.addEventListener("click", () => openQuickDrawer(b.dataset.mv)));
    }

    renderAiMarketPulse(map);
    if (state.view === "news") {
      updateConverter();
      updateAiDailyBrief();
    }
    return true;
  }

  function computeMarketRegimeStats() {
    const valid = state.allAssets.filter((x) => x.change_pct !== null && !Number.isNaN(Number(x.change_pct)));
    const up = valid.filter((x) => x.change_pct > 0.05).length;
    const dn = valid.filter((x) => x.change_pct < -0.05).length;
    const flat = Math.max(0, valid.length - up - dn);
    const total = Math.max(1, valid.length);
    const breadthPct = (up / total) * 100;
    const vixObj = state.allAssets.find((x) => x.symbol === "VIX");
    const vix = vixObj && vixObj.price != null ? Number(vixObj.price) : null;
    const btcObj = state.allAssets.find((x) => x.symbol === "BTC");
    const btcChg = btcObj && btcObj.change_pct != null ? Number(btcObj.change_pct) : 0;

    // Şeffaf 0-100 AI Piyasa Nabzı Skoru (Genişlik %60 + VIX %25 + BTC momentum %15)
    let score = breadthPct * 0.65;
    if (vix != null) {
      const vixScore = vix <= 14 ? 90 : vix <= 18 ? 72 : vix <= 24 ? 48 : vix <= 30 ? 28 : 12;
      score += vixScore * 0.22;
    } else {
      score += 50 * 0.22;
    }
    const btcScore = Math.max(10, Math.min(90, 50 + btcChg * 6));
    score += btcScore * 0.13;
    score = Math.max(0, Math.min(100, Math.round(score)));

    let label = "Dengeli", col = "#fcd535", note = "Piyasada yükselen ve düşen varlıklar dengede — seçici hareket edip stop koymak en sağlıklısı.";
    if (score >= 70) { label = "Güçlü İştah"; col = "#0ecb81"; note = "Alıcılar piyasaya hakim. Fırsatlar bol ama tepeden kovalamamaya dikkat et."; }
    else if (score >= 56) { label = "Ilımlı Pozitif"; col = "#34e09b"; note = "Çoğu varlık yeşil bölgede; trend yönünde kademeli takip uygun."; }
    else if (score <= 28) { label = "Aşırı Korku"; col = "#f6465d"; note = "Geniş çaplı satış baskısı var. Nakit koruması ve sabır öncelikli."; }
    else if (score <= 44) { label = "Temkinli / Korku"; col = "#fb7185"; note = "Satıcılar biraz daha baskın; dönüş onayı olmadan acele etme."; }

    // Kategori bazlı ortalama değişim
    const catStats = {};
    for (const a of valid) {
      const c = a.primary_category || "diger";
      if (!catStats[c]) catStats[c] = { sum: 0, n: 0 };
      catStats[c].sum += Number(a.change_pct || 0);
      catStats[c].n += 1;
    }
    const catAvg = Object.entries(catStats).map(([k, v]) => ({
      key: k,
      label: CAT_LABELS[k] || k,
      avg: v.sum / v.n,
      n: v.n,
    })).sort((a, b) => b.avg - a.avg);

    return { up, dn, flat, total: valid.length, breadthPct, vix, btcChg, score, label, col, note, catAvg };
  }

  function renderAiMarketPulse() {
    if (!el.aiMarketPulseBar || !state.allAssets.length) return;
    const s = computeMarketRegimeStats();
    const upW = ((s.up / Math.max(1, s.total)) * 100).toFixed(1);
    const flW = ((s.flat / Math.max(1, s.total)) * 100).toFixed(1);
    const dnW = ((s.dn / Math.max(1, s.total)) * 100).toFixed(1);
    const lead = s.catAvg[0];
    const lag = s.catAvg[s.catAvg.length - 1];
    const r = 21, circ = 2 * Math.PI * r;
    const dashOff = (circ * (1 - s.score / 100)).toFixed(1);
    el.aiMarketPulseBar.innerHTML = `
      <div class="pulse-left" style="--pulse-col:${s.col}">
        <div class="pulse-gauge" aria-label="Piyasa Nabzı ${s.score}">
          <svg viewBox="0 0 52 52">
            <circle cx="26" cy="26" r="${r}" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="4"/>
            <circle cx="26" cy="26" r="${r}" fill="none" stroke="${s.col}" stroke-width="4" stroke-linecap="round"
              stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${dashOff}" transform="rotate(-90 26 26)"/>
          </svg>
          <span>${s.score}</span>
        </div>
        <div class="pulse-title-col">
          <div class="pulse-label">AI Piyasa Nabzı</div>
          <div class="pulse-state">${s.label}</div>
        </div>
      </div>
      <div class="pulse-mid">
        <div class="breadth-head">
          <span><strong class="up-t">${s.up} ↑</strong> · <span class="flat-t">${s.flat} →</span> · <strong class="dn-t">${s.dn} ↓</strong></span>
          <span class="breadth-pct-tag">%${s.breadthPct.toFixed(0)} yeşil</span>
        </div>
        <div class="breadth-track">
          <div class="breadth-up" style="width:${upW}%"></div>
          <div class="breadth-flat" style="width:${flW}%"></div>
          <div class="breadth-dn" style="width:${dnW}%"></div>
        </div>
        <div class="pulse-note">${esc(s.note)}</div>
      </div>
      <div class="pulse-right">
        ${s.vix != null ? `<span class="pulse-pill">VIX ${s.vix.toFixed(1)}</span>` : ""}
        ${lead ? `<span class="pulse-pill up-t">▲ ${esc(lead.label)} ${fmtPct(lead.avg)}</span>` : ""}
        ${lag && lag !== lead ? `<span class="pulse-pill dn-t">▼ ${esc(lag.label)} ${fmtPct(lag.avg)}</span>` : ""}
      </div>`;
  }

  function heatBg(pct) {
    const v = Number(pct);
    if (pct === null || Number.isNaN(v)) return "#1e293b";
    if (v >= 3.5) return "#047857";
    if (v >= 1.5) return "#065f46";
    if (v >= 0.25) return "#064e3b";
    if (v > -0.25) return "#27303f";
    if (v > -1.5) return "#5c1b24";
    if (v > -3.5) return "#7f1d1d";
    return "#991b1b";
  }

  function renderMarketHeatmap(items) {
    if (!el.marketHeatmapBody) return;
    if (el.heatmapMeta) el.heatmapMeta.textContent = `${items.length} varlık · Kutuya tıklayınca grafik & AI analiz açılır`;
    if (!items.length) {
      el.marketHeatmapBody.innerHTML = `<div class="pos-empty-card">Bu filtrede gösterilecek varlık yok.</div>`;
      return;
    }
    const groups = new Map();
    for (const it of items) {
      const cat = it.primary_category || "diger";
      if (!groups.has(cat)) groups.set(cat, []);
      groups.get(cat).push(it);
    }
    const html = Array.from(groups.entries()).map(([cat, list]) => {
      const sorted = [...list].sort((a, b) => Number(b.change_pct || -999) - Number(a.change_pct || -999));
      const tiles = sorted.map((it) => `
        <button type="button" class="hm-tile" style="background:${heatBg(it.change_pct)}" data-hm-sym="${esc(it.symbol)}" title="${esc(it.name)} (${esc(it.symbol)}) · ${fmtPrice(it.price, it.currency)}">
          <b>${esc(displayShortSymbol(it))}</b>
          <span>${fmtPct(it.change_pct)}</span>
          <small>${esc(it.name)}</small>
        </button>`).join("");
      return `<div><div class="hm-group-title"><span>${esc(CAT_LABELS[cat] || cat)}</span><span>${sorted.length} varlık</span></div><div class="hm-grid">${tiles}</div></div>`;
    }).join("");
    el.marketHeatmapBody.innerHTML = html;
    el.marketHeatmapBody.querySelectorAll("[data-hm-sym]").forEach((b) => {
      b.addEventListener("click", () => switchView("studio", b.dataset.hmSym));
    });
  }

  function renderFilterBars() {
    const baseMarketCount = state.tabs.find((t) => t.id === "all")?.count || state.allAssets.length || 203;
    const grandTotal = baseMarketCount + (state.fundsCount || 0);
    const mTabs = [
      ...state.tabs.map((t) => t.id === "all" ? { ...t, label: "Tümü", count: grandTotal } : t),
      { id: "funds", label: "Fonlar", count: state.fundsCount || 0, placeholder: "Fon kodu veya adı ara…", sepBefore: true },
      { id: "fav", label: "★ Favoriler", count: state.favorites.size, placeholder: "Favorilerde ara…" },
    ];
    const mHtml = mTabs.map((t) => `${t.sepBefore ? '<span class="filter-sep" aria-hidden="true"></span>' : ""}<button type="button" class="filter-btn ${t.id === state.category ? "active" : ""}" data-cat="${esc(t.id)}" title="${t.id === "all" ? `${baseMarketCount} canlı piyasa + ${state.fundsCount || 0} TEFAS fonu = ${grandTotal}` : (t.id === "funds" ? `TEFAS yatırım fonları (${state.fundsCount || 0} fon)` : "")}"><span>${esc(t.label)}</span><span class="count-badge">${t.count ?? 0}</span></button>`).join("");
    if (el.filterBar && el.filterBar._lastHtml !== mHtml) {
      el.filterBar.innerHTML = mHtml;
      el.filterBar._lastHtml = mHtml;
    }
    if (el.filterBar && !el.filterBar._delegated) {
      el.filterBar._delegated = true;
      el.filterBar.addEventListener("click", (e) => {
        const b = e.target.closest(".filter-btn");
        if (!b || !el.filterBar.contains(b)) return;
        state.category = b.dataset.cat;
        state.marketLimit = 50;
        if (state.category !== "yabanci") state.fSubCat = "yabanci";
        renderFilterBars();
        updateScopes();
        syncMarketFundsMode();
        if (state.category === "funds") fetchFunds();
        else fetchAssets();
      });
    }
    const fSubBar = document.getElementById("marketForeignSubBar");
    if (fSubBar) {
      fSubBar.classList.toggle("hidden", state.category !== "yabanci");
      const curSub = state.fSubCat || "yabanci";
      fSubBar.querySelectorAll(".filter-btn").forEach((x) => x.classList.toggle("active", x.dataset.fsub === curSub));
      if (!fSubBar._delegated) {
        fSubBar._delegated = true;
        fSubBar.addEventListener("click", (e) => {
          const b = e.target.closest(".filter-btn");
          if (!b || !fSubBar.contains(b)) return;
          state.fSubCat = b.dataset.fsub;
          fSubBar.querySelectorAll(".filter-btn").forEach((x) => x.classList.toggle("active", x === b));
          fetchAssets();
        });
      }
    }

    const aHtml = state.tabs.map((t) => `<button type="button" class="filter-btn ${t.id === state.aCategory ? "active" : ""}" data-cat="${esc(t.id)}"><span>${esc(t.label)}</span><span class="count-badge">${t.count ?? 0}</span></button>`).join("");
    if (el.analysisFilterBar && el.analysisFilterBar._lastHtml !== aHtml) {
      el.analysisFilterBar.innerHTML = aHtml;
      el.analysisFilterBar._lastHtml = aHtml;
    }
    if (el.analysisFilterBar && !el.analysisFilterBar._delegated) {
      el.analysisFilterBar._delegated = true;
      el.analysisFilterBar.addEventListener("click", (e) => {
        const b = e.target.closest(".filter-btn");
        if (!b || !el.analysisFilterBar.contains(b)) return;
        state.aCategory = b.dataset.cat;
        renderFilterBars();
        updateScopes();
        fetchAnalysis();
      });
    }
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
  }

  const NUMERIC_SYMBOL_LABELS = { "005930": "SAMSUNG" };
  function displayShortSymbol(it) {
    if (!it) return "";
    const sym = String(it.symbol || "").trim();
    if (NUMERIC_SYMBOL_LABELS[sym]) return NUMERIC_SYMBOL_LABELS[sym];
    if (/^\d+$/.test(sym) && it.name) {
      const first = String(it.name).replace(/\(.*?\)/g, "").trim().split(/\s+/)[0];
      if (first) return first.slice(0, 10).toUpperCase();
    }
    return sym;
  }

  function fmtCompactVol(v) {
    const n = Number(v);
    if (v === null || v === undefined || Number.isNaN(n) || n <= 0) return null;
    if (n >= 1e9) return `${(n / 1e9).toLocaleString("tr-TR", { maximumFractionDigits: 2 })} Mr`;
    if (n >= 1e6) return `${(n / 1e6).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} Mn`;
    if (n >= 1e3) return `${(n / 1e3).toLocaleString("tr-TR", { maximumFractionDigits: 0 })} B`;
    return n.toLocaleString("tr-TR", { maximumFractionDigits: 0 });
  }

  function renderAssetRows(tbody, items, emptyText) {
    const isBistMode = state.category === "bist30" || state.category === "bist100";
    const tryHead = document.getElementById("marketTryColHead");
    const tryLbl = document.getElementById("marketTryColLabel");
    const tryInd = tryHead ? tryHead.querySelector(".sort-ind") : null;
    if (tryHead) {
      if (isBistMode) {
        const hasAnyVol = items.some((x) => Number(x.volume) > 0);
        if (tryLbl) tryLbl.textContent = hasAnyVol ? "Hacim" : "Gün İçi Aralık";
        else tryHead.textContent = hasAnyVol ? "Hacim" : "Gün İçi Aralık";
        if (hasAnyVol) {
          tryHead.classList.add("sortable");
          tryHead.dataset.sort = "volume";
        } else {
          tryHead.classList.remove("sortable");
          delete tryHead.dataset.sort;
          if (tryInd) tryInd.textContent = "";
        }
      } else {
        if (tryLbl) tryLbl.textContent = "TL Karşılığı";
        else tryHead.textContent = "TL Karşılığı";
        tryHead.classList.remove("sortable");
        delete tryHead.dataset.sort;
        if (tryInd) tryInd.textContent = "";
        if (state.sortBy === "volume") { state.sortBy = "default"; state.sortDir = "asc"; }
      }
    }
    document.querySelectorAll(".data-table th.sortable").forEach((th) => {
      const ind = th.querySelector(".sort-ind");
      if (ind) ind.textContent = th.dataset.sort === state.sortBy ? (state.sortDir === "asc" ? "▲" : "▼") : "";
    });
    if (!items.length) {
      document.getElementById("marketMoreWrap")?.classList.add("hidden");
      tbody.innerHTML = `<tr><td colspan="8" class="table-message"><div class="empty-state"><div class="empty-title">${esc(emptyText)}</div><div class="empty-desc">Arama tüm genişletilmiş varlık havuzunda yapılır.</div></div></td></tr>`;
      return;
    }
    // Sayfalama: Arama yokken ilk `state.marketLimit` (varsayılan 50) satır çizilir, arama tüm havuzu getirir!
    state.lastMarketCount = items.length;
    const isSearching = Boolean(state.query && state.query.trim());
    const shownItems = isSearching ? items : items.slice(0, state.marketLimit);
    const moreWrap = document.getElementById("marketMoreWrap");
    const moreMeta = document.getElementById("marketMoreMeta");
    const moreBtn = document.getElementById("marketMoreBtn");
    if (moreWrap) {
      const remaining = items.length - shownItems.length;
      moreWrap.classList.toggle("hidden", isSearching || remaining <= 0);
      if (moreMeta) moreMeta.textContent = `${shownItems.length} / ${items.length} varlık gösteriliyor (${remaining} tane daha var)`;
      if (moreBtn) moreBtn.textContent = `Daha Fazla Göster (+${Math.min(50, remaining)})`;
    }
    function avatarCatClass(it) {
      const c = it.primary_category || "";
      if (c === "coin") return "cat-coin";
      if (c === "altin") return "cat-altin";
      if (c === "doviz") return "cat-doviz";
      if (c === "endeks") return "cat-endeks";
      if (c.startsWith("yb_") || c === "yabanci" || c === "abd") return "cat-yabanci";
      return "cat-bist";
    }
    function renderRangeCell(it) {
      const lo = Number(it.day_low), hi = Number(it.day_high), pr = Number(it.price);
      if (it.day_low == null || it.day_high == null || !Number.isFinite(lo) || !Number.isFinite(hi) || hi <= lo) {
        return `<span class="mkt-range-empty">—</span>`;
      }
      const pos = Number.isFinite(pr) ? Math.max(0, Math.min(100, ((pr - lo) / (hi - lo)) * 100)) : 50;
      return `<div class="mkt-range-wrap">
        <div class="mkt-range-nums"><span>${fmtNum(lo, it.currency)}</span><span>${fmtNum(hi, it.currency)}</span></div>
        <div class="mkt-range-track"><span class="mkt-range-fill" style="width:${pos.toFixed(1)}%"></span><span class="mkt-range-dot" style="left:${pos.toFixed(1)}%"></span></div>
      </div>`;
    }

    tbody.innerHTML = shownItems.map((it) => {
      const isFav = state.favorites.has(it.symbol);
      const prev = state.lastPrices.get(it.symbol);
      let flash = "";
      if (prev !== undefined && it.price !== null) flash = it.price > prev + 1e-9 ? "flash-up" : it.price < prev - 1e-9 ? "flash-down" : "";
      if (it.price !== null) state.lastPrices.set(it.symbol, it.price);
      const rngPlain = it.day_low != null && it.day_high != null ? `${fmtNum(it.day_low, it.currency)} – ${fmtNum(it.day_high, it.currency)}` : "—";
      let secondColCell;
      if (isBistMode) {
        const volStr = fmtCompactVol(it.volume);
        secondColCell = volStr ? `${volStr} lot` : rngPlain;
      } else {
        secondColCell = it.currency === "TRY" ? `${fmtNum(it.price, "TRY")} ₺` : it.price_try != null ? `${fmtNum(it.price_try, "TRY")} ₺` : "—";
      }
      const regionTag = (it.categories || []).includes("yb_avrupa") ? "Avrupa" : (it.categories || []).includes("yb_asya") ? "Asya" : (it.categories || []).includes("yb_abd") ? "ABD" : (CAT_LABELS[it.primary_category] || it.primary_category);
      const dispSym = displayShortSymbol(it);
      const monoLbl = dispSym.replace(/[^A-Z0-9]/gi, "").slice(0, 3).toUpperCase() || dispSym.slice(0, 2).toUpperCase();
      return `
        <tr data-symbol="${esc(it.symbol)}" class="${flash}">
          <td class="col-fav"><button type="button" class="fav-btn ${isFav ? "active" : ""}" data-fav="${esc(it.symbol)}" aria-label="Favori">${isFav ? "★" : "☆"}</button></td>
          <td>
            <div class="mkt-asset-row">
              <span class="mkt-avatar ${avatarCatClass(it)}" aria-hidden="true">${esc(monoLbl)}</span>
              <div class="asset-cell">
                <div class="asset-top"><span class="asset-symbol" title="${esc(it.symbol)}">${esc(dispSym)}</span><span class="cat-dot">${esc(regionTag)}</span></div>
                <span class="asset-name">${esc(it.name)}</span>
              </div>
            </div>
          </td>
          <td class="num"><span class="price-main">${fmtNum(it.price, it.currency)}</span><span class="price-curr">${esc(currSym(it.currency))}</span></td>
          <td class="num hide-sm mkt-sub-num">${secondColCell}</td>
          <td class="num"><span class="change-pill ${chgCls(it.change_pct)}">${fmtPct(it.change_pct)}</span></td>
          <td class="num range-cell hide-md">${renderRangeCell(it)}</td>
          <td class="col-spark hide-md">${sparkSvg(it.sparkline, it.change_pct)}</td>
          <td class="col-action"><div class="row-actions-group"><button type="button" class="mini-ai-btn" data-ai-sym="${esc(it.symbol)}" title="${esc(dispSym)} için AI Teknik Analizi çalıştır">✦ AI</button><button type="button" class="mini-chart-btn">Grafik</button></div></td>
        </tr>`;
    }).join("");
    tbody.querySelectorAll("tr[data-symbol]").forEach((tr) => tr.addEventListener("click", (e) => {
      if (e.target.closest(".fav-btn") || e.target.closest(".mini-ai-btn")) return;
      if (e.target.closest(".mini-chart-btn")) { switchView("studio", tr.dataset.symbol); return; }
      openQuickDrawer(tr.dataset.symbol);
    }));
    tbody.querySelectorAll(".mini-ai-btn").forEach((b) => b.addEventListener("click", (e) => { e.stopPropagation(); switchView("studio", b.dataset.aiSym, true); }));
    tbody.querySelectorAll(".fav-btn").forEach((b) => b.addEventListener("click", (e) => {
      e.stopPropagation();
      const s = b.dataset.fav;
      const adding = !state.favorites.has(s);
      if (adding) state.favorites.add(s); else state.favorites.delete(s);
      saveFavorites();
      b.classList.toggle("active", adding);
      b.textContent = adding ? "★" : "☆";
      renderFilterBars();
      showToast(adding ? `${s} favorilere eklendi.` : `${s} favorilerden çıkarıldı.`);
      if (state.category === "fav") fetchAssets();
    }));
  }

  function fundFavKey(code) { return `FUND:${String(code || "").toUpperCase()}`; }
  function renderUnifiedFundsSection(fundItems, totalFound, qTrim) {
    if (!el.unifiedFundsCard || !el.unifiedFundsTbody) return;
    const allowedCat = state.category === "all" || state.category === "fav";
    if (!allowedCat || !fundItems.length) {
      el.unifiedFundsCard.classList.add("hidden");
      return;
    }
    el.unifiedFundsCard.classList.remove("hidden");
    const shown = fundItems.slice(0, (qTrim || state.category === "fav") ? 60 : 12);
    el.unifiedFundsMeta.textContent = state.category === "fav"
      ? `${totalFound} favori fon`
      : (qTrim
        ? `${totalFound} eşleşen fon${totalFound > shown.length ? ` (ilk ${shown.length} gösteriliyor)` : ""}`
        : `${totalFound} fondan öne çıkan ${shown.length} tanesi`);
    el.unifiedFundsTbody.innerHTML = shown.map((f) => {
      const r1m = f.returns ? f.returns["1m"] : null;
      const r1y = f.returns ? f.returns["1y"] : null;
      const rb = riskBadgeInfo(f.risk_level);
      const catLabel = FUND_CAT_LABELS[f.category] || f.category || "—";
      const invStr = f.investor_count ? Number(f.investor_count).toLocaleString("tr-TR") : "—";
      const inCmp = state.fundCompareCodes.includes(f.code);
      const isFav = state.favorites.has(fundFavKey(f.code));
      return `<tr class="fund-row" data-fundcode="${esc(f.code)}">
        <td class="col-fav"><button type="button" class="fav-btn ${isFav ? "active" : ""}" data-fav-fund="${esc(f.code)}" title="Favoriye ekle / çıkar">${isFav ? "★" : "☆"}</button></td>
        <td>
          <div class="fund-name-cell">
            <div class="fund-sym-line"><span class="fund-sym">${esc(f.code)}</span></div>
            <span class="fund-subname" title="${esc(f.name)}">${esc(f.name)}</span>
          </div>
        </td>
        <td class="hide-sm"><span class="fund-cat-pill">${esc(catLabel)}</span></td>
        <td class="num mono">${fmtFundPrice(f.price)}</td>
        <td class="num mono ${r1m !== null && r1m !== undefined ? chgCls(r1m) : ""}">${r1m !== null && r1m !== undefined ? fmtPct(r1m) : "—"}</td>
        <td class="num mono ${r1y !== null && r1y !== undefined ? chgCls(r1y) : ""}">${r1y !== null && r1y !== undefined ? fmtPct(r1y) : "—"}</td>
        <td class="num mono hide-md">${invStr}</td>
        <td class="num hide-sm"><span class="fund-risk-badge ${rb.cls}">${rb.label}</span></td>
        <td class="col-action" style="white-space:nowrap">
          <button type="button" class="ghost-btn btn-cmp-chip ${inCmp ? "active" : ""}" data-cmpcode="${esc(f.code)}" title="Karşılaştırmaya ekle/çıkar">${inCmp ? "✓" : "⇄"}</button>
          <button type="button" class="ghost-btn" style="padding:4px 9px;font-size:11px">İncele</button>
        </td>
      </tr>`;
    }).join("");
    el.unifiedFundsTbody.querySelectorAll(".fund-row").forEach((tr) => {
      tr.addEventListener("click", (e) => {
        const favBtn = e.target.closest("[data-fav-fund]");
        if (favBtn) {
          e.stopPropagation();
          const fk = fundFavKey(favBtn.dataset.favFund);
          state.favorites.has(fk) ? state.favorites.delete(fk) : state.favorites.add(fk);
          saveFavorites();
          renderFilterBars();
          fetchAssets();
          return;
        }
        const cmpBtn = e.target.closest(".btn-cmp-chip");
        if (cmpBtn) { e.stopPropagation(); toggleFundCompareCode(cmpBtn.dataset.cmpcode); return; }
        openFundModal(tr.dataset.fundcode, false);
      });
    });
  }

  function renderTableSkeleton(tbody, rows = 8) {
    if (!tbody) return;
    tbody.innerHTML = Array.from({ length: rows }).map(() => `
      <tr class="skel-row">
        <td><span class="skel-bar" style="width:16px"></span></td>
        <td><span class="skel-bar" style="width:110px"></span></td>
        <td class="num"><span class="skel-bar" style="width:72px"></span></td>
        <td class="num hide-sm"><span class="skel-bar" style="width:68px"></span></td>
        <td class="num"><span class="skel-bar" style="width:52px"></span></td>
        <td class="num hide-md"><span class="skel-bar" style="width:86px"></span></td>
        <td class="hide-md"><span class="skel-bar" style="width:78px;height:18px"></span></td>
        <td class="num"><span class="skel-bar" style="width:84px;height:20px"></span></td>
      </tr>`).join("");
  }

  function parseSmartQuery(raw) {
    const q = normTr(raw || "");
    if (!q) return null;
    let cat = null;
    let catLabel = "";
    if (/\b(coin|coinler|kripto|kriptolar)\b/.test(q)) { cat = "coin"; catLabel = "Coin"; }
    else if (/\bbist\s*30\b/.test(q)) { cat = "bist30"; catLabel = "BIST 30"; }
    else if (/\b(bist|hisse|hisseler|borsa)\b/.test(q)) { cat = "bist100"; catLabel = "BIST 100"; }
    else if (/\b(altin|altinlar|gumus|maden|emtia)\b/.test(q)) { cat = "altin"; catLabel = "Altın & Maden"; }
    else if (/\b(doviz|kur|kurlar|dolar|euro|fx)\b/.test(q)) { cat = "doviz"; catLabel = "Döviz"; }
    else if (/\b(abd|amerika|nasdaq|wall street)\b/.test(q)) { cat = "yb_abd"; catLabel = "ABD"; }
    else if (/\b(avrupa|almanya|ingiltere)\b/.test(q)) { cat = "yb_avrupa"; catLabel = "Avrupa"; }
    else if (/\b(asya|japonya|kore|cin)\b/.test(q)) { cat = "yb_asya"; catLabel = "Asya"; }
    else if (/\b(yabanci|yabancilar|kuresel|global)\b/.test(q)) { cat = "yabanci"; catLabel = "Yabancı"; }
    else if (/\b(endeks|endeksler)\b/.test(q)) { cat = "endeks"; catLabel = "Endeks"; }

    let dir = null;
    let sortMode = null;
    if (/\ben\s*cok\s*(yukselen|kazandiran|artan)\b/.test(q)) { dir = "up"; sortMode = "desc"; }
    else if (/\ben\s*cok\s*(dusen|kaybettiren|azalan)\b/.test(q)) { dir = "down"; sortMode = "asc"; }
    else if (/\b(yukselen|yukselis|pozitif|yesil|artan|kar|kazandiran)\b/.test(q)) { dir = "up"; }
    else if (/\b(dusen|dusus|negatif|kirmizi|azalan|zarar|kaybettiren|eksi)\b/.test(q)) { dir = "down"; }

    let minPct = null, maxPct = null;
    // Örn: "%3 üstü", "3% üzeri", ">3", "%-2 altı", "<-2", "%2 altı"
    const mOver = q.match(/(?:%\s*([+-]?\d+(?:[.,]\d+)?)|([+-]?\d+(?:[.,]\d+)?)\s*%)\s*(?:ustu|uzeri|fazla|yukari|buyuk|\+)/);
    const mUnder = q.match(/(?:%\s*([+-]?\d+(?:[.,]\d+)?)|([+-]?\d+(?:[.,]\d+)?)\s*%)\s*(?:alti|asagi|az|kucuk|-)/);
    const mSymGt = q.match(/(?:>|>=)\s*%?\s*([+-]?\d+(?:[.,]\d+)?)/);
    const mSymLt = q.match(/(?:<|<=)\s*%?\s*([+-]?\d+(?:[.,]\d+)?)/);
    if (mOver) minPct = parseFloat((mOver[1] || mOver[2]).replace(",", "."));
    else if (mSymGt) minPct = parseFloat(mSymGt[1].replace(",", "."));
    if (mUnder) maxPct = parseFloat((mUnder[1] || mUnder[2]).replace(",", "."));
    else if (mSymLt) maxPct = parseFloat(mSymLt[1].replace(",", "."));

    // Sadece doğal dil niyeti varsa aktif et (normal sembol aramalarını bozma!)
    if (!dir && minPct === null && maxPct === null && !(cat && q.includes(" "))) return null;
    if (!dir && minPct === null && maxPct === null && q.length <= 5) return null;

    const tags = [];
    if (catLabel) tags.push(catLabel);
    if (minPct !== null) tags.push(`Değişim ≥ ${minPct > 0 ? "+" : ""}%${minPct}`);
    else if (maxPct !== null) tags.push(`Değişim ≤ %${maxPct}`);
    else if (dir === "up") tags.push("Yükselenler (> %0)");
    else if (dir === "down") tags.push("Düşenler (< %0)");
    if (sortMode === "desc") tags.push("En Yüksek→Düşük");
    if (sortMode === "asc") tags.push("En Düşük→Yüksek");

    return { cat, dir, minPct, maxPct, sortMode, label: tags.join(" · ") };
  }

  function applySmartQuery(list, smart) {
    let out = list.filter((it) => {
      if (smart.cat) {
        const cats = it.categories || [];
        if (it.primary_category !== smart.cat && !cats.includes(smart.cat)) return false;
      }
      const chg = Number(it.change_pct);
      if (it.change_pct === null || Number.isNaN(chg)) return false;
      if (smart.minPct !== null && chg < smart.minPct) return false;
      if (smart.maxPct !== null && chg > smart.maxPct) return false;
      if (smart.minPct === null && smart.maxPct === null) {
        if (smart.dir === "up" && chg <= 0) return false;
        if (smart.dir === "down" && chg >= 0) return false;
      }
      return true;
    });
    if (smart.sortMode === "desc" || smart.dir === "up" || smart.minPct !== null) {
      out.sort((a, b) => Number(b.change_pct || 0) - Number(a.change_pct || 0));
    } else if (smart.sortMode === "asc" || smart.dir === "down" || smart.maxPct !== null) {
      out.sort((a, b) => Number(a.change_pct || 0) - Number(b.change_pct || 0));
    }
    return out;
  }

  function calcAssetAnalytics(it) {
    const sp = Array.isArray(it.sparkline) ? it.sparkline.map(Number).filter((v) => Number.isFinite(v) && v > 0) : [];
    let periodPct = null;
    let volatility = null;
    if (sp.length >= 2) {
      periodPct = ((sp[sp.length - 1] - sp[0]) / sp[0]) * 100;
      const rets = [];
      for (let i = 1; i < sp.length; i++) rets.push(((sp[i] - sp[i - 1]) / sp[i - 1]) * 100);
      const mean = rets.reduce((a, b) => a + b, 0) / rets.length;
      const variance = rets.reduce((a, b) => a + (b - mean) ** 2, 0) / rets.length;
      volatility = Math.sqrt(variance);
    }
    const lo = Number(it.day_low), hi = Number(it.day_high), pr = Number(it.price);
    const hasRange = Number.isFinite(lo) && Number.isFinite(hi) && hi > lo && Number.isFinite(pr);
    const rangePos = hasRange ? Math.max(0, Math.min(100, ((pr - lo) / (hi - lo)) * 100)) : 50;
    const chg = Number(it.change_pct || 0);
    // 0-100 basit trend gücü (günlük momentum %45 + dönem trendi %35 + gün içi konum %20)
    let trend = 50 + chg * 5.2 + (periodPct != null ? periodPct * 2.1 : 0) + (hasRange ? (rangePos - 50) * 0.28 : 0);
    trend = Math.max(5, Math.min(98, Math.round(trend)));
    return { periodPct, volatility, hasRange, rangePos, trend };
  }

  function buildShortAiNote(it, stx) {
    const name = displayShortSymbol(it);
    const chg = Number(it.change_pct || 0);
    const parts = [];
    if (chg >= 2.5) parts.push(`${name} bugün güçlü alıcı ilgisiyle (${fmtPct(chg)}) pozitif ayrışıyor.`);
    else if (chg > 0.2) parts.push(`${name} bugün ılımlı yukarı yönlü (${fmtPct(chg)}) seyrediyor.`);
    else if (chg <= -2.5) parts.push(`${name} bugün belirgin satış baskısı (${fmtPct(chg)}) altında.`);
    else if (chg < -0.2) parts.push(`${name} bugün hafif negatif (${fmtPct(chg)}) bölgede hareket ediyor.`);
    else parts.push(`${name} bugün yatay ve dengeli bir görünüm sergiliyor.`);

    if (stx.hasRange) {
      if (stx.rangePos >= 78) parts.push("Fiyat gün içi zirveye yakın (momentum güçlü, kâr satışı ihtimaline dikkat).");
      else if (stx.rangePos <= 22) parts.push("Fiyat gün içi dip bölgesinde (tepki arayışı veya zayıflık izlenmeli).");
      else parts.push("Fiyat gün içi aralığın orta bandında dengeleniyor.");
    }
    if (stx.volatility != null) {
      parts.push(stx.volatility >= 2.5 ? "Oynaklık yüksek; pozisyon boyutunu küçük tutmak güvenli olur." : "Oynaklık görece kontrollü.");
    }
    return parts.join(" ");
  }

  function bigSparkSvg(values, changePct) {
    const sp = Array.isArray(values) ? values.map(Number).filter((v) => Number.isFinite(v)) : [];
    if (sp.length < 2) return `<div style="color:var(--text-dim);font-size:12px;text-align:center;padding:24px 0">Trend grafiği için yeterli veri yok.</div>`;
    const W = 340, H = 96, pad = 6;
    const mn = Math.min(...sp), mx = Math.max(...sp), span = Math.max(1e-9, mx - mn);
    const pts = sp.map((v, i) => {
      const x = pad + (i / (sp.length - 1)) * (W - pad * 2);
      const y = H - pad - ((v - mn) / span) * (H - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const up = Number(changePct || 0) >= 0;
    const col = up ? "#0ecb81" : "#f6465d";
    const fill = up ? "rgba(14,203,129,0.22)" : "rgba(246,70,93,0.22)";
    const lastPt = pts[pts.length - 1].split(",");
    const area = `M ${pad},${H - pad} L ${pts.join(" L ")} L ${W - pad},${H - pad} Z`;
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:96px;display:block">
      <defs><linearGradient id="drSparkGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${fill}"/><stop offset="100%" stop-color="rgba(0,0,0,0)"/></linearGradient></defs>
      <path d="${area}" fill="url(#drSparkGrad)"/>
      <polyline points="${pts.join(" ")}" fill="none" stroke="${col}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>
      <circle cx="${lastPt[0]}" cy="${lastPt[1]}" r="3.6" fill="${col}"/>
    </svg>`;
  }

  function closeQuickDrawer() {
    state.drawerSymbol = null;
    document.getElementById("quickPreviewDrawer")?.classList.add("hidden");
    document.getElementById("quickPreviewBackdrop")?.classList.add("hidden");
  }

  function openQuickDrawer(symbol) {
    const it = state.allAssets.find((x) => x.symbol === symbol);
    if (!it) { switchView("studio", symbol); return; }
    state.drawerSymbol = symbol;
    const dr = document.getElementById("quickPreviewDrawer");
    const bd = document.getElementById("quickPreviewBackdrop");
    const head = document.getElementById("drawerHeadInfo");
    const body = document.getElementById("drawerBody");
    const favBtn = document.getElementById("drawerFavBtn");
    if (!dr || !bd || !body) return;
    const disp = displayShortSymbol(it);
    const catLbl = CAT_LABELS[it.primary_category] || it.primary_category || "";
    const isFav = state.favorites.has(it.symbol);
    if (head) head.innerHTML = `<div class="drawer-sym">${esc(disp)} <span class="cat-dot">${esc(catLbl)}</span></div><div class="drawer-name">${esc(it.name)} ${disp !== it.symbol ? `· ${esc(it.symbol)}` : ""}</div>`;
    if (favBtn) { favBtn.classList.toggle("active", isFav); favBtn.textContent = isFav ? "★" : "☆"; }
    const stx = calcAssetAnalytics(it);
    const tryTxt = it.currency === "TRY" ? `${fmtNum(it.price, "TRY")} ₺` : (it.price_try != null ? `${fmtNum(it.price_try, "TRY")} ₺` : "—");
    const volTxt = fmtCompactVol(it.volume);
    body.innerHTML = `
      <div class="drawer-price-card">
        <div class="drawer-price-main">${fmtPrice(it.price, it.currency)}</div>
        <div class="drawer-price-sub">
          <span>TL Karşılığı: <b style="color:#e2e8f0">${tryTxt}</b></span>
          <span class="change-pill ${chgCls(it.change_pct)}">${fmtPct(it.change_pct)}</span>
        </div>
      </div>
      ${stx.hasRange ? `<div class="drawer-range-box">
        <div class="drawer-range-labels"><span>Dip: ${fmtNum(it.day_low, it.currency)}</span><span>Gün İçi %${stx.rangePos.toFixed(0)}</span><span>Zirve: ${fmtNum(it.day_high, it.currency)}</span></div>
        <div class="drawer-range-track"><div class="drawer-range-dot" style="left:${stx.rangePos.toFixed(1)}%"></div></div>
      </div>` : ""}
      <div class="drawer-spark-box">
        <div class="drawer-range-labels" style="margin-bottom:4px"><span>Mini Trend Grafiği</span><span>${stx.periodPct != null ? `Dönem: ${fmtPct(stx.periodPct)}` : ""}</span></div>
        ${bigSparkSvg(it.sparkline, it.change_pct)}
      </div>
      <div class="drawer-metrics-grid">
        <div class="drawer-metric"><span>Trend Gücü</span><strong style="color:${stx.trend >= 60 ? "#0ecb81" : stx.trend <= 40 ? "#f6465d" : "#fcd535"}">${stx.trend} / 100</strong></div>
        <div class="drawer-metric"><span>Volatilite</span><strong>${stx.volatility != null ? `%${stx.volatility.toFixed(2)}` : "—"}</strong></div>
        <div class="drawer-metric"><span>Önceki Kapanış</span><strong>${it.prev_close != null ? fmtPrice(it.prev_close, it.currency) : "—"}</strong></div>
        <div class="drawer-metric"><span>Hacim</span><strong>${volTxt ? `${volTxt}` : "—"}</strong></div>
      </div>
      <div class="drawer-ai-box">
        <div class="brief-tag" style="display:inline-block">✦ AI HIZLI ÖZET</div>
        <p>${esc(buildShortAiNote(it, stx))}</p>
      </div>`;
    bd.classList.remove("hidden");
    dr.classList.remove("hidden");
  }

  function populateCompareSelects(defA, defB) {
    const selA = document.getElementById("cmpSelectA");
    const selB = document.getElementById("cmpSelectB");
    if (!selA || !selB || !state.allAssets.length) return;
    const opts = [...state.allAssets]
      .sort((a, b) => displayShortSymbol(a).localeCompare(displayShortSymbol(b), "tr"))
      .map((a) => `<option value="${esc(a.symbol)}">${esc(displayShortSymbol(a))} — ${esc(a.name)}</option>`)
      .join("");
    selA.innerHTML = opts;
    selB.innerHTML = opts;
    const has = (s) => state.allAssets.some((x) => x.symbol === s);
    selA.value = has(defA) ? defA : (has("BTC") ? "BTC" : state.allAssets[0].symbol);
    selB.value = has(defB) ? defB : (has("GAU/TRY") ? "GAU/TRY" : (has("ASELS") ? "ASELS" : state.allAssets[Math.min(1, state.allAssets.length - 1)].symbol));
  }

  function renderAiCompare() {
    const selA = document.getElementById("cmpSelectA");
    const selB = document.getElementById("cmpSelectB");
    const body = document.getElementById("cmpBody");
    if (!selA || !selB || !body) return;
    const a = state.allAssets.find((x) => x.symbol === selA.value);
    const b = state.allAssets.find((x) => x.symbol === selB.value);
    if (!a || !b) { body.innerHTML = `<div class="pos-empty-card">Karşılaştırılacak varlıklar yükleniyor…</div>`; return; }
    const sa = calcAssetAnalytics(a);
    const sb = calcAssetAnalytics(b);
    const winA = sa.trend > sb.trend;
    const winB = sb.trend > sa.trend;
    const card = (it, stx, isWin) => {
      const disp = displayShortSymbol(it);
      const tryTxt = it.currency === "TRY" ? `${fmtNum(it.price, "TRY")} ₺` : (it.price_try != null ? `${fmtNum(it.price_try, "TRY")} ₺` : "—");
      return `<div class="cmp-card ${isWin ? "is-winner" : ""}">
        <div class="cmp-card-head">
          <div>
            <strong style="font-size:16px;color:#f8fafc">${esc(disp)}</strong>
            <div style="font-size:11px;color:var(--text-muted)">${esc(it.name)}</div>
          </div>
          ${isWin ? `<span class="cmp-win-tag">Güçlü Trend</span>` : `<span class="cat-dot">${esc(CAT_LABELS[it.primary_category] || "")}</span>`}
        </div>
        <div class="cmp-stat-row"><span>Güncel Fiyat</span><strong>${fmtPrice(it.price, it.currency)}</strong></div>
        <div class="cmp-stat-row"><span>TL Karşılığı</span><strong>${tryTxt}</strong></div>
        <div class="cmp-stat-row"><span>Günlük Değişim</span><strong class="${chgCls(it.change_pct)}">${fmtPct(it.change_pct)}</strong></div>
        <div class="cmp-stat-row"><span>Kısa Dönem (Trend)</span><strong class="${chgCls(stx.periodPct)}">${stx.periodPct != null ? fmtPct(stx.periodPct) : "—"}</strong></div>
        <div class="cmp-stat-row"><span>Gün İçi Aralık</span><strong>${stx.hasRange ? `${fmtNum(it.day_low, it.currency)} – ${fmtNum(it.day_high, it.currency)}` : "—"}</strong></div>
        <div class="cmp-stat-row"><span>Volatilite (Risk)</span><strong>${stx.volatility != null ? `%${stx.volatility.toFixed(2)}` : "—"}</strong></div>
        <div class="cmp-stat-row"><span>Trend Gücü</span><strong style="color:${stx.trend >= 60 ? "#0ecb81" : stx.trend <= 40 ? "#f6465d" : "#fcd535"}">${stx.trend} / 100</strong></div>
      </div>`;
    };
    const nA = displayShortSymbol(a), nB = displayShortSymbol(b);
    const momLine = sa.trend === sb.trend
      ? `<b>${esc(nA)}</b> ve <b>${esc(nB)}</b> şu an benzer trend gücüne (${sa.trend}/100) sahip.`
      : `Trend gücü bakımından <b>${esc(winA ? nA : nB)}</b> (${Math.max(sa.trend, sb.trend)}/100), <b>${esc(winA ? nB : nA)}</b> (${Math.min(sa.trend, sb.trend)}/100) karşısında daha güçlü bir momentum sergiliyor.`;
    let volLine = "İki varlığın da kısa dönem oynaklığı dengeli görünüyor.";
    if (sa.volatility != null && sb.volatility != null) {
      const moreVol = sa.volatility > sb.volatility ? nA : nB;
      const lessVol = sa.volatility > sb.volatility ? nB : nA;
      volLine = `Risk / oynaklık tarafında <b>${esc(moreVol)}</b> daha dalgalı (%${Math.max(sa.volatility, sb.volatility).toFixed(2)}), <b>${esc(lessVol)}</b> ise daha sakin (%${Math.min(sa.volatility, sb.volatility).toFixed(2)}) hareket ediyor.`;
    }
    const chgDiff = Number(a.change_pct || 0) - Number(b.change_pct || 0);
    const dayLine = Math.abs(chgDiff) < 0.2
      ? `Günlük performansta ikisi neredeyse başa baş.`
      : `Bugün <b>${esc(chgDiff > 0 ? nA : nB)}</b>, rakibine göre <b>%${Math.abs(chgDiff).toFixed(2)} puan</b> daha iyi günlük performans gösterdi.`;
    body.innerHTML = `<div class="cmp-grid">${card(a, sa, winA)}${card(b, sb, winB)}</div>
      <div class="cmp-ai-summary">
        <span class="brief-tag">✦ AI KARŞILAŞTIRMA YORUMU</span>
        <p>${momLine} ${dayLine} ${volLine}</p>
      </div>`;
  }

  function openAiCompareModal(symA = null, symB = null) {
    const modal = document.getElementById("aiCompareModal");
    if (!modal) return;
    const isBist = state.category === "bist30" || state.category === "bist100";
    const defA = symA || (isBist ? "AKBNK" : "BTC");
    const defB = symB || (isBist ? "ASELS" : "GAU/TRY");
    populateCompareSelects(defA, defB);
    renderAiCompare();
    modal.classList.remove("hidden");
  }

  async function fetchAssets(reuseAllAssets = false) {
    const qTrim = state.query.trim();
    const smart = parseSmartQuery(qTrim);
    if (smart && state.allAssets.length > 0 && state.category !== "funds") {
      let items = applySmartQuery(state.allAssets, smart);
      if (state.category === "fav") items = items.filter((it) => state.favorites.has(it.symbol));
      const isHeat = state.marketMode === "heatmap";
      if (el.marketTableCard) el.marketTableCard.classList.toggle("hidden", isHeat);
      if (el.unifiedFundsCard) el.unifiedFundsCard.classList.add("hidden");
      if (el.marketHeatmapCard) el.marketHeatmapCard.classList.toggle("hidden", !isHeat);
      if (el.resultCountText) el.resultCountText.textContent = `✦ ${smart.label} · ${items.length} sonuç`;
      if (isHeat) renderMarketHeatmap(items);
      else renderAssetRows(el.marketTbody, items, `"${qTrim}" filtresine uyan varlık bulunamadı`);
      return;
    }

    const reqCat = state.category === "fav"
      ? "all"
      : (state.category === "yabanci" ? (state.fSubCat || "yabanci") : state.category);
    const p = new URLSearchParams({ category: reqCat, q: state.category === "fav" ? "" : state.query, sort: state.sortBy, dir: state.sortDir });

    let items = [];
    let fundItems = [];
    const canReuseAssets = reuseAllAssets && reqCat === "all" && !qTrim && state.sortBy === "default" && state.allAssets.length > 0;
    if (!canReuseAssets && state.marketMode === "table" && state.category !== "funds") {
      renderTableSkeleton(el.marketTbody, 8);
    }

    if (state.category === "all" || state.category === "fav") {
      const canReuseFunds = !qTrim && Array.isArray(state.allFundsCache) && state.allFundsCacheVer === state.fundsVersion;
      const deferFundsInBg = state.category === "all" && !qTrim && !canReuseFunds;
      const tasks = [];
      if (!canReuseAssets) tasks.push(fetch(`/api/assets?${p}`));
      else tasks.push(Promise.resolve(null));
      if (!canReuseFunds && !deferFundsInBg) {
        const fp = new URLSearchParams({ category: "all", q: qTrim, sort: "investor_count", dir: "desc" });
        tasks.push(fetch(`/api/funds?${fp}`));
      } else {
        tasks.push(Promise.resolve(null));
      }
      const [resA, resF] = await Promise.all(tasks);
      if (canReuseAssets) {
        items = state.allAssets;
      } else {
        if (!resA || !resA.ok) return;
        items = (await resA.json()).items || [];
      }
      if (canReuseFunds) {
        fundItems = state.allFundsCache;
      } else if (deferFundsInBg) {
        fundItems = Array.isArray(state.allFundsCache) ? state.allFundsCache : [];
        if (!fetchAssets._bgFundsInFlight) {
          fetchAssets._bgFundsInFlight = true;
          fetch("/api/funds?category=all&q=&sort=investor_count&dir=desc", { cache: "no-store" })
            .then((r) => (r.ok && isJsonResponse(r) ? r.json() : null))
            .then((fd) => {
              if (!fd) return;
              const fList = fd.items || [];
              state.allFundsCache = fList;
              state.allFundsCacheVer = state.fundsVersion;
              if (typeof fd.total_cached === "number" && fd.total_cached !== state.fundsCount) {
                state.fundsCount = fd.total_cached;
                renderFilterBars();
              }
              if (state.view === "markets" && state.category === "all" && !state.query.trim()) {
                const isH = state.marketMode === "heatmap";
                const grandNow = state.allAssets.length + fList.length;
                if (el.resultCountText) {
                  el.resultCountText.textContent = `${grandNow} toplam (${state.allAssets.length} piyasa · ${fList.length} fon)`;
                }
                if (!isH) renderUnifiedFundsSection(fList, fList.length, "");
              }
            })
            .catch(() => {})
            .finally(() => { fetchAssets._bgFundsInFlight = false; });
        }
      } else if (resF && resF.ok) {
        const fd = await resF.json();
        fundItems = fd.items || [];
        if (!qTrim) {
          state.allFundsCache = fundItems;
          state.allFundsCacheVer = state.fundsVersion;
        }
        if (typeof fd.total_cached === "number" && fd.total_cached !== state.fundsCount) {
          state.fundsCount = fd.total_cached;
          renderFilterBars();
        }
      }
    } else if (canReuseAssets) {
      items = state.allAssets;
    } else {
      const res = await fetch(`/api/assets?${p}`);
      if (!res.ok) return;
      items = (await res.json()).items || [];
    }

    if (state.category === "fav") {
      items = items.filter((it) => state.favorites.has(it.symbol));
      fundItems = fundItems.filter((f) => state.favorites.has(fundFavKey(f.code)));
      const qn = normTr(state.query);
      if (qn) {
        items = items.filter((it) => qn.split(/\s+/).every((t) => normTr(`${it.symbol} ${it.name}`).includes(t)));
        fundItems = fundItems.filter((f) => qn.split(/\s+/).every((t) => normTr(`${f.code} ${f.name}`).includes(t)));
      }
    }
    const label = CAT_LABELS[state.category] || state.category;
    const isHeat = state.marketMode === "heatmap" && state.category !== "funds";
    if (state.category === "all") {
      const grand = items.length + fundItems.length;
      el.resultCountText.textContent = qTrim
        ? `Tümü · ${grand} sonuç (${items.length} piyasa · ${fundItems.length} fon)`
        : `${grand} toplam (${items.length} piyasa · ${fundItems.length} fon)`;
      if (el.marketTableCard) el.marketTableCard.classList.toggle("hidden", isHeat || Boolean(qTrim && items.length === 0 && fundItems.length > 0));
      if (!isHeat) renderUnifiedFundsSection(fundItems, fundItems.length, qTrim);
      else if (el.unifiedFundsCard) el.unifiedFundsCard.classList.add("hidden");
    } else if (state.category === "fav") {
      const grand = items.length + fundItems.length;
      el.resultCountText.textContent = grand
        ? `Favoriler · ${grand} (${items.length} piyasa · ${fundItems.length} fon)`
        : "Henüz favori eklenmedi";
      if (el.marketTableCard) el.marketTableCard.classList.toggle("hidden", isHeat || Boolean(items.length === 0 && fundItems.length > 0));
      if (!isHeat) renderUnifiedFundsSection(fundItems, fundItems.length, qTrim);
      else if (el.unifiedFundsCard) el.unifiedFundsCard.classList.add("hidden");
    } else {
      if (el.marketTableCard) el.marketTableCard.classList.toggle("hidden", isHeat);
      if (el.unifiedFundsCard) el.unifiedFundsCard.classList.add("hidden");
      el.resultCountText.textContent = qTrim ? `${label} · ${items.length} sonuç` : `${items.length} varlık`;
    }
    if (el.marketHeatmapCard) el.marketHeatmapCard.classList.toggle("hidden", !isHeat);
    document.querySelectorAll(".data-table th.sortable").forEach((th) => {
      const ind = th.querySelector(".sort-ind");
      if (ind) ind.textContent = th.dataset.sort === state.sortBy ? (state.sortDir === "asc" ? "▲" : "▼") : "";
    });
    if (isHeat) renderMarketHeatmap(items);
    else renderAssetRows(el.marketTbody, items, qTrim ? `"${label}" içinde "${qTrim}" bulunamadı` : "Kayıt yok");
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
      const tagsHtml = (c.tags || []).slice(0, 4).map((t) => `<span class="cs-tag ${esc(t.tone)}">${esc(t.label)}</span>`).join("");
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
          <div class="cs-foot">
            <span class="cs-reason">${esc(c.reasons || "")}</span>
            <button type="button" class="mini-trade-btn" data-cs-trade="${esc(c.symbol)}" data-stop="${esc(c.stop_price ?? "")}" data-tp="${esc(c.target_price ?? "")}" data-verdict="${esc(c.verdict || "ALINIR")}">Al / Sat</button>
          </div>
        </div>`;
    }).join("");
    el.coinSignalGrid.querySelectorAll("[data-cs-trade]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        if (typeof window._sendAiPlanToPaper === "function") {
          window._sendAiPlanToPaper(btn.dataset.csTrade, Number(btn.dataset.stop || 0), Number(btn.dataset.tp || 0), btn.dataset.verdict);
        }
      });
    });
    el.coinSignalGrid.querySelectorAll(".cs-card").forEach((card) => card.addEventListener("click", () => switchView("studio", card.dataset.symbol)));
  }

  // Analiz alt sekme geçişi (Tüm Piyasalar <-> Canlı Coin Radarı)
  const analSubtabs = document.getElementById("analysisSubtabs");
  if (analSubtabs && !analSubtabs._bound) {
    analSubtabs._bound = true;
    analSubtabs.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-atab]");
      if (!btn) return;
      const target = btn.dataset.atab || "all";
      analSubtabs.querySelectorAll("[data-atab]").forEach((b) => b.classList.toggle("active", b.dataset.atab === target));
      document.querySelectorAll("#view-analysis [data-atab-pane]").forEach((p) => {
        p.classList.toggle("hidden", p.dataset.atabPane !== target);
      });
      if (target === "coins") fetchCoinSignals();
    });
  }

  async function fetchAnalysis() {
    const p = new URLSearchParams({ category: state.aCategory, q: state.aQuery, signal: state.aSignal, sort: state.aSortBy, dir: state.aSortDir });
    const res = await fetch(`/api/analysis?${p}`);
    if (!res.ok) return;
    const d = await res.json();
    if (d.analysis_date && el.analysisMetaText) el.analysisMetaText.textContent = `Tarih: ${d.analysis_date} · Her sabah 09:00'da yenilenir · Teknik gösterge referansıdır (yatırım tavsiyesi değildir).`;
    const s = d.summary || {};
    if (el.analysisStats) {
      el.analysisStats.innerHTML = `
        <div class="stat-chip"><span>Toplam</span><strong>${s.total ?? 0}</strong></div>
        <div class="stat-chip"><span>ALINIR</span><strong class="text-green">${s.buy_watch ?? 0}</strong></div>
        <div class="stat-chip"><span>Pozitif</span><strong style="color:#60a5fa">${s.positive ?? 0}</strong></div>
        <div class="stat-chip"><span>Dikkat</span><strong style="color:#fbbf24">${s.caution ?? 0}</strong></div>`;
    }
    document.querySelectorAll(".data-table th.sortable-a").forEach((th) => {
      const ind = th.querySelector(".sort-ind");
      if (ind) ind.textContent = th.dataset.sort === state.aSortBy ? (state.aSortDir === "asc" ? "▲" : "▼") : "";
    });
    const items = d.items || [];
    if (!items.length) {
      el.analysisTbody.innerHTML = `<tr><td colspan="7" class="table-message"><div class="empty-state"><div class="empty-title">Sonuç bulunamadı</div></div></td></tr>`;
      return;
    }
    function _analAvatarCls(cat) {
      const c = String(cat || "").toLowerCase();
      if (c === "coin") return "cat-coin";
      if (c === "altin") return "cat-altin";
      if (c === "doviz") return "cat-doviz";
      if (c === "endeks") return "cat-endeks";
      if (c.startsWith("yb_") || c === "yabanci") return "cat-yabanci";
      return "cat-bist";
    }
    el.analysisTbody.innerHTML = items.map((a) => {
      const sc = Number(a.score ?? 50);
      const rsi = a.rsi14 != null ? Number(a.rsi14) : null;
      const col = sc >= 64 ? "#0ecb81" : sc >= 52 ? "#fcd535" : sc <= 38 ? "#f6465d" : "#94a3b8";
      const isBuy = sc >= 64 && (rsi == null || rsi < 68);
      const isAvoid = sc <= 38 || (rsi != null && rsi >= 72);
      const vCls = isBuy ? "is-buy" : (isAvoid ? "is-avoid" : "is-wait");
      const vTxt = isBuy ? "ALINIR" : (isAvoid ? "ALINMAZ" : "BEKLE");
      const rsiCol = rsi == null ? "var(--text-dim)" : (rsi <= 35 ? "#0ecb81" : rsi >= 70 ? "#f6465d" : "var(--text)");
      const tpVal = a.resistance_high ?? a.resistance_low ?? "";
      const supVal = a.support_low ?? a.support_high;
      const mono = String(a.symbol || "").replace(/[^A-Z0-9]/gi, "").slice(0, 3).toUpperCase() || "?";
      return `<tr data-symbol="${esc(a.symbol)}" title="${esc(a.summary_tr || "")}">
        <td>
          <div class="mkt-asset-row">
            <span class="mkt-avatar ${_analAvatarCls(a.primary_category)}" aria-hidden="true">${esc(mono)}</span>
            <div class="asset-cell">
              <div class="asset-top"><span class="asset-symbol">${esc(a.symbol)}</span><span class="cat-dot">${esc(CAT_LABELS[a.primary_category] || a.primary_category)}</span></div>
              <span class="asset-name">${esc(a.name)}</span>
            </div>
          </div>
        </td>
        <td class="num"><span class="price-main">${fmtPrice(a.price, a.currency)}</span></td>
        <td>
          <div class="anal-decision-cell">
            <span class="anal-verdict-pill ${vCls}">${vTxt}</span>
            <div class="anal-score-mini">
              <span class="score-num" style="color:${col}">${sc.toFixed(0)}</span>
              <div class="score-track"><div class="score-fill" style="width:${sc}%;background:${col}"></div></div>
            </div>
          </div>
        </td>
        <td class="num hide-sm mono" style="color:${rsiCol};font-weight:600">${rsi != null ? rsi.toFixed(1) : "—"}</td>
        <td class="num hide-md anal-sr-cell"><span class="band-buy">${fmtNum(supVal, a.currency)}</span> <span class="anal-arrow">→</span> <span class="band-sell">${fmtNum(tpVal, a.currency)}</span></td>
        <td class="num band-stop hide-lg mono">${fmtNum(a.stop_ref, a.currency)}</td>
        <td class="col-action"><div class="anal-actions"><button type="button" class="mini-trade-btn" data-anal-trade="${esc(a.symbol)}" data-stop="${esc(a.stop_ref ?? "")}" data-tp="${esc(tpVal)}" data-verdict="${vTxt}">Al / Sat</button><button type="button" class="mini-chart-btn">Grafik</button></div></td>
      </tr>`;
    }).join("");
    el.analysisTbody.querySelectorAll("[data-anal-trade]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const sym = btn.dataset.analTrade;
        const stp = Number(btn.dataset.stop || 0);
        const tp = Number(btn.dataset.tp || 0);
        const vd = btn.dataset.verdict || "BEKLE";
        if (typeof window._sendAiPlanToPaper === "function") {
          window._sendAiPlanToPaper(sym, stp, tp, vd);
        }
      });
    });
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
    if (!el.pfDonut || !el.pfLegend) return;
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
    if (el.setWinToast) el.setWinToast.checked = Boolean(s.windows_toast);
    if (el.setSound) el.setSound.checked = Boolean(s.sound_enabled);
    if (el.setTgEnabled) el.setTgEnabled.checked = Boolean(s.telegram_enabled);
    if (el.setTgToken) {
      el.setTgToken.value = "";
      el.setTgToken.placeholder = s.telegram_token_set ? `Şifreli kayıtlı (${s.telegram_token_masked})` : "123456:ABC...";
    }
    if (el.setTgChatId) {
      el.setTgChatId.value = "";
      el.setTgChatId.placeholder = s.telegram_chat_id_masked ? `Şifreli kayıtlı (${s.telegram_chat_id_masked})` : "987654321";
    }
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
    const res = await fetch("/api/auth/security-info");
    if (!res.ok) return;
    const d = await res.json();
    const enabled = Boolean(d.totp_enabled);
    if (el.totpStatusBadge) {
      el.totpStatusBadge.textContent = enabled ? "2FA Aktif" : "2FA Kapalı";
      el.totpStatusBadge.className = `signal-badge ${enabled ? "buy_watch" : "neutral"}`;
    }
    if (el.totpPrepareBtn) el.totpPrepareBtn.classList.toggle("hidden", enabled);
    if (el.totpDisableBtn) el.totpDisableBtn.classList.toggle("hidden", !enabled);
    if (enabled && el.totpSetupBox) el.totpSetupBox.classList.add("hidden");

    const isAdm = d.role === "admin";
    state.isAdmin = isAdm;
    const navUsersTab = document.getElementById("navUsersTab");
    if (navUsersTab) navUsersTab.classList.toggle("hidden", !isAdm);
    const mnavUsersTab = document.getElementById("mnavUsersTab");
    if (mnavUsersTab) mnavUsersTab.classList.toggle("hidden", !isAdm);
    const dhPill = document.getElementById("dataHealthBtn");
    if (dhPill) dhPill.classList.toggle("hidden", !isAdm);
    if (el.adminSettingsCard) el.adminSettingsCard.classList.toggle("hidden", !isAdm);
    if (el.auditLogCard) el.auditLogCard.classList.toggle("hidden", !isAdm);
    if (isAdm) fetchAdminUsers();

    if (el.auditTbody) {
      const evLabels = { setup: "İlk Kurulum", login: "Giriş", login_2fa: "2FA Giriş", lockout: "IP Kilit", revoke_all: "Tüm Çıkış", "2fa_enable": "2FA Açıldı", "2fa_disable": "2FA Kapandı", user_add: "Hesap Eklendi", user_del: "Hesap Silindi" };
      el.auditTbody.innerHTML = (d.audit_logs || []).map((l) => `
        <tr>
          <td style="font-size:11px;color:var(--text-dim);white-space:nowrap">${fmtTime(l.created_at)}</td>
          <td>${esc(evLabels[l.event] || l.event)}</td>
          <td style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted)">${esc(l.ip || "—")}</td>
          <td><span class="signal-badge ${l.status === "ok" ? "buy_watch" : "caution"}">${esc(l.status)}</span></td>
        </tr>`).join("") || `<tr><td colspan="4" class="table-message">Henüz kayıt yok.</td></tr>`;
    }
  }

  function updateRiskShieldUI() {
    const box = document.getElementById("riskShieldBox");
    if (!box) return;
    const d = state.paperSummary;
    const k = d?.kpis || {};
    const cfg = d?.config || {};
    const equity = Number(k.total_equity || cfg.initial_cash || 100000);
    const cash = Number(k.cash ?? 100000);
    const sym = (document.getElementById("paperOrderSym")?.value || "BTC").toUpperCase().trim();
    const amt = Number(document.getElementById("paperOrderAmount")?.value || 0);
    const customSl = Number(document.getElementById("paperOrderSlPrice")?.value || 0);
    const livePx = Number(state.paperOrderLivePrice || 0);
    const targetPx = Number(document.getElementById("paperOrderTargetPrice")?.value || 0);
    const refPx = (state.paperOrderType && state.paperOrderType !== "MARKET" && targetPx > 0) ? targetPx : livePx;

    let riskPct = 2;
    try {
      const sv = Number(localStorage.getItem("pt_risk_pct") || 2);
      if ([1, 2, 3].includes(sv)) riskPct = sv;
    } catch {}
    const defaultSlPct = Math.max(0.5, Number(document.getElementById("paperSlPct")?.value || cfg.stop_loss_pct || 4));
    let slDistPct = defaultSlPct;
    if (customSl > 0 && refPx > 0 && customSl < refPx) {
      slDistPct = ((refPx - customSl) / refPx) * 100;
    }
    const maxLossBudget = equity * (riskPct / 100);
    const rawRec = slDistPct > 0 ? (maxLossBudget / (slDistPct / 100)) : equity * 0.15;
    const recAmt = Math.max(0, Math.min(rawRec, equity * 0.35, cash > 0 ? cash : equity * 0.35));
    const estLossAtAmt = amt * (slDistPct / 100);
    const allocPct = equity > 0 ? (amt / equity) * 100 : 0;

    const recEl = document.getElementById("rsRecAmount");
    const lossEl = document.getElementById("rsMaxLoss");
    const allocEl = document.getElementById("rsAllocPct");
    const applyBtn = document.getElementById("rsApplyBtn");
    const warnEl = document.getElementById("rsWarnBox");

    if (recEl) recEl.textContent = recAmt >= 250 ? fmtTry(Math.round(recAmt)) : (cash < 250 ? "Nakit yok" : fmtTry(0));
    if (lossEl) lossEl.textContent = `${fmtTry(Math.round(estLossAtAmt))} (Stop %${slDistPct.toFixed(1)})`;
    if (allocEl) allocEl.textContent = `%${allocPct.toFixed(1)}`;
    if (applyBtn) applyBtn.dataset.recAmount = String(Math.round(recAmt));

    if (warnEl) {
      warnEl.classList.remove("hidden", "ok", "warn", "danger");
      const msgs = [];
      let level = "ok";
      if (state.paperOrderSide === "SELL") {
        warnEl.classList.add("ok");
        warnEl.textContent = "Satış emri: risk azaltma işlemi (kâr alma / zarar kes).";
        return;
      }
      if (amt > cash) {
        msgs.push(`Yetersiz nakit (${fmtTry(cash)} kullanılabilir).`);
        level = "danger";
      }
      if (allocPct > 35) {
        msgs.push(`Tek coine (${sym}) bütçenin %${allocPct.toFixed(0)}'ini yatırıyorsun — yüksek yoğunlaşma riski!`);
        level = "danger";
      }
      if (estLossAtAmt > maxLossBudget * 1.05) {
        msgs.push(`Stop olursan tahmini kayıp ${fmtTry(Math.round(estLossAtAmt))} — seçili %${riskPct} risk limitini (${fmtTry(Math.round(maxLossBudget))}) aşıyor.`);
        if (level === "ok") level = "warn";
      }
      if (level === "ok") {
        warnEl.classList.add("ok");
        warnEl.textContent = `Risk Kalkanı temiz: %${riskPct} risk limitinin içinde (${sym} · Stop %${slDistPct.toFixed(1)}).`;
      } else {
        warnEl.classList.add(level);
        warnEl.textContent = msgs.join(" · ");
      }
    }
  }

  async function fetchLeaderboard() {
    const tbody = document.getElementById("leaderboardTbody");
    const badge = document.getElementById("lbCountBadge");
    if (!tbody) return;
    try {
      const res = await fetch("/api/paper/leaderboard", { cache: "no-store" });
      if (!res.ok) return;
      const d = await res.json();
      const items = d.items || [];
      if (badge) badge.textContent = `${items.length} yarışmacı`;
      tbody.innerHTML = items.map((u) => {
        const medal = u.rank === 1 ? "🥇" : (u.rank === 2 ? "🥈" : (u.rank === 3 ? "🥉" : `#${u.rank}`));
        const cls = u.net_pnl_pct > 0.001 ? "up" : (u.net_pnl_pct < -0.001 ? "down" : "flat");
        return `<tr class="${u.is_me ? "lb-me-row" : ""}">
          <td><strong>${medal}</strong></td>
          <td><strong>${esc(u.username)}</strong>${u.is_me ? ' <span class="cat-dot">SEN</span>' : ""}</td>
          <td class="num"><span class="change-pill ${cls}">${fmtPct(u.net_pnl_pct)}</span></td>
          <td class="num mono hide-sm">%${Number(u.win_rate_pct || 0).toFixed(0)}</td>
          <td class="num mono hide-sm">${u.closed_trades} kapalı · ${u.open_positions} açık</td>
        </tr>`;
      }).join("") || `<tr><td colspan="5" class="table-message">Henüz sanal hesap yok.</td></tr>`;
    } catch {}
  }

  function fmtRelativeTr(iso) {
    if (!iso) return "Henüz giriş yapmadı";
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return "—";
    const sec = Math.max(0, Math.floor((Date.now() - dt.getTime()) / 1000));
    if (sec < 60) return "Şimdi aktif";
    const min = Math.floor(sec / 60);
    if (min < 60) return `${min} dk önce`;
    const hr = Math.floor(min / 60);
    if (hr < 24) return `${hr} sa önce`;
    const day = Math.floor(hr / 24);
    if (day === 1) return "Dün";
    if (day < 7) return `${day} gün önce`;
    return dt.toLocaleString("tr-TR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  }

  async function fetchAdminUsers() {
    if (!el.usersTbody) return;
    const res = await fetch("/api/admin/users", { cache: "no-store" });
    if (!res.ok) return;
    const d = await res.json();
    const items = d.items || [];
    const onlineCnt = items.filter((u) => u.is_online).length;
    const sessionCnt = items.filter((u) => u.has_active_session).length;
    const badge = document.getElementById("usersOnlineBadge");
    if (badge) {
      badge.textContent = onlineCnt > 0
        ? `${onlineCnt} aktif · ${sessionCnt} oturum açık · ${items.length} kayıtlı`
        : `${sessionCnt} oturum açık · ${items.length} kayıtlı`;
    }
    el.usersTbody.innerHTML = items.map((u) => {
      let pCls = "offline";
      let pTxt = "Çevrimdışı";
      if (u.is_online) { pCls = "online"; pTxt = "Aktif"; }
      else if (u.has_active_session) { pCls = "idle"; pTxt = "Oturum Açık"; }
      const devNote = u.active_sessions > 1
        ? `${u.active_sessions} cihaz${u.last_device ? ` · ${esc(u.last_device)}` : ""}`
        : (u.last_device ? esc(u.last_device) : "");
      return `
      <tr>
        <td>
          <div class="user-name-cell">
            <strong>${esc(u.username)}</strong>
            <span class="presence-badge ${pCls}"><span class="p-dot"></span>${pTxt}</span>
          </div>
        </td>
        <td class="user-seen-cell">${esc(fmtRelativeTr(u.last_seen_at))}${devNote ? `<small>${devNote}</small>` : ""}</td>
        <td><span class="signal-badge ${u.role === "admin" ? "positive" : "neutral"}">${u.role === "admin" ? "Yönetici" : "Kullanıcı"}</span></td>
        <td>${u.totp_enabled ? "Aktif" : "Kapalı"}</td>
        <td class="col-action">${u.role === "admin" ? "" : `<button type="button" class="ghost-btn danger" data-del-u="${esc(u.username)}">Sil</button>`}</td>
      </tr>`;
    }).join("");
    el.usersTbody.querySelectorAll("[data-del-u]").forEach((b) => b.addEventListener("click", async () => {
      await fetch(`/api/admin/users/${encodeURIComponent(b.dataset.delU)}`, { method: "DELETE" });
      showToast("Kullanıcı silindi.");
      fetchAdminUsers();
    }));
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

  function renderCalendar() {
    const list = (state.newsCalendar || []).filter((c) => state.calRegion === "all" || c.region === state.calRegion);
    el.calendarList.innerHTML = list.map((c) => {
      const stars = "★".repeat(Math.max(1, Math.min(3, Number(c.stars || 2)))) + "☆".repeat(Math.max(0, 3 - Number(c.stars || 2)));
      const soon = Number(c.days_left ?? 99) <= 3;
      const cd = c.countdown ? `<span class="cal-cd ${soon ? "soon" : ""}">${esc(c.countdown)}</span>` : "";
      return `<div class="cal-item">
        <div class="cal-top">
          <div style="display:flex;align-items:center;gap:6px"><span class="cal-tag">${esc(c.tag)}</span><span class="cal-stars" title="Oynaklık etkisi: ${esc(c.impact)}">${stars}</span></div>
          ${cd}
        </div>
        <div class="cal-title">${esc(c.title)}</div>
        <div class="cal-date">${esc(c.next_date ? `${c.next_date} · ` : "")}${esc(c.cadence)}</div>
        ${c.note ? `<div class="cal-note">${esc(c.note)}</div>` : ""}
      </div>`;
    }).join("") || `<div style="color:var(--text-dim);font-size:12px">Bu bölgede yaklaşan olay yok.</div>`;
  }

  function updateAiDailyBrief() {
    if (!el.aiDailyBriefCard) return;
    const s = state.allAssets.length ? computeMarketRegimeStats() : null;
    const nextEv = (state.newsCalendar || [])[0];
    if (!s) {
      el.aiDailyBriefCard.innerHTML = `<div class="brief-head"><span class="brief-tag">AI GÜNLÜK BRİFİNG</span></div><div style="font-size:12px;color:var(--text-dim)">Canlı piyasa verileri yükleniyor…</div>`;
      return;
    }
    const lead = s.catAvg[0];
    const lag = s.catAvg[s.catAvg.length - 1];
    el.aiDailyBriefCard.innerHTML = `
      <div class="brief-head">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <span class="brief-tag">AI GÜNLÜK BRİFİNG</span>
          <strong style="font-size:13.5px;color:#f8fafc">Bugünün Piyasa Özeti</strong>
        </div>
        <span style="font-size:11px;color:var(--text-dim)">Yapay zeka sentezi · Yatırım tavsiyesi değildir</span>
      </div>
      <div class="brief-grid">
        <div class="brief-box">
          <span>Piyasa Havası</span>
          <strong style="color:${s.col}">${s.label} (${s.score}/100)</strong>
          <small>${s.up} varlık yükselişte, ${s.dn} düşüşte${s.vix != null ? ` · VIX ${s.vix.toFixed(1)}` : ""}.</small>
        </div>
        <div class="brief-box">
          <span>Para Nereye Akıyor?</span>
          <strong>${lead ? `${esc(lead.label)} (${fmtPct(lead.avg)})` : "—"}</strong>
          <small>${lag && lag !== lead ? `En zayıf: ${esc(lag.label)} (${fmtPct(lag.avg)}).` : "Tek yönlü hareket hakim."}</small>
        </div>
        <div class="brief-box">
          <span>Sıradaki Kritik Veri</span>
          <strong>${nextEv ? esc(nextEv.title) : "Takvim yükleniyor"}</strong>
          <small>${nextEv ? `${esc(nextEv.countdown)} · ${esc(nextEv.impact)} oynaklık beklenebilir.` : "Önemli günlerde pozisyon boyutunu küçük tut."}</small>
        </div>
      </div>`;
  }

  function updateConverter() {
    const resEl = document.getElementById("convResult");
    const amtEl = document.getElementById("convAmount");
    const fromEl = document.getElementById("convFrom");
    const toEl = document.getElementById("convTo");
    if (!resEl || !amtEl || !fromEl || !toEl) return;
    const ratesTry = { TRY: 1 };
    const mapSym = { USD: "USD/TRY", EUR: "EUR/TRY", GBP: "GBP/TRY", CHF: "CHF/TRY", GAU: "GAU/TRY" };
    Object.entries(mapSym).forEach(([k, sym]) => {
      const a = state.allAssets.find((x) => x.symbol === sym);
      if (a && a.price > 0) ratesTry[k] = Number(a.price);
    });
    const amt = Math.max(0, Number(amtEl.value) || 0);
    const fr = fromEl.value, to = toEl.value;
    if (!ratesTry[fr] || !ratesTry[to]) { resEl.textContent = "Canlı kur bekleniyor…"; return; }
    const val = (amt * ratesTry[fr]) / ratesTry[to];
    const fmt = val >= 100 ? val.toLocaleString("tr-TR", { maximumFractionDigits: 2 }) : val.toLocaleString("tr-TR", { maximumFractionDigits: 4 });
    resEl.textContent = `${amt.toLocaleString("tr-TR")} ${fr} = ${fmt} ${to}`;
  }

  function updateFibCalc() {
    const hiEl = document.getElementById("fibHigh");
    const loEl = document.getElementById("fibLow");
    const out = document.getElementById("fibResult");
    if (!hiEl || !loEl || !out) return;
    const hi = Number(hiEl.value), lo = Number(loEl.value);
    if (!(hi > 0 && lo > 0 && hi > lo)) {
      out.innerHTML = `<span style="font-size:11.5px;color:var(--text-dim)">Tepe fiyattan küçük bir dip fiyat gir (örn: Tepe 100, Dip 80).</span>`;
      return;
    }
    const diff = hi - lo;
    const lvls = [
      ["%23.6", hi - diff * 0.236],
      ["%38.2", hi - diff * 0.382],
      ["%50.0", hi - diff * 0.5],
      ["%61.8 (Altın)", hi - diff * 0.618],
      ["%78.6", hi - diff * 0.786],
    ];
    out.innerHTML = lvls.map(([lbl, v]) => `<div class="fib-row"><b>${lbl}</b><span>${v.toLocaleString("tr-TR", { maximumFractionDigits: 4 })}</span></div>`).join("");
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
    state.newsCalendar = d.calendar || [];
    renderCalendar();
    updateAiDailyBrief();
    updateConverter();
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

  // ============ Yatırım Fonları (TEFAS) & Varlık Dağılımı ============
  function fmtCompactTry(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const n = Number(val);
    if (n >= 1e9) return `${(n / 1e9).toLocaleString("tr-TR", { maximumFractionDigits: 2 })} Mr ₺`;
    if (n >= 1e6) return `${(n / 1e6).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} Mn ₺`;
    if (n >= 1e3) return `${(n / 1e3).toLocaleString("tr-TR", { maximumFractionDigits: 0 })} B ₺`;
    return `${n.toLocaleString("tr-TR", { maximumFractionDigits: 0 })} ₺`;
  }

  function fmtFundPrice(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return `${Number(val).toLocaleString("tr-TR", { minimumFractionDigits: 4, maximumFractionDigits: 6 })} ₺`;
  }

  function riskBadgeInfo(r) {
    if (r === null || r === undefined) return { cls: "mid", label: "—" };
    const n = Number(r);
    if (n <= 2) return { cls: "low", label: `${n}/7` };
    if (n <= 4) return { cls: "mid", label: `${n}/7` };
    return { cls: "high", label: `${n}/7` };
  }

  async function fetchFunds() {
    if (!el.fundsTbody) return;
    const params = new URLSearchParams({
      category: state.fundCat,
      q: state.fundQuery,
      sort: state.fundSortBy,
      dir: state.fundSortDir,
    });
    el.fundsScopeBadge.textContent = FUND_CAT_LABELS[state.fundCat] || "Fonlar";
    const res = await fetch(`/api/funds?${params}`);
    if (res.status === 401) { window.location.replace("/login.html"); return; }
    if (!res.ok) return;
    const d = await res.json();
    state.fundsVersion = d.funds_version || state.fundsVersion;
    if (typeof d.total_cached === "number") state.fundsCount = d.total_cached;
    el.fundsCountText.textContent = `${d.count} fon`;
    if (d.running) {
      el.fundsMetaText.textContent = "Fon verileri ve varlık dağılımları arka planda güncelleniyor…";
    } else if (d.total_cached > 0) {
      el.fundsMetaText.textContent = `${d.total_cached} kayıtlı fon · Herhangi bir TEFAS fon kodunu yukarıda yazıp canlı inceleyebilirsin · Bilgi amaçlıdır.`;
    }
    const items = d.items || [];
    state.fundItems = items;
    state.fundLimit = 100;
    if (!items.length) {
      if (el.fundsMoreWrap) el.fundsMoreWrap.classList.add("hidden");
      const hint = state.fundQuery.trim()
        ? `“${esc(state.fundQuery.trim().toUpperCase())}” listemizde yok. “Kodu Canlı İncele” butonuna basarak canlı çekebilirsin.`
        : (d.running ? "TEFAS fon verileri çekiliyor, birkaç saniye içinde görünecek…" : "Bu kategoride henüz fon verisi yok.");
      el.fundsTbody.innerHTML = `<tr><td colspan="9" class="table-message"><div class="empty-state"><span class="empty-title">Sonuç bulunamadı</span><span class="empty-desc">${hint}</span></div></td></tr>`;
      return;
    }
    renderFundsRows();
  }

  function renderFundsRows() {
    const items = state.fundItems || [];
    const shown = items.slice(0, state.fundLimit);
    el.fundsTbody.innerHTML = shown.map((f) => {
      const r1m = f.returns ? f.returns["1m"] : null;
      const r1y = f.returns ? f.returns["1y"] : null;
      const rb = riskBadgeInfo(f.risk_level);
      const catLabel = FUND_CAT_LABELS[f.category] || f.category || "—";
      const invStr = f.investor_count ? Number(f.investor_count).toLocaleString("tr-TR") : "—";
      const inCmp = state.fundCompareCodes.includes(f.code);
      const isFav = state.favorites.has(fundFavKey(f.code));
      return `<tr class="fund-row" data-fundcode="${esc(f.code)}">
        <td class="col-fav"><button type="button" class="fav-btn ${isFav ? "active" : ""}" data-fav-fund="${esc(f.code)}" title="Favoriye ekle / çıkar">${isFav ? "★" : "☆"}</button></td>
        <td>
          <div class="fund-name-cell">
            <div class="fund-sym-line"><span class="fund-sym">${esc(f.code)}</span></div>
            <span class="fund-subname" title="${esc(f.name)}">${esc(f.name)}</span>
          </div>
        </td>
        <td class="hide-sm"><span class="fund-cat-pill">${esc(catLabel)}</span></td>
        <td class="num mono">${fmtFundPrice(f.price)}</td>
        <td class="num mono ${r1m !== null && r1m !== undefined ? chgCls(r1m) : ""}">${r1m !== null && r1m !== undefined ? fmtPct(r1m) : "—"}</td>
        <td class="num mono ${r1y !== null && r1y !== undefined ? chgCls(r1y) : ""}">${r1y !== null && r1y !== undefined ? fmtPct(r1y) : "—"}</td>
        <td class="num mono hide-md">${invStr}</td>
        <td class="num mono hide-lg">${fmtCompactTry(f.total_value)}</td>
        <td class="num hide-sm"><span class="fund-risk-badge ${rb.cls}">${rb.label}</span></td>
        <td class="col-action" style="white-space:nowrap">
          <button type="button" class="ghost-btn btn-cmp-chip ${inCmp ? "active" : ""}" data-cmpcode="${esc(f.code)}" title="Karşılaştırmaya ekle/çıkar">${inCmp ? "✓" : "⇄"}</button>
          <button type="button" class="ghost-btn btn-inspect-fund" data-fundcode="${esc(f.code)}" style="padding:4px 9px;font-size:11px">İncele</button>
        </td>
      </tr>`;
    }).join("");

    el.fundsTbody.querySelectorAll(".fund-row").forEach((tr) => {
      tr.addEventListener("click", (e) => {
        const favBtn = e.target.closest("[data-fav-fund]");
        if (favBtn) {
          e.stopPropagation();
          const fk = fundFavKey(favBtn.dataset.favFund);
          state.favorites.has(fk) ? state.favorites.delete(fk) : state.favorites.add(fk);
          saveFavorites();
          renderFilterBars();
          renderFundsRows();
          return;
        }
        const cmpBtn = e.target.closest(".btn-cmp-chip");
        if (cmpBtn) { e.stopPropagation(); toggleFundCompareCode(cmpBtn.dataset.cmpcode); return; }
        openFundModal(tr.dataset.fundcode, false);
      });
    });

    const rem = items.length - shown.length;
    if (el.fundsMoreWrap && el.fundsMoreBtn) {
      el.fundsMoreWrap.classList.toggle("hidden", rem <= 0);
      if (rem > 0) {
        el.fundsMoreBtn.textContent = `Daha Fazla Göster (${rem} fon daha)`;
      }
    }
  }

  function drawFundDonut(allocations, targetCanvas = null, sizePx = 184) {
    const canvas = targetCanvas || el.fmAllocDonut;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const size = sizePx;
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    canvas.style.width = `${size}px`;
    canvas.style.height = `${size}px`;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, size, size);

    const cx = size / 2;
    const cy = size / 2;
    const outerR = Math.round(size * 0.42);
    const innerR = Math.round(size * 0.265);

    const total = allocations.reduce((s, x) => s + Number(x.value || 0), 0);
    if (!allocations.length || total <= 0) {
      ctx.beginPath();
      ctx.arc(cx, cy, outerR, 0, Math.PI * 2);
      ctx.arc(cx, cy, innerR, 0, Math.PI * 2, true);
      ctx.fillStyle = "#232836";
      ctx.fill();
      ctx.fillStyle = "#98a0b3";
      ctx.font = "600 12px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("Veri yok", cx, cy);
      return;
    }

    let angle = -Math.PI / 2;
    allocations.forEach((item, idx) => {
      const slice = (Number(item.value || 0) / total) * Math.PI * 2;
      const color = DONUT_COLORS[idx % DONUT_COLORS.length];
      ctx.beginPath();
      ctx.arc(cx, cy, outerR, angle, angle + slice);
      ctx.arc(cx, cy, innerR, angle + slice, angle, true);
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.fill();
      if (allocations.length > 1) {
        ctx.strokeStyle = "#0e1118";
        ctx.lineWidth = 2;
        ctx.stroke();
      }
      angle += slice;
    });

    const topItem = allocations[0];
    ctx.fillStyle = "#f8fafc";
    ctx.font = `800 ${Math.round(size * 0.098)}px JetBrains Mono, Consolas, monospace`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(`%${Number(topItem.value).toLocaleString("tr-TR", { maximumFractionDigits: 1 })}`, cx, cy - Math.round(size * 0.04));
    ctx.fillStyle = "#98a0b3";
    ctx.font = `600 ${Math.max(9, Math.round(size * 0.056))}px Inter, sans-serif`;
    const maxLen = size < 150 ? 12 : 16;
    const shortLabel = topItem.title.length > maxLen ? topItem.title.slice(0, maxLen - 1) + "…" : topItem.title;
    ctx.fillText(shortLabel, cx, cy + Math.round(size * 0.068));
  }

  function updateFundCompareBadge() {
    const n = state.fundCompareCodes.length;
    if (el.fundCompareBadge) {
      el.fundCompareBadge.textContent = String(n);
      el.fundCompareBadge.classList.toggle("hidden", n === 0);
    }
    if (el.fmAddCompareBtn && state.currentFundCode) {
      const has = state.fundCompareCodes.includes(state.currentFundCode);
      el.fmAddCompareBtn.textContent = has ? "✓ Karşılaştırmada" : "⇄ Karşılaştır";
    }
    document.querySelectorAll(".btn-cmp-chip").forEach((btn) => {
      const has = state.fundCompareCodes.includes(btn.dataset.cmpcode);
      btn.classList.toggle("active", has);
      btn.textContent = has ? "✓" : "⇄";
    });
  }

  function toggleFundCompareCode(code, openAfter = false) {
    const clean = String(code || "").toUpperCase().replace(/[^A-Z0-9]/g, "").trim();
    if (!clean) return;
    const idx = state.fundCompareCodes.indexOf(clean);
    if (idx >= 0) {
      state.fundCompareCodes.splice(idx, 1);
      showToast(`${clean} karşılaştırmadan çıkarıldı.`);
    } else {
      if (state.fundCompareCodes.length >= 3) {
        showToast("En fazla 3 fon karşılaştırabilirsin (önce birini çıkar).");
        return;
      }
      state.fundCompareCodes.push(clean);
      showToast(`${clean} karşılaştırmaya eklendi (${state.fundCompareCodes.length}/3).`);
    }
    updateFundCompareBadge();
    if (openAfter || (el.fundCompareModal && !el.fundCompareModal.classList.contains("hidden"))) {
      openFundCompareModal();
    }
  }

  async function openFundCompareModal() {
    if (!el.fundCompareModal) return;
    el.fundCompareModal.classList.remove("hidden");
    const codes = [...state.fundCompareCodes];

    el.fcSelectedBar.innerHTML = codes.length
      ? codes.map((c, i) => `<span class="fc-sel-pill"><span class="fc-sel-dot" style="background:${FUND_CMP_COLORS[i % 3]}"></span>${esc(c)} <button type="button" data-fc-rem="${esc(c)}" title="Çıkar">✕</button></span>`).join("")
      : `<span style="color:var(--text-dim);font-size:12px">Karşılaştırmak için yukarıdan 2 veya 3 fon kodu ekle (veya hızlı çiftlerden birini seç).</span>`;
    el.fcSelectedBar.querySelectorAll("[data-fc-rem]").forEach((b) => {
      b.addEventListener("click", () => {
        state.fundCompareCodes = state.fundCompareCodes.filter((x) => x !== b.dataset.fcRem);
        updateFundCompareBadge();
        openFundCompareModal();
      });
    });

    if (codes.length === 0) {
      el.fcBody.innerHTML = "";
      return;
    }

    el.fcBody.innerHTML = `<div class="fc-section" style="text-align:center;color:var(--text-dim);padding:26px">${esc(codes.join(" · "))} canlı verileri ve varlık dağılımları yükleniyor…</div>`;
    const results = await Promise.all(codes.map(async (c) => {
      try {
        const res = await fetch(`/api/funds/${encodeURIComponent(c)}`);
        if (!res.ok) return { code: c, error: "Bulunamadı" };
        const d = await res.json();
        return d.item || { code: c, error: "Veri yok" };
      } catch {
        return { code: c, error: "Bağlantı hatası" };
      }
    }));

    const funds = results.filter((x) => !x.error);
    const failed = results.filter((x) => x.error);
    if (!funds.length) {
      el.fcBody.innerHTML = `<div class="fc-section" style="color:var(--red)">Fon verileri alınamadı: ${failed.map((x) => esc(x.code)).join(", ")}</div>`;
      return;
    }

    // 1) Getiri Karşılaştırma Grafiği
    const periods = [["1m", "1A"], ["3m", "3A"], ["6m", "6A"], ["ytd", "YBB"], ["1y", "1Y"], ["3y", "3Y"], ["5y", "5Y"]];
    const barsHtml = periods.map(([pk, plbl]) => {
      const vals = funds.map((f) => (f.returns && f.returns[pk] !== undefined && f.returns[pk] !== null) ? Number(f.returns[pk]) : null);
      const maxAbs = Math.max(...vals.filter((v) => v !== null).map((v) => Math.abs(v)), 1);
      const rows = funds.map((f, i) => {
        const v = vals[i];
        const col = FUND_CMP_COLORS[i % 3];
        const w = v !== null ? Math.max(4, Math.min(100, (Math.abs(v) / maxAbs) * 100)) : 0;
        return `<div class="fc-bar-row">
          <span class="fc-bar-code" style="color:${col}">${esc(f.code)}</span>
          <div class="fc-bar-track"><div class="fc-bar-fill" style="width:${w.toFixed(1)}%;background:${col}"></div></div>
          <span class="fc-bar-val ${v !== null ? chgCls(v) : ""}">${v !== null ? fmtPct(v) : "—"}</span>
        </div>`;
      }).join("");
      return `<div class="fc-period-col"><div class="fc-period-lbl">${plbl}</div>${rows}</div>`;
    }).join("");

    // 2) Yan Yana Metrik Tablosu (En iyi değerler yeşil vurgulanır)
    function metricRow(label, getter, formatter, mode = "none") {
      const rawVals = funds.map(getter);
      const valid = rawVals.filter((v) => v !== null && v !== undefined && !Number.isNaN(Number(v))).map(Number);
      let best = null;
      if (valid.length >= 2) {
        if (mode === "max") best = Math.max(...valid);
        else if (mode === "min") best = Math.min(...valid);
      }
      const tds = funds.map((f, i) => {
        const rv = rawVals[i];
        const isWin = best !== null && rv !== null && rv !== undefined && Math.abs(Number(rv) - best) < 1e-6;
        return `<td class="num mono ${isWin ? "fc-win" : ""}">${formatter(rv, f)}${isWin ? " ★" : ""}</td>`;
      }).join("");
      return `<tr><td style="color:var(--text-muted);font-weight:600">${label}</td>${tds}</tr>`;
    }

    const headCols = funds.map((f, i) => `<th class="num" style="color:${FUND_CMP_COLORS[i % 3]}">${esc(f.code)}</th>`).join("");
    const tableHtml = `
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Metrik</th>${headCols}</tr></thead>
          <tbody>
            ${metricRow("Fon Adı", (f) => f.name, (v) => `<span style="font-family:var(--font-ui);font-size:11px;color:var(--text-muted)">${esc((v || "—").slice(0, 34))}${(v || "").length > 34 ? "…" : ""}</span>`)}
            ${metricRow("Kategori", (f) => FUND_CAT_LABELS[f.category] || f.category || "—", (v) => `<span class="fund-cat-pill">${esc(v)}</span>`)}
            ${metricRow("Birim Pay Fiyatı", (f) => f.price, (v) => fmtFundPrice(v))}
            ${metricRow("1A Getiri", (f) => f.returns?.["1m"], (v) => v != null ? fmtPct(v) : "—", "max")}
            ${metricRow("6A Getiri", (f) => f.returns?.["6m"], (v) => v != null ? fmtPct(v) : "—", "max")}
            ${metricRow("1Y Getiri", (f) => f.returns?.["1y"], (v) => v != null ? fmtPct(v) : "—", "max")}
            ${metricRow("3Y Getiri", (f) => f.returns?.["3y"], (v) => v != null ? fmtPct(v) : "—", "max")}
            ${metricRow("Portföy Büyüklüğü", (f) => f.total_value, (v) => fmtCompactTry(v), "max")}
            ${metricRow("Yatırımcı Sayısı", (f) => f.investor_count, (v) => v ? Number(v).toLocaleString("tr-TR") : "—", "max")}
            ${metricRow("Yönetim Ücreti", (f) => f.management_fee, (v) => v != null ? `%${Number(v).toLocaleString("tr-TR", { maximumFractionDigits: 2 })}` : "—", "min")}
            ${metricRow("Risk Değeri (1–7)", (f) => f.risk_level, (v) => v != null ? `${v}/7` : "—", "min")}
            ${metricRow("Alış / Satış Valör", (f) => f.sell_valor, (v, f) => (f.buy_valor != null || f.sell_valor != null) ? `T+${f.buy_valor ?? "?"} / T+${f.sell_valor ?? "?"}` : "—", "min")}
            ${metricRow("Stopaj / Vergi", (f) => f.tax_info, (v) => v ? (v.includes("%0") ? "%0" : v.includes("%17,5") ? "%17,5" : "Standart") : "—")}
          </tbody>
        </table>
      </div>`;

    // 3) Yan Yana Varlık Dağılımı Halka Grafikleri
    const donutsHtml = funds.map((f, i) => {
      const allocs = Array.isArray(f.allocations) ? f.allocations : [];
      const rowsHtml = allocs.slice(0, 6).map((a, ai) => {
        const col = DONUT_COLORS[ai % DONUT_COLORS.length];
        return `<div class="fc-mini-alloc-row"><span><i class="alloc-dot" style="background:${col}"></i>${esc(a.title)}</span><strong>%${Number(a.value).toLocaleString("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</strong></div>`;
      }).join("") || `<span style="font-size:11.5px;color:var(--text-dim)">Dağılım verisi yok</span>`;
      return `<div class="fc-donut-card">
        <div class="fc-donut-card-head"><strong style="color:${FUND_CMP_COLORS[i % 3]}">${esc(f.code)}</strong><span>${esc(f.asset_date || "Güncel")}</span></div>
        <canvas id="fcDonut_${i}" width="136" height="136"></canvas>
        <div class="fc-mini-alloc">${rowsHtml}</div>
      </div>`;
    }).join("");

    el.fcBody.innerHTML = `
      ${failed.length ? `<div style="margin-bottom:8px;font-size:11.5px;color:var(--amber)">Alınamayan kodlar: ${failed.map((x) => esc(x.code)).join(", ")}</div>` : ""}
      <div class="fc-section"><h4>Getiri Karşılaştırması</h4><div class="fc-bars-grid">${barsHtml}</div></div>
      <div class="fc-section"><h4>Temel Metrikler <span style="font-weight:400;color:var(--text-dim);font-size:11px">(★ en avantajlı değer)</span></h4>${tableHtml}</div>
      <div class="fc-section"><h4>Varlık Dağılımları (Yan Yana)</h4><div class="fc-donuts-grid">${donutsHtml}</div></div>`;

    funds.forEach((f, i) => {
      const cv = document.getElementById(`fcDonut_${i}`);
      if (cv) drawFundDonut(Array.isArray(f.allocations) ? f.allocations : [], cv, 136);
    });
  }

  async function openFundModal(code, forceRefresh = false) {
    const clean = String(code || "").toUpperCase().replace(/[^A-Z0-9]/g, "").trim();
    if (!clean) { showToast("Geçerli bir fon kodu gir (örn: MAC, AFT, TCA)."); return; }
    state.currentFundCode = clean;
    el.fundModal.classList.remove("hidden");
    el.fmCode.textContent = clean;
    el.fmCategory.textContent = "Yükleniyor…";
    el.fmRiskBadge.className = "fund-risk-badge mid";
    el.fmRiskBadge.textContent = "Risk —";
    el.fmName.textContent = `${clean} fon verisi alınıyor…`;
    el.fmFounder.textContent = "Lütfen bekleyin";
    el.fmPrice.textContent = "—";
    el.fmReturnsStrip.innerHTML = "";
    el.fmStatsGrid.innerHTML = "";
    el.fmAllocBars.innerHTML = `<span style="color:var(--text-dim);font-size:12px">Varlık dağılımı yükleniyor…</span>`;
    el.fmHoldingsCard.classList.add("hidden");
    el.fmTaxNote.classList.add("hidden");

    const url = `/api/funds/${encodeURIComponent(clean)}${forceRefresh ? "?refresh=1" : ""}`;
    const res = await fetch(url);
    if (res.status === 401) { window.location.replace("/login.html"); return; }
    const d = await res.json().catch(() => ({}));
    if (!res.ok || !d.item) {
      el.fmName.textContent = `${clean} bulunamadı`;
      el.fmFounder.textContent = d.error || "Fon verisi şu an alınamadı.";
      el.fmAllocBars.innerHTML = `<span style="color:var(--text-dim);font-size:12px">Varlık dağılımı bulunamadı.</span>`;
      drawFundDonut([]);
      return;
    }

    const f = d.item;
    const rb = riskBadgeInfo(f.risk_level);
    el.fmCode.textContent = f.code;
    el.fmCategory.textContent = FUND_CAT_LABELS[f.category] || f.category || "Fon";
    el.fmRiskBadge.className = `fund-risk-badge ${rb.cls}`;
    el.fmRiskBadge.textContent = `Risk ${rb.label}`;
    el.fmName.textContent = f.name;
    el.fmFounder.textContent = f.founder || "—";
    el.fmPrice.textContent = fmtFundPrice(f.price);

    const retOrder = [
      ["1m", "1A"], ["3m", "3A"], ["6m", "6A"], ["ytd", "YBB"],
      ["1y", "1Y"], ["3y", "3Y"], ["5y", "5Y"],
    ];
    el.fmReturnsStrip.innerHTML = retOrder
      .filter(([k]) => f.returns && f.returns[k] !== undefined && f.returns[k] !== null)
      .map(([k, lbl]) => {
        const v = Number(f.returns[k]);
        return `<div class="fund-ret-chip"><span>${lbl}</span><strong class="${chgCls(v)}">${fmtPct(v)}</strong></div>`;
      }).join("");

    const buyV = f.buy_valor !== null && f.buy_valor !== undefined ? `T+${f.buy_valor}` : "—";
    const sellV = f.sell_valor !== null && f.sell_valor !== undefined ? `T+${f.sell_valor}` : "—";
    el.fmStatsGrid.innerHTML = [
      ["Portföy Büyüklüğü", fmtCompactTry(f.total_value)],
      ["Yatırımcı Sayısı", f.investor_count ? Number(f.investor_count).toLocaleString("tr-TR") : "—"],
      ["Kategori Pazar Payı", f.market_share !== null && f.market_share !== undefined ? `%${Number(f.market_share).toLocaleString("tr-TR", { maximumFractionDigits: 2 })}` : "—"],
      ["Yönetim Ücreti", f.management_fee !== null && f.management_fee !== undefined ? `%${Number(f.management_fee).toLocaleString("tr-TR", { maximumFractionDigits: 2 })}` : "—"],
      ["Alış / Satış Valör", `${buyV} / ${sellV}`],
      ["TEFAS İşlem", f.tefas ? "Açık" : "Kapalı"],
    ].map(([k, v]) => `<div class="fund-stat-box"><span>${k}</span><strong>${esc(v)}</strong></div>`).join("");

    const allocs = Array.isArray(f.allocations) ? f.allocations : [];
    el.fmAssetDate.textContent = f.asset_date ? `Tarih: ${f.asset_date}` : "Güncel dağılım";
    drawFundDonut(allocs);
    if (!allocs.length) {
      el.fmAllocBars.innerHTML = `<span style="color:var(--text-dim);font-size:12px">Bu fon için varlık dağılımı verisi yayınlanmamış.</span>`;
    } else {
      el.fmAllocBars.innerHTML = allocs.map((a, idx) => {
        const col = DONUT_COLORS[idx % DONUT_COLORS.length];
        const pctVal = Math.max(0, Math.min(100, Number(a.value || 0)));
        return `<div class="alloc-bar-item">
          <div class="alloc-bar-top">
            <span class="alloc-label"><span class="alloc-dot" style="background:${col}"></span>${esc(a.title)}</span>
            <span class="alloc-pct">%${Number(a.value).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
          </div>
          <div class="alloc-track"><div class="alloc-fill" style="width:${pctVal.toFixed(2)}%;background:${col}"></div></div>
        </div>`;
      }).join("");
    }

    const holdings = Array.isArray(f.holdings) ? f.holdings : [];
    if (holdings.length > 0) {
      el.fmHoldingsCard.classList.remove("hidden");
      el.fmHoldingsDate.textContent = f.holdings_date ? `Rapor: ${f.holdings_date}` : "";
      const maxW = Math.max(...holdings.map((h) => Number(h.weight || 0)), 1);
      el.fmHoldingsGrid.innerHTML = holdings.slice(0, 18).map((h) => {
        const w = Number(h.weight || 0);
        return `<div class="holding-chip">
          <div class="holding-top"><strong>${esc(h.code)}</strong><span>%${w.toLocaleString("tr-TR", { maximumFractionDigits: 2 })}</span></div>
          <div class="holding-track"><div class="holding-fill" style="width:${Math.min(100, (w / maxW) * 100).toFixed(1)}%"></div></div>
        </div>`;
      }).join("");
    } else {
      el.fmHoldingsCard.classList.add("hidden");
    }

    if (f.tax_info) {
      el.fmTaxNote.textContent = `Vergi / Stopaj: ${f.tax_info}`;
      el.fmTaxNote.classList.remove("hidden");
    } else {
      el.fmTaxNote.classList.add("hidden");
    }

    if (state.view === "markets" && state.category === "funds" && forceRefresh) fetchFunds();
    updateFundCompareBadge();
  }

  function fmtTry(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return `${Number(val).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ₺`;
  }

  async function fetchPaperTrading(syncForm = true) {
    const kpiEl = document.getElementById("paperKpis");
    const posWrapEl = document.getElementById("paperPositionsCards");
    const trdEl = document.getElementById("paperTradesTbody");
    if (!kpiEl || !posWrapEl || !trdEl) return;
    if (!syncForm && state.paperFetchInFlight) return;
    state.paperFetchInFlight = true;
    try {
      const res = await fetch("/api/paper", { cache: "no-store" });
      if (res.status === 401) { window.location.replace("/login.html"); return; }
      if (!res.ok) return;
      renderPaperTrading(await res.json(), syncForm);
    } catch {} finally {
      state.paperFetchInFlight = false;
    }
  }

  function renderRiskDoctor(d) {
    const box = el.paperRiskDoctor || document.getElementById("paperRiskDoctor");
    if (!box || !d || !d.kpis) return;
    const k = d.kpis;
    const positions = d.positions || [];
    const eq = Math.max(0.01, Number(k.total_equity || 0));
    const cash = Number(k.cash || 0);
    const cashPct = (cash / eq) * 100;

    if (!positions.length) {
      box.innerHTML = `<div class="rd-head">
        <div class="rd-title-wrap">
          <div class="rd-score" style="--rd-col:#0ecb81">100</div>
          <div>
            <div class="rd-title">AI Risk Doktoru</div>
            <div class="rd-sub">Tüm paran (%100) güvende nakitte — sıfır piyasa riski.</div>
          </div>
        </div>
        <span class="rd-badge" style="--rd-col:#0ecb81">Sağlıklı</span>
      </div>`;
      return;
    }

    let score = 100;
    const notes = [];
    // 1. Nakit yastığı kontrolü
    if (cashPct < 5) {
      score -= 22;
      notes.push(["bad", `<b>Nakit kritik (%${cashPct.toFixed(1)}):</b> Düşüşte ekleme yapma veya yeni fırsat yakalama şansın kalmadı. Genelde %20–30 nakit tampon önerilir.`]);
    } else if (cashPct < 20) {
      score -= 10;
      notes.push(["warn", `<b>Nakit düşük (%${cashPct.toFixed(1)}):</b> Acil fırsatlar için bir miktar daha nakit ayırmak dengeyi artırır.`]);
    } else {
      notes.push(["ok", `<b>Nakit tamponu iyi (%${cashPct.toFixed(1)}):</b> Hem riski dengeliyor hem yeni fırsatlara alan bırakıyor.`]);
    }

    // 2. Tek varlık yoğunlaşması
    const topPos = [...positions].sort((a, b) => Number(b.market_value || 0) - Number(a.market_value || 0))[0];
    const topPct = topPos ? (Number(topPos.market_value || 0) / eq) * 100 : 0;
    if (topPct > 45) {
      score -= 24;
      notes.push(["bad", `<b>Tek varlık riski (${esc(topPos.symbol)} %${topPct.toFixed(1)}):</b> Bütçenin neredeyse yarısı tek coinde. Beklenmedik düşüşte tüm portföy sarsılabilir.`]);
    } else if (topPct > 30) {
      score -= 12;
      notes.push(["warn", `<b>Yoğunlaşma yüksek (${esc(topPos.symbol)} %${topPct.toFixed(1)}):</b> Tek varlık için %25–30 üst sınırı aşılıyor.`]);
    } else {
      notes.push(["ok", `<b>Dağılım dengeli:</b> En büyük pozisyon ${esc(topPos.symbol)} (%${topPct.toFixed(1)}).`]);
    }

    // 3. Stop-Loss koruması & en kötü senaryo zararı
    let withStop = 0;
    let totalRiskTry = 0;
    for (const p of positions) {
      const stop = Number(p.stop_price || 0);
      const live = Number(p.live_price || p.entry_price || 0);
      const qty = Number(p.quantity || 0);
      const mv = Number(p.market_value || 0);
      if (stop > 0) {
        withStop += 1;
        if (live > stop && qty > 0) {
          const dropRatio = Math.min(1, (live - stop) / live);
          totalRiskTry += mv * dropRatio;
        }
      }
    }
    const riskPct = (totalRiskTry / eq) * 100;
    if (withStop < positions.length) {
      score -= 25;
      notes.push(["bad", `<b>Stop eksik (${withStop}/${positions.length} korunuyor):</b> Bazı pozisyonlarda otomatik zarar kes yok!`]);
    } else {
      notes.push(["ok", `<b>Stop koruması tam (${withStop}/${positions.length}):</b> Tüm açık pozisyonlar otomatik stop ile izleniyor.`]);
    }

    if (riskPct > 8) {
      score -= 18;
      notes.push(["bad", `<b>Hepsi stop olursa:</b> ~${fmtTry(totalRiskTry)} (%${riskPct.toFixed(1)}) kayıp riski var — biraz yüksek!`]);
    } else if (riskPct > 4) {
      score -= 8;
      notes.push(["warn", `<b>Hepsi stop olursa:</b> ~${fmtTry(totalRiskTry)} (%${riskPct.toFixed(1)}) kayıp riski (kabul edilebilir üst sınır).`]);
    } else {
      notes.push(["ok", `<b>Toplam stop riski kontrollü:</b> ~${fmtTry(totalRiskTry)} (%${riskPct.toFixed(1)}).`]);
    }

    score = Math.max(0, Math.min(100, Math.round(score)));
    const badge = score >= 80 ? "Sağlıklı" : score >= 55 ? "Orta Risk" : "Dikkat — Riskli";
    const col = score >= 80 ? "#0ecb81" : score >= 55 ? "#fcd535" : "#f6465d";

    box.innerHTML = `
      <div class="rd-head">
        <div class="rd-title-wrap">
          <div class="rd-score" style="--rd-col:${col}">${score}</div>
          <div>
            <div class="rd-title">AI Portföy Risk Doktoru</div>
            <div class="rd-sub">${positions.length} açık pozisyon · Canlı sermaye ve stop analizi</div>
          </div>
        </div>
        <span class="rd-badge" style="--rd-col:${col}">${badge}</span>
      </div>
      <div class="rd-list">
        ${notes.map(([cls, txt]) => `<div class="rd-item ${cls}">${txt}</div>`).join("")}
      </div>`;
  }

  window._sendAiPlanToPaper = (sym, stop, target, verdict) => {
    const cleanSym = String(sym || "").toUpperCase().trim();
    if (!cleanSym) return;
    switchView("portfolio");
    if (typeof window._switchPaperSubtab === "function") window._switchPaperSubtab("trade");
    state.paperOrderSide = "BUY";
    state.paperOrderType = "MARKET";
    state.paperOrderLiveSym = "";
    state.paperOrderLivePrice = 0;
    state.paperOrderLiveData = null;
    const symInp = document.getElementById("paperOrderSym");
    if (symInp) symInp.value = cleanSym;
    const slInp = document.getElementById("paperOrderSlPrice");
    if (slInp) slInp.value = stop > 0 ? (Number(stop) < 1 ? Number(stop).toFixed(5) : Number(stop).toFixed(2)) : "";
    const tpInp = document.getElementById("paperOrderTpPrice");
    if (tpInp) tpInp.value = target > 0 ? (Number(target) < 1 ? Number(target).toFixed(5) : Number(target).toFixed(2)) : "";
    if (typeof updatePaperOrderTicketUI === "function") updatePaperOrderTicketUI(true);
    if (typeof updateRiskShieldUI === "function") updateRiskShieldUI();
    showToast(`${cleanSym} Al / Sat paneline aktarıldı (${verdict || "AI"}) — canlı fiyat ve AI yorumu yükleniyor.`);
  };

  function renderPaperTrading(d, syncForm = true) {
    if (!d || !d.config || !d.kpis) return;
    state.paperSummary = d;
    const cfg = d.config;
    const k = d.kpis;
    const scopeKey = String(cfg.bot_scope || "all").toLowerCase() === "coin" ? "coin" : "all";
    const scopeTag = scopeKey === "all" ? "TÜM" : "COİN";
    const badge = document.getElementById("paperStatusBadge");
    if (badge) {
      badge.className = `btc-regime ${cfg.enabled ? "buy" : "neutral"}`;
      badge.textContent = cfg.enabled ? `AKTİF (${String(cfg.timeframe).toUpperCase()} · ${scopeTag})` : "DURAKLATILDI";
    }
    const meta = document.getElementById("paperMetaText");
    if (meta) {
      const liveTxt = d.live_updated_at ? `Canlı fiyat: ${fmtTime(d.live_updated_at)} (${d.price_source || "Binance"}) · ` : "";
      const t = cfg.last_run_at ? `Son kontrol: ${fmtTime(cfg.last_run_at)} · ` : "";
      meta.textContent = `${liveTxt}${t}${cfg.last_note || "Gerçek para kullanmaz."} · Komisyon: %${cfg.commission_pct}`;
    }
    // Arka plan canlı yenilemelerinde kullanıcının değiştirdiği form alanlarını / onay kutusunu ezme!
    if (syncForm) {
      const setVal = (id, v) => { const n = document.getElementById(id); if (n) n.value = v; };
      const enEl = document.getElementById("paperEnabled");
      if (enEl) enEl.checked = Boolean(cfg.enabled);
      const aoEl = document.getElementById("paperAutoOrders");
      if (aoEl) aoEl.checked = cfg.auto_orders_enabled !== false;
      const seEl = document.getElementById("paperSmartEntry");
      if (seEl) seEl.checked = cfg.smart_entry_filter !== false;
      const dcaEl = document.getElementById("paperDcaEnabled");
      if (dcaEl) dcaEl.checked = cfg.dca_enabled !== false;
      const noEl = document.getElementById("paperNotifyOpp");
      if (noEl) noEl.checked = cfg.notify_opportunities !== false;
      setVal("paperBotScope", scopeKey);
      setVal("paperTf", cfg.timeframe || "1h");
      setVal("paperOrderSize", cfg.order_size_try ?? cfg.order_size_usd);
      setVal("paperMaxPos", cfg.max_positions);
      setVal("paperSlPct", cfg.stop_loss_pct);
      setVal("paperTpPct", cfg.take_profit_pct);
      setVal("paperDllPct", cfg.daily_loss_limit_pct);
      setVal("paperBePct", cfg.breakeven_trigger_pct ?? 1);
      setVal("paperTrPct", cfg.trailing_stop_pct ?? 1.2);
      setVal("paperTimeStopMin", cfg.time_stop_min ?? 60);
    }

    const kpiEl = document.getElementById("paperKpis");
    if (kpiEl) {
      const totEq = Math.max(0.01, Number(k.total_equity || 0));
      const cashPct = (Number(k.cash || 0) / totEq) * 100;
      const inTradePct = (Number(k.positions_value || 0) / totEq) * 100;
      const openCnt = (d.positions || []).length;
      kpiEl.innerHTML = [
        ["Toplam Sanal Portföy", fmtTry(k.total_equity), `Başlangıç: ${fmtTry(k.initial_cash)}`, "", "kpi-hero-total"],
        ["Boştaki Para (Nakit)", fmtTry(k.cash), `%${cashPct.toFixed(1)} boşta · alıma hazır`, "", "kpi-cash-idle"],
        ["İşlemdeki Para", fmtTry(k.positions_value), `%${inTradePct.toFixed(1)} işlemde · ${openCnt} açık coin`, "", "kpi-in-trade"],
        ["Net K / Z", `${k.net_pnl >= 0 ? "+" : ""}${fmtTry(k.net_pnl)}`, `${fmtPct(k.net_pnl_pct)} · Detay için tıkla ▸`, chgCls(k.net_pnl), "kpi-pnl-click"],
      ].map(([lbl, val, sub, cls, extra]) => `<div class="kpi-card ${extra}" ${extra === "kpi-pnl-click" ? 'id="paperPnlCard" role="button" tabindex="0" title="Elindeki coinlerin kâr / zarar dökümünü gör"' : ""}><span>${lbl}</span><strong class="mono ${cls}">${val}</strong><em>${sub}</em></div>`).join("");
      const pnlCard = document.getElementById("paperPnlCard");
      if (pnlCard) {
        const openPnl = () => {
          const modal = document.getElementById("pnlBreakdownModal");
          const body = document.getElementById("pnlModalBody");
          const sub = document.getElementById("pnlModalSub");
          if (!modal || !body) return;
          const posList = d.positions || [];
          if (sub) sub.textContent = `${posList.length} açık coin · Toplam Net K/Z: ${k.net_pnl >= 0 ? "+" : ""}${fmtTry(k.net_pnl)} (${fmtPct(k.net_pnl_pct)})`;
          const summaryHtml = `<div class="dh-grid">
            <div class="dh-card"><span>Açık Coin K / Z</span><strong class="mono ${chgCls(k.unrealized_pnl)}">${k.unrealized_pnl >= 0 ? "+" : ""}${fmtTry(k.unrealized_pnl)}</strong><em>Canlı fiyata göre anlık</em></div>
            <div class="dh-card"><span>Kapanan İşlem K / Z</span><strong class="mono ${chgCls(k.realized_pnl)}">${k.realized_pnl >= 0 ? "+" : ""}${fmtTry(k.realized_pnl)}</strong><em>Komisyon toplamı: ${fmtTry(k.total_fees)}</em></div>
          </div>`;
          const rowsHtml = !posList.length
            ? `<div class="pos-empty-card">Şu an elinde açık sanal coin yok.</div>`
            : posList.map((p) => {
                const up = Number(p.unrealized_pnl || 0) >= 0;
                return `<div class="pnl-coin-row ${up ? "is-up" : "is-down"}" data-pnl-sym="${esc(p.symbol)}" title="Grafiği aç">
                  <div class="pnl-coin-left">
                    <strong>${esc(p.symbol)} <span style="font-size:11px;color:var(--text-dim);font-weight:500">· ${fmtQty(p.quantity)} adet</span></strong>
                    <small>${fmtPrice(p.entry_price, p.currency || "USD")} → ${fmtPrice(p.live_price, p.currency || "USD")} · ${fmtTry(p.market_value)}</small>
                  </div>
                  <div class="pnl-coin-right">
                    <strong class="${up ? "text-green" : "text-red"}">${up ? "+" : ""}${fmtTry(p.unrealized_pnl)}</strong>
                    <span class="${up ? "up" : "down"}">${fmtPct(p.unrealized_pct)}</span>
                  </div>
                </div>`;
              }).join("");
          body.innerHTML = `${summaryHtml}<div style="display:flex;flex-direction:column;gap:8px">${rowsHtml}</div>`;
          body.querySelectorAll("[data-pnl-sym]").forEach((row) => {
            row.addEventListener("click", () => {
              modal.classList.add("hidden");
              switchView("studio", row.dataset.pnlSym);
            });
          });
          modal.classList.remove("hidden");
        };
        pnlCard.addEventListener("click", openPnl);
        pnlCard.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openPnl(); } });
      }
    }

    // Bakiye Eğrisi (SVG) ve Performans Karnesi
    const perf = d.performance || {};
    const curvePts = Array.isArray(perf.equity_curve) ? perf.equity_curve : [];
    const endEl = document.getElementById("paperCurveEnd");
    const chartEl = document.getElementById("paperEquityChart");
    const perfStatsEl = document.getElementById("paperPerfStats");
    if (endEl) {
      endEl.textContent = `${fmtTry(k.total_equity)} (${k.net_pnl >= 0 ? "+" : ""}${Number(k.net_pnl_pct || 0).toFixed(2)}%)`;
      endEl.className = `mono ${chgCls(k.net_pnl)}`;
    }
    if (chartEl) {
      const vals = curvePts.map((p) => Number(p.equity || k.initial_cash));
      const base = Number(k.initial_cash || 100000);
      if (vals.length < 2) {
        vals.push(base, Number(k.total_equity || base));
      }
      const minV = Math.min(base, ...vals);
      const maxV = Math.max(base, ...vals);
      const pad = Math.max((maxV - minV) * 0.16, base * 0.005);
      const lo = minV - pad;
      const hi = maxV + pad;
      const W = 520;
      const H = 104;
      const xAt = (i) => (vals.length <= 1 ? W / 2 : (i / (vals.length - 1)) * (W - 16) + 8);
      const yAt = (v) => H - 10 - ((v - lo) / (hi - lo || 1)) * (H - 20);
      const baseY = yAt(base);
      const linePath = vals.map((v, i) => `${i === 0 ? "M" : "L"}${xAt(i).toFixed(1)},${yAt(v).toFixed(1)}`).join(" ");
      const areaPath = `${linePath} L${xAt(vals.length - 1).toFixed(1)},${H - 8} L${xAt(0).toFixed(1)},${H - 8} Z`;
      const isUp = Number(k.net_pnl || 0) >= 0;
      const strokeCol = isUp ? "#26a69a" : "#ef5350";
      const fillCol = isUp ? "rgba(38,166,154,0.22)" : "rgba(239,83,80,0.20)";
      const dots = curvePts.slice(-12).map((pt, idx, arr) => {
        const realIdx = vals.length - arr.length + idx;
        const cx = xAt(Math.max(0, realIdx));
        const cy = yAt(Number(pt.equity || base));
        return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${idx === arr.length - 1 ? 3.8 : 2.3}" fill="${strokeCol}"><title>${esc(pt.label || "")}: ${fmtTry(pt.equity)}</title></circle>`;
      }).join("");
      chartEl.innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Bakiye eğrisi">
        <defs><linearGradient id="eqGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${fillCol}"/><stop offset="100%" stop-color="rgba(0,0,0,0)"/></linearGradient></defs>
        <line x1="8" y1="${baseY.toFixed(1)}" x2="${W - 8}" y2="${baseY.toFixed(1)}" stroke="rgba(148,163,184,0.35)" stroke-dasharray="4 4" stroke-width="1"/>
        <path d="${areaPath}" fill="url(#eqGrad)"/>
        <path d="${linePath}" fill="none" stroke="${strokeCol}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>
        ${dots}
      </svg>`;
    }
    if (perfStatsEl) {
      const bt = perf.best_trade;
      const wt = perf.worst_trade;
      const pfText = perf.profit_factor === null || perf.profit_factor === undefined
        ? "—"
        : (perf.profit_factor >= 99 ? "∞" : Number(perf.profit_factor).toFixed(2));
      perfStatsEl.innerHTML = [
        ["Zirve Bakiye", fmtTry(perf.peak_equity ?? k.total_equity), ""],
        ["Maks. Düşüş", `%${Number(perf.max_drawdown_pct || 0).toFixed(2)}`, Number(perf.max_drawdown_pct || 0) < 0 ? "neg" : ""],
        ["Ort. İşlem K/Z", perf.total_sells > 0 ? `${perf.avg_trade_pnl >= 0 ? "+" : ""}${fmtTry(perf.avg_trade_pnl)}` : "—", chgCls(perf.avg_trade_pnl || 0)],
        ["Kâr Faktörü", pfText, ""],
        ["En İyi İşlem", bt ? `${bt.symbol} +${fmtTry(bt.pnl)}` : "—", bt ? "pos" : ""],
        ["En Kötü İşlem", wt ? `${wt.symbol} ${fmtTry(wt.pnl)}` : "—", wt ? "neg" : ""],
      ].map(([lbl, val, cls]) => `<div class="perf-stat"><span>${lbl}</span><strong class="mono ${cls}">${val}</strong></div>`).join("");
    }

    if (typeof updatePaperOrderTicketUI === "function") updatePaperOrderTicketUI(false);
    if (typeof updateRiskShieldUI === "function") updateRiskShieldUI();
    renderRiskDoctor(d);

    function fmtQty(val) {
      if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
      const n = Number(val);
      const maxF = n < 1 ? 6 : n < 100 ? 4 : 2;
      return n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: maxF });
    }

    function fmtDateTimeTr(iso) {
      if (!iso) return "—";
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return iso.slice(0, 16).replace("T", " ");
      return d.toLocaleString("tr-TR", {
        day: "2-digit", month: "2-digit", year: "numeric",
        hour: "2-digit", minute: "2-digit", second: "2-digit",
      });
    }

    // Bekleyen Emirler (Limit / Stop — Otomatik & Manuel)
    const ordEl = document.getElementById("paperOrdersTbody");
    const ordEmptyEl = document.getElementById("paperOrdersEmpty");
    const ordWrapEl = document.getElementById("paperOrdersTableWrap");
    const ordCntEl = document.getElementById("paperOrdersCount");
    const openOrders = d.orders || [];
    const autoCnt = openOrders.filter((o) => o.is_auto).length;
    if (ordCntEl) {
      ordCntEl.textContent = autoCnt > 0
        ? `${openOrders.length} açık emir (${autoCnt} oto)`
        : `${openOrders.length} açık emir`;
    }
    if (ordEl && !ordEl._delegated) {
      ordEl._delegated = true;
      ordEl.addEventListener("click", async (e) => {
        const btn = e.target.closest(".btn-paper-cancel-order");
        if (!btn || !ordEl.contains(btn) || btn.disabled) return;
        const oid = btn.dataset.oid;
        const orig = btn.textContent;
        btn.disabled = true;
        btn.textContent = "…";
        try {
          const res = await apiFetch(`/api/paper/orders/${encodeURIComponent(oid)}`, { method: "DELETE" });
          const jd = await res.json().catch(() => ({}));
          showToast(jd.message || jd.error || "Emir iptal edildi.");
          if (jd.summary) renderPaperTrading(jd.summary, false);
        } catch {
          showToast("Emir iptal edilemedi.");
        } finally {
          if (document.body.contains(btn)) {
            btn.disabled = false;
            btn.textContent = orig;
          }
        }
      });
    }
    if (ordEl && ordEmptyEl && ordWrapEl) {
      if (!openOrders.length) {
        ordEmptyEl.classList.remove("hidden");
        ordWrapEl.classList.add("hidden");
        ordEl._lastHtml = "";
      } else {
        ordEmptyEl.classList.add("hidden");
        ordWrapEl.classList.remove("hidden");
        const ordHtml = openOrders.map((o) => {
          const isBuy = o.side === "BUY";
          const typeTr = o.order_type === "STOP" ? "STOP" : "LİMİT";
          const srcBadge = o.is_auto
            ? `<span class="po-src-badge oto" title="Otomatik risk/kâr emri">OTO</span>`
            : `<span class="po-src-badge man" title="Senin verdiğin manuel emir">MANUEL</span>`;
          const noteLine = o.note_clean
            ? `<div class="po-order-note">${esc(o.note_clean)}</div>`
            : "";
          const dist = o.distance_pct !== null && o.distance_pct !== undefined
            ? `<div style="font-size:10.5px;color:var(--text-dim);margin-top:2px">${o.distance_pct >= 0 ? "+" : ""}${Number(o.distance_pct).toFixed(2)}%</div>`
            : "";
          const amtTxt = isBuy ? fmtTry(o.amount_try) : `%${Number(o.sell_pct || 100).toFixed(0)} Sat`;
          const oCur = o.currency || "USD";
          const slTpTxt = isBuy && (o.stop_price || o.target_tp_price)
            ? `<span style="color:var(--red)">${o.stop_price ? fmtPrice(o.stop_price, oCur) : "Oto"}</span><div style="color:var(--green-bright);margin-top:2px">${o.target_tp_price ? fmtPrice(o.target_tp_price, oCur) : "Oto"}</div>`
            : `<span style="color:var(--text-dim)">Otomatik</span>`;
          return `<tr>
            <td><strong>${esc(o.symbol)}</strong><div style="font-size:10.5px;color:var(--text-dim);margin-top:2px">${fmtDateTimeTr(o.created_at)}</div></td>
            <td><span class="po-order-tag ${isBuy ? "buy" : "sell"}">${typeTr} ${isBuy ? "AL" : "SAT"}</span>${srcBadge}${noteLine}</td>
            <td class="num mono" style="color:#f8fafc;font-weight:700">${fmtPrice(o.target_price, oCur)}</td>
            <td class="num mono">${o.live_price ? fmtPrice(o.live_price, oCur) : "—"}${dist}</td>
            <td class="num mono">${amtTxt}</td>
            <td class="num mono" style="font-size:11px">${slTpTxt}</td>
            <td class="col-action" style="white-space:nowrap">
              <button type="button" class="ghost-btn danger btn-paper-cancel-order" data-oid="${esc(o.id)}" style="padding:4px 9px;font-size:11px">İptal</button>
            </td>
          </tr>`;
        }).join("");
        if (ordEl._lastHtml !== ordHtml) {
          ordEl.innerHTML = ordHtml;
          ordEl._lastHtml = ordHtml;
        }
      }
    }

    const posWrap = document.getElementById("paperPositionsCards");
    if (posWrap && !posWrap._delegated) {
      posWrap._delegated = true;
      posWrap.addEventListener("click", async (e) => {
        const ch = e.target.closest(".btn-paper-chart");
        if (ch) { switchView("studio", ch.dataset.pcsym); return; }
      const ordB = e.target.closest(".btn-paper-order-pos");
      if (ordB) {
        const sym = ordB.dataset.posym;
        const symInp = document.getElementById("paperOrderSym");
        if (symInp) symInp.value = sym;
        state.paperOrderSide = "SELL";
        state.paperOrderType = "LIMIT";
        if (typeof window._switchPaperSubtab === "function") window._switchPaperSubtab("trade");
        updatePaperOrderTicketUI(true);
        document.getElementById("paperOrderCard")?.scrollIntoView({ behavior: "smooth", block: "center" });
        return;
      }
        const cl = e.target.closest(".btn-paper-close");
        if (cl) {
          const sym = cl.dataset.psym;
          const btnText = cl.textContent;
          cl.disabled = true;
          cl.textContent = "Satılıyor…";
          try {
            const res = await fetch("/api/paper/sell", {
              method: "POST",
              headers: { "Content-Type": "application/json", "X-Requested-With": "PiyasaAnaliz" },
              body: JSON.stringify({ symbol: sym }),
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok && data.summary) {
              renderPaperTrading(data.summary, false);
              showToast(data.message || `${sym} satıldı.`);
              fetchLeaderboard();
            } else {
              showToast(data.error || data.message || "Satış başarısız.");
              cl.disabled = false;
              cl.textContent = btnText;
            }
          } catch {
            showToast("Bağlantı hatası.");
            cl.disabled = false;
            cl.textContent = btnText;
          }
        }
      });
    }
    if (posWrap) {
      const positions = d.positions || [];
      if (!positions.length) {
        posWrap.innerHTML = `<div class="pos-empty-card">Açık sanal pozisyon yok. Yukarıdan alım yapabilir veya <strong>Sinyal Turu Çalıştır</strong>'a basabilirsin.</div>`;
      } else {
        const fmtHeld = (iso) => {
          if (!iso) return "";
          const dt = new Date(iso);
          if (Number.isNaN(dt.getTime())) return "";
          const mins = Math.max(0, Math.floor((Date.now() - dt.getTime()) / 60000));
          if (mins < 60) return `${mins} dk oldu`;
          const hrs = Math.floor(mins / 60);
          if (hrs < 24) return `${hrs} sa ${mins % 60} dk oldu`;
          const days = Math.floor(hrs / 24);
          return `${days} gün ${hrs % 24} sa oldu`;
        };
        const usdTryNow = Number(d.usd_try || 0);
        posWrap.innerHTML = positions.map((p) => {
          const isUp = Number(p.unrealized_pnl || 0) >= 0;
          const prevP = state.lastPaperPrices.get(p.symbol);
          const curP = Number(p.live_price);
          let flash = "";
          if (prevP !== undefined && Number.isFinite(curP)) {
            flash = curP > prevP + 1e-12 ? "flash-up" : curP < prevP - 1e-12 ? "flash-down" : "";
          }
          if (Number.isFinite(curP)) state.lastPaperPrices.set(p.symbol, curP);
          const isLocked = Number(p.stop_price) > 0 && Number(p.entry_price) > 0 && Number(p.stop_price) >= Number(p.entry_price);
          const stopTag = p.stop_mode === "trailing"
            ? `<span class="cat-dot" style="color:#2dd4bf;border-color:rgba(45,212,191,.45)">TRAIL</span>`
            : p.stop_mode === "profit_lock"
              ? `<span class="cat-dot" style="color:#4ade80;border-color:rgba(74,222,128,.5)">KÂR KİLİDİ</span>`
              : p.stop_mode === "breakeven"
                ? `<span class="cat-dot" style="color:#60a5fa;border-color:rgba(96,165,250,.45)">BE+</span>`
                : "";
          const entryTryUnit = usdTryNow > 0 ? (Number(p.entry_price) * usdTryNow) : 0;
          const feePaid = Number(p.fee_paid || 0);
          const netAfterFee = Number(p.unrealized_pnl || 0) - feePaid;
          const heldTxt = fmtHeld(p.opened_at);
          return `<div class="pos-card ${isUp ? "is-up" : "is-down"}" data-pos-sym="${esc(p.symbol)}">
            <div class="pos-card-head">
              <div>
                <div class="pos-card-sym">
                  <strong>${esc(p.symbol)}</strong>
                  ${stopTag}
                </div>
                <div class="pos-card-date">Alım: <b>${fmtDateTimeTr(p.opened_at)}</b>${heldTxt ? ` · ${heldTxt}` : ""}</div>
              </div>
              <div class="pos-card-pnl">
                <strong class="mono ${isUp ? "text-green" : "text-red"}">${isUp ? "+" : ""}${fmtTry(p.unrealized_pnl)}</strong>
                <span class="mono ${isUp ? "up" : "down"}">${fmtPct(p.unrealized_pct)}</span>
              </div>
            </div>
            <div class="pos-card-stats">
              <div class="pos-stat">
                <span>Kaç Adet Aldım</span>
                <strong>${fmtQty(p.quantity)} ${esc(p.symbol)}</strong>
                <small>Maliyet: ${fmtTry(p.cost_try ?? p.cost_usd)}</small>
              </div>
              <div class="pos-stat">
                <span>Kaçtan Aldım</span>
                <strong>${fmtPrice(p.entry_price, p.currency || "USD")}</strong>
                <small>${(p.currency || "USD") === "TRY" ? "TL bazlı" : (entryTryUnit > 0 ? `≈ ${fmtTry(entryTryUnit)} / adet` : "—")}</small>
              </div>
              <div class="pos-stat">
                <span>Canlı Fiyat</span>
                <strong class="${flash}">${fmtPrice(p.live_price, p.currency || "USD")}</strong>
                <small>Değer: ${fmtTry(p.market_value)}</small>
              </div>
              <div class="pos-stat">
                <span>${isLocked ? "Kâr Kilidi / Hedef" : "Stop / Hedef"}</span>
                <strong style="color:${isLocked ? "#4ade80" : "#f87171"}">${fmtPrice(p.stop_price, p.currency || "USD")}</strong>
                <small style="color:#34d399">Hedef: ${fmtPrice(p.target_price, p.currency || "USD")}</small>
              </div>
            </div>
            <div class="pos-card-foot">
              <span class="pos-card-note">Komisyon dahil net: <b class="mono ${netAfterFee >= 0 ? "text-green" : "text-red"}">${netAfterFee >= 0 ? "+" : ""}${fmtTry(netAfterFee)}</b></span>
              <div class="pos-card-actions">
                <button type="button" class="ghost-btn btn-paper-chart" data-pcsym="${esc(p.symbol)}" style="padding:4px 9px;font-size:11px">Grafik</button>
                <button type="button" class="ghost-btn btn-paper-order-pos" data-posym="${esc(p.symbol)}" style="padding:4px 9px;font-size:11px">Emir</button>
                <button type="button" class="ghost-btn danger btn-paper-close" data-psym="${esc(p.symbol)}" style="padding:4px 10px;font-size:11px">Sat</button>
              </div>
            </div>
          </div>`;
        }).join("");
      }
    }

    const posEl = document.getElementById("paperPositionsTbody");
    if (posEl && !posEl._delegated) {
      posEl._delegated = true;
      posEl.addEventListener("click", async (e) => {
        const chartBtn = e.target.closest(".btn-paper-chart");
        if (chartBtn && posEl.contains(chartBtn)) {
          switchView("studio", chartBtn.dataset.pcsym);
          return;
        }
        const orderPosBtn = e.target.closest(".btn-paper-order-pos");
        if (orderPosBtn && posEl.contains(orderPosBtn)) {
          if (typeof prefillPaperOrder === "function") {
            prefillPaperOrder(orderPosBtn.dataset.posym, "SELL", "LIMIT");
          }
          return;
        }
        const closeBtn = e.target.closest(".btn-paper-close");
        if (closeBtn && posEl.contains(closeBtn) && !closeBtn.disabled) {
          const sym = closeBtn.dataset.psym;
          const orig = closeBtn.textContent;
          closeBtn.disabled = true;
          closeBtn.textContent = "…";
          try {
            const res = await apiFetch("/api/paper/sell", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ symbol: sym }) });
            const jd = await res.json().catch(() => ({}));
            showToast(jd.message || jd.error || "İşlem tamamlandı.");
            if (jd.summary) renderPaperTrading(jd.summary, false);
          } catch {
            showToast("Satış isteği gönderilemedi.");
          } finally {
            if (document.body.contains(closeBtn)) {
              closeBtn.disabled = false;
              closeBtn.textContent = orig;
            }
          }
        }
      });
    }

    const positions = d.positions || [];
    const symKey = positions.map((p) => `${p.symbol}:${p.opened_at}:${Number(p.quantity).toFixed(6)}`).join("|");
    if (posEl) {
      if (!positions.length) {
      const emptyPosHtml = `<tr><td colspan="8" class="table-message" style="padding:20px;font-size:12px">Açık sanal pozisyon yok. Yukarıdaki Emir Panelinden alım yap veya <strong>Sinyal Turu Çalıştır</strong>'a bas.</td></tr>`;
      if (posEl._lastSyms !== "__empty__") {
        posEl.innerHTML = emptyPosHtml;
        posEl._lastSyms = "__empty__";
      }
    } else if (posEl._lastSyms === symKey && posEl.querySelectorAll("tr[data-pos-sym]").length === positions.length) {
      // Pozisyon listesi aynıysa butonları silmeden sadece canlı fiyat/değer/stop/KZ hücrelerini yerinde güncelle
      positions.forEach((p) => {
        const tr = posEl.querySelector(`tr[data-pos-sym="${CSS.escape(p.symbol)}"]`);
        if (!tr) return;
        const prevP = state.lastPaperPrices.get(p.symbol);
        const curP = Number(p.live_price);
        let flash = "";
        if (prevP !== undefined && Number.isFinite(curP)) {
          flash = curP > prevP + 1e-12 ? "flash-up" : curP < prevP - 1e-12 ? "flash-down" : "";
        }
        if (Number.isFinite(curP)) state.lastPaperPrices.set(p.symbol, curP);

        const pCur = p.currency || "USD";
        const liveTd = tr.querySelector(".pp-live");
        if (liveTd) {
          const nextTxt = fmtPrice(p.live_price, pCur);
          if (liveTd.textContent !== nextTxt) liveTd.textContent = nextTxt;
          if (flash) {
            liveTd.classList.remove("flash-up", "flash-down");
            void liveTd.offsetWidth;
            liveTd.classList.add(flash);
          }
        }
        const valTd = tr.querySelector(".pp-val");
        if (valTd) {
          const valHtml = `${fmtTry(p.cost_try ?? p.cost_usd)}<div style="font-size:10.5px;color:#cbd5e1;margin-top:2px">${fmtTry(p.market_value)}</div>`;
          if (valTd.innerHTML !== valHtml) valTd.innerHTML = valHtml;
        }
        const _fmtPaperStopHtml = (p) => {
          const pc = p.currency || "USD";
          const isLocked = Number(p.stop_price) > 0 && Number(p.entry_price) > 0 && Number(p.stop_price) >= Number(p.entry_price);
          const stopColor = isLocked ? "var(--green-bright)" : "var(--red)";
          const modeBadge = p.stop_mode === "trailing"
            ? ` <span class="cat-dot" style="color:#2dd4bf;border-color:rgba(45,212,191,.45)">TRAIL</span>`
            : p.stop_mode === "profit_lock"
              ? ` <span class="cat-dot" style="color:#4ade80;border-color:rgba(74,222,128,.5)">KÂR KİLİDİ</span>`
              : p.stop_mode === "breakeven"
                ? ` <span class="cat-dot" style="color:#60a5fa;border-color:rgba(96,165,250,.45)">BE+</span>`
                : "";
          return `<span style="color:${stopColor};font-weight:${isLocked ? "700" : "500"}">${fmtPrice(p.stop_price, pc)}</span>${modeBadge}<div style="color:var(--green-bright);margin-top:2px">${fmtPrice(p.target_price, pc)}</div>`;
        };
        const stopTd = tr.querySelector(".pp-stop");
        if (stopTd) {
          const stopHtml = _fmtPaperStopHtml(p);
          if (stopTd.innerHTML !== stopHtml) stopTd.innerHTML = stopHtml;
        }
        const pnlTd = tr.querySelector(".pp-pnl");
        if (pnlTd) {
          pnlTd.className = `num mono pp-pnl ${chgCls(p.unrealized_pnl)}`;
          const pnlHtml = `${p.unrealized_pnl >= 0 ? "+" : ""}${fmtTry(p.unrealized_pnl)}<div style="font-size:10.5px;margin-top:2px">${fmtPct(p.unrealized_pct)}</div>`;
          if (pnlTd.innerHTML !== pnlHtml) pnlTd.innerHTML = pnlHtml;
        }
      });
    } else {
      posEl.innerHTML = positions.map((p) => {
        const pc = p.currency || "USD";
        const prevP = state.lastPaperPrices.get(p.symbol);
        const curP = Number(p.live_price);
        let flash = "";
        if (prevP !== undefined && Number.isFinite(curP)) {
          flash = curP > prevP + 1e-12 ? "flash-up" : curP < prevP - 1e-12 ? "flash-down" : "";
        }
        if (Number.isFinite(curP)) state.lastPaperPrices.set(p.symbol, curP);
        const isLocked = Number(p.stop_price) > 0 && Number(p.entry_price) > 0 && Number(p.stop_price) >= Number(p.entry_price);
        const stopColor = isLocked ? "var(--green-bright)" : "var(--red)";
        const modeBadge = p.stop_mode === "trailing"
          ? ` <span class="cat-dot" style="color:#2dd4bf;border-color:rgba(45,212,191,.45)">TRAIL</span>`
          : p.stop_mode === "profit_lock"
            ? ` <span class="cat-dot" style="color:#4ade80;border-color:rgba(74,222,128,.5)">KÂR KİLİDİ</span>`
            : p.stop_mode === "breakeven"
              ? ` <span class="cat-dot" style="color:#60a5fa;border-color:rgba(96,165,250,.45)">BE+</span>`
              : "";
        return `<tr data-pos-sym="${esc(p.symbol)}">
        <td><strong>${esc(p.symbol)}</strong><div style="font-size:10.5px;color:var(--text-dim);margin-top:2px">${fmtDateTimeTr(p.opened_at)}</div></td>
        <td class="num mono">${fmtQty(p.quantity)} <span style="font-size:10px;color:var(--text-dim)">${esc(p.symbol)}</span></td>
        <td class="num mono">${fmtPrice(p.entry_price, pc)}</td>
        <td class="num mono pp-live ${flash}" style="color:#f8fafc;font-weight:700">${fmtPrice(p.live_price, pc)}</td>
        <td class="num mono pp-val">${fmtTry(p.cost_try ?? p.cost_usd)}<div style="font-size:10.5px;color:#cbd5e1;margin-top:2px">${fmtTry(p.market_value)}</div></td>
        <td class="num mono pp-stop" style="font-size:11px"><span style="color:${stopColor};font-weight:${isLocked ? "700" : "500"}">${fmtPrice(p.stop_price, pc)}</span>${modeBadge}<div style="color:var(--green-bright);margin-top:2px">${fmtPrice(p.target_price, pc)}</div></td>
        <td class="num mono pp-pnl ${chgCls(p.unrealized_pnl)}">${p.unrealized_pnl >= 0 ? "+" : ""}${fmtTry(p.unrealized_pnl)}<div style="font-size:10.5px;margin-top:2px">${fmtPct(p.unrealized_pct)}</div></td>
        <td class="col-action" style="white-space:nowrap">
          <button type="button" class="ghost-btn btn-paper-chart" data-pcsym="${esc(p.symbol)}" style="padding:4px 8px;font-size:11px;margin-right:4px" title="Gerçek grafikte AL/STOP/HEDEF gör">Grafik</button>
          <button type="button" class="ghost-btn btn-paper-order-pos" data-posym="${esc(p.symbol)}" style="padding:4px 8px;font-size:11px;margin-right:4px" title="Bu varlık için Limit/Stop satış emri ver">Emir</button>
          <button type="button" class="ghost-btn danger btn-paper-close" data-psym="${esc(p.symbol)}" style="padding:4px 9px;font-size:11px">Sat</button>
        </td>
      </tr>`;
      }).join("");
      posEl._lastSyms = symKey;
      }
    }

    const trdEl = document.getElementById("paperTradesTbody");
    if (trdEl && !trdEl._delegated) {
      trdEl._delegated = true;
      trdEl.addEventListener("click", (e) => {
        const tr = e.target.closest("tr[data-tcsym]");
        if (tr && trdEl.contains(tr)) switchView("studio", tr.dataset.tcsym);
      });
    }
    const trades = d.trades || [];
    const tradesHtml = !trades.length
      ? `<tr><td colspan="8" class="table-message" style="padding:20px;font-size:12px">Henüz sanal işlem yapılmadı.</td></tr>`
      : trades.map((t) => {
        const isBuy = t.side === "BUY";
        const pnlTxt = t.realized_pnl !== null && t.realized_pnl !== undefined
          ? `<span class="${chgCls(t.realized_pnl)}">${t.realized_pnl >= 0 ? "+" : ""}${fmtTry(t.realized_pnl)}</span>`
          : `<span style="color:var(--text-dim)">—</span>`;
        return `<tr class="fund-row" data-tcsym="${esc(t.symbol)}" title="Grafikte AL/SAT işaretini gör">
          <td class="mono" style="font-size:11px;color:var(--text-dim);white-space:nowrap">${fmtDateTimeTr(t.created_at)}</td>
          <td><span class="signal-badge ${isBuy ? "buy_watch" : "caution"}">${isBuy ? "AL" : "SAT"}</span></td>
          <td><strong>${esc(t.symbol)}</strong></td>
          <td class="num mono">${fmtQty(t.quantity)}</td>
          <td class="num mono">${fmtPrice(t.price, t.currency || "USD")}</td>
          <td class="num mono">${fmtTry(t.gross_usd)}<div style="font-size:10px;color:var(--text-dim);margin-top:2px">Kom: ${fmtTry(t.fee_usd)}</div></td>
          <td class="num mono">${pnlTxt}</td>
          <td style="font-size:11px;color:var(--text-muted)">${esc(t.reason || "—")}</td>
        </tr>`;
      }).join("");
    if (trdEl._lastHtml !== tradesHtml) {
      trdEl.innerHTML = tradesHtml;
      trdEl._lastHtml = tradesHtml;
    }
  }

  function isUserInteracting() {
    return state.pointerActive || (Date.now() - state.lastPointerAt < 550);
  }

  // Dokunma / tıklama sırasında arka plan DOM yenilemesini kısa süre ertele (ilk dokunuş kaçmasın)
  document.addEventListener("pointerdown", () => { state.pointerActive = true; state.lastPointerAt = Date.now(); }, { capture: true, passive: true });
  document.addEventListener("pointerup", () => { state.pointerActive = false; state.lastPointerAt = Date.now(); }, { capture: true, passive: true });
  document.addEventListener("pointercancel", () => { state.pointerActive = false; state.lastPointerAt = Date.now(); }, { capture: true, passive: true });
  document.addEventListener("touchstart", () => { state.pointerActive = true; state.lastPointerAt = Date.now(); }, { capture: true, passive: true });
  document.addEventListener("touchend", () => { state.pointerActive = false; state.lastPointerAt = Date.now(); }, { capture: true, passive: true });
  document.addEventListener("touchcancel", () => { state.pointerActive = false; state.lastPointerAt = Date.now(); }, { capture: true, passive: true });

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

    // Sanal cüzdan sekmesi açıkken coin fiyatlarını data_version'dan bağımsız her 6 saniyede canlı güncelle
    clearInterval(state.paperLiveTimer);
    state.paperLiveTimer = setInterval(() => {
      if (document.hidden || isUserInteracting()) return;
      if (state.view === "portfolio") fetchPaperTrading(false);
    }, 6000);

    function sendBrowserNotification(title, body, tag = "") {
      try {
        if (typeof window === "undefined" || !("Notification" in window)) return;
        if (Notification.permission !== "granted") return;
        const n = new Notification(title, {
          body: body || "",
          icon: "/icon-192.png",
          badge: "/icon-192.png",
          tag: tag || undefined,
          renotify: Boolean(tag),
        });
        n.onclick = () => {
          try { window.focus(); } catch {}
          if (typeof switchView === "function") switchView("portfolio");
          if (typeof window._switchPaperSubtab === "function") window._switchPaperSubtab("opportunities");
          n.close();
        };
      } catch {}
    }

    function syncBrowserNotifButton() {
      const btn = document.getElementById("enableBrowserNotifBtn");
      if (!btn) return;
      if (typeof window === "undefined" || !("Notification" in window)) {
        btn.textContent = "🔔 Tarayıcı Bildirimi Yok";
        btn.disabled = true;
        return;
      }
      if (Notification.permission === "granted") {
        btn.textContent = "✅ Bildirimler Açık";
        btn.classList.add("is-granted");
      } else if (Notification.permission === "denied") {
        btn.textContent = "🔕 Tarayıcıda Engelli";
        btn.classList.remove("is-granted");
      } else {
        btn.textContent = "🔔 Bildirimleri Aç";
        btn.classList.remove("is-granted");
      }
    }
    window._syncBrowserNotifButton = syncBrowserNotifButton;

    function fmtOppCountdown(sec) {
      if (sec == null || !Number.isFinite(Number(sec))) return "—";
      const s = Math.max(0, Math.round(Number(sec)));
      const m = Math.floor(s / 60);
      const r = s % 60;
      return m > 0 ? `${m} dk ${r} sn` : `${r} sn`;
    }

    function renderCoinOpportunities(data) {
      if (!data) return;
      const live = Array.isArray(data.live_buys) ? data.live_buys : [];
      const hist = Array.isArray(data.history) ? data.history : [];
      const badge = document.getElementById("paperOppBadge");
      if (badge) {
        badge.textContent = String(live.length);
        badge.classList.toggle("hidden", live.length === 0);
      }
      const ivBadge = document.getElementById("oppIntervalBadge");
      if (ivBadge && data.interval_sec) {
        ivBadge.textContent = `Her ${Math.max(1, Math.round(Number(data.interval_sec) / 60))} dk`;
      }
      const metaEl = document.getElementById("oppScanMeta");
      if (metaEl) {
        metaEl.textContent = data.running
          ? "⏳ Coin ve tüm piyasalar şu an taranıyor…"
          : `Coin, BIST, Yabancı, Altın & Döviz otomatik taranıyor · Sonraki kontrol: ${fmtOppCountdown(data.next_scan_in_sec)}`;
      }
      const liveCnt = document.getElementById("oppLiveCount");
      if (liveCnt) liveCnt.textContent = live.length ? `${live.length} aktif ALINIR fırsatı` : "Şu an temiz fırsat yok";
      const histCnt = document.getElementById("oppHistCount");
      if (histCnt) histCnt.textContent = hist.length ? `Son ${hist.length} kayıt` : "Kayıt yok";

      const OPP_CAT_LBL = { coin: "Coin", bist: "BIST", yabanci: "Yabancı", altin: "Altın", doviz: "Döviz", endeks: "Endeks" };
      const liveGrid = document.getElementById("oppLiveGrid");
      if (liveGrid) {
        if (!live.length) {
          liveGrid.innerHTML = `<div class="pos-empty-card">Bu kategoride şu an Düşen Bıçak &amp; FOMO filtresinden geçen ALINIR fırsatı yok. Radar sürekli tarayıp fırsat bulduğunda bildirim gönderecek.</div>`;
        } else {
          liveGrid.innerHTML = live.map((it) => {
            const sym = String(it.symbol || "").toUpperCase();
            const tfLbl = it.timeframe === "1d" ? "1G" : "1S";
            const catLbl = OPP_CAT_LBL[it.category] || "Coin";
            const cur = it.currency || (it.category === "bist" || it.category === "doviz" ? "TRY" : "USD");
            const pr = Number(it.price || 0);
            const tp = Number(it.target_price || 0);
            const sl = Number(it.stop_price || 0);
            const upPct = (pr > 0 && tp > pr) ? ((tp - pr) / pr * 100) : null;
            const sc = Math.round(Number(it.score || 0));
            const rsi = it.rsi14 != null ? Number(it.rsi14).toFixed(0) : "—";
            return `<div class="opp-card">
              <div class="opp-card-top">
                <div class="opp-card-sym">
                  <strong>${esc(sym)}</strong>
                  <span class="opp-tf-pill">${catLbl}</span>
                  <span class="opp-tf-pill">${tfLbl}</span>
                </div>
                <span class="opp-score-pill">ALINIR · ${sc}</span>
              </div>
              <div class="opp-card-metrics">
                <div><span>Fiyat</span><strong class="mono">${fmtPrice(pr, cur)}</strong></div>
                <div><span>Hedef</span><strong class="mono pos">${tp > 0 ? fmtPrice(tp, cur) : "—"}${upPct ? ` (+%${upPct.toFixed(1)})` : ""}</strong></div>
                <div><span>Stop / RSI</span><strong class="mono">${sl > 0 ? fmtPrice(sl, cur) : "—"} · RSI ${rsi}</strong></div>
              </div>
              <div class="opp-card-reason">${esc(it.reasons || "Çoklu indikatör alım onayı")}</div>
              <div class="opp-card-actions">
                <button type="button" class="btn-solid opp-buy-btn" data-opp-buy="${esc(sym)}">Hemen Al</button>
                <button type="button" class="ghost-btn opp-chart-btn" data-opp-chart="${esc(sym)}">Grafik</button>
              </div>
            </div>`;
          }).join("");

          liveGrid.querySelectorAll("[data-opp-buy]").forEach((btn) => {
            btn.addEventListener("click", () => {
              const sym = btn.dataset.oppBuy;
              const symSel = document.getElementById("paperOrderSym");
              if (symSel) {
                symSel.value = sym;
                symSel.dispatchEvent(new Event("input", { bubbles: true }));
                symSel.dispatchEvent(new Event("change", { bubbles: true }));
              }
              const sideBuy = document.getElementById("paperSideBuy");
              if (sideBuy) sideBuy.click();
              if (typeof window._switchPaperSubtab === "function") window._switchPaperSubtab("trade");
              showToast(`${sym} Al / Sat paneline yüklendi — AI yorumu güncelleniyor.`);
            });
          });
          liveGrid.querySelectorAll("[data-opp-chart]").forEach((btn) => {
            btn.addEventListener("click", () => {
              const sym = btn.dataset.oppChart;
              if (typeof openChartStudio === "function") openChartStudio(sym);
            });
          });
        }
      }

      const histList = document.getElementById("oppHistoryList");
      if (histList) {
        if (!hist.length) {
          histList.innerHTML = `<div class="pos-empty-card">Tarayıcı yeni alınabilir fırsat bulduğunda bildirim geçmişi burada birikecek.</div>`;
        } else {
          const histCatMap = { coin: "Coin", bist: "BIST", yabanci: "Yabancı", altin: "Altın", doviz: "Döviz", endeks: "Endeks" };
          histList.innerHTML = hist.slice(0, 15).map((h) => {
            const sym = String(h.symbol || "").toUpperCase();
            const tfLbl = h.timeframe === "1d" ? "1G" : "1S";
            const sc = Math.round(Number(h.score || 0));
            const hCat = String(h.category || "coin").toLowerCase();
            const catLbl = histCatMap[hCat] || hCat.toUpperCase();
            return `<div class="opp-hist-row" data-hist-sym="${esc(sym)}" style="cursor:pointer" title="Tıkla: ${esc(sym)} Al / Sat panelinde aç">
              <div class="opp-hist-left">
                <div class="opp-hist-head">
                  <strong>${esc(sym)}</strong>
                  <span class="opp-tf-pill">${esc(catLbl)}</span>
                  <span class="opp-tf-pill">${tfLbl}</span>
                  <span class="opp-score-pill">Skor ${sc}</span>
                  <span class="opp-hist-time">${fmtTime(h.created_at)}</span>
                </div>
                <div class="opp-hist-reason">${esc(h.reasons || "")}</div>
              </div>
              <div class="opp-hist-right mono">
                <div>${fmtPrice(h.price, h.currency || "USD")}</div>
                ${h.target_price ? `<small class="pos">→ ${fmtPrice(h.target_price, h.currency || "USD")}</small>` : ""}
              </div>
            </div>`;
          }).join("");
          histList.querySelectorAll("[data-hist-sym]").forEach((row) => {
            row.addEventListener("click", () => {
              const sym = row.dataset.histSym;
              if (sym && typeof window._sendAiPlanToPaper === "function") {
                window._sendAiPlanToPaper(sym, 0, 0, "ALINIR");
              }
            });
          });
        }
      }
    }

    async function fetchCoinOpportunities() {
      try {
        const cat = state.oppCategory || "all";
        const res = await fetch(`/api/coin-opportunities?limit=24&category=${encodeURIComponent(cat)}`, { cache: "no-store" });
        if (!res.ok) return;
        const data = await res.json();
        renderCoinOpportunities(data);
      } catch {}
    }
    window._fetchCoinOpportunities = fetchCoinOpportunities;

    const oppCatFilterEl = document.getElementById("oppCatFilter");
    if (oppCatFilterEl && !oppCatFilterEl._bound) {
      oppCatFilterEl._bound = true;
      oppCatFilterEl.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-oppcat]");
        if (!btn) return;
        state.oppCategory = btn.dataset.oppcat || "all";
        oppCatFilterEl.querySelectorAll("[data-oppcat]").forEach((b) => {
          b.classList.toggle("active", b.dataset.oppcat === state.oppCategory);
        });
        fetchCoinOpportunities();
      });
    }

    clearInterval(state.livePollTimer);
    state.livePollTimer = setInterval(async () => {
      if (isUserInteracting()) return;
      try {
        const res = await fetch(`/api/refresh-status?alert_seq=${state.alertSeq}`, { cache: "no-store" });
        if (res.status === 401) { window.location.replace("/login.html"); return; }
        if (!res.ok) return;
        const st = await res.json();
        if (isUserInteracting()) return;
        applyAutoUi(st.auto, Boolean(st.running || st.crypto_running || st.analysis_running));
        if (st.latest_alert_seq > state.alertSeq) state.alertSeq = st.latest_alert_seq;
        if (Array.isArray(st.new_alerts) && st.new_alerts.length) {
          playAlertChime();
          let hasOpp = false;
          let hasBot = false;
          st.new_alerts.forEach((ev) => {
            const icon = ev.kind === "opportunity" ? "🟢" : (ev.kind === "bot" ? "🤖" : "🔔");
            showToast(`${icon} ${ev.title}: ${ev.message}`);
            sendBrowserNotification(`${icon} ${ev.title}`, ev.message, ev.id || ev.symbol || "");
            if (ev.kind === "opportunity") hasOpp = true;
            if (ev.kind === "bot") hasBot = true;
          });
          fetchMeta();
          if (state.view === "alarms") fetchAlarms();
          if (hasOpp) fetchCoinOpportunities();
          if (hasBot && state.view === "portfolio") fetchPaperTrading(false);
        }
        if (st.coin_scan_version && st.coin_scan_version !== state.coinScanVersion) {
          state.coinScanVersion = st.coin_scan_version;
          fetchCoinOpportunities();
        }
        if (document.hidden) return;
        if (st.crosscheck_version && st.crosscheck_version !== state.crosscheckVersion) {
          state.crosscheckVersion = st.crosscheck_version;
          fetchMeta();
          if (el.verifyModal && !el.verifyModal.classList.contains("hidden")) openVerifyModal();
        }
        if (st.data_version && st.data_version !== state.dataVersion) {
          state.dataVersion = st.data_version;
          const nowTs = Date.now();
          const onMarketView = state.view === "markets";
          if (onMarketView) {
            await fetchSummaryStrip();
            state.lastBgStripAt = nowTs;
            if (nowTs - state.lastBgMetaAt > 20000) {
              state.lastBgMetaAt = nowTs;
              fetchMeta();
            }
            if (isUserInteracting()) return;
            if (state.view === "markets" && state.category !== "funds") await fetchAssets(true);
          } else {
            // Başka sekmedeyken üst şerit / portföyü makul aralıkla güncelle, sunucuyu yorma
            if (state.view === "portfolio" && nowTs - state.lastBgPortfolioAt > 15000) {
              state.lastBgPortfolioAt = nowTs;
              fetchPortfolio();
            }
            if (nowTs - state.lastBgStripAt > 25000) {
              state.lastBgStripAt = nowTs;
              fetchSummaryStrip();
            }
          }
        }
        if (st.analysis_version && st.analysis_version !== state.analysisVersion) {
          state.analysisVersion = st.analysis_version;
          if (state.view === "analysis") await fetchAnalysis();
        }
        if (st.coin_scan_version && st.coin_scan_version !== state.coinScanVersion) {
          state.coinScanVersion = st.coin_scan_version;
          if (state.view === "analysis") await fetchCoinSignals();
        }
        if (st.funds_version && st.funds_version !== state.fundsVersion) {
          state.fundsVersion = st.funds_version;
          state.allFundsCache = null;
          if (state.view === "markets" && state.category === "funds") await fetchFunds();
        }
      } catch {}
    }, 5000);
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
  [el.verifyModal, el.mobileModal, el.fundModal, el.fundCompareModal].filter(Boolean).forEach((m) => m.addEventListener("click", (e) => { if (e.target === m) m.classList.add("hidden"); }));

  if (el.openFundCompareBtn) el.openFundCompareBtn.addEventListener("click", openFundCompareModal);
  const openCmp2 = document.getElementById("openFundCompareBtn2");
  if (openCmp2) openCmp2.addEventListener("click", openFundCompareModal);
  if (el.fmAddCompareBtn) el.fmAddCompareBtn.addEventListener("click", () => {
    if (state.currentFundCode) toggleFundCompareCode(state.currentFundCode, false);
  });
  if (el.fcClearBtn) el.fcClearBtn.addEventListener("click", () => {
    state.fundCompareCodes = [];
    updateFundCompareBadge();
    openFundCompareModal();
  });
  if (el.fcAddForm) el.fcAddForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const code = (el.fcCodeInput.value || "").toUpperCase().replace(/[^A-Z0-9]/g, "").trim();
    if (!code) return;
    if (state.fundCompareCodes.includes(code)) { showToast(`${code} zaten listede.`); return; }
    if (state.fundCompareCodes.length >= 3) { showToast("En fazla 3 fon karşılaştırabilirsin."); return; }
    state.fundCompareCodes.push(code);
    el.fcCodeInput.value = "";
    updateFundCompareBadge();
    openFundCompareModal();
  });
  document.querySelectorAll(".fc-preset-btn").forEach((b) => b.addEventListener("click", () => {
    state.fundCompareCodes = b.dataset.pair.split(",").filter(Boolean).slice(0, 3);
    updateFundCompareBadge();
    openFundCompareModal();
  }));

  if (el.fundsCategoryBar) el.fundsCategoryBar.querySelectorAll(".filter-btn").forEach((b) => b.addEventListener("click", () => {
    el.fundsCategoryBar.querySelectorAll(".filter-btn").forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
    state.fundCat = b.dataset.fundcat;
    fetchFunds();
  }));
  let fundDeb = null;
  if (el.fundsSearchInput) {
    el.fundsSearchInput.addEventListener("input", (e) => {
      state.fundQuery = e.target.value;
      el.fundsClearBtn.classList.toggle("hidden", !state.fundQuery);
      clearTimeout(fundDeb);
      fundDeb = setTimeout(fetchFunds, 120);
    });
    el.fundsSearchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && state.fundQuery.trim().length >= 2) {
        openFundModal(state.fundQuery.trim(), false);
      }
    });
  }
  if (el.fundsClearBtn) el.fundsClearBtn.addEventListener("click", () => {
    state.fundQuery = ""; el.fundsSearchInput.value = ""; el.fundsClearBtn.classList.add("hidden"); fetchFunds();
  });
  if (el.fundLookupBtn) el.fundLookupBtn.addEventListener("click", () => {
    const q = (el.fundsSearchInput.value || "").trim().toUpperCase();
    if (!q) { showToast("Örnek fon kodu gir: MAC, AFT, TCA, PPN, TI2…"); el.fundsSearchInput.focus(); return; }
    openFundModal(q, false);
  });
  if (el.fmRefreshLiveBtn) el.fmRefreshLiveBtn.addEventListener("click", () => {
    if (state.currentFundCode) openFundModal(state.currentFundCode, true);
  });
  if (el.fundsRefreshBtn) el.fundsRefreshBtn.addEventListener("click", async () => {
    showToast("Fon listesi güncelleniyor…");
    await fetch("/api/funds/refresh", { method: "POST" });
    setTimeout(fetchFunds, 2500);
  });
  if (el.jumpToAllFundsBtn) el.jumpToAllFundsBtn.addEventListener("click", () => {
    const q = (state.query || "").trim();
    state.category = "funds";
    if (q) {
      state.fundQuery = q;
      el.fundsSearchInput.value = q;
      el.fundsClearBtn.classList.remove("hidden");
    }
    renderFilterBars();
    updateScopes();
    syncMarketFundsMode();
    fetchFunds();
  });
  if (el.fundsMoreBtn) el.fundsMoreBtn.addEventListener("click", () => {
    state.fundLimit += 100;
    renderFundsRows();
  });
  document.querySelectorAll(".data-table th.sortable-f").forEach((th) => th.addEventListener("click", () => {
    const c = th.dataset.sort;
    state.fundSortDir = state.fundSortBy === c ? (state.fundSortDir === "asc" ? "desc" : "asc") : (c === "code" ? "asc" : "desc");
    state.fundSortBy = c;
    fetchFunds();
  }));

  if (el.autoIntervalSelect) el.autoIntervalSelect.addEventListener("change", async (e) => {
    const num = Number(e.target.value);
    const res = await fetch("/api/auto-config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(num <= 0 ? { enabled: false } : { enabled: true, full_interval_sec: num }) });
    if (res.ok) { const st = await res.json(); applyAutoUi(st.auto, Boolean(st.running)); showToast(num <= 0 ? "Duraklatıldı." : `Canlı: Coin 6 sn · Piyasa ${num / 60} dk`); }
  });

  let mDeb = null;
  el.searchInput.addEventListener("input", (e) => { state.query = e.target.value; el.clearSearchBtn.classList.toggle("hidden", !state.query); clearTimeout(mDeb); mDeb = setTimeout(fetchAssets, 100); });
  el.clearSearchBtn.addEventListener("click", () => { state.query = ""; el.searchInput.value = ""; el.clearSearchBtn.classList.add("hidden"); fetchAssets(); });

  const mModeBox = document.getElementById("marketViewMode");
  if (mModeBox) {
    mModeBox.querySelectorAll(".mkt-mode-btn").forEach((b) => b.addEventListener("click", () => {
      mModeBox.querySelectorAll(".mkt-mode-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.marketMode = b.dataset.mmode;
      syncMarketFundsMode();
      fetchAssets(true);
    }));
  }

  document.getElementById("marketMoreBtn")?.addEventListener("click", () => {
    state.marketLimit += 50;
    fetchAssets(true);
  });
  document.getElementById("marketShowAllBtn")?.addEventListener("click", () => {
    state.marketLimit = Math.max(state.lastMarketCount || 500, 1000);
    fetchAssets(true);
  });

  // Tablo Yoğunluk Seçici (Rahat / Kompakt)
  const densBox = document.getElementById("marketDensityMode");
  function applyTableDensity() {
    if (el.marketTableCard) el.marketTableCard.classList.toggle("table-compact", state.tableDensity === "compact");
    if (densBox) {
      densBox.querySelectorAll("[data-mdens]").forEach((b) => b.classList.toggle("active", b.dataset.mdens === state.tableDensity));
    }
  }
  applyTableDensity();
  if (densBox) {
    densBox.querySelectorAll("[data-mdens]").forEach((b) => b.addEventListener("click", () => {
      state.tableDensity = b.dataset.mdens;
      try { localStorage.setItem("piyasa_density_v1", state.tableDensity); } catch {}
      applyTableDensity();
    }));
  }

  // Akıllı Arama hızlı komut çipleri
  const smartRow = document.getElementById("smartChipsRow");
  if (smartRow) {
    smartRow.querySelectorAll("[data-smart-q]").forEach((b) => b.addEventListener("click", () => {
      const q = b.dataset.smartQ;
      state.query = q;
      el.searchInput.value = q;
      el.clearSearchBtn.classList.remove("hidden");
      if (state.category === "funds") { state.category = "all"; renderFilterBars(); syncMarketFundsMode(); }
      fetchAssets();
    }));
  }

  // AI Karşılaştırma Modalı olayları
  ["openAiCompareBtn", "openAiCompareBtn2"].forEach((id) => {
    const btn = document.getElementById(id);
    if (btn) btn.addEventListener("click", () => openAiCompareModal());
  });
  const cmpModal = document.getElementById("aiCompareModal");
  if (cmpModal) {
    cmpModal.addEventListener("click", (e) => {
      if (e.target === cmpModal || e.target.closest('[data-close="aiCompareModal"]')) cmpModal.classList.add("hidden");
    });
    document.getElementById("cmpSelectA")?.addEventListener("change", renderAiCompare);
    document.getElementById("cmpSelectB")?.addEventListener("change", renderAiCompare);
    document.getElementById("cmpSwapBtn")?.addEventListener("click", () => {
      const sA = document.getElementById("cmpSelectA"), sB = document.getElementById("cmpSelectB");
      if (sA && sB) { const tmp = sA.value; sA.value = sB.value; sB.value = tmp; renderAiCompare(); }
    });
  }

  // Sağ Önizleme Çekmecesi (Drawer) olayları
  document.getElementById("quickPreviewBackdrop")?.addEventListener("click", closeQuickDrawer);
  document.getElementById("drawerCloseBtn")?.addEventListener("click", closeQuickDrawer);
  document.getElementById("drawerFavBtn")?.addEventListener("click", () => {
    if (!state.drawerSymbol) return;
    const s = state.drawerSymbol;
    const adding = !state.favorites.has(s);
    if (adding) state.favorites.add(s); else state.favorites.delete(s);
    saveFavorites();
    renderFilterBars();
    const fb = document.getElementById("drawerFavBtn");
    if (fb) { fb.classList.toggle("active", adding); fb.textContent = adding ? "★" : "☆"; }
    showToast(adding ? `${s} favorilere eklendi.` : `${s} favorilerden çıkarıldı.`);
    fetchAssets(true);
  });
  document.getElementById("drawerFullChartBtn")?.addEventListener("click", () => {
    if (!state.drawerSymbol) return;
    const s = state.drawerSymbol;
    closeQuickDrawer();
    switchView("studio", s);
  });
  document.getElementById("drawerAiBtn")?.addEventListener("click", () => {
    if (!state.drawerSymbol) return;
    const s = state.drawerSymbol;
    closeQuickDrawer();
    switchView("studio", s, true);
  });
  document.getElementById("drawerTradeBtn")?.addEventListener("click", () => {
    if (!state.drawerSymbol) return;
    const s = state.drawerSymbol;
    closeQuickDrawer();
    switchView("portfolio");
    const symInp = document.getElementById("paperOrderSym");
    if (symInp) {
      symInp.value = s;
      symInp.dispatchEvent(new Event("input", { bubbles: true }));
    }
    const sideBuy = document.getElementById("paperSideBuy");
    if (sideBuy) sideBuy.click();
    if (typeof window._switchPaperSubtab === "function") window._switchPaperSubtab("trade");
  });
  document.getElementById("drawerCompareBtn")?.addEventListener("click", () => {
    if (!state.drawerSymbol) return;
    const s = state.drawerSymbol;
    closeQuickDrawer();
    openAiCompareModal(s, s === "BTC" ? "GAU/TRY" : "BTC");
  });

  if (el.calRegionChips) {
    el.calRegionChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => {
      el.calRegionChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active"));
      c.classList.add("active");
      state.calRegion = c.dataset.calr;
      renderCalendar();
    }));
  }
  ["convAmount", "convFrom", "convTo"].forEach((id) => {
    const node = document.getElementById(id);
    if (node) node.addEventListener("input", updateConverter);
    if (node) node.addEventListener("change", updateConverter);
  });
  ["fibHigh", "fibLow"].forEach((id) => {
    const node = document.getElementById(id);
    if (node) node.addEventListener("input", updateFibCalc);
  });

  let aDeb = null;
  el.analysisSearchInput.addEventListener("input", (e) => { state.aQuery = e.target.value; el.analysisClearBtn.classList.toggle("hidden", !state.aQuery); clearTimeout(aDeb); aDeb = setTimeout(fetchAnalysis, 100); });
  el.analysisClearBtn.addEventListener("click", () => { state.aQuery = ""; el.analysisSearchInput.value = ""; el.analysisClearBtn.classList.add("hidden"); fetchAnalysis(); });

  el.signalChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.signalChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.aSignal = c.dataset.sig; fetchAnalysis(); }));
  if (el.coinTfChips) el.coinTfChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.coinTfChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.coinTf = c.dataset.ctf; fetchCoinSignals(); }));
  if (el.coinActionChips) el.coinActionChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.coinActionChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.coinAction = c.dataset.cact; fetchCoinSignals(); }));
  if (el.newsCatChips) el.newsCatChips.querySelectorAll(".sig-chip").forEach((c) => c.addEventListener("click", () => { el.newsCatChips.querySelectorAll(".sig-chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); state.newsCat = c.dataset.ncat; fetchNews(); }));

  // Olay delegasyonu: dinamik olarak sortable olan HACİM başlığı da tıklanabilsin
  const marketHeadRow = document.querySelector("#marketTableCard thead tr");
  if (marketHeadRow) {
    marketHeadRow.addEventListener("click", (e) => {
      const th = e.target.closest("th.sortable");
      if (!th || !th.dataset.sort) return;
      const c = th.dataset.sort;
      const descDefault = (c === "price" || c === "change_pct" || c === "volume");
      state.sortDir = state.sortBy === c ? (state.sortDir === "asc" ? "desc" : "asc") : (descDefault ? "desc" : "asc");
      state.sortBy = c;
      fetchAssets();
    });
  }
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
    const res = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ windows_toast: Boolean(el.setWinToast?.checked), sound_enabled: Boolean(el.setSound?.checked), telegram_enabled: Boolean(el.setTgEnabled?.checked), telegram_token: el.setTgToken?.value || "", telegram_chat_id: el.setTgChatId?.value || "" }) });
    if (res.ok) { state.soundEnabled = Boolean(el.setSound?.checked); showToast("Kaydedildi."); }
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

  function isJsonResponse(res) {
    if (!res) return false;
    const ct = (res.headers.get("content-type") || "").toLowerCase();
    return ct.includes("application/json");
  }

  async function waitForServerReady(maxWaitMs = 45000) {
    const deadline = Date.now() + maxWaitMs;
    let attempt = 0;
    while (Date.now() < deadline) {
      attempt++;
      try {
        const ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
        const killer = ctrl ? setTimeout(() => { try { ctrl.abort(); } catch {} }, 8000) : null;
        const res = await fetch(`/api/ping?wake=${Date.now()}`, {
          cache: "no-store",
          signal: ctrl ? ctrl.signal : undefined,
        });
        if (killer) clearTimeout(killer);
        if (res.ok && isJsonResponse(res)) {
          const d = await res.json().catch(() => null);
          if (d && d.ok && d.ready !== false) return true;
        }
      } catch {}
      await new Promise((r) => setTimeout(r, attempt < 6 ? 1500 : 2500));
    }
    return false;
  }

  async function apiFetch(url, opts = {}, retries = 2) {
    let lastErr = null;
    for (let i = 0; i <= retries; i++) {
      try {
        const res = await fetch(url, { cache: "no-store", ...opts });
        if (res.status === 401) { window.location.replace("/login.html"); return res; }
        const retryableStatus = res.status === 502 || res.status === 503 || res.status === 504;
        const nonJsonWarmup = res.ok && !isJsonResponse(res);
        if ((retryableStatus || nonJsonWarmup) && i < retries) {
          await new Promise((r) => setTimeout(r, Math.min(3000, 900 * (i + 1))));
          continue;
        }
        return res;
      } catch (err) {
        lastErr = err;
        if (i < retries) {
          await new Promise((r) => setTimeout(r, Math.min(3000, 900 * (i + 1))));
          continue;
        }
      }
    }
    throw lastErr || new Error("Sunucuya ulaşılamadı");
  }

  function _collectPaperConfigPayload(overrides = {}) {
    return {
      enabled: Boolean(document.getElementById("paperEnabled")?.checked),
      auto_orders_enabled: document.getElementById("paperAutoOrders") ? Boolean(document.getElementById("paperAutoOrders").checked) : true,
      smart_entry_filter: document.getElementById("paperSmartEntry") ? Boolean(document.getElementById("paperSmartEntry").checked) : true,
      dca_enabled: document.getElementById("paperDcaEnabled") ? Boolean(document.getElementById("paperDcaEnabled").checked) : true,
      notify_opportunities: document.getElementById("paperNotifyOpp") ? Boolean(document.getElementById("paperNotifyOpp").checked) : true,
      bot_scope: document.getElementById("paperBotScope")?.value || "all",
      timeframe: document.getElementById("paperTf")?.value || "1h",
      order_size_try: Number(document.getElementById("paperOrderSize")?.value || 15000),
      max_positions: Number(document.getElementById("paperMaxPos")?.value || 5),
      stop_loss_pct: Number(document.getElementById("paperSlPct")?.value || 2),
      take_profit_pct: Number(document.getElementById("paperTpPct")?.value || 8),
      daily_loss_limit_pct: Number(document.getElementById("paperDllPct")?.value || 6),
      breakeven_trigger_pct: Number(document.getElementById("paperBePct")?.value ?? 1),
      trailing_stop_pct: Number(document.getElementById("paperTrPct")?.value ?? 1.2),
      time_stop_min: Number(document.getElementById("paperTimeStopMin")?.value ?? 60),
      ...overrides,
    };
  }

  function _bindInstantPaperToggle(elId, fieldKey, msgOn, msgOff) {
    const chk = document.getElementById(elId);
    if (!chk) return;
    chk.addEventListener("change", async () => {
      const nextChecked = Boolean(chk.checked);
      chk.disabled = true;
      try {
        const res = await apiFetch("/api/paper/config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(_collectPaperConfigPayload({ [fieldKey]: nextChecked })),
        });
        const jd = await res.json().catch(() => ({}));
        if (res.ok && jd.summary) {
          renderPaperTrading(jd.summary, true);
          showToast(nextChecked ? msgOn : msgOff);
        } else {
          chk.checked = !nextChecked;
          showToast(jd.error || "Ayar kaydedilemedi.");
        }
      } catch {
        chk.checked = !nextChecked;
        showToast("Sunucuya ulaşılamadı, tekrar deneyin.");
      } finally {
        chk.disabled = false;
      }
    });
  }

  _bindInstantPaperToggle("paperEnabled", "enabled", "Otomatik işlem botu AÇILDI ve kaydedildi!", "Otomatik işlem botu duraklatıldı.");
  _bindInstantPaperToggle("paperAutoOrders", "auto_orders_enabled", "Otomatik emirler AÇILDI — kademeli TP/SL ve dip alım emirleri hazırlandı!", "Otomatik emirler kapatıldı (manuel emirlerin korundu).");
  _bindInstantPaperToggle("paperSmartEntry", "smart_entry_filter", "Düşen Bıçak & FOMO giriş filtresi AÇILDI.", "Düşen Bıçak giriş filtresi kapatıldı.");
  _bindInstantPaperToggle("paperDcaEnabled", "dca_enabled", "2 Parçalı Kademeli Alım (Akıllı DCA) AÇILDI.", "2 Parçalı Kademeli Alım kapatıldı.");
  _bindInstantPaperToggle("paperNotifyOpp", "notify_opportunities", "Tüm piyasalar için fırsat & bot bildirimleri AÇILDI.", "Fırsat bildirimleri sessize alındı.");

  const paperScopeSel = document.getElementById("paperBotScope");
  if (paperScopeSel) {
    paperScopeSel.addEventListener("change", async () => {
      const nextScope = paperScopeSel.value === "coin" ? "coin" : "all";
      paperScopeSel.disabled = true;
      try {
        const res = await apiFetch("/api/paper/config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(_collectPaperConfigPayload({ bot_scope: nextScope })),
        });
        const jd = await res.json().catch(() => ({}));
        if (res.ok && jd.summary) {
          renderPaperTrading(jd.summary, true);
          showToast(nextScope === "all"
            ? "Bot kapsamı: Tüm Piyasalar (Coin + BIST + Altın + Yabancı) olarak kaydedildi!"
            : "Bot kapsamı: Sadece Kripto (40 Coin) olarak kaydedildi.");
        } else {
          showToast(jd.error || "Bot kapsamı kaydedilemedi.");
        }
      } catch {
        showToast("Sunucuya ulaşılamadı, tekrar deneyin.");
      } finally {
        paperScopeSel.disabled = false;
      }
    });
  }

  const enableNotifBtn = document.getElementById("enableBrowserNotifBtn");
  if (enableNotifBtn) {
    if (typeof window._syncBrowserNotifButton === "function") window._syncBrowserNotifButton();
    enableNotifBtn.addEventListener("click", async () => {
      if (typeof window === "undefined" || !("Notification" in window)) {
        showToast("Bu tarayıcı sistem bildirimlerini desteklemiyor (uygulama içi + Telegram aktif).");
        return;
      }
      try {
        const perm = await Notification.requestPermission();
        if (typeof window._syncBrowserNotifButton === "function") window._syncBrowserNotifButton();
        if (perm === "granted") {
          showToast("✅ Bildirimler açıldı! Yeni alınabilir fırsat çıktığında anında haber verilecek.");
          try {
            new Notification("🟢 Fırsat Bildirimleri Aktif", {
              body: "Bot tüm piyasalarda yeni alınabilir fırsat bulduğunda anında bildirim gönderecek.",
              icon: "/icon-192.png",
            });
          } catch {}
        } else {
          showToast("Bildirim izni verilmedi — tarayıcı ayarlarından açabilirsin.");
        }
      } catch {
        showToast("Bildirim izni istenemedi.");
      }
    });
  }

  const oppScanNowBtn = document.getElementById("oppScanNowBtn");
  if (oppScanNowBtn) {
    oppScanNowBtn.addEventListener("click", async () => {
      if (oppScanNowBtn.disabled) return;
      const orig = oppScanNowBtn.textContent;
      oppScanNowBtn.disabled = true;
      oppScanNowBtn.textContent = "⏳ Taranıyor…";
      try {
        const res = await apiFetch("/api/coin-opportunities/scan", { method: "POST" });
        if (res.ok) {
          showToast("🔍 Piyasa fırsatları taranıyor, yeni fırsat çıkınca anında bildirilecek…");
          setTimeout(() => { if (typeof window._fetchCoinOpportunities === "function") window._fetchCoinOpportunities(); }, 3500);
          setTimeout(() => { if (typeof window._fetchCoinOpportunities === "function") window._fetchCoinOpportunities(); }, 8000);
        } else {
          showToast("Tarama başlatılamadı, birazdan tekrar dene.");
        }
      } catch {
        showToast("Sunucuya ulaşılamadı.");
      } finally {
        setTimeout(() => {
          oppScanNowBtn.disabled = false;
          oppScanNowBtn.textContent = orig;
        }, 2200);
      }
    });
  }

  const paperCfgForm = document.getElementById("paperConfigForm");
  if (paperCfgForm) paperCfgForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = paperCfgForm.querySelector('button[type="submit"]');
    const origTxt = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "Kaydediliyor…"; }
    try {
      const res = await apiFetch("/api/paper/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(_collectPaperConfigPayload()),
      });
      const jd = await res.json().catch(() => ({}));
      if (res.ok && jd.summary) { renderPaperTrading(jd.summary); showToast("Pro Bot ve otomatik emir ayarları kaydedildi."); }
      else showToast(jd.error || "Kaydedilemedi.");
    } catch {
      showToast("Sunucuya ulaşılamadı, tekrar deneyin.");
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = origTxt; }
    }
  });

  const paperLowRiskBtn = document.getElementById("paperLowRiskPresetBtn");
  if (paperLowRiskBtn) paperLowRiskBtn.addEventListener("click", async () => {
    if (paperLowRiskBtn.disabled) return;
    const origTxt = paperLowRiskBtn.textContent;
    paperLowRiskBtn.disabled = true;
    paperLowRiskBtn.textContent = "Aktifleştiriliyor…";
    try {
      const res = await apiFetch("/api/paper/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(_collectPaperConfigPayload({
          enabled: true,
          auto_orders_enabled: true,
          smart_entry_filter: true,
          dca_enabled: true,
          notify_opportunities: true,
          bot_scope: "all",
          timeframe: "1h",
          order_size_try: 15000,
          max_positions: 5,
          stop_loss_pct: 2.0,
          take_profit_pct: 8.0,
          daily_loss_limit_pct: 6.0,
          breakeven_trigger_pct: 1.0,
          trailing_stop_pct: 1.2,
          time_stop_min: 60,
        })),
      });
      const jd = await res.json().catch(() => ({}));
      if (res.ok && jd.summary) {
        renderPaperTrading(jd.summary, true);
        showToast("🛡️ En İyi Bot (Tüm Piyasalar) AÇILDI! Coin + BIST + Altın + Yabancı takibi, kâr kilidi ve fırsat bildirimi aktif.");
      } else {
        showToast(jd.error || "Mod uygulanamadı.");
      }
    } catch {
      showToast("Sunucuya ulaşılamadı, tekrar deneyin.");
    } finally {
      paperLowRiskBtn.disabled = false;
      paperLowRiskBtn.textContent = origTxt;
    }
  });

  const paperRunBtn = document.getElementById("paperRunBtn");
  if (paperRunBtn) paperRunBtn.addEventListener("click", async () => {
    if (paperRunBtn.disabled) return;
    const banner = document.getElementById("paperRunBanner");
    const origText = "Sinyal Turu Çalıştır";
    paperRunBtn.disabled = true;
    paperRunBtn.classList.remove("is-done");
    paperRunBtn.textContent = "⏳ Kontrol ediliyor…";
    if (banner) {
      banner.className = "paper-run-banner is-running";
      banner.textContent = "⏳ Canlı Binance fiyatları, Stop/Hedef ve indikatör sinyalleri kontrol ediliyor…";
    }
    const t0 = Date.now();
    try {
      const res = await apiFetch("/api/paper/run", { method: "POST" }, 1);
      const jd = await res.json().catch(() => ({}));
      const wait = Math.max(0, 480 - (Date.now() - t0));
      if (wait > 0) await new Promise((r) => setTimeout(r, wait));
      const ts = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      if (res.ok && jd.summary) {
        renderPaperTrading(jd.summary, true);
        const didTrade = (jd.opened?.length || 0) + (jd.closed?.length || 0) > 0;
        paperRunBtn.classList.add("is-done");
        paperRunBtn.textContent = didTrade ? "✓ İşlem Yapıldı!" : "✓ Kontrol Edildi";
        if (banner) {
          banner.className = `paper-run-banner${didTrade ? " has-trades" : ""}`;
          banner.textContent = `✓ [${ts}] ${jd.note || "Sinyal turu tamamlandı."}`;
        }
        showToast(jd.note || "Sinyal turu tamamlandı.");
      } else {
        paperRunBtn.textContent = origText;
        if (banner) {
          banner.className = "paper-run-banner is-running";
          banner.textContent = `⚠ [${ts}] ${jd.error || "Çalıştırılamadı."}`;
        }
        showToast(jd.error || "Çalıştırılamadı.");
      }
    } catch {
      paperRunBtn.textContent = origText;
      if (banner) {
        banner.className = "paper-run-banner is-running";
        banner.textContent = "⚠ Sunucu yanıt vermedi (bağlantı veya güncelleme yenileniyor olabilir). Birkaç saniye sonra tekrar dene.";
      }
    } finally {
      paperRunBtn.disabled = false;
      setTimeout(() => {
        paperRunBtn.classList.remove("is-done");
        paperRunBtn.textContent = origText;
      }, 2400);
    }
  });

  const paperResetBtn = document.getElementById("paperResetBtn");
  if (paperResetBtn) paperResetBtn.addEventListener("click", async () => {
    if (paperResetBtn.disabled) return;
    if (!confirm("Sanal portföy 100.000 ₺ olarak sıfırlansın mı?")) return;
    const origTxt = paperResetBtn.textContent;
    paperResetBtn.disabled = true;
    paperResetBtn.textContent = "Sıfırlanıyor…";
    try {
      const res = await apiFetch("/api/paper/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ initial_cash: 100000 }) });
      const jd = await res.json().catch(() => ({}));
      if (res.ok) { renderPaperTrading(jd); showToast("Sanal hesap 100.000 ₺ olarak sıfırlandı."); }
      else showToast(jd.error || "Sıfırlanamadı.");
    } catch {
      showToast("Sunucuya ulaşılamadı, tekrar deneyin.");
    } finally {
      paperResetBtn.disabled = false;
      paperResetBtn.textContent = origTxt;
    }
  });

  const POPULAR_PAPER_COINS = ["BTC", "ETH", "SOL", "THYAO", "ASELS", "GRAM-ALTIN", "NVDA", "USD/TRY"];
  const PAPER_QUICK_BY_CAT = {
    all: ["BTC", "ETH", "THYAO", "ASELS", "GRAM-ALTIN", "NVDA", "AAPL", "USD/TRY"],
    coin: ["BTC", "ETH", "SOL", "BNB", "AVAX", "XRP", "LINK", "DOGE"],
    bist: ["THYAO", "ASELS", "GARAN", "KCHOL", "TUPRS", "AKBNK", "BIMAS", "SASA"],
    yabanci: ["NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "META", "GOOGL", "AMD"],
    altin: ["GRAM-ALTIN", "ONS-ALTIN", "CEYREK-ALTIN", "GUMUS-TL", "ONS-GUMUS"],
    doviz: ["USD/TRY", "EUR/TRY", "GBP/TRY", "CHF/TRY"],
    endeks: ["XU100", "SP500", "NASDAQ", "DAX"],
  };
  const PAPER_ORDER_HINTS = {
    "BUY:MARKET": "Güncel canlı fiyattan hemen alım yapar (açık pozisyon varsa ortalamaya ekler).",
    "BUY:LIMIT": "Fiyat belirttiğin hedefe veya altına düşünce otomatik alım yapar (uygulama kapalı olsa bile).",
    "BUY:STOP": "Fiyat belirttiğin kırılım seviyesine veya üstüne çıkınca otomatik alım yapar.",
    "SELL:MARKET": "Açık pozisyonunun seçtiğin yüzdesini güncel canlı fiyattan hemen satar.",
    "SELL:LIMIT": "Fiyat hedeflediğin kâr seviyesine veya üstüne çıkınca otomatik satar.",
    "SELL:STOP": "Fiyat belirttiğin zarar kes seviyesine veya altına düşünce otomatik satar.",
  };

  function _findCatalogAsset(sym) {
    const s = (sym || "").toUpperCase().trim();
    if (!s) return null;
    const base = s.replace(/-USD$/, "").replace(/\.IS$/, "");
    return (state.allAssets || []).find((a) => {
      const as = String(a.symbol || "").toUpperCase();
      return as === s || as === base || as === `${base}-USD` || as === `${base}.IS`;
    }) || null;
  }

  function _getKnownAssetMeta(sym) {
    const s = (sym || "").toUpperCase().trim();
    const usdTry = Number(state.paperSummary?.usd_try || 0) || 40;
    if (state.paperOrderLiveData && String(state.paperOrderLiveData.symbol || "").toUpperCase() === s) {
      return {
        price: Number(state.paperOrderLiveData.price || state.paperOrderLiveData.price_usd || 0) || null,
        currency: state.paperOrderLiveData.currency || "USD",
        fxToTry: Number(state.paperOrderLiveData.fx_to_try || (state.paperOrderLiveData.currency === "TRY" ? 1 : usdTry)),
        name: state.paperOrderLiveData.name || s,
        category: state.paperOrderLiveData.category || "coin",
      };
    }
    const pos = (state.paperSummary?.positions || []).find((p) => String(p.symbol).toUpperCase() === s);
    const asset = _findCatalogAsset(s);
    const currency = pos?.currency || asset?.currency || "USD";
    let price = null;
    if (state.paperOrderLiveSym === s && state.paperOrderLivePrice > 0) price = state.paperOrderLivePrice;
    else if (pos && Number(pos.live_price) > 0) price = Number(pos.live_price);
    else if (asset && Number(asset.price) > 0) price = Number(asset.price);
    else {
      const ord = (state.paperSummary?.orders || []).find((o) => String(o.symbol).toUpperCase() === s);
      if (ord && Number(ord.live_price) > 0) price = Number(ord.live_price);
    }
    let fxToTry = currency === "TRY" ? 1 : usdTry;
    if (currency !== "TRY" && currency !== "USD" && asset && Number(asset.price) > 0 && Number(asset.price_try) > 0) {
      fxToTry = Number(asset.price_try) / Number(asset.price);
    }
    return {
      price,
      currency,
      fxToTry,
      name: asset?.name || s,
      category: asset?.primary_category || pos?.category || "coin",
    };
  }

  function _getKnownCoinPrice(sym) {
    return _getKnownAssetMeta(sym).price;
  }

  function _populatePaperCoinDatalist() {
    const dl = document.getElementById("paperCoinDatalist");
    if (!dl) return;
    const cat = state.paperAssetCat || "all";
    const entries = new Map();
    (state.allAssets || []).forEach((a) => {
      const sym = String(a.symbol || "").toUpperCase().trim();
      if (!sym) return;
      const acat = String(a.primary_category || a.category || "").toLowerCase();
      if (cat !== "all") {
        if (cat === "yabanci" && !(acat === "yabanci" || acat.startsWith("yb_"))) return;
        if (cat !== "yabanci" && acat !== cat) return;
      }
      const lbl = `${a.name || sym}${acat ? ` (${CAT_LABELS[acat] || acat.toUpperCase()})` : ""}`;
      entries.set(sym, lbl);
    });
    (state.paperSummary?.positions || []).forEach((p) => {
      const ps = String(p.symbol || "").toUpperCase();
      if (ps && !entries.has(ps)) entries.set(ps, "Açık Pozisyon");
    });
    (PAPER_QUICK_BY_CAT[cat] || POPULAR_PAPER_COINS).forEach((c) => {
      if (!entries.has(c)) entries.set(c, "");
    });
    const html = Array.from(entries.entries())
      .sort((a, b) => a[0].localeCompare(b[0]))
      .map(([sym, lbl]) => `<option value="${esc(sym)}"${lbl ? ` label="${esc(lbl)}"` : ""}></option>`)
      .join("");
    if (dl._lastHtml !== html) {
      dl.innerHTML = html;
      dl._lastHtml = html;
      dl._populated = true;
    }
  }

  function _renderPaperAiVerdictCard(data) {
    const card = document.getElementById("paperAiVerdictCard");
    if (!card) return;
    const badge = document.getElementById("paperAiBadge");
    const title = document.getElementById("paperAiTitle");
    const meta = document.getElementById("paperAiMeta");
    const comment = document.getElementById("paperAiComment");
    const levels = document.getElementById("paperAiLevels");
    const applyBtn = document.getElementById("paperApplyAiLevelsBtn");

    if (!data || !data.ai) {
      card.className = "po-ai-card is-wait";
      if (badge) { badge.className = "po-ai-badge is-wait"; badge.textContent = "⏳ ANALİZ"; }
      if (title) title.textContent = "Yapay Zeka Yorumu";
      if (meta) meta.textContent = "Yükleniyor…";
      if (comment) comment.textContent = "Varlık için canlı teknik analiz ve ALINIR / ALINMAZ yorumu hazırlanıyor…";
      if (levels) levels.innerHTML = "";
      return;
    }
    const ai = data.ai;
    const cur = data.currency || "USD";
    const act = ai.action || "wait";
    const cls = act === "buy" ? "is-buy" : (act === "avoid" ? "is-avoid" : "is-wait");
    const icon = act === "buy" ? "✅" : (act === "avoid" ? "⛔" : "⏳");
    card.className = `po-ai-card ${cls}`;
    if (badge) {
      badge.className = `po-ai-badge ${cls}`;
      badge.textContent = `${icon} ${ai.verdict || "BEKLE"}`;
    }
    if (title) {
      const catLbl = CAT_LABELS[data.category] || (data.category || "").toUpperCase();
      title.textContent = `${data.name || data.symbol}${catLbl ? ` · ${catLbl}` : ""}`;
    }
    if (meta) {
      const rsiTxt = ai.rsi14 != null ? ` · RSI ${Number(ai.rsi14).toFixed(0)}` : "";
      meta.textContent = `Skor ${Math.round(Number(ai.score || 0))}/100${rsiTxt}`;
    }
    if (comment) comment.textContent = ai.comment || "Teknik gösterge özeti hazır.";
    if (levels) {
      const chips = [];
      if (ai.stop_price) chips.push(`<span class="po-ai-lvl stop">Stop: ${fmtPrice(ai.stop_price, cur)}</span>`);
      if (ai.target_price) chips.push(`<span class="po-ai-lvl target">Hedef: ${fmtPrice(ai.target_price, cur)}</span>`);
      if (ai.rr_ratio) chips.push(`<span class="po-ai-lvl rr">R/R 1:${Number(ai.rr_ratio).toFixed(1)}</span>`);
      levels.innerHTML = chips.join("");
    }
    if (applyBtn) {
      applyBtn.dataset.stop = ai.stop_price ? _formatTargetStep(Number(ai.stop_price)) : "";
      applyBtn.dataset.target = ai.target_price ? _formatTargetStep(Number(ai.target_price)) : "";
      applyBtn.disabled = !(ai.stop_price || ai.target_price);
    }
  }

  function _schedulePaperPriceLookup(sym) {
    clearTimeout(state.paperPriceTimer);
    const s = (sym || "").toUpperCase().trim();
    if (!s || s.length < 2) return;
    _renderPaperAiVerdictCard(null);
    state.paperPriceTimer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/paper/price?symbol=${encodeURIComponent(s)}`, { cache: "no-store" });
        if (!res.ok) return;
        const d = await res.json();
        const curInput = (document.getElementById("paperOrderSym")?.value || "").trim().toUpperCase();
        if (curInput !== s && String(d.symbol || "").toUpperCase() !== curInput) return;
        state.paperOrderLiveData = d;
        const px = Number(d.price || d.price_usd || 0);
        if (px > 0) {
          state.paperOrderLiveSym = curInput || s;
          state.paperOrderLivePrice = px;
        }
        _renderPaperAiVerdictCard(d);
        updatePaperOrderTicketUI(false);
      } catch {}
    }, 240);
  }

  function _formatTargetStep(val) {
    if (!Number.isFinite(val) || val <= 0) return "";
    if (val >= 1000) return val.toFixed(2);
    if (val >= 1) return val.toFixed(4);
    return val.toFixed(6);
  }

  function updatePaperOrderTicketUI(fetchPriceIfMissing = false) {
    const symInput = document.getElementById("paperOrderSym");
    if (!symInput) return;
    _populatePaperCoinDatalist();

    const side = state.paperOrderSide || "BUY";
    const otype = state.paperOrderType || "MARKET";
    const sym = (symInput.value || "").trim().toUpperCase();
    const isBuy = side === "BUY";
    const isPending = otype !== "MARKET";
    const assetMeta = _getKnownAssetMeta(sym);
    const assetCur = assetMeta.currency || "USD";
    const curSign = currSym(assetCur);
    const fxToTry = assetMeta.fxToTry || 1;

    document.querySelectorAll(".po-side-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.side === side);
    });
    document.querySelectorAll(".po-type-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.otype === otype);
    });

    const hintEl = document.getElementById("paperOrderHint");
    if (hintEl) hintEl.textContent = PAPER_ORDER_HINTS[`${side}:${otype}`] || "";

    const targetWrap = document.getElementById("paperTargetPriceWrap");
    const targetLbl = document.getElementById("paperTargetPriceLabel");
    const sltpLbl = document.getElementById("paperSlTpLabel");
    const slInp = document.getElementById("paperOrderSlPrice");
    const tpInp = document.getElementById("paperOrderTpPrice");
    const buyWrap = document.getElementById("paperBuyAmountWrap");
    const sellWrap = document.getElementById("paperSellPctWrap");
    const sltpWrap = document.getElementById("paperSlTpWrap");
    if (targetWrap) targetWrap.classList.toggle("hidden", !isPending);
    if (buyWrap) buyWrap.classList.toggle("hidden", !isBuy);
    if (sellWrap) sellWrap.classList.toggle("hidden", isBuy);
    if (sltpWrap) sltpWrap.classList.toggle("hidden", !isBuy);
    if (targetLbl) {
      targetLbl.textContent = otype === "STOP"
        ? (isBuy ? `Stop (Kırılım) Alım Fiyatı (${curSign})` : `Stop (Zarar Kes) Satış Fiyatı (${curSign})`)
        : (isBuy ? `Limit Alım Fiyatı (${curSign})` : `Limit Satış / Kâr Al Fiyatı (${curSign})`);
    }
    if (sltpLbl) sltpLbl.textContent = `Özel Stop-Loss / Hedef (${curSign} · isteğe bağlı)`;
    if (slInp) slInp.placeholder = `Stop-Loss (${curSign})`;
    if (tpInp) tpInp.placeholder = `Take-Profit (${curSign})`;

    const summary = state.paperSummary;
    const cashTry = Number(summary?.kpis?.cash || 0);
    const positions = summary?.positions || [];
    const heldPos = positions.find((p) => String(p.symbol).toUpperCase() === sym);

    const availEl = document.getElementById("paperOrderAvail");
    if (availEl) {
      if (isBuy) {
        availEl.textContent = summary ? `Kullanılabilir Nakit: ${fmtTry(cashTry)}` : "Kullanılabilir Nakit: —";
      } else if (heldPos) {
        availEl.textContent = `Açık ${sym}: ${Number(heldPos.quantity).toFixed(heldPos.quantity < 1 ? 5 : 3)} (${fmtTry(heldPos.market_value)})`;
      } else {
        availEl.textContent = positions.length ? `${positions.length} açık pozisyonun var` : "Açık pozisyon yok";
      }
    }

    // Hızlı varlık butonları (AL: seçili kategorinin popüler varlıkları, SAT: açık pozisyonlar)
    const quickWrap = document.getElementById("paperOrderQuickCoins");
    if (quickWrap) {
      let chipsHtml = "";
      if (isBuy) {
        const cat = state.paperAssetCat || "all";
        let qList = PAPER_QUICK_BY_CAT[cat] || POPULAR_PAPER_COINS;
        if (cat !== "all" && (state.allAssets || []).length) {
          const fromCat = state.allAssets
            .filter((a) => {
              const ac = String(a.primary_category || a.category || "").toLowerCase();
              return cat === "yabanci" ? (ac === "yabanci" || ac.startsWith("yb_")) : ac === cat;
            })
            .slice(0, 10)
            .map((a) => String(a.symbol || "").toUpperCase());
          if (fromCat.length) qList = Array.from(new Set([...qList.filter((s) => _findCatalogAsset(s)), ...fromCat])).slice(0, 10);
        }
        chipsHtml = qList.map((c) => `<button type="button" class="po-chip${c === sym ? " active" : ""}" data-qsym="${esc(c)}">${esc(c)}</button>`).join("");
      } else if (positions.length) {
        chipsHtml = positions.map((p) => {
          const ps = String(p.symbol).toUpperCase();
          const pctTxt = Number.isFinite(Number(p.unrealized_pct)) ? ` ${p.unrealized_pct >= 0 ? "+" : ""}${Number(p.unrealized_pct).toFixed(1)}%` : "";
          return `<button type="button" class="po-chip${ps === sym ? " active" : ""}" data-qsym="${esc(ps)}">${esc(ps)}${pctTxt}</button>`;
        }).join("");
      } else {
        chipsHtml = `<span class="po-sub-note">Satış için önce bir varlık almalısın.</span>`;
      }
      if (quickWrap._lastHtml !== chipsHtml) {
        quickWrap.innerHTML = chipsHtml;
        quickWrap._lastHtml = chipsHtml;
      }
    }

    const livePrice = assetMeta.price;
    if (fetchPriceIfMissing && sym) _schedulePaperPriceLookup(sym);

    const livePill = document.getElementById("paperOrderLivePill");
    if (livePill) {
      if (livePrice && livePrice > 0) {
        const tryTxt = assetCur !== "TRY" && fxToTry > 0 ? ` · ${fmtTry(livePrice * fxToTry)}` : "";
        livePill.textContent = `${fmtPrice(livePrice, assetCur)}${tryTxt}`;
      } else {
        livePill.textContent = sym ? "Fiyat çekiliyor…" : "Canlı: —";
      }
    }

    // Tahmini adet / satış tutarı hesapla (TRY için fxToTry = 1, USD için usd_try)
    const refPrice = (isPending && Number(document.getElementById("paperOrderTargetPrice")?.value) > 0)
      ? Number(document.getElementById("paperOrderTargetPrice").value)
      : livePrice;

    if (isBuy) {
      const estEl = document.getElementById("paperOrderEstQty");
      const amt = Number(document.getElementById("paperOrderAmount")?.value || 0);
      if (estEl) {
        if (amt > 0 && refPrice > 0 && fxToTry > 0) {
          const estQty = amt / (refPrice * fxToTry);
          const dec = estQty < 1 ? 6 : estQty < 100 ? 4 : 2;
          estEl.textContent = `≈ ${estQty.toLocaleString("tr-TR", { maximumFractionDigits: dec })} ${sym || ""}`;
        } else {
          estEl.textContent = "Tahmini: —";
        }
      }
    } else {
      const estSellEl = document.getElementById("paperOrderEstSell");
      const spct = Math.max(5, Math.min(100, Number(document.getElementById("paperOrderSellPct")?.value || 100)));
      if (estSellEl) {
        if (heldPos && refPrice > 0 && fxToTry > 0) {
          const qtyToSell = Number(heldPos.quantity) * (spct / 100);
          const estTry = qtyToSell * refPrice * fxToTry;
          estSellEl.textContent = `≈ ${fmtTry(estTry)}`;
        } else if (!heldPos && sym) {
          estSellEl.textContent = `${sym} pozisyonu yok`;
        } else {
          estSellEl.textContent = "Tahmini: —";
        }
      }
      document.querySelectorAll("#paperSellPctChips .po-chip").forEach((b) => {
        b.classList.toggle("active", Number(b.dataset.sellpct) === Math.round(spct));
      });
    }

    const submitBtn = document.getElementById("paperOrderSubmitBtn");
    if (submitBtn && !submitBtn.disabled) {
      submitBtn.className = `po-submit-btn ${isBuy ? "is-buy" : "is-sell"}`;
      const sLbl = sym || "VARLIK";
      const actMap = {
        "BUY:MARKET": `${sLbl} — Piyasa Alımı Yap`,
        "BUY:LIMIT": `${sLbl} — Limit Alım Emri Ver`,
        "BUY:STOP": `${sLbl} — Stop Alım Emri Ver`,
        "SELL:MARKET": `${sLbl} — Piyasa Satışı Yap`,
        "SELL:LIMIT": `${sLbl} — Limit Satış Emri Ver`,
        "SELL:STOP": `${sLbl} — Stop Satış Emri Ver`,
      };
      submitBtn.textContent = actMap[`${side}:${otype}`] || "Emri Gönder";
    }
  }

  function prefillPaperOrder(symbol, side = "SELL", orderType = "LIMIT") {
    const sym = (symbol || "").toUpperCase().trim();
    state.paperOrderSide = side;
    state.paperOrderType = orderType;
    const symInput = document.getElementById("paperOrderSym");
    if (symInput && sym) symInput.value = sym;
    const live = _getKnownCoinPrice(sym);
    const tpInput = document.getElementById("paperOrderTargetPrice");
    if (tpInput && live > 0 && orderType !== "MARKET") {
      const mult = (side === "SELL" && orderType === "LIMIT") ? 1.05
        : (side === "SELL" && orderType === "STOP") ? 0.96
        : (side === "BUY" && orderType === "LIMIT") ? 0.97 : 1.03;
      tpInput.value = _formatTargetStep(live * mult);
    }
    updatePaperOrderTicketUI(true);
    const card = document.getElementById("paperOrderCard");
    if (card) card.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // Manuel Emir Paneli etkileşimleri
  const paperOrderCard = document.getElementById("paperOrderCard");
  if (paperOrderCard) {
    paperOrderCard.addEventListener("click", (e) => {
      const sideBtn = e.target.closest(".po-side-btn");
      if (sideBtn) {
        state.paperOrderSide = sideBtn.dataset.side || "BUY";
        // SAT seçilince mevcut coin elde yoksa ilk açık pozisyonu otomatik seç
        if (state.paperOrderSide === "SELL") {
          const symEl = document.getElementById("paperOrderSym");
          const positions = state.paperSummary?.positions || [];
          const cur = (symEl?.value || "").trim().toUpperCase();
          if (symEl && positions.length && !positions.some((p) => String(p.symbol).toUpperCase() === cur)) {
            symEl.value = String(positions[0].symbol).toUpperCase();
          }
        }
        updatePaperOrderTicketUI(true);
        return;
      }
      const typeBtn = e.target.closest(".po-type-btn");
      if (typeBtn) {
        state.paperOrderType = typeBtn.dataset.otype || "MARKET";
        const tpEl = document.getElementById("paperOrderTargetPrice");
        const sym = (document.getElementById("paperOrderSym")?.value || "").trim().toUpperCase();
        const live = _getKnownCoinPrice(sym);
        if (tpEl && state.paperOrderType !== "MARKET" && !tpEl.value && live > 0) {
          const mult = (state.paperOrderSide === "BUY" && state.paperOrderType === "LIMIT") ? 0.98
            : (state.paperOrderSide === "BUY" && state.paperOrderType === "STOP") ? 1.02
            : (state.paperOrderSide === "SELL" && state.paperOrderType === "LIMIT") ? 1.04 : 0.97;
          tpEl.value = _formatTargetStep(live * mult);
        }
        updatePaperOrderTicketUI(true);
        return;
      }
      const qSymBtn = e.target.closest("[data-qsym]");
      if (qSymBtn) {
        const symEl = document.getElementById("paperOrderSym");
        if (symEl) symEl.value = qSymBtn.dataset.qsym;
        const tpEl = document.getElementById("paperOrderTargetPrice");
        if (tpEl) tpEl.value = "";
        updatePaperOrderTicketUI(true);
        return;
      }
      const pOffBtn = e.target.closest("[data-poff]");
      if (pOffBtn) {
        const sym = (document.getElementById("paperOrderSym")?.value || "").trim().toUpperCase();
        const live = _getKnownCoinPrice(sym);
        const tpEl = document.getElementById("paperOrderTargetPrice");
        if (live > 0 && tpEl) {
          const off = Number(pOffBtn.dataset.poff || 0);
          tpEl.value = _formatTargetStep(live * (1 + off / 100));
          updatePaperOrderTicketUI(false);
        } else {
          showToast("Önce geçerli bir coin seçin.");
        }
        return;
      }
      const cashPctBtn = e.target.closest("[data-cashpct]");
      if (cashPctBtn) {
        const cash = Number(state.paperSummary?.kpis?.cash || 0);
        const pct = Number(cashPctBtn.dataset.cashpct || 0);
        const amtEl = document.getElementById("paperOrderAmount");
        if (amtEl && cash > 0) {
          const raw = pct >= 100 ? Math.floor(cash) : Math.max(250, Math.round((cash * pct / 100) / 50) * 50);
          amtEl.value = Math.min(Math.floor(cash), raw);
          updatePaperOrderTicketUI(false);
        }
        return;
      }
      const sellPctBtn = e.target.closest("[data-sellpct]");
      if (sellPctBtn) {
        const spEl = document.getElementById("paperOrderSellPct");
        if (spEl) spEl.value = Number(sellPctBtn.dataset.sellpct || 100);
        updatePaperOrderTicketUI(false);
        return;
      }
      const catBtn = e.target.closest("[data-pcat]");
      if (catBtn) {
        state.paperAssetCat = catBtn.dataset.pcat || "all";
        document.querySelectorAll("#paperAssetCatBar [data-pcat]").forEach((b) => {
          b.classList.toggle("active", b.dataset.pcat === state.paperAssetCat);
        });
        updatePaperOrderTicketUI(false);
        return;
      }
      const aiApplyBtn = e.target.closest("#paperApplyAiLevelsBtn");
      if (aiApplyBtn) {
        const slInp = document.getElementById("paperOrderSlPrice");
        const tpInp = document.getElementById("paperOrderTpPrice");
        const slVal = aiApplyBtn.dataset.stop || "";
        const tpVal = aiApplyBtn.dataset.target || "";
        if (slInp && slVal) slInp.value = slVal;
        if (tpInp && tpVal) tpInp.value = tpVal;
        updateRiskShieldUI();
        showToast("Yapay zeka Stop-Loss ve Hedef seviyeleri emire yazıldı.");
        return;
      }
      if (e.target.closest("#paperFillLiveBtn")) {
        const sym = (document.getElementById("paperOrderSym")?.value || "").trim().toUpperCase();
        const live = _getKnownCoinPrice(sym);
        const tpEl = document.getElementById("paperOrderTargetPrice");
        if (live > 0 && tpEl) {
          tpEl.value = _formatTargetStep(live);
          updatePaperOrderTicketUI(false);
        }
      }
    });

    ["paperOrderSym", "paperOrderTargetPrice", "paperOrderAmount", "paperOrderSellPct", "paperOrderSlPrice", "paperSlPct"].forEach((id) => {
      const inp = document.getElementById(id);
      if (inp) inp.addEventListener("input", () => {
        if (id !== "paperOrderSlPrice" && id !== "paperSlPct") updatePaperOrderTicketUI(id === "paperOrderSym");
        updateRiskShieldUI();
      });
    });

    // Binance / TradingView tarzı Sanal Hesap alt sekmeleri
    function switchPaperSubtab(tabName) {
      document.querySelectorAll("#paperSubtabs .pro-subtab").forEach((b) => {
        b.classList.toggle("active", b.dataset.ptab === tabName);
      });
      document.querySelectorAll("[data-ptab-pane]").forEach((p) => {
        p.classList.toggle("hidden", p.dataset.ptabPane !== tabName);
      });
      if (tabName === "opportunities") {
        if (typeof window._fetchCoinOpportunities === "function") window._fetchCoinOpportunities();
        if (typeof window._syncBrowserNotifButton === "function") window._syncBrowserNotifButton();
      } else if (tabName === "trade") {
        updatePaperOrderTicketUI(true);
      }
    }
    window._switchPaperSubtab = switchPaperSubtab;
    document.querySelectorAll("#paperSubtabs .pro-subtab").forEach((btn) => {
      btn.addEventListener("click", () => switchPaperSubtab(btn.dataset.ptab));
    });

    // AI Risk Kalkanı profil & tek-tık uygulama
    let riskProfilePct = 2;
    try {
      const saved = Number(localStorage.getItem("pt_risk_pct") || 2);
      if ([1, 2, 3].includes(saved)) riskProfilePct = saved;
    } catch {}
    document.querySelectorAll(".rs-prof-btn").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.riskpct) === riskProfilePct);
      btn.addEventListener("click", () => {
        riskProfilePct = Number(btn.dataset.riskpct) || 2;
        try { localStorage.setItem("pt_risk_pct", String(riskProfilePct)); } catch {}
        document.querySelectorAll(".rs-prof-btn").forEach((b) => b.classList.toggle("active", Number(b.dataset.riskpct) === riskProfilePct));
        updateRiskShieldUI();
      });
    });
    const rsApplyBtn = document.getElementById("rsApplyBtn");
    if (rsApplyBtn) {
      rsApplyBtn.addEventListener("click", () => {
        const rec = Number(rsApplyBtn.dataset.recAmount || 0);
        const amtEl = document.getElementById("paperOrderAmount");
        if (rec > 0 && amtEl) {
          amtEl.value = Math.round(rec / 100) * 100 || Math.round(rec);
          updatePaperOrderTicketUI(false);
          updateRiskShieldUI();
          showToast(`Risk kalkanı tutarı yazıldı: ${fmtTry(amtEl.value)}`);
        }
      });
    }
  }

  const paperOrderForm = document.getElementById("paperOrderForm");
  if (paperOrderForm) paperOrderForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const sym = (document.getElementById("paperOrderSym")?.value || "").trim().toUpperCase();
    const side = state.paperOrderSide || "BUY";
    const otype = state.paperOrderType || "MARKET";
    const amt = Number(document.getElementById("paperOrderAmount")?.value || 0);
    const tprice = document.getElementById("paperOrderTargetPrice")?.value;
    const sellPct = Number(document.getElementById("paperOrderSellPct")?.value || 100);
    const slPrice = document.getElementById("paperOrderSlPrice")?.value;
    const tpPrice = document.getElementById("paperOrderTpPrice")?.value;

    if (!sym) { showToast("Bir varlık sembolü gir (örn: BTC, THYAO, AAPL, GRAM-ALTIN)."); return; }
    if (side === "BUY" && amt < 250) { showToast("Minimum alım tutarı 250 ₺ olmalıdır."); return; }
    if (otype !== "MARKET" && (!tprice || Number(tprice) <= 0)) { showToast("Bekleyen emir için geçerli hedef fiyat gir."); return; }

    const btn = document.getElementById("paperOrderSubmitBtn");
    if (btn) { btn.disabled = true; btn.textContent = "Emir işleniyor…"; }
    try {
      const payload = {
        symbol: sym,
        side,
        order_type: otype,
        amount_try: side === "BUY" ? amt : null,
        target_price: otype !== "MARKET" ? Number(tprice) : null,
        sell_pct: side === "SELL" ? sellPct : 100,
        stop_price: side === "BUY" && slPrice ? Number(slPrice) : null,
        target_tp_price: side === "BUY" && tpPrice ? Number(tpPrice) : null,
      };
      const res = await apiFetch("/api/paper/order", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const jd = await res.json().catch(() => ({}));
      showToast(jd.message || jd.error || "İşlem tamamlandı.");
      if (jd.summary) renderPaperTrading(jd.summary, false);
      if (res.ok) {
        if (document.getElementById("paperOrderTargetPrice")) document.getElementById("paperOrderTargetPrice").value = "";
        if (document.getElementById("paperOrderSlPrice")) document.getElementById("paperOrderSlPrice").value = "";
        if (document.getElementById("paperOrderTpPrice")) document.getElementById("paperOrderTpPrice").value = "";
      }
    } catch {
      showToast("Sunucuya ulaşılamadı, tekrar deneyin.");
    } finally {
      if (btn) btn.disabled = false;
      updatePaperOrderTicketUI(false);
    }
  });
  if (el.addUserForm) el.addUserForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/admin/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: el.newUserName.value.trim(), password: el.newUserPw.value }),
    });
    const d = await res.json().catch(() => ({}));
    if (res.ok) { el.newUserName.value = ""; el.newUserPw.value = ""; showToast(`${d.username} hesabı oluşturuldu!`); fetchAdminUsers(); }
    else showToast(d.error || "Hesap oluşturulamadı.");
  });

  // Veri Sağlığı Rozeti & Modal
  const dhBtn = document.getElementById("dataHealthBtn");
  const dhModal = document.getElementById("dataHealthModal");
  async function fetchDataHealth(openModal = false) {
    if (!state.isAdmin) return;
    try {
      const res = await fetch("/api/data-health", { cache: "no-store" });
      if (!res.ok) return;
      const d = await res.json();
      const dot = document.getElementById("dataHealthDot");
      const lbl = document.getElementById("dataHealthLabel");
      if (dot) dot.className = `health-dot ${d.overall || "ok"}`;
      if (lbl) {
        if (d.overall === "error") lbl.textContent = `${d.bad_prices} Hata`;
        else if (d.cross_checks && d.cross_checks.warnings > 0) lbl.textContent = `${d.ok_assets}/${d.total_assets} · ${d.cross_checks.warnings} Uyarı`;
        else lbl.textContent = `${d.ok_assets}/${d.total_assets} Sağlıklı`;
      }
      if (openModal || (dhModal && !dhModal.classList.contains("hidden"))) {
        const sub = document.getElementById("dhSubtitle");
        const body = document.getElementById("dhBody");
        if (sub) {
          const dt = d.checked_at ? new Date(d.checked_at).toLocaleString("tr-TR") : "—";
          sub.textContent = `Son kontrol: ${dt} · Veritabanı: ${d.cloud_db ? "Ortak Bulut (Turso)" : "Yerel SQLite"}`;
        }
        if (body) {
          const run = d.last_fetch_run || {};
          const runAt = run.finished_at ? new Date(run.finished_at).toLocaleString("tr-TR") : "—";
          const f = d.funds || {};
          const cc = d.cross_checks || {};
          const issueCls = (d.issues && d.issues.length) ? "dh-issues" : "dh-issues ok";
          const issueHtml = (d.issues && d.issues.length)
            ? `<div class="${issueCls}"><strong>Dikkat Edilecekler:</strong><ul>${d.issues.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>`
            : `<div class="${issueCls}"><strong>Her şey yolunda!</strong> Tüm varlık fiyatları, sparkline'lar ve çapraz kontroller temiz.</div>`;
          const warnsHtml = (cc.warning_items && cc.warning_items.length)
            ? `<table class="dh-warn-table"><thead><tr><th>Sembol</th><th class="num">${esc(cc.warning_items[0].source_a || "Kaynak A")}</th><th class="num">${esc(cc.warning_items[0].source_b || "Kaynak B")}</th><th class="num">Fark</th></tr></thead><tbody>${cc.warning_items.map((w) => `<tr><td><strong>${esc(w.symbol)}</strong></td><td class="num mono">${Number(w.price_a || 0).toFixed(4)}</td><td class="num mono">${Number(w.price_b || 0).toFixed(4)}</td><td class="num mono">${Number(w.diff_pct || 0).toFixed(2)}%</td></tr>`).join("")}</tbody></table>`
            : "";
          const liveStatusHtml = `<div class="dh-card" style="grid-column:1/-1;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px">
            <span>Canlı Bağlantı Durumu</span>
            <strong style="color:#0ecb81;font-size:12.5px">● Sunucu Aktif · ${d.cloud_db ? "Turso Bulut Bağlı" : "Yerel DB"} · Kaynaklar: Binance / Yahoo / Truncgil / TEFAS</strong>
          </div>`;
          body.innerHTML = `
            <div class="dh-grid">
              ${liveStatusHtml}
              <div class="dh-card"><span>Piyasa Varlıkları</span><strong class="mono">${d.ok_assets}/${d.total_assets}</strong><em>Son tur: ${runAt} (${run.succeeded ?? 0} başarılı · ${run.failed ?? 0} hata)</em></div>
              <div class="dh-card"><span>Çapraz Doğrulama</span><strong class="mono">${cc.verified ?? 0}/${cc.total ?? 0} doğrulandı</strong><em>${cc.warnings ? `${cc.warnings} uyarı var` : "Sapma yok"}</em></div>
              <div class="dh-card"><span>TEFAS Fonları</span><strong class="mono">${f.count ?? 0} fon</strong><em>${esc(f.note || "—")}</em></div>
              <div class="dh-card"><span>Bulut &amp; Şifreleme</span><strong>${d.cloud_db ? "Turso Bağlı" : "Yerel DB"}</strong><em>${d.master_key_env ? "PIYASA_MASTER_KEY aktif" : "Sabit anahtar eksik (2FA için önerilir)"}</em></div>
            </div>
            ${issueHtml}
            ${warnsHtml}
            <div id="dhDailyReportsBox" style="margin-top:14px;padding-top:12px;border-top:1px solid var(--line)">
              <div style="font-size:12px;color:var(--text-dim)">Günlük bulut raporları yükleniyor…</div>
            </div>
          `;
          loadDailyHealthReports();
        }
      }
    } catch (_err) { /* sessiz */ }
  }

  async function loadDailyHealthReports() {
    const box = document.getElementById("dhDailyReportsBox");
    if (!box || !state.isAdmin) return;
    try {
      const r = await fetch("/api/admin/daily-reports", { cache: "no-store" });
      if (!r.ok) { box.innerHTML = ""; return; }
      const dr = await r.json();
      const reps = dr.reports || [];
      const rows = reps.slice(0, 7).map((it) => {
        const col = it.overall === "ok" ? "#0ecb81" : it.overall === "warning" ? "#fcd535" : "#f6465d";
        const lbl = it.overall === "ok" ? "Sağlıklı" : it.overall === "warning" ? "Uyarı" : "Hata";
        const acts = (it.details && Array.isArray(it.details.actions_done)) ? it.details.actions_done : [];
        return `<div style="background:#0b0e13;border:1px solid var(--line);border-left:3px solid ${col};border-radius:8px;padding:9px 11px;margin-top:7px">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <strong class="mono" style="font-size:12px;color:#f8fafc">${esc(it.report_date)}</strong>
            <span style="font-size:10.5px;font-weight:800;color:${col}">${lbl}</span>
          </div>
          <div style="font-size:11.3px;color:#cbd5e1;margin-top:4px;line-height:1.45">${esc(it.summary_tr)}</div>
          ${acts.length ? `<ul style="margin:5px 0 0 16px;padding:0;font-size:10.8px;color:var(--text-muted);line-height:1.45">${acts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}
        </div>`;
      }).join("") || `<div style="font-size:11.5px;color:var(--text-dim);margin-top:6px">Henüz kayıtlı günlük rapor yok.</div>`;
      box.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <strong style="font-size:12.5px;color:#fcd535">📅 Günlük Otomatik Raporlar (Bulut · 7/24)</strong>
          <button type="button" class="ghost-btn" id="dhRunAuditBtn" style="padding:4px 10px;font-size:11px">Şimdi Test &amp; Kaydet</button>
        </div>
        ${dr.rule ? `<div style="font-size:11px;color:var(--text-dim);margin-top:4px">Kayıtlı Kural: ${esc(dr.rule)}</div>` : ""}
        ${rows}`;
      const runBtn = document.getElementById("dhRunAuditBtn");
      if (runBtn) {
        runBtn.addEventListener("click", async () => {
          runBtn.disabled = true;
          runBtn.textContent = "Çalışıyor…";
          const rr = await fetch("/api/admin/daily-reports/run", { method: "POST" });
          if (rr.ok) {
            showToast("Günlük denetim çalıştırıldı ve Turso veritabanına kaydedildi.");
            loadDailyHealthReports();
            fetchDataHealth(false);
          } else {
            showToast("Denetim çalıştırılamadı.");
            runBtn.disabled = false;
            runBtn.textContent = "Şimdi Test & Kaydet";
          }
        });
      }
    } catch (_e) { /* sessiz */ }
  }
  if (dhBtn && dhModal) {
    dhBtn.addEventListener("click", () => {
      dhModal.classList.remove("hidden");
      const sub = document.getElementById("dhSubtitle");
      const body = document.getElementById("dhBody");
      if (sub) sub.textContent = "Canlı veri kaynakları ve uyarılar kontrol ediliyor…";
      if (body && !body.innerHTML.trim()) body.innerHTML = `<div style="padding:16px 0;color:var(--text-dim)">Kontrol ediliyor…</div>`;
      fetchDataHealth(true);
    });
    const dhRef = document.getElementById("dhRefreshBtn");
    if (dhRef) dhRef.addEventListener("click", () => {
      const sub = document.getElementById("dhSubtitle");
      if (sub) sub.textContent = "Yenileniyor…";
      fetchDataHealth(true);
    });
    dhModal.addEventListener("click", (e) => {
      if (e.target === dhModal || e.target.closest('[data-close="dataHealthModal"]')) {
        dhModal.classList.add("hidden");
      }
    });
  }

  const pnlModal = document.getElementById("pnlBreakdownModal");
  if (pnlModal) {
    pnlModal.addEventListener("click", (e) => {
      if (e.target === pnlModal || e.target.closest('[data-close="pnlBreakdownModal"]')) {
        pnlModal.classList.add("hidden");
      }
    });
  }

  // Eğitim Akademisi (sekmeler, mini risk hesaplayıcı, işlem öncesi kontrol listesi)
  document.querySelectorAll("#eduSubtabs .pro-subtab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const t = btn.dataset.etab;
      document.querySelectorAll("#eduSubtabs .pro-subtab").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll("[data-etab-pane]").forEach((p) => p.classList.toggle("hidden", p.dataset.etabPane !== t));
    });
  });

  function updateEduCalc() {
    const out = document.getElementById("eduCalcResult");
    if (!out) return;
    const budget = Math.max(0, Number(document.getElementById("eduBudget")?.value || 100000));
    const riskPct = Math.max(0.1, Number(document.getElementById("eduRiskPct")?.value || 2));
    const stopPct = Math.max(0.5, Number(document.getElementById("eduStopPct")?.value || 5));
    const maxLoss = budget * (riskPct / 100);
    const recPos = Math.min(budget, maxLoss / (stopPct / 100));
    const pctOfBudget = budget > 0 ? (recPos / budget) * 100 : 0;
    out.innerHTML = `
      <div class="edu-calc-box"><span>Önerilen İşlem Tutarı</span><strong>${fmtTry(Math.round(recPos))}</strong></div>
      <div class="edu-calc-box"><span>Stop Olursa Maks. Zarar</span><strong style="color:#f6465d">${fmtTry(Math.round(maxLoss))}</strong></div>
      <div class="edu-calc-box"><span>Bütçe Payı</span><strong style="color:#0ecb81">%${pctOfBudget.toFixed(1)}</strong></div>`;
  }
  ["eduBudget", "eduRiskPct", "eduStopPct"].forEach((id) => {
    const el2 = document.getElementById(id);
    if (el2) el2.addEventListener("input", updateEduCalc);
    if (el2) el2.addEventListener("change", updateEduCalc);
  });
  updateEduCalc();

  const eduChecklist = document.getElementById("eduChecklist");
  const eduCheckStatus = document.getElementById("eduCheckStatus");
  if (eduChecklist && eduCheckStatus) {
    const refreshChecklist = () => {
      const boxes = eduChecklist.querySelectorAll('input[type="checkbox"]');
      const checked = [...boxes].filter((x) => x.checked).length;
      eduCheckStatus.classList.toggle("ready", checked === boxes.length);
      eduCheckStatus.textContent = checked === boxes.length
        ? "5 / 5 tamam — Disiplinli işlem için hazırsın!"
        : `${checked} / ${boxes.length} tamamlandı`;
    };
    eduChecklist.addEventListener("change", refreshChecklist);
  }

  // TradingView Tarzı Akıllı Arama Modalı (önce tür seç, sonra anında ara)
  const tvsModal = document.getElementById("tvSearchModal");
  const tvsInput = document.getElementById("tvsInput");
  const tvsClearBtn = document.getElementById("tvsClearBtn");
  const tvsResults = document.getElementById("tvsResults");
  const tvsMeta = document.getElementById("tvsMeta");
  const tvsCatBar = document.getElementById("tvsCatBar");
  let tvsCat = "all";
  let tvsLastItems = [];

  const TVS_PLACEHOLDERS = {
    all: "Tümü içinde ara (örn: THYAO, BTC, MAC, Altın)…",
    bist100: "BIST hissesi ara (örn: THYAO, ASELS, TUPRS)…",
    coin: "Coin ara (örn: BTC, ETH, SOL, UNI)…",
    funds: "TEFAS fonu ara (örn: MAC, AFT, TCA, PPN)…",
    yabanci: "Yabancı hisse ara (örn: AAPL, NVDA, ASML, Samsung)…",
    altin: "Altın veya maden ara (örn: Gram, Çeyrek, Ons, Gümüş)…",
    doviz: "Döviz ara (örn: USD, EUR, GBP, CHF)…",
    endeks: "Endeks ara (örn: XU100, SPX, NDX, DAX)…",
  };
  const TVS_CAT_LABELS = {
    bist30: "BIST", bist100: "BIST", coin: "COIN", altin: "ALTIN",
    doviz: "DÖVİZ", abd: "ABD", yabanci: "YABANCI", endeks: "ENDEKS", funds: "FON",
  };

  async function ensureFundsLoadedForSearch() {
    if (Array.isArray(state.allFundsCache) && state.allFundsCache.length) return state.allFundsCache;
    try {
      const res = await fetch("/api/funds?category=all&q=&sort=investor_count&dir=desc");
      if (res.ok) {
        const d = await res.json();
        state.allFundsCache = d.items || [];
        return state.allFundsCache;
      }
    } catch {}
    return [];
  }

  function renderTvsResults() {
    if (!tvsResults) return;
    const q = (tvsInput?.value || "").trim();
    const qn = normTr(q);
    if (tvsClearBtn) tvsClearBtn.classList.toggle("hidden", !q);

    const out = [];
    if (tvsCat !== "funds") {
      const assets = state.allAssets || [];
      assets.forEach((a) => {
        const cats = Array.isArray(a.categories) ? a.categories : [a.primary_category];
        if (tvsCat !== "all") {
          if (tvsCat === "bist100") {
            if (!cats.includes("bist100") && !cats.includes("bist30")) return;
          } else if (!cats.includes(tvsCat) && a.primary_category !== tvsCat) {
            return;
          }
        }
        if (qn) {
          const hay = normTr(`${a.symbol} ${a.name} ${a.primary_category || ""}`);
          if (!qn.split(/\s+/).every((tok) => hay.includes(tok))) return;
        }
        out.push({
          kind: "asset",
          symbol: a.symbol,
          name: a.name,
          tag: TVS_CAT_LABELS[a.primary_category] || "PİYASA",
          price: fmtPrice(a.price, a.currency),
          chg: a.change_pct,
          favKey: a.symbol,
        });
      });
    }
    if (tvsCat === "all" || tvsCat === "funds") {
      const funds = state.allFundsCache || [];
      funds.forEach((f) => {
        if (qn) {
          const hay = normTr(`${f.code} ${f.name} ${f.founder || ""} ${f.category || ""}`);
          if (!qn.split(/\s+/).every((tok) => hay.includes(tok))) return;
        }
        const r1m = f.returns ? f.returns["1m"] : null;
        out.push({
          kind: "fund",
          symbol: f.code,
          name: f.name,
          tag: "FON",
          price: fmtFundPrice(f.price),
          chg: r1m,
          favKey: fundFavKey(f.code),
        });
      });
    }

    const shown = out.slice(0, 60);
    tvsLastItems = shown;
    if (tvsMeta) {
      tvsMeta.textContent = `${out.length} sonuç${out.length > shown.length ? ` (ilk ${shown.length})` : ""} · Enter ile ilk sonucu aç`;
    }
    if (!shown.length) {
      tvsResults.innerHTML = `<div class="tvs-empty">Bu kategoride <strong>"${esc(q)}"</strong> bulunamadı. Yukarıdan başka bir tür seçebilirsin.</div>`;
      return;
    }
    tvsResults.innerHTML = shown.map((it) => {
      const isFav = state.favorites.has(it.favKey);
      const hasChg = it.chg !== null && it.chg !== undefined && !Number.isNaN(Number(it.chg));
      const chgHtml = hasChg ? `<span class="tvs-row-chg ${chgCls(it.chg)}">${fmtPct(it.chg)}</span>` : "";
      return `<div class="tvs-row" data-tvs-kind="${it.kind}" data-tvs-sym="${esc(it.symbol)}">
        <button type="button" class="fav-btn ${isFav ? "active" : ""}" data-tvs-fav="${esc(it.favKey)}" title="Favoriye ekle / çıkar">${isFav ? "★" : "☆"}</button>
        <div class="tvs-row-main">
          <div class="tvs-row-top">
            <strong>${esc(it.symbol)}</strong>
            <span class="cat-dot">${esc(it.tag)}</span>
          </div>
          <div class="tvs-row-name">${esc(it.name)}</div>
        </div>
        <div class="tvs-row-right">
          <span class="tvs-row-price">${it.price}</span>
          ${chgHtml}
        </div>
      </div>`;
    }).join("");
  }

  function openTvsModal(presetCat = null) {
    if (!tvsModal) return;
    if (presetCat) tvsCat = presetCat;
    if (tvsCatBar) {
      tvsCatBar.querySelectorAll(".tvs-cat").forEach((b) => b.classList.toggle("active", b.dataset.tvscat === tvsCat));
    }
    if (tvsInput) {
      tvsInput.placeholder = TVS_PLACEHOLDERS[tvsCat] || TVS_PLACEHOLDERS.all;
    }
    tvsModal.classList.remove("hidden");
    renderTvsResults();
    ensureFundsLoadedForSearch().then(() => {
      if (!tvsModal.classList.contains("hidden")) renderTvsResults();
    });
    setTimeout(() => tvsInput?.focus(), 40);
  }

  function closeTvsModal() {
    if (tvsModal) tvsModal.classList.add("hidden");
  }

  function activateTvsItem(kind, sym) {
    closeTvsModal();
    if (kind === "fund") openFundModal(sym, false);
    else switchView("studio", sym);
  }

  if (tvsModal) {
    tvsModal.addEventListener("click", (e) => {
      if (e.target === tvsModal || e.target.closest('[data-close="tvSearchModal"]')) {
        closeTvsModal();
        return;
      }
      const favBtn = e.target.closest("[data-tvs-fav]");
      if (favBtn) {
        e.stopPropagation();
        const k = favBtn.dataset.tvsFav;
        state.favorites.has(k) ? state.favorites.delete(k) : state.favorites.add(k);
        saveFavorites();
        renderFilterBars();
        renderTvsResults();
        if (state.view === "markets") fetchAssets();
        return;
      }
      const row = e.target.closest(".tvs-row");
      if (row) activateTvsItem(row.dataset.tvsKind, row.dataset.tvsSym);
    });
  }
  if (tvsCatBar) {
    tvsCatBar.addEventListener("click", (e) => {
      const btn = e.target.closest(".tvs-cat");
      if (!btn) return;
      tvsCat = btn.dataset.tvscat;
      tvsCatBar.querySelectorAll(".tvs-cat").forEach((b) => b.classList.toggle("active", b === btn));
      if (tvsInput) {
        tvsInput.placeholder = TVS_PLACEHOLDERS[tvsCat] || TVS_PLACEHOLDERS.all;
        tvsInput.focus();
      }
      renderTvsResults();
    });
  }
  if (tvsInput) {
    tvsInput.addEventListener("input", renderTvsResults);
    tvsInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        const raw = tvsInput.value.trim();
        const smart = parseSmartQuery(raw);
        if (smart) {
          e.preventDefault();
          closeTvsModal();
          state.query = raw;
          if (el.searchInput) el.searchInput.value = raw;
          if (el.clearSearchBtn) el.clearSearchBtn.classList.remove("hidden");
          if (state.category === "funds") { state.category = "all"; renderFilterBars(); syncMarketFundsMode(); }
          fetchAssets();
          showToast(`Akıllı filtre uygulandı: ${smart.label}`);
          return;
        }
        if (tvsLastItems.length) {
          e.preventDefault();
          activateTvsItem(tvsLastItems[0].kind, tvsLastItems[0].symbol);
        }
      }
    });
  }
  if (tvsClearBtn) {
    tvsClearBtn.addEventListener("click", () => {
      if (tvsInput) { tvsInput.value = ""; tvsInput.focus(); }
      renderTvsResults();
    });
  }
  // Piyasalar ve Fonlar arama kutusuna tıklanınca TradingView arama modalını aç
  if (el.searchInput) {
    el.searchInput.addEventListener("click", () => {
      if (!el.searchInput.value) {
        const initCat = ["coin", "bist100", "bist30", "funds", "yabanci", "altin", "doviz", "endeks"].includes(state.category)
          ? (state.category === "bist30" ? "bist100" : state.category)
          : "all";
        openTvsModal(initCat);
      }
    });
  }
  if (el.fundsSearchInput) {
    el.fundsSearchInput.addEventListener("click", () => {
      if (!el.fundsSearchInput.value) openTvsModal("funds");
    });
  }

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      openTvsModal("all");
      return;
    }
    if (e.key === "Escape") {
      if (tvsModal && !tvsModal.classList.contains("hidden")) { closeTvsModal(); return; }
      closeQuickDrawer();
      document.getElementById("aiCompareModal")?.classList.add("hidden");
      if (el.verifyModal) el.verifyModal.classList.add("hidden");
      if (el.mobileModal) el.mobileModal.classList.add("hidden");
      if (dhModal) dhModal.classList.add("hidden");
      if (pnlModal) pnlModal.classList.add("hidden");
      if (el.fundModal) el.fundModal.classList.add("hidden");
      if (el.fundCompareModal) el.fundCompareModal.classList.add("hidden");
      if (state.view === "markets" && state.category === "funds" && state.fundQuery) { state.fundQuery = ""; el.fundsSearchInput.value = ""; el.fundsClearBtn.classList.add("hidden"); fetchFunds(); }
      else if (state.view === "markets" && state.query) { state.query = ""; el.searchInput.value = ""; el.clearSearchBtn.classList.add("hidden"); fetchAssets(); }
      else if (state.view === "analysis" && state.aQuery) { state.aQuery = ""; el.analysisSearchInput.value = ""; el.analysisClearBtn.classList.add("hidden"); fetchAnalysis(); }
    } else if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      e.preventDefault();
      openTvsModal(state.category === "funds" ? "funds" : "all");
    }
  });

  // Ağ-öncelikli kurtarma Service Worker'ını kaydet (önbellek tutmaz, sadece 502/503/ağ hatasında uyanma ekranı gösterir)
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).catch(() => {});
  }
  if ("caches" in window) {
    caches.keys().then((keys) => keys.forEach((k) => caches.delete(k))).catch(() => {});
  }

  const BOOT_CACHE_KEY = "piyasa_boot_cache_v1";

  function saveBootCache(meta, assets) {
    try {
      if (!meta || !assets || !Array.isArray(assets.items) || !assets.items.length) return;
      const lightMeta = {
        tabs: meta.tabs,
        last_updated: meta.last_updated,
        funds_count: meta.funds_count,
        crosscheck_summary: meta.crosscheck_summary,
        auto: meta.auto,
        active_alarm_count: meta.active_alarm_count,
      };
      // Sparkline noktalarını kısaltarak localStorage'ı hafif tut
      const lightItems = assets.items.map((it) => ({
        ...it,
        sparkline: Array.isArray(it.sparkline) ? it.sparkline.slice(-16) : [],
      }));
      localStorage.setItem(BOOT_CACHE_KEY, JSON.stringify({
        savedAt: Date.now(),
        meta: lightMeta,
        assets: { items: lightItems },
      }));
    } catch {}
  }

  function hydrateBootCache() {
    try {
      const raw = localStorage.getItem(BOOT_CACHE_KEY);
      if (!raw) return false;
      const parsed = JSON.parse(raw);
      if (!parsed || !parsed.savedAt || (Date.now() - parsed.savedAt) > 24 * 3600 * 1000) return false;
      if (parsed.meta) applyMetaPayload(parsed.meta);
      if (parsed.assets && Array.isArray(parsed.assets.items) && parsed.assets.items.length) {
        applySummaryPayload(parsed.assets);
        const label = CAT_LABELS[state.category] || state.category;
        if (state.marketMode === "table") {
          renderAssetRows(el.marketTbody, state.allAssets, "Kayıt yok");
        }
        if (el.resultCountText) {
          const fc = state.fundsCount || 0;
          el.resultCountText.textContent = fc
            ? `${state.allAssets.length + fc} toplam (${state.allAssets.length} piyasa · ${fc} fon)`
            : `${state.allAssets.length} varlık`;
        }
        return true;
      }
    } catch {}
    return false;
  }

  async function fetchBootstrap() {
    const res = await apiFetch("/api/bootstrap", {}, 4);
    if (!res || !res.ok || !isJsonResponse(res)) return false;
    const d = await res.json();
    if (!d || (!d.meta && !d.assets)) return false;
    if (d.meta) applyMetaPayload(d.meta);
    if (d.assets) applySummaryPayload(d.assets);
    saveBootCache(d.meta, d.assets);
    return true;
  }

  let _lastHiddenAt = 0;
  let _resumeInFlight = false;
  async function recoverOnResume() {
    if (_resumeInFlight || document.hidden) return;
    _resumeInFlight = true;
    try {
      const ready = await waitForServerReady(45000);
      if (!ready) return;
      const bootOk = await fetchBootstrap().catch(() => false);
      if (!bootOk) {
        await Promise.all([fetchMeta(), fetchSummaryStrip()]).catch(() => {});
      }
      state.lastBgMetaAt = Date.now();
      state.lastBgStripAt = Date.now();
      if (state.view === "markets" && state.category !== "funds") {
        await fetchAssets(true).catch(() => {});
      }
    } finally {
      _resumeInFlight = false;
    }
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      _lastHiddenAt = Date.now();
    } else if (_lastHiddenAt && Date.now() - _lastHiddenAt > 20000) {
      recoverOnResume();
    }
  });
  window.addEventListener("pageshow", (e) => {
    if (e.persisted) recoverOnResume();
  });
  window.addEventListener("online", () => {
    recoverOnResume();
  });

  async function init() {
    updateFundCompareBadge();
    // Son görülen piyasa verilerini milisaniyeler içinde ekrana bas (sıfır bekleme)
    hydrateBootCache();
    let ok = false;
    try {
      ok = await fetchBootstrap();
    } catch {}
    if (!ok) {
      try {
        const [mOk, sOk] = await Promise.all([fetchMeta(), fetchSummaryStrip()]);
        ok = Boolean(mOk || sOk);
      } catch {}
    }
    if (!ok) {
      showToast("Sunucu uyanıyor, bağlanılıyor…");
      const ready = await waitForServerReady(45000);
      if (ready) {
        const bOk = await fetchBootstrap().catch(() => false);
        if (!bOk) await Promise.all([fetchMeta(), fetchSummaryStrip()]);
      }
    }
    state.lastBgMetaAt = Date.now();
    state.lastBgStripAt = Date.now();
    await fetchAssets(true);
    setInterval(() => {
      if (!document.hidden && state.isAdmin) fetchDataHealth(false);
    }, 60000);
    setInterval(() => {
      if (!document.hidden && state.view === "users" && state.isAdmin) {
        fetchAdminUsers();
      }
    }, 15000);
    startLiveLoops();
    // Yönetici veri sağlığı ve Portföy ön-yüklemesini ilk çizimi yavaşlatmamak için kısa gecikmeyle başlat
    setTimeout(() => {
      if (!document.hidden && state.isAdmin) fetchDataHealth(false);
    }, 2200);
    setTimeout(() => {
      if (!document.hidden && !state.paperSummary) {
        fetchPaperTrading(true);
      }
    }, 2800);
  }
  init().catch((err) => showToast(`Başlatma hatası: ${err.message}`));
})();
