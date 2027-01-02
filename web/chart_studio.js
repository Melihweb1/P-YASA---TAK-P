/* TradingView Tarzı Profesyonel Grafik Motoru
   - Zoom (fare tekerleği) & Pan (sürükle-kaydır) & Çift tıkla ölçek sıfırlama
   - Sağ fiyat ekseni + Alt tarih ekseni crosshair etiketleri
   - Canlı fiyat çizgisi + Görünür aralık High/Low işaretçileri
   - Grafik içi yüzen OHLC ve aktif indikatör değer efsanesi
   - Üst katmanlar: EMA 20, Supertrend (10,3), Volume Profile, Bollinger (20,2), VWAP, Ichimoku Bulutu, Hacim, Destek/Direnç
   - Alt paneller: MACD (12,26,9), RSI (14), OBV, ATR (14)
   - Çizim araçları: İmleç/Kaydır, Trend, Yatay, Bölge, Fibonacci, Cetvel/Ölçüm (%), Geri Al, Temizle, PNG, Tam Ekran
   - Dokunmatik mobil destek
*/
(() => {
  const DRAW_STORAGE_KEY = "piyasa_takip_drawings_v2";
  const FIB_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
  const TV_BG = "#0b0e14";
  const TV_GRID = "rgba(255, 255, 255, 0.04)";
  const TV_BULL = "#0ecb81";
  const TV_BEAR = "#f6465d";
  const TV_AXIS_TEXT = "#7c8596";

  const st = {
    initialized: false,
    allAssets: [],
    category: "all",
    symbol: "BTC",
    range: "1y",
    chartType: "candle",
    subPanel: "none",
    tool: "cursor",
    candles: [],
    compareSymbol: "",
    compareCandles: [],
    analysis: null,
    asset: null,
    paperMarkers: null,
    aiPlan: null,
    // Görünür pencere (Zoom/Pan)
    viewStart: 0,
    viewEnd: 0,
    isPanning: false,
    panStartX: 0,
    panOrigStart: 0,
    panOrigEnd: 0,
    hoverX: -1,
    hoverY: -1,
    pendingPoint: null,
    measureResult: null,
    drawingsBySym: loadAllDrawings(),
    bounds: null,
    cachedInd: null,
  };

  function loadAllDrawings() {
    try {
      const raw = localStorage.getItem(DRAW_STORAGE_KEY) || localStorage.getItem("piyasa_takip_drawings_v1");
      return raw ? JSON.parse(raw) : {};
    } catch { return {}; }
  }
  function saveAllDrawings() {
    try { localStorage.setItem(DRAW_STORAGE_KEY, JSON.stringify(st.drawingsBySym)); } catch {}
  }
  function getDrawings(sym) {
    if (!st.drawingsBySym[sym]) st.drawingsBySym[sym] = [];
    return st.drawingsBySym[sym];
  }

  function fmt(val, curr = "TRY") {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const n = Number(val);
    let maxF = 2;
    const a = Math.abs(n);
    if (a > 0 && a < 0.001) maxF = 8;
    else if (a > 0 && a < 0.1) maxF = 5;
    else if (a > 0 && a < 10) maxF = 4;
    const s = n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: maxF });
    if (curr === "TRY") return `${s} ₺`;
    if (curr === "USD") return `$${s}`;
    if (curr === "EUR") return `€${s}`;
    if (curr === "GBP") return `£${s}`;
    return s;
  }

  function fmtAxis(val, curr = "TRY") {
    return fmt(val, curr).replace(/[₺$€£]/g, "").trim();
  }

  function fmtCompact(val) {
    const a = Math.abs(val);
    if (a >= 1e9) return `${(val / 1e9).toFixed(2)}B`;
    if (a >= 1e6) return `${(val / 1e6).toFixed(2)}M`;
    if (a >= 1e3) return `${(val / 1e3).toFixed(1)}K`;
    return val.toFixed(0);
  }

  function els() {
    return {
      shell: document.getElementById("tvShell"),
      catSel: document.getElementById("studioCategorySelect"),
      symSel: document.getElementById("studioSymbolSelect"),
      livePrice: document.getElementById("tvLivePrice"),
      liveChg: document.getElementById("tvLiveChg"),
      rangeBar: document.getElementById("studioRangeBar"),
      typeBar: document.getElementById("studioTypeBar"),
      indBtn: document.getElementById("tvIndBtn"),
      indPopover: document.getElementById("tvIndPopover"),
      subPanel: document.getElementById("studioSubPanel"),
      drawBar: document.getElementById("drawToolBar"),
      drawHint: document.getElementById("studioDrawHint"),
      undoBtn: document.getElementById("studioUndoBtn"),
      clearBtn: document.getElementById("studioClearBtn"),
      resetBtn: document.getElementById("studioResetViewBtn"),
      compareSel: document.getElementById("studioCompareSelect"),
      splitBar: document.getElementById("studioSplitBar"),
      splitGrid: document.getElementById("studioSplitGrid"),
      pngBtn: document.getElementById("studioPngBtn"),
      fsBtn: document.getElementById("studioFsBtn"),
      ovEma20: document.getElementById("ovEma20"),
      ovSupertrend: document.getElementById("ovSupertrend"),
      ovIchimoku: document.getElementById("ovIchimoku"),
      ovVwap: document.getElementById("ovVwap"),
      ovVolProf: document.getElementById("ovVolProf"),
      ovBB: document.getElementById("ovBB"),
      ovVol: document.getElementById("ovVol"),
      ovLevels: document.getElementById("ovLevels"),
      title: document.getElementById("studioAssetTitle"),
      ohlcInfo: document.getElementById("studioOhlcInfo"),
      indLegend: document.getElementById("studioIndLegend"),
      wrap: document.getElementById("studioCanvasWrap"),
      canvas: document.getElementById("studioCanvas"),
      sideScore: document.getElementById("sideScore"),
      sideSignal: document.getElementById("sideSignal"),
      sideScoreFill: document.getElementById("sideScoreFill"),
      sideSupport: document.getElementById("sideSupport"),
      sideResistance: document.getElementById("sideResistance"),
      sideStop: document.getElementById("sideStop"),
      sideMetrics: document.getElementById("sideMetrics"),
      sideSummary: document.getElementById("sideSummary"),
    };
  }

  function populateSymbols() {
    const e = els();
    const list = st.allAssets.filter((a) => st.category === "all" || (a.categories || []).includes(st.category));
    if (!list.length) {
      e.symSel.innerHTML = `<option value="">Varlık yok</option>`;
      return;
    }
    e.symSel.innerHTML = list.map((a) => `<option value="${a.symbol}">${a.symbol} — ${a.name}</option>`).join("");
    if (!list.some((a) => a.symbol === st.symbol)) st.symbol = list[0].symbol;
    e.symSel.value = st.symbol;
    if (e.compareSel) {
      const prev = st.compareSymbol;
      e.compareSel.innerHTML = `<option value="">Kıyasla: Yok</option>` +
        st.allAssets.map((a) => `<option value="${a.symbol}">${a.symbol}</option>`).join("");
      e.compareSel.value = prev;
    }
  }

  async function loadCompare(sym) {
    st.compareSymbol = sym || "";
    if (!st.compareSymbol) { st.compareCandles = []; draw(); return; }
    try {
      const res = await fetch(`/api/chart/${encodeURIComponent(st.compareSymbol)}?range=${encodeURIComponent(st.range)}`);
      if (res.ok) st.compareCandles = (await res.json()).candles || [];
    } catch { st.compareCandles = []; }
    draw();
  }

  function renderSplitView(mode) {
    const e = els();
    const body = document.querySelector(".tv-body");
    if (!e.splitGrid || !body) return;
    if (mode <= 1) {
      e.splitGrid.classList.add("hidden");
      body.classList.remove("hidden");
      setTimeout(draw, 40);
      return;
    }
    body.classList.add("hidden");
    e.splitGrid.classList.remove("hidden");
    const defaults = mode === 2 ? [st.symbol, "BTC" === st.symbol ? "ETH" : "BTC"] : ["BTC", "ETH", "XU100", "USD/TRY"];
    e.splitGrid.innerHTML = defaults.map((sym) => {
      const a = st.allAssets.find((x) => x.symbol === sym) || { symbol: sym, name: sym, price: null, change_pct: 0, sparkline: [], currency: "USD" };
      const vals = a.sparkline || [];
      let svg = `<div style="height:140px;display:grid;place-items:center;color:#666f85;font-size:11px">Grafik yükleniyor</div>`;
      if (vals.length >= 2) {
        const w = 440, h = 150, mn = Math.min(...vals), mx = Math.max(...vals), sp = mx - mn || 1;
        const pts = vals.map((v, i) => `${(10 + (i / (vals.length - 1)) * (w - 20)).toFixed(1)},${(h - 14 - ((v - mn) / sp) * (h - 28)).toFixed(1)}`).join(" ");
        const col = (a.change_pct || 0) >= 0 ? "#26a69a" : "#ef5350";
        svg = `<svg viewBox="0 0 ${w} ${h}" style="width:100%;height:150px"><polyline fill="none" stroke="${col}" stroke-width="2.2" stroke-linejoin="round" points="${pts}"/></svg>`;
      }
      const chg = a.change_pct != null ? `${a.change_pct >= 0 ? "+" : ""}${a.change_pct.toFixed(2)}%` : "—";
      return `<div class="split-card" data-open-sym="${a.symbol}"><div class="split-head"><strong>${a.symbol} · ${a.name}</strong><span class="${(a.change_pct || 0) >= 0 ? "text-green" : "text-red"}">${fmt(a.price, a.currency)} (${chg})</span></div>${svg}</div>`;
    }).join("");
    e.splitGrid.querySelectorAll(".split-card").forEach((c) => c.addEventListener("click", () => {
      if (e.splitBar) { e.splitBar.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.split === "1")); }
      renderSplitView(1);
      loadChart(c.dataset.openSym, st.range);
    }));
  }

  // ---- İndikatörler ----
  function calcEMA(values, p) {
    const out = new Array(values.length).fill(null);
    if (values.length < p) return out;
    const k = 2 / (p + 1);
    let e = values.slice(0, p).reduce((a, b) => a + b, 0) / p;
    out[p - 1] = e;
    for (let i = p; i < values.length; i++) { e = values[i] * k + e * (1 - k); out[i] = e; }
    return out;
  }

  function calcBB(values, p = 20, k = 2) {
    const lo = new Array(values.length).fill(null);
    const up = new Array(values.length).fill(null);
    const mid = new Array(values.length).fill(null);
    for (let i = p - 1; i < values.length; i++) {
      const sl = values.slice(i - p + 1, i + 1);
      const mean = sl.reduce((a, b) => a + b, 0) / p;
      const sd = Math.sqrt(sl.reduce((a, b) => a + (b - mean) ** 2, 0) / p);
      mid[i] = mean; lo[i] = mean - k * sd; up[i] = mean + k * sd;
    }
    return { lo, up, mid };
  }

  function calcATR(candles, p = 14) {
    const out = new Array(candles.length).fill(null);
    if (candles.length <= p) return out;
    const tr = candles.map((c, i) => {
      if (i === 0) return c.high - c.low;
      const pc = candles[i - 1].close;
      return Math.max(c.high - c.low, Math.abs(c.high - pc), Math.abs(c.low - pc));
    });
    let a = tr.slice(1, p + 1).reduce((s, v) => s + v, 0) / p;
    out[p] = a;
    for (let i = p + 1; i < candles.length; i++) { a = (a * (p - 1) + tr[i]) / p; out[i] = a; }
    return out;
  }

  function calcSupertrend(candles, period = 10, mult = 3) {
    const n = candles.length;
    const atr = calcATR(candles, period);
    const line = new Array(n).fill(null);
    const dir = new Array(n).fill(1);
    let upper = 0, lower = 0, trend = 1;
    for (let i = 0; i < n; i++) {
      if (atr[i] === null) continue;
      const hl2 = (candles[i].high + candles[i].low) / 2;
      const basicU = hl2 + mult * atr[i];
      const basicL = hl2 - mult * atr[i];
      if (i === period || line[i - 1] === null) {
        upper = basicU; lower = basicL;
        trend = candles[i].close >= hl2 ? 1 : -1;
      } else {
        upper = (basicU < upper || candles[i - 1].close > upper) ? basicU : upper;
        lower = (basicL > lower || candles[i - 1].close < lower) ? basicL : lower;
        if (trend === 1 && candles[i].close < lower) trend = -1;
        else if (trend === -1 && candles[i].close > upper) trend = 1;
      }
      dir[i] = trend;
      line[i] = trend === 1 ? lower : upper;
    }
    return { line, dir };
  }

  function calcIchimoku(candles) {
    const n = candles.length;
    const mid = (i, p) => {
      if (i < p - 1) return null;
      let hi = -Infinity, lo = Infinity;
      for (let k = i - p + 1; k <= i; k++) { if (candles[k].high > hi) hi = candles[k].high; if (candles[k].low < lo) lo = candles[k].low; }
      return (hi + lo) / 2;
    };
    const tenkan = new Array(n).fill(null);
    const kijun = new Array(n).fill(null);
    const spanA = new Array(n).fill(null);
    const spanB = new Array(n).fill(null);
    for (let i = 0; i < n; i++) {
      tenkan[i] = mid(i, 9); kijun[i] = mid(i, 26);
      if (tenkan[i] !== null && kijun[i] !== null) spanA[i] = (tenkan[i] + kijun[i]) / 2;
      spanB[i] = mid(i, 52);
    }
    return { tenkan, kijun, spanA, spanB };
  }

  function calcVWAP(candles) {
    let cumPV = 0, cumV = 0;
    return candles.map((c) => {
      const tp = (c.high + c.low + c.close) / 3;
      const v = c.volume > 0 ? c.volume : 1;
      cumPV += tp * v; cumV += v;
      return cumPV / cumV;
    });
  }

  function calcOBV(candles) {
    const out = [0];
    for (let i = 1; i < candles.length; i++) {
      const v = candles[i].volume || 0;
      if (candles[i].close > candles[i - 1].close) out.push(out[i - 1] + v);
      else if (candles[i].close < candles[i - 1].close) out.push(out[i - 1] - v);
      else out.push(out[i - 1]);
    }
    return out;
  }

  function calcRSI(values, p = 14) {
    const out = new Array(values.length).fill(null);
    if (values.length <= p) return out;
    let avgG = 0, avgL = 0;
    for (let i = 1; i <= p; i++) { const d = values[i] - values[i - 1]; if (d >= 0) avgG += d; else avgL += -d; }
    avgG /= p; avgL /= p;
    out[p] = avgL === 0 ? 100 : 100 - 100 / (1 + avgG / avgL);
    for (let i = p + 1; i < values.length; i++) {
      const d = values[i] - values[i - 1];
      avgG = (avgG * (p - 1) + Math.max(0, d)) / p;
      avgL = (avgL * (p - 1) + Math.max(0, -d)) / p;
      out[i] = avgL === 0 ? 100 : 100 - 100 / (1 + avgG / avgL);
    }
    return out;
  }

  function calcMACD(values) {
    const e12 = calcEMA(values, 12), e26 = calcEMA(values, 26);
    const line = values.map((_, i) => (e12[i] !== null && e26[i] !== null ? e12[i] - e26[i] : null));
    const valid = [], validIdx = [];
    line.forEach((v, i) => { if (v !== null) { valid.push(v); validIdx.push(i); } });
    const sigShort = calcEMA(valid, 9);
    const signal = new Array(values.length).fill(null);
    validIdx.forEach((origI, k) => { signal[origI] = sigShort[k]; });
    const hist = values.map((_, i) => (line[i] !== null && signal[i] !== null ? line[i] - signal[i] : null));
    return { line, signal, hist };
  }

  function computeIndicators(candles) {
    const closes = candles.map((c) => c.close);
    return {
      ema20: calcEMA(closes, 20),
      stData: calcSupertrend(candles, 10, 3),
      ichi: calcIchimoku(candles),
      vwap: calcVWAP(candles),
      bb: calcBB(closes, 20, 2),
      rsi: calcRSI(closes, 14),
      macd: calcMACD(closes),
      obv: calcOBV(candles),
      atr: calcATR(candles, 14),
    };
  }

  function resetView() {
    const n = st.candles.length;
    st.viewStart = 0;
    st.viewEnd = Math.max(0, n - 1);
    st.measureResult = null;
    draw();
  }

  async function loadChart(symbol, range) {
    if (symbol) st.symbol = symbol;
    if (range) st.range = range;
    st.pendingPoint = null;
    st.measureResult = null;
    const e = els();
    e.title.textContent = st.symbol;
    e.ohlcInfo.textContent = "Yükleniyor…";
    try {
      const [res, mRes] = await Promise.all([
        fetch(`/api/chart/${encodeURIComponent(st.symbol)}?range=${encodeURIComponent(st.range)}`),
        fetch(`/api/paper/markers/${encodeURIComponent(st.symbol)}`).catch(() => null),
      ]);
      if (!res.ok) throw new Error("Grafik alınamadı");
      const data = await res.json();
      st.paperMarkers = (mRes && mRes.ok) ? await mRes.json() : null;
      if (st.aiPlan && st.aiPlan.symbol !== st.symbol) {
        st.aiPlan = null;
        const box = document.getElementById("aiVerdictBox");
        if (box) box.classList.add("hidden");
      }
      st.asset = data.asset;
      st.candles = data.candles || [];
      st.analysis = data.analysis || null;
      st.cachedInd = st.candles.length ? computeIndicators(st.candles) : null;
      const n = st.candles.length;
      const initialBars = Math.min(n, 48);
      st.viewStart = Math.max(0, n - initialBars);
      st.viewEnd = Math.max(0, n - 1);

      const curr = data.asset.currency || "TRY";
      e.title.textContent = `${data.asset.symbol} · ${data.asset.name}`;
      if (e.livePrice) e.livePrice.textContent = fmt(data.asset.price, curr);
      if (e.liveChg) {
        const pct = Number(data.asset.change_pct ?? 0);
        e.liveChg.textContent = `${pct > 0 ? "+" : ""}${pct.toFixed(2)}%`;
        e.liveChg.className = `tv-live-chg ${pct >= 0 ? "up" : "down"}`;
      }
      if (st.compareSymbol) await loadCompare(st.compareSymbol);
      updateSidebar();
      draw();
      if (st.candles.length) showLegendAt(st.candles.length - 1);
    } catch (err) {
      e.ohlcInfo.textContent = `Hata: ${err.message}`;
    }
  }

  function updateSidebar() {
    const e = els();
    const a = st.analysis;
    const curr = (st.asset && st.asset.currency) || "TRY";
    if (!a) {
      e.sideScore.textContent = "—";
      e.sideSignal.textContent = "Bekliyor";
      e.sideSignal.className = "signal-badge neutral";
      e.sideScoreFill.style.width = "0%";
      e.sideSupport.textContent = "—";
      e.sideResistance.textContent = "—";
      e.sideStop.textContent = "—";
      e.sideMetrics.innerHTML = "";
      e.sideSummary.textContent = "Analiz kaydı yok.";
      return;
    }
    const score = Number(a.score ?? 50);
    const col = score >= 68 ? TV_BULL : score >= 55 ? "#3b82f6" : score <= 38 ? "#f59e0b" : "#64748b";
    e.sideScore.textContent = `${score.toFixed(0)}/100`;
    e.sideSignal.textContent = a.signal || "—";
    e.sideSignal.className = `signal-badge ${a.signal_key || "neutral"}`;
    e.sideScoreFill.style.width = `${score}%`;
    e.sideScoreFill.style.background = col;
    e.sideSupport.textContent = `${fmt(a.support_low, curr)} – ${fmt(a.support_high, curr)}`;
    e.sideResistance.textContent = `${fmt(a.resistance_low, curr)} – ${fmt(a.resistance_high, curr)}`;
    e.sideStop.textContent = fmt(a.stop_ref, curr);

    const lastAtr = st.cachedInd?.atr ? [...st.cachedInd.atr].reverse().find((v) => v !== null) : a.atr14;
    const lastStDir = st.cachedInd?.stData ? st.cachedInd.stData.dir[st.cachedInd.stData.dir.length - 1] : null;
    const metrics = [
      ["Supertrend", lastStDir === 1 ? "▲ Yükseliş" : lastStDir === -1 ? "▼ Düşüş" : "—"],
      ["RSI (14)", a.rsi14 != null ? Number(a.rsi14).toFixed(1) : "—"],
      ["ATR (14)", lastAtr != null ? fmt(lastAtr, curr) : "—"],
      ["EMA 12", fmt(a.ema12, curr)],
      ["SMA 20", fmt(a.sma20, curr)],
      ["R / Ö", a.rr_ratio != null ? `${Number(a.rr_ratio).toFixed(2)}x` : "—"],
    ];
    e.sideMetrics.innerHTML = metrics.map(([k, v]) => `<div class="side-m-item"><span>${k}</span><strong>${v}</strong></div>`).join("");
    e.sideSummary.textContent = a.summary_tr || "—";
  }

  function showLegendAt(idx) {
    const e = els();
    const c = st.candles[idx];
    if (!c) return;
    const curr = (st.asset && st.asset.currency) || "TRY";
    const up = c.close >= c.open;
    const col = up ? TV_BULL : TV_BEAR;
    const diffPct = c.open > 0 ? ((c.close - c.open) / c.open) * 100 : 0;
    e.ohlcInfo.innerHTML =
      `<span style="color:#787b86">${c.date}</span> &nbsp;` +
      `A <b style="color:${col}">${fmtAxis(c.open, curr)}</b> ` +
      `Y <b style="color:${col}">${fmtAxis(c.high, curr)}</b> ` +
      `D <b style="color:${col}">${fmtAxis(c.low, curr)}</b> ` +
      `K <b style="color:${col}">${fmtAxis(c.close, curr)}</b> ` +
      `<span style="color:${col}">(${diffPct >= 0 ? "+" : ""}${diffPct.toFixed(2)}%)</span>` +
      (c.volume > 0 ? ` &nbsp;Hacim <b style="color:#b2b5be">${fmtCompact(c.volume)}</b>` : "");

    // Aktif indikatörlerin o bardaki değerleri
    if (e.indLegend && st.cachedInd) {
      const bits = [];
      if (e.ovEma20?.checked && st.cachedInd.ema20[idx] != null)
        bits.push(`<span style="color:#3b82f6">EMA20 ${fmtAxis(st.cachedInd.ema20[idx], curr)}</span>`);
      if (e.ovSupertrend?.checked && st.cachedInd.stData.line[idx] != null) {
        const d = st.cachedInd.stData.dir[idx];
        bits.push(`<span style="color:${d === 1 ? TV_BULL : TV_BEAR}">ST ${fmtAxis(st.cachedInd.stData.line[idx], curr)} (${d === 1 ? "AL" : "SAT"})</span>`);
      }
      if (e.ovVwap?.checked && st.cachedInd.vwap[idx] != null)
        bits.push(`<span style="color:#f59e0b">VWAP ${fmtAxis(st.cachedInd.vwap[idx], curr)}</span>`);
      if (e.ovBB?.checked && st.cachedInd.bb.up[idx] != null)
        bits.push(`<span style="color:#94a3b8">BB ${fmtAxis(st.cachedInd.bb.lo[idx], curr)}–${fmtAxis(st.cachedInd.bb.up[idx], curr)}</span>`);
      if (st.subPanel === "rsi" && st.cachedInd.rsi[idx] != null)
        bits.push(`<span style="color:#60a5fa">RSI ${st.cachedInd.rsi[idx].toFixed(1)}</span>`);
      if (st.subPanel === "macd" && st.cachedInd.macd.line[idx] != null)
        bits.push(`<span style="color:#60a5fa">MACD ${st.cachedInd.macd.line[idx].toFixed(2)}</span>`);
      if (st.subPanel === "atr" && st.cachedInd.atr[idx] != null)
        bits.push(`<span style="color:#fb923c">ATR ${fmtAxis(st.cachedInd.atr[idx], curr)}</span>`);
      e.indLegend.innerHTML = bits.join("");
    }
  }

  function drawLineSeries(ctx, arr, start, end, xAt, yAt, color, width, dash = null) {
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    if (dash) ctx.setLineDash(dash);
    ctx.beginPath();
    let started = false;
    for (let i = start; i <= end; i++) {
      const v = arr[i];
      if (v === null || v === undefined) continue;
      const x = xAt(i), y = yAt(v);
      if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
  }

  function draw() {
    const e = els();
    const rect = e.wrap.getBoundingClientRect();
    const w = Math.max(300, Math.floor(rect.width));
    const h = Math.max(320, Math.floor(rect.height));
    const dpr = window.devicePixelRatio || 1;

    e.canvas.width = Math.floor(w * dpr);
    e.canvas.height = Math.floor(h * dpr);
    e.canvas.style.width = `${w}px`;
    e.canvas.style.height = `${h}px`;

    const ctx = e.canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = TV_BG;
    ctx.fillRect(0, 0, w, h);

    const candles = st.candles;
    if (!candles.length || !st.cachedInd) return;

    const n = candles.length;
    const sIdx = Math.max(0, Math.min(n - 1, Math.floor(st.viewStart)));
    const eIdx = Math.max(sIdx, Math.min(n - 1, Math.ceil(st.viewEnd)));
    const visCount = Math.max(1, eIdx - sIdx + 1);

    const showSub = st.subPanel !== "none";
    const subH = showSub ? Math.min(118, Math.floor(h * 0.21)) : 0;
    const subGap = showSub ? 14 : 0;
    const pad = { l: 8, r: 78, t: 16, b: 26 + subH + subGap };
    const cw = w - pad.l - pad.r;
    const ch = h - pad.t - pad.b;

    // Fiyat min/max sadece görünür pencereden hesaplanır (otomatik ölçek!)
    let minP = Infinity, maxP = -Infinity, hiIdx = sIdx, loIdx = sIdx;
    for (let i = sIdx; i <= eIdx; i++) {
      if (candles[i].low < minP) { minP = candles[i].low; loIdx = i; }
      if (candles[i].high > maxP) { maxP = candles[i].high; hiIdx = i; }
    }
    if (e.ovBB?.checked) {
      for (let i = sIdx; i <= eIdx; i++) {
        const lo = st.cachedInd.bb.lo[i], up = st.cachedInd.bb.up[i];
        if (lo !== null && lo < minP) minP = lo;
        if (up !== null && up > maxP) maxP = up;
      }
    }
    if (e.ovLevels?.checked && st.analysis) {
      const a = st.analysis;
      [a.support_low, a.resistance_high, a.stop_ref].forEach((v) => {
        if (v != null && v > 0) {
          if (v > minP * 0.78 && v < minP) minP = v;
          if (v < maxP * 1.22 && v > maxP) maxP = v;
        }
      });
    }
    const margin = (maxP - minP || maxP * 0.02 || 1) * 0.1;
    minP -= margin; maxP += margin;
    const span = maxP - minP || 1;

    // Sağ tarafta küçük boşluk (TradingView future buffer)
    const rightGap = Math.max(18, Math.min(40, cw * 0.04));
    const plotW = cw - rightGap;
    const xAt = (i) => pad.l + (visCount === 1 ? plotW / 2 : ((i - sIdx) / (visCount - 1)) * plotW);
    const yAt = (p) => pad.t + ((maxP - p) / span) * ch;
    const idxAtX = (x) => Math.max(sIdx, Math.min(eIdx, sIdx + Math.round(((x - pad.l) / plotW) * (visCount - 1))));
    const priceAtY = (y) => maxP - ((y - pad.t) / ch) * span;

    st.bounds = { pad, cw, plotW, ch, w, h, sIdx, eIdx, visCount, xAt, yAt, idxAtX, priceAtY };
    const curr = (st.asset && st.asset.currency) || "TRY";

    // Ana eksen çizgileri (sağ fiyat ekseni + alt zaman ekseni)
    ctx.strokeStyle = "#2a2e39";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(w - pad.r, 0); ctx.lineTo(w - pad.r, h - 24);
    ctx.moveTo(0, h - 24); ctx.lineTo(w, h - 24);
    ctx.stroke();

    // Yatay & dikey grid
    ctx.strokeStyle = TV_GRID;
    ctx.font = "10.5px 'Inter', 'Segoe UI', sans-serif";
    ctx.fillStyle = TV_AXIS_TEXT;
    ctx.textAlign = "left";
    for (let i = 0; i <= 6; i++) {
      const p = minP + (span * i) / 6;
      const y = yAt(p);
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillText(fmtAxis(p, curr), w - pad.r + 7, y + 3.5);
    }
    const vSteps = Math.min(7, visCount);
    ctx.textAlign = "center";
    for (let i = 0; i < vSteps; i++) {
      const idx = Math.floor(sIdx + (i / Math.max(1, vSteps - 1)) * (visCount - 1));
      const x = xAt(idx);
      ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, h - 24); ctx.stroke();
      ctx.fillText(candles[idx].date.slice(2), x, h - 8);
    }

    // Clip ana grafik alanı
    ctx.save();
    ctx.beginPath();
    ctx.rect(pad.l, pad.t, cw, ch);
    ctx.clip();

    // Volume Profile (sağ kenarda yatay histogram + POC çizgisi)
    if (e.ovVolProf?.checked) {
      const bins = 20;
      const vols = new Array(bins).fill(0);
      for (let i = sIdx; i <= eIdx; i++) {
        const tp = (candles[i].high + candles[i].low + candles[i].close) / 3;
        const b = Math.max(0, Math.min(bins - 1, Math.floor(((tp - minP) / span) * bins)));
        vols[b] += candles[i].volume > 0 ? candles[i].volume : 1;
      }
      const maxV = Math.max(...vols, 1);
      const binH = ch / bins;
      const poc = vols.indexOf(maxV);
      for (let b = 0; b < bins; b++) {
        const bw = (vols[b] / maxV) * Math.min(96, cw * 0.22);
        const y = pad.t + ch - (b + 1) * binH;
        ctx.fillStyle = b === poc ? "rgba(245, 158, 11, 0.30)" : "rgba(41, 98, 255, 0.12)";
        ctx.fillRect(w - pad.r - bw, y + 1, bw, Math.max(1, binH - 2));
      }
    }

    // Ichimoku Bulutu
    if (e.ovIchimoku?.checked) {
      const { spanA, spanB, tenkan, kijun } = st.cachedInd.ichi;
      for (let i = Math.max(1, sIdx + 1); i <= eIdx; i++) {
        if (spanA[i - 1] == null || spanA[i] == null || spanB[i - 1] == null || spanB[i] == null) continue;
        ctx.fillStyle = spanA[i] >= spanB[i] ? "rgba(38, 166, 154, 0.12)" : "rgba(239, 83, 80, 0.12)";
        ctx.beginPath();
        ctx.moveTo(xAt(i - 1), yAt(spanA[i - 1])); ctx.lineTo(xAt(i), yAt(spanA[i]));
        ctx.lineTo(xAt(i), yAt(spanB[i])); ctx.lineTo(xAt(i - 1), yAt(spanB[i - 1]));
        ctx.closePath(); ctx.fill();
      }
      drawLineSeries(ctx, tenkan, sIdx, eIdx, xAt, yAt, "rgba(56,189,248,0.8)", 1.1);
      drawLineSeries(ctx, kijun, sIdx, eIdx, xAt, yAt, "rgba(244,114,182,0.8)", 1.1);
    }

    // Hacim çubukları
    if (e.ovVol?.checked) {
      let maxVol = 0;
      for (let i = sIdx; i <= eIdx; i++) if ((candles[i].volume || 0) > maxVol) maxVol = candles[i].volume;
      if (maxVol > 0) {
        const bw = Math.max(1.5, Math.min(12, (plotW / Math.max(8, visCount)) * 0.62));
        for (let i = sIdx; i <= eIdx; i++) {
          const v = candles[i].volume || 0;
          if (!v) continue;
          const bh = (v / maxVol) * (ch * 0.18);
          ctx.fillStyle = candles[i].close >= candles[i].open ? "rgba(38,166,154,0.28)" : "rgba(239,83,80,0.28)";
          ctx.fillRect(xAt(i) - bw / 2, pad.t + ch - bh, bw, bh);
        }
      }
    }

    // Sabah Analizi Destek/Direnç Bantları
    if (e.ovLevels?.checked && st.analysis) {
      const a = st.analysis;
      if (a.support_low != null && a.support_high != null) {
        const y1 = yAt(a.support_high), y2 = yAt(a.support_low);
        ctx.fillStyle = "rgba(38,166,154,0.08)";
        ctx.fillRect(pad.l, Math.min(y1, y2), cw, Math.max(2, Math.abs(y2 - y1)));
        ctx.strokeStyle = "rgba(38,166,154,0.45)"; ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(pad.l, y1); ctx.lineTo(w - pad.r, y1); ctx.stroke();
        ctx.setLineDash([]);
      }
      if (a.resistance_low != null && a.resistance_high != null) {
        const y1 = yAt(a.resistance_high), y2 = yAt(a.resistance_low);
        ctx.fillStyle = "rgba(245,158,11,0.08)";
        ctx.fillRect(pad.l, Math.min(y1, y2), cw, Math.max(2, Math.abs(y2 - y1)));
        ctx.strokeStyle = "rgba(245,158,11,0.45)"; ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(pad.l, y2); ctx.lineTo(w - pad.r, y2); ctx.stroke();
        ctx.setLineDash([]);
      }
      if (a.stop_ref != null) {
        const ys = yAt(a.stop_ref);
        ctx.strokeStyle = "rgba(239,83,80,0.45)"; ctx.setLineDash([2, 4]);
        ctx.beginPath(); ctx.moveTo(pad.l, ys); ctx.lineTo(w - pad.r, ys); ctx.stroke();
        ctx.setLineDash([]);
      }
    }

    // Bollinger
    if (e.ovBB?.checked) {
      drawLineSeries(ctx, st.cachedInd.bb.up, sIdx, eIdx, xAt, yAt, "rgba(148,163,184,0.5)", 1, [3, 2]);
      drawLineSeries(ctx, st.cachedInd.bb.lo, sIdx, eIdx, xAt, yAt, "rgba(148,163,184,0.5)", 1, [3, 2]);
    }

    // Grafik tipi: Mum / Çizgi / Alan
    if (st.chartType === "candle") {
      const bw = Math.max(1.8, Math.min(13, (plotW / Math.max(8, visCount)) * 0.68));
      for (let i = sIdx; i <= eIdx; i++) {
        const c = candles[i], x = xAt(i), col = c.close >= c.open ? TV_BULL : TV_BEAR;
        ctx.strokeStyle = col; ctx.lineWidth = 1.15;
        ctx.beginPath(); ctx.moveTo(x, yAt(c.high)); ctx.lineTo(x, yAt(c.low)); ctx.stroke();
        const top = yAt(Math.max(c.open, c.close)), bot = yAt(Math.min(c.open, c.close));
        ctx.fillStyle = col;
        ctx.fillRect(x - bw / 2, top, bw, Math.max(1.4, bot - top));
      }
    } else {
      const closes = candles.map((c) => c.close);
      const col = candles[eIdx].close >= candles[sIdx].close ? TV_BULL : TV_BEAR;
      if (st.chartType === "area") {
        const grad = ctx.createLinearGradient(0, pad.t, 0, pad.t + ch);
        grad.addColorStop(0, col === TV_BULL ? "rgba(38,166,154,0.28)" : "rgba(239,83,80,0.28)");
        grad.addColorStop(1, "rgba(19,23,34,0.0)");
        ctx.beginPath();
        ctx.moveTo(xAt(sIdx), pad.t + ch);
        for (let i = sIdx; i <= eIdx; i++) ctx.lineTo(xAt(i), yAt(closes[i]));
        ctx.lineTo(xAt(eIdx), pad.t + ch);
        ctx.closePath();
        ctx.fillStyle = grad; ctx.fill();
      }
      drawLineSeries(ctx, closes, sIdx, eIdx, xAt, yAt, col, 2);
    }

    // Supertrend
    if (e.ovSupertrend?.checked) {
      const { line, dir } = st.cachedInd.stData;
      for (let i = Math.max(1, sIdx + 1); i <= eIdx; i++) {
        if (line[i - 1] == null || line[i] == null) continue;
        ctx.strokeStyle = dir[i] === 1 ? "#22c55e" : "#f43f5e";
        ctx.lineWidth = 1.8;
        ctx.beginPath(); ctx.moveTo(xAt(i - 1), yAt(line[i - 1])); ctx.lineTo(xAt(i), yAt(line[i])); ctx.stroke();
      }
    }
    if (e.ovEma20?.checked) drawLineSeries(ctx, st.cachedInd.ema20, sIdx, eIdx, xAt, yAt, "#2962ff", 1.5);
    if (e.ovVwap?.checked) drawLineSeries(ctx, st.cachedInd.vwap, sIdx, eIdx, xAt, yAt, "#f59e0b", 1.4, [5, 3]);

    // % Karşılaştırma Çizgisi (2. varlık, başlangıç noktasına göre normalize)
    if (st.compareSymbol && st.compareCandles.length) {
      const cmap = new Map(st.compareCandles.map((c) => [c.date, c.close]));
      const baseMain = candles[sIdx].close;
      const baseCmp = cmap.get(candles[sIdx].date) || st.compareCandles[0].close;
      if (baseMain > 0 && baseCmp > 0) {
        const cmpNorm = candles.map((c) => {
          const cv = cmap.get(c.date);
          return cv != null ? baseMain * (cv / baseCmp) : null;
        });
        drawLineSeries(ctx, cmpNorm, sIdx, eIdx, xAt, yAt, "#e879f9", 1.8, [4, 2]);
        ctx.fillStyle = "#e879f9"; ctx.font = "bold 10px Inter, sans-serif"; ctx.textAlign = "left";
        ctx.fillText(`Kıyas: ${st.compareSymbol}`, pad.l + 8, pad.t + 54);
      }
    }

    // Sanal İşlem Botu Gerçek Grafik İşaretçileri (Giriş / Stop / Hedef çizgileri + ▲ AL / ▼ SAT okları)
    if (st.paperMarkers) {
      const pm = st.paperMarkers;
      const dateMap = new Map(candles.map((c, i) => [c.date, i]));

      const drawTradeLine = (price, color, label, dash) => {
        if (price == null || Number.isNaN(Number(price))) return;
        const py = yAt(Number(price));
        if (py < pad.t - 4 || py > pad.t + ch + 4) return;
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.6;
        if (dash) ctx.setLineDash(dash);
        ctx.beginPath();
        ctx.moveTo(pad.l, py);
        ctx.lineTo(w - pad.r, py);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.font = "bold 10px Inter, sans-serif";
        const tw = ctx.measureText(label).width + 10;
        ctx.fillStyle = color;
        ctx.fillRect(pad.l + 6, py - 9, tw, 17);
        ctx.fillStyle = "#fff";
        ctx.textAlign = "left";
        ctx.fillText(label, pad.l + 11, py + 3);
        ctx.restore();
      };

      if (pm.position) {
        const pos = pm.position;
        const unrlSign = pos.unrealized_try >= 0 ? "+" : "";
        drawTradeLine(pos.entry_price, "#2962ff", `GİRİŞ ${fmtAxis(pos.entry_price, curr)} (${unrlSign}${pos.unrealized_try.toLocaleString("tr-TR", { maximumFractionDigits: 0 })} ₺)`, null);
        if (pos.stop_price) {
          const sLbl = pos.stop_mode === "trailing" ? "İZ SÜREN STOP" : pos.stop_mode === "breakeven" ? "BAŞABAŞ STOP" : "STOP";
          const sCol = pos.stop_mode === "trailing" ? "#14b8a6" : pos.stop_mode === "breakeven" ? "#60a5fa" : "#ef5350";
          drawTradeLine(pos.stop_price, sCol, `${sLbl} ${fmtAxis(pos.stop_price, curr)}`, [5, 4]);
        }
        if (pos.target_price) drawTradeLine(pos.target_price, "#26a69a", `HEDEF ${fmtAxis(pos.target_price, curr)}`, [5, 4]);
      }

      const trades = Array.isArray(pm.trades) ? pm.trades : [];
      trades.forEach((tr) => {
        let idx = dateMap.has(tr.date) ? dateMap.get(tr.date) : eIdx;
        if (idx < sIdx || idx > eIdx) return;
        const x = xAt(idx);
        const isBuy = tr.side === "BUY";
        const yBase = isBuy ? Math.min(pad.t + ch - 18, yAt(candles[idx].low) + 14) : Math.max(pad.t + 18, yAt(candles[idx].high) - 14);
        ctx.save();
        ctx.fillStyle = isBuy ? "#22c55e" : "#ef4444";
        ctx.beginPath();
        if (isBuy) {
          ctx.moveTo(x, yBase - 8);
          ctx.lineTo(x - 6, yBase + 3);
          ctx.lineTo(x + 6, yBase + 3);
        } else {
          ctx.moveTo(x, yBase + 8);
          ctx.lineTo(x - 6, yBase - 3);
          ctx.lineTo(x + 6, yBase - 3);
        }
        ctx.closePath();
        ctx.fill();
        ctx.font = "bold 9.5px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.fillStyle = isBuy ? "#4ade80" : "#f87171";
        ctx.fillText(isBuy ? "AL" : "SAT", x, isBuy ? yBase + 13 : yBase - 7);
        ctx.restore();
      });
    }

    // AI Anlık Analiz Çizgileri (Trend + Destek + Hedef + Stop)
    if (st.aiPlan && st.aiPlan.symbol === st.symbol) {
      const ap = st.aiPlan;
      const drawAiHLine = (price, color, label, dash) => {
        if (price == null || !Number.isFinite(Number(price))) return;
        const py = yAt(Number(price));
        if (py < pad.t - 4 || py > pad.t + ch + 4) return;
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.9;
        if (dash) ctx.setLineDash(dash);
        ctx.beginPath();
        ctx.moveTo(pad.l, py);
        ctx.lineTo(w - pad.r, py);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.font = "bold 10px Inter, sans-serif";
        const tw = ctx.measureText(label).width + 12;
        const lx = Math.max(pad.l + 6, w - pad.r - tw - 6);
        ctx.fillStyle = color;
        ctx.fillRect(lx, py - 9, tw, 18);
        ctx.fillStyle = (color === "#f0b90b" || color === "#fcd535") ? "#0b0e11" : "#fff";
        ctx.textAlign = "left";
        ctx.fillText(label, lx + 6, py + 3.5);
        ctx.restore();
      };
      if (ap.trendStartIdx != null && ap.trendEndIdx != null && ap.trendStartIdx >= sIdx && ap.trendEndIdx <= eIdx) {
        ctx.save();
        ctx.strokeStyle = "#f0b90b";
        ctx.lineWidth = 2.1;
        ctx.setLineDash([7, 4]);
        ctx.beginPath();
        ctx.moveTo(xAt(ap.trendStartIdx), yAt(ap.trendStartPrice));
        ctx.lineTo(xAt(ap.trendEndIdx), yAt(ap.trendEndPrice));
        ctx.stroke();
        ctx.restore();
      }
      drawAiHLine(ap.target, "#0ecb81", `AI HEDEF ${fmtAxis(ap.target, curr)}`, [6, 4]);
      drawAiHLine(ap.support, "#34e09b", `AI DESTEK ${fmtAxis(ap.support, curr)}`, [4, 4]);
      drawAiHLine(ap.stop, "#f6465d", `AI STOP ${fmtAxis(ap.stop, curr)}`, [5, 3]);
    }

    // Görünür Yüksek / Düşük etiketleri
    ctx.font = "600 10px Inter, sans-serif";
    ctx.fillStyle = "#b2b5be";
    ctx.textAlign = "center";
    ctx.fillText(`Y: ${fmtAxis(candles[hiIdx].high, curr)}`, Math.max(pad.l + 40, Math.min(w - pad.r - 45, xAt(hiIdx))), Math.max(pad.t + 12, yAt(candles[hiIdx].high) - 5));
    ctx.fillText(`D: ${fmtAxis(candles[loIdx].low, curr)}`, Math.max(pad.l + 40, Math.min(w - pad.r - 45, xAt(loIdx))), Math.min(pad.t + ch - 6, yAt(candles[loIdx].low) + 12));

    // Kullanıcının çizimleri
    const dateIdx = new Map(candles.map((c, i) => [c.date, i]));
    const resolveX = (pt) => pt.date && dateIdx.has(pt.date) ? xAt(dateIdx.get(pt.date)) : xAt(sIdx + Math.round(pt.frac * (visCount - 1)));
    for (const sh of getDrawings(st.symbol)) drawShape(ctx, sh, resolveX, yAt, pad, w, curr, false);
    if (st.measureResult) drawMeasure(ctx, st.measureResult, resolveX, yAt, curr);
    if (st.pendingPoint && st.hoverX >= pad.l && st.hoverX <= w - pad.r) {
      const p2 = { date: candles[idxAtX(st.hoverX)]?.date, frac: (st.hoverX - pad.l) / plotW, price: priceAtY(st.hoverY) };
      if (st.tool === "measure") drawMeasure(ctx, { p1: st.pendingPoint, p2 }, resolveX, yAt, curr);
      else drawShape(ctx, { type: st.tool, p1: st.pendingPoint, p2 }, resolveX, yAt, pad, w, curr, true);
    }

    ctx.restore(); // clip sonu

    // Güncel fiyat kesikli yatay çizgisi + renkli sağ eksen etiketi
    const lastC = candles[n - 1];
    const lastCol = lastC.close >= lastC.open ? TV_BULL : TV_BEAR;
    const ly = yAt(lastC.close);
    if (ly >= pad.t && ly <= pad.t + ch) {
      ctx.save();
      ctx.strokeStyle = lastCol; ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(pad.l, ly); ctx.lineTo(w - pad.r, ly); ctx.stroke();
      ctx.restore();
      ctx.fillStyle = lastCol;
      ctx.fillRect(w - pad.r, ly - 9, pad.r - 2, 18);
      ctx.fillStyle = "#fff"; ctx.font = "bold 10.5px Inter, sans-serif"; ctx.textAlign = "left";
      ctx.fillText(fmtAxis(lastC.close, curr), w - pad.r + 6, ly + 3.5);
    }

    // Alt İndikatör Paneli (MACD / RSI / OBV / ATR)
    if (showSub) {
      const subTop = pad.t + ch + subGap;
      ctx.strokeStyle = "#2a2e39"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(0, subTop - 4); ctx.lineTo(w, subTop - 4); ctx.stroke();
      ctx.fillStyle = TV_AXIS_TEXT; ctx.font = "10px Inter, sans-serif"; ctx.textAlign = "left";

      if (st.subPanel === "rsi") {
        const arr = st.cachedInd.rsi;
        const ry = (v) => subTop + ((100 - v) / 100) * subH;
        ctx.fillStyle = "rgba(41,98,255,0.06)"; ctx.fillRect(pad.l, ry(70), cw, ry(30) - ry(70));
        ctx.strokeStyle = "rgba(255,255,255,0.12)"; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(pad.l, ry(70)); ctx.lineTo(w - pad.r, ry(70)); ctx.moveTo(pad.l, ry(30)); ctx.lineTo(w - pad.r, ry(30)); ctx.stroke();
        ctx.setLineDash([]);
        drawLineSeries(ctx, arr, sIdx, eIdx, xAt, ry, "#7c3aed", 1.5);
        ctx.fillStyle = TV_AXIS_TEXT; ctx.fillText("RSI 14", pad.l + 4, subTop + 11);
        ctx.fillText("70", w - pad.r + 6, ry(70) + 3); ctx.fillText("30", w - pad.r + 6, ry(30) + 3);
      } else if (st.subPanel === "macd") {
        const { line, signal, hist } = st.cachedInd.macd;
        let absMax = 1e-6;
        for (let i = sIdx; i <= eIdx; i++) {
          [line[i], signal[i], hist[i]].forEach((v) => { if (v != null && Math.abs(v) > absMax) absMax = Math.abs(v); });
        }
        const my = (v) => subTop + subH / 2 - (v / (absMax * 1.18)) * (subH / 2 - 4);
        const bw = Math.max(1.5, Math.min(9, (plotW / Math.max(8, visCount)) * 0.56));
        ctx.strokeStyle = "rgba(255,255,255,0.1)";
        ctx.beginPath(); ctx.moveTo(pad.l, my(0)); ctx.lineTo(w - pad.r, my(0)); ctx.stroke();
        for (let i = sIdx; i <= eIdx; i++) {
          if (hist[i] == null) continue;
          const y0 = my(0), yv = my(hist[i]);
          ctx.fillStyle = hist[i] >= 0 ? "rgba(38,166,154,0.65)" : "rgba(239,83,80,0.65)";
          ctx.fillRect(xAt(i) - bw / 2, Math.min(y0, yv), bw, Math.max(1, Math.abs(yv - y0)));
        }
        drawLineSeries(ctx, line, sIdx, eIdx, xAt, my, "#2962ff", 1.3);
        drawLineSeries(ctx, signal, sIdx, eIdx, xAt, my, "#ff9800", 1.3);
        ctx.fillStyle = TV_AXIS_TEXT; ctx.fillText("MACD 12 26 close 9", pad.l + 4, subTop + 11);
      } else if (st.subPanel === "obv") {
        const obv = st.cachedInd.obv;
        const sl = obv.slice(sIdx, eIdx + 1);
        const mn = Math.min(...sl), mx = Math.max(...sl), sp = mx - mn || 1;
        const oy = (v) => subTop + 14 + ((mx - v) / sp) * (subH - 20);
        drawLineSeries(ctx, obv, sIdx, eIdx, xAt, oy, "#a78bfa", 1.5);
        ctx.fillStyle = TV_AXIS_TEXT; ctx.fillText("OBV", pad.l + 4, subTop + 11);
        ctx.fillStyle = "#c4b5fd"; ctx.fillText(fmtCompact(obv[eIdx]), w - pad.r + 6, oy(obv[eIdx]) + 3);
      } else if (st.subPanel === "atr") {
        const atrArr = st.cachedInd.atr;
        const sl = atrArr.slice(sIdx, eIdx + 1).filter((v) => v != null);
        const mn = Math.min(...sl, 0), mx = Math.max(...sl, 1e-6), sp = mx - mn || 1;
        const ay = (v) => subTop + 14 + ((mx - v) / sp) * (subH - 20);
        drawLineSeries(ctx, atrArr, sIdx, eIdx, xAt, ay, "#fb923c", 1.5);
        ctx.fillStyle = TV_AXIS_TEXT; ctx.fillText("ATR 14", pad.l + 4, subTop + 11);
        if (sl.length) { ctx.fillStyle = "#fdba74"; ctx.fillText(fmtAxis(sl[sl.length - 1], curr), w - pad.r + 6, ay(sl[sl.length - 1]) + 3); }
      }
    }

    // Crosshair + Sağ Fiyat Etiketi + Alt Tarih Etiketi
    if (st.hoverX >= pad.l && st.hoverX <= w - pad.r && st.hoverY >= pad.t && st.hoverY <= h - 24) {
      const hIdx = idxAtX(st.hoverX);
      const sx = xAt(hIdx);
      ctx.strokeStyle = "rgba(178,181,190,0.38)"; ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(sx, 0); ctx.lineTo(sx, h - 24);
      ctx.moveTo(0, st.hoverY); ctx.lineTo(w - pad.r, st.hoverY);
      ctx.stroke(); ctx.setLineDash([]);

      // Alt tarih etiketi
      const dTxt = candles[hIdx].date;
      ctx.fillStyle = "#363a45";
      ctx.fillRect(Math.max(4, Math.min(w - pad.r - 78, sx - 38)), h - 22, 76, 18);
      ctx.fillStyle = "#f1f5f9"; ctx.font = "600 10px Inter, sans-serif"; ctx.textAlign = "center";
      ctx.fillText(dTxt, Math.max(42, Math.min(w - pad.r - 40, sx)), h - 10);

      // Sağ fiyat etiketi
      if (st.hoverY <= pad.t + ch) {
        const hp = priceAtY(st.hoverY);
        ctx.fillStyle = "#363a45";
        ctx.fillRect(w - pad.r, st.hoverY - 9, pad.r - 2, 18);
        ctx.fillStyle = "#f1f5f9"; ctx.textAlign = "left";
        ctx.fillText(fmtAxis(hp, curr), w - pad.r + 6, st.hoverY + 3.5);
      }
    }
  }

  function drawMeasure(ctx, m, resolveX, yAt, curr) {
    if (!m.p1 || !m.p2) return;
    const x1 = resolveX(m.p1), y1 = yAt(m.p1.price);
    const x2 = resolveX(m.p2), y2 = yAt(m.p2.price);
    const diff = m.p2.price - m.p1.price;
    const pct = m.p1.price > 0 ? (diff / m.p1.price) * 100 : 0;
    const isUp = diff >= 0;
    const col = isUp ? "rgba(38,166,154,0.22)" : "rgba(239,83,80,0.22)";
    const stroke = isUp ? TV_BULL : TV_BEAR;
    ctx.save();
    ctx.fillStyle = col; ctx.strokeStyle = stroke; ctx.lineWidth = 1.2;
    ctx.fillRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
    ctx.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
    const label = `${isUp ? "+" : ""}${fmtAxis(diff, curr)} (${isUp ? "+" : ""}${pct.toFixed(2)}%)`;
    const bx = (x1 + x2) / 2, by = isUp ? Math.min(y1, y2) - 18 : Math.max(y1, y2) + 8;
    ctx.font = "bold 10.5px Inter, sans-serif";
    const tw = ctx.measureText(label).width + 14;
    ctx.fillStyle = stroke;
    ctx.fillRect(bx - tw / 2, by, tw, 19);
    ctx.fillStyle = "#fff"; ctx.textAlign = "center";
    ctx.fillText(label, bx, by + 13);
    ctx.restore();
  }

  function drawShape(ctx, sh, resolveX, yAt, pad, w, curr, isPreview) {
    ctx.save();
    if (isPreview) ctx.globalAlpha = 0.72;
    if (sh.type === "hline") {
      const y = yAt(sh.price);
      ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillStyle = "#0ea5e9"; ctx.fillRect(w - pad.r, y - 8, pad.r - 2, 16);
      ctx.fillStyle = "#fff"; ctx.font = "bold 9.5px Inter, sans-serif"; ctx.textAlign = "left";
      ctx.fillText(fmtAxis(sh.price, curr), w - pad.r + 6, y + 3);
    } else if (sh.type === "trend" && sh.p1 && sh.p2) {
      const x1 = resolveX(sh.p1), y1 = yAt(sh.p1.price), x2 = resolveX(sh.p2), y2 = yAt(sh.p2.price);
      ctx.strokeStyle = "#facc15"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      [[x1, y1], [x2, y2]].forEach(([px, py]) => { ctx.fillStyle = "#facc15"; ctx.beginPath(); ctx.arc(px, py, 3.2, 0, Math.PI * 2); ctx.fill(); });
    } else if (sh.type === "rect" && sh.p1 && sh.p2) {
      const x1 = resolveX(sh.p1), y1 = yAt(sh.p1.price), x2 = resolveX(sh.p2), y2 = yAt(sh.p2.price);
      ctx.fillStyle = "rgba(41,98,255,0.16)"; ctx.strokeStyle = "rgba(91,140,255,0.85)"; ctx.lineWidth = 1.3;
      ctx.fillRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
      ctx.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
    } else if (sh.type === "fib" && sh.p1 && sh.p2) {
      const x1 = Math.min(resolveX(sh.p1), resolveX(sh.p2));
      const x2 = Math.max(resolveX(sh.p1), resolveX(sh.p2), x1 + 60);
      const pHigh = sh.p1.price, pLow = sh.p2.price, diff = pHigh - pLow;
      const colors = ["#94a3b8", "#f472b6", "#fbbf24", "#38bdf8", "#34d399", "#a78bfa", "#94a3b8"];
      FIB_LEVELS.forEach((lvl, i) => {
        const price = pHigh - diff * lvl, y = yAt(price);
        ctx.strokeStyle = colors[i % colors.length]; ctx.lineWidth = lvl === 0.618 || lvl === 0.5 ? 1.5 : 1;
        ctx.setLineDash([4, 3]); ctx.beginPath(); ctx.moveTo(x1, y); ctx.lineTo(Math.min(x2, w - pad.r), y); ctx.stroke(); ctx.setLineDash([]);
        ctx.fillStyle = colors[i % colors.length]; ctx.font = "bold 9.5px Inter, sans-serif"; ctx.textAlign = "left";
        ctx.fillText(`%${(lvl * 100).toFixed(1)} (${fmtAxis(price, curr)})`, x1 + 4, y - 3);
      });
    }
    ctx.restore();
  }

  function updateToolHint() {
    const h = els().drawHint;
    if (!h) return;
    if (st.tool === "cursor") { h.classList.add("hidden"); return; }
    const msgs = {
      trend: st.pendingPoint ? "Bitiş noktasına tıkla" : "Trend başlangıcına tıkla",
      hline: "Yatay çizgi için fiyat seviyesine tıkla",
      rect: st.pendingPoint ? "Karşı köşeye tıkla" : "İlk köşeye tıkla",
      fib: st.pendingPoint ? "Dip / 2. noktaya tıkla" : "Tepe / 1. noktaya tıkla",
      measure: st.pendingPoint ? "Bitiş noktasına tıkla" : "Ölçüm başlangıcına tıkla",
    };
    h.textContent = msgs[st.tool] || "";
    h.classList.toggle("hidden", !h.textContent);
  }

  function handleDrawClick(x, y) {
    if (!st.bounds || !st.candles.length || st.tool === "cursor") return;
    const { pad, plotW, ch, idxAtX, priceAtY, w } = st.bounds;
    if (x < pad.l || x > w - pad.r || y < pad.t || y > pad.t + ch) return;
    const pt = { date: st.candles[idxAtX(x)].date, frac: (x - pad.l) / plotW, price: priceAtY(y) };
    if (st.tool === "hline") {
      getDrawings(st.symbol).push({ type: "hline", price: pt.price });
      saveAllDrawings(); draw();
    } else if (st.tool === "measure") {
      if (!st.pendingPoint) { st.pendingPoint = pt; st.measureResult = null; updateToolHint(); draw(); }
      else { st.measureResult = { p1: st.pendingPoint, p2: pt }; st.pendingPoint = null; updateToolHint(); draw(); }
    } else if (["trend", "rect", "fib"].includes(st.tool)) {
      if (!st.pendingPoint) { st.pendingPoint = pt; updateToolHint(); draw(); }
      else { getDrawings(st.symbol).push({ type: st.tool, p1: st.pendingPoint, p2: pt }); st.pendingPoint = null; saveAllDrawings(); updateToolHint(); draw(); }
    }
  }

  function bindEvents() {
    const e = els();
    e.catSel.addEventListener("change", () => { st.category = e.catSel.value; populateSymbols(); loadChart(st.symbol, st.range); });
    e.symSel.addEventListener("change", () => { if (e.symSel.value) loadChart(e.symSel.value, st.range); });
    e.subPanel.addEventListener("change", () => { st.subPanel = e.subPanel.value; draw(); });

    e.indBtn.addEventListener("click", (ev) => { ev.stopPropagation(); e.indPopover.classList.toggle("hidden"); });
    document.addEventListener("click", (ev) => {
      if (!e.indPopover.contains(ev.target) && ev.target !== e.indBtn) e.indPopover.classList.add("hidden");
    });

    e.rangeBar.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      e.rangeBar.querySelectorAll("button").forEach((x) => x.classList.remove("active")); b.classList.add("active");
      loadChart(st.symbol, b.dataset.range);
    }));
    e.typeBar.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      e.typeBar.querySelectorAll("button").forEach((x) => x.classList.remove("active")); b.classList.add("active");
      st.chartType = b.dataset.ctype; draw();
    }));
    [e.ovEma20, e.ovSupertrend, e.ovIchimoku, e.ovVwap, e.ovVolProf, e.ovBB, e.ovVol, e.ovLevels].forEach((cb) => cb && cb.addEventListener("change", draw));
    e.drawBar.querySelectorAll(".tv-rail-btn").forEach((b) => b.addEventListener("click", () => {
      e.drawBar.querySelectorAll(".tv-rail-btn").forEach((x) => x.classList.remove("active")); b.classList.add("active");
      st.tool = b.dataset.tool; st.pendingPoint = null; st.measureResult = null;
      e.canvas.style.cursor = st.tool === "cursor" ? "grab" : "crosshair";
      updateToolHint(); draw();
    }));
    e.undoBtn.addEventListener("click", () => { const arr = getDrawings(st.symbol); if (arr.length) { arr.pop(); saveAllDrawings(); draw(); } });
    e.clearBtn.addEventListener("click", () => { st.drawingsBySym[st.symbol] = []; st.pendingPoint = null; st.measureResult = null; saveAllDrawings(); draw(); });
    e.resetBtn.addEventListener("click", resetView);
    if (e.compareSel) e.compareSel.addEventListener("change", () => loadCompare(e.compareSel.value));
    if (e.splitBar) e.splitBar.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      e.splitBar.querySelectorAll("button").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      renderSplitView(Number(b.dataset.split));
    }));
    if (e.pngBtn) e.pngBtn.addEventListener("click", () => {
      const link = document.createElement("a");
      link.download = `${st.symbol}_${st.range}.png`;
      link.href = e.canvas.toDataURL("image/png");
      link.click();
    });
    e.fsBtn.addEventListener("click", () => {
      e.shell.classList.toggle("is-fullscreen");
      setTimeout(draw, 60);
    });

    // Zoom (mouse wheel)
    e.canvas.addEventListener("wheel", (evt) => {
      if (!st.bounds || st.candles.length < 10) return;
      evt.preventDefault();
      const n = st.candles.length;
      const curSpan = st.viewEnd - st.viewStart + 1;
      const zoomFactor = evt.deltaY > 0 ? 1.18 : 0.84;
      const newSpan = Math.max(12, Math.min(n, Math.round(curSpan * zoomFactor)));
      const r = e.canvas.getBoundingClientRect();
      const frac = Math.max(0, Math.min(1, (evt.clientX - r.left - st.bounds.pad.l) / st.bounds.plotW));
      const anchor = st.viewStart + frac * (curSpan - 1);
      let ns = Math.round(anchor - frac * (newSpan - 1));
      let ne = ns + newSpan - 1;
      if (ns < 0) { ns = 0; ne = newSpan - 1; }
      if (ne > n - 1) { ne = n - 1; ns = Math.max(0, n - newSpan); }
      st.viewStart = ns; st.viewEnd = ne;
      draw();
    }, { passive: false });

    // Sol tık basılı tutarak veya dokunarak TradingView gibi sağa/sola akıcı kaydırma (Pan)
    e.canvas.style.cursor = st.tool === "cursor" ? "grab" : "crosshair";
    e.canvas.style.touchAction = "none";
    const startPan = (clientX, pointerId = null) => {
      if (st.tool !== "cursor" || !st.candles.length) return;
      st.isPanning = true;
      st.panStartX = clientX;
      st.panOrigStart = st.viewStart;
      st.panOrigEnd = st.viewEnd;
      e.canvas.style.cursor = "grabbing";
      document.body.style.userSelect = "none";
      if (pointerId !== null && e.canvas.setPointerCapture) {
        try { e.canvas.setPointerCapture(pointerId); } catch {}
      }
    };
    const movePan = (clientX) => {
      if (!st.isPanning || !st.bounds || !st.candles.length) return;
      const n = st.candles.length;
      const span = Math.max(1, st.panOrigEnd - st.panOrigStart);
      if (n <= span + 1) return;
      const dx = clientX - st.panStartX;
      const pxPerBar = Math.max(1, st.bounds.plotW / span);
      const shift = -Math.round(dx / pxPerBar);
      let ns = st.panOrigStart + shift;
      let ne = ns + span;
      if (ns < 0) { ns = 0; ne = span; }
      if (ne > n - 1) { ne = n - 1; ns = Math.max(0, n - 1 - span); }
      if (ns !== st.viewStart || ne !== st.viewEnd) {
        st.viewStart = ns;
        st.viewEnd = ne;
        draw();
      }
    };
    const endPan = () => {
      if (st.isPanning) {
        st.isPanning = false;
        document.body.style.userSelect = "";
        if (st.tool === "cursor") e.canvas.style.cursor = "grab";
      }
    };

    if (window.PointerEvent) {
      e.canvas.addEventListener("pointerdown", (evt) => {
        if (evt.button !== 0 && evt.pointerType === "mouse") return;
        const r = e.canvas.getBoundingClientRect();
        st.hoverX = evt.clientX - r.left;
        st.hoverY = evt.clientY - r.top;
        if (st.tool === "cursor") {
          evt.preventDefault();
          startPan(evt.clientX, evt.pointerId);
        }
      });
      window.addEventListener("pointermove", (evt) => {
        if (st.isPanning) {
          movePan(evt.clientX);
        }
      });
      window.addEventListener("pointerup", endPan);
      window.addEventListener("pointercancel", endPan);
    } else {
      e.canvas.addEventListener("mousedown", (evt) => {
        if (evt.button !== 0) return;
        evt.preventDefault();
        startPan(evt.clientX);
      });
      window.addEventListener("mousemove", (evt) => movePan(evt.clientX));
      window.addEventListener("mouseup", endPan);
    }
    e.canvas.addEventListener("mousemove", (evt) => {
      if (!st.bounds || !st.candles.length || st.isPanning) return;
      const r = e.canvas.getBoundingClientRect();
      st.hoverX = evt.clientX - r.left; st.hoverY = evt.clientY - r.top;
      showLegendAt(st.bounds.idxAtX(st.hoverX));
      draw();
    });
    e.canvas.addEventListener("mouseleave", () => { st.hoverX = -1; st.hoverY = -1; draw(); });
    e.canvas.addEventListener("dblclick", resetView);
    e.canvas.addEventListener("click", (evt) => {
      if (st.tool === "cursor") return;
      const r = e.canvas.getBoundingClientRect();
      handleDrawClick(evt.clientX - r.left, evt.clientY - r.top);
    });

    // Dokunmatik pan PointerEvent ile zaten aktif; yoksa fallback olarak koru
    if (!window.PointerEvent) {
    e.canvas.addEventListener("touchstart", (evt) => {
      if (!st.bounds || !evt.touches[0]) return;
      const r = e.canvas.getBoundingClientRect();
      const x = evt.touches[0].clientX - r.left, y = evt.touches[0].clientY - r.top;
      st.hoverX = x; st.hoverY = y;
      showLegendAt(st.bounds.idxAtX(x));
      if (st.tool !== "cursor") handleDrawClick(x, y);
      else {
        st.isPanning = true; st.panStartX = evt.touches[0].clientX;
        st.panOrigStart = st.viewStart; st.panOrigEnd = st.viewEnd;
      }
      draw();
    }, { passive: true });
    e.canvas.addEventListener("touchmove", (evt) => {
      if (!st.bounds || !evt.touches[0]) return;
      const r = e.canvas.getBoundingClientRect();
      st.hoverX = evt.touches[0].clientX - r.left; st.hoverY = evt.touches[0].clientY - r.top;
      if (st.isPanning && st.tool === "cursor") {
        const dx = evt.touches[0].clientX - st.panStartX;
        const span = st.panOrigEnd - st.panOrigStart;
        const shift = -Math.round((dx / st.bounds.plotW) * Math.max(1, span));
        let ns = st.panOrigStart + shift, ne = ns + span;
        const n = st.candles.length;
        if (ns < 0) { ns = 0; ne = span; }
        if (ne > n - 1) { ne = n - 1; ns = Math.max(0, n - 1 - span); }
        st.viewStart = ns; st.viewEnd = ne;
      }
      showLegendAt(st.bounds.idxAtX(st.hoverX));
      draw();
    }, { passive: true });
    e.canvas.addEventListener("touchend", () => { st.isPanning = false; }, { passive: true });
    }

    window.addEventListener("resize", () => {
      const p = document.getElementById("view-studio");
      if (p && !p.classList.contains("hidden")) draw();
    });

    // AI Analiz Yap butonu (indikatörleri aç, çizgileri çiz, net ALINIR / BEKLE / ALINMAZ fikir ver)
    const aiBtn = document.getElementById("tvAiAnalyzeBtn");
    const aiClearBtn = document.getElementById("aiClearLinesBtn");
    if (aiClearBtn) {
      aiClearBtn.addEventListener("click", () => {
        st.aiPlan = null;
        const box = document.getElementById("aiVerdictBox");
        if (box) box.classList.add("hidden");
        draw();
      });
    }
    if (aiBtn) {
      aiBtn.addEventListener("click", () => runAiChartAnalysis());
    }
    const aiGuideBtn = document.getElementById("aiGuideToggleBtn");
    if (aiGuideBtn) {
      aiGuideBtn.addEventListener("click", () => {
        const g = document.getElementById("aiGuideBox");
        if (g) g.classList.toggle("hidden");
      });
    }
    const aiPaperBtn = document.getElementById("aiSendToPaperBtn");
    if (aiPaperBtn) {
      aiPaperBtn.addEventListener("click", () => {
        if (!st.aiPlan || !st.symbol) return;
        if (typeof window._sendAiPlanToPaper === "function") {
          window._sendAiPlanToPaper(st.symbol, st.aiPlan.stop, st.aiPlan.target, st.aiPlan.verdict);
        }
      });
    }
    const quickTradeBtn = document.getElementById("tvQuickTradeBtn");
    if (quickTradeBtn) {
      quickTradeBtn.addEventListener("click", () => {
        if (!st.symbol || typeof window._sendAiPlanToPaper !== "function") return;
        const stopVal = st.aiPlan?.stop || st.analysis?.stop_ref || 0;
        const tpVal = st.aiPlan?.target || st.analysis?.resistance_high || st.analysis?.resistance_low || 0;
        const verdict = st.aiPlan?.verdict || st.analysis?.signal || "Grafik";
        window._sendAiPlanToPaper(st.symbol, stopVal, tpVal, verdict);
      });
    }
  }

  function _gaugeSvg(title, rawScore, detail) {
    const s = Math.max(0, Math.min(100, Math.round(rawScore)));
    const angle = -90 + (s / 100) * 180; // -90 (Strong Sell) .. +90 (Strong Buy)
    let lbl = "NÖTR", col = "#fcd535";
    if (s >= 72) { lbl = "GÜÇLÜ AL"; col = "#0ecb81"; }
    else if (s >= 56) { lbl = "AL"; col = "#34e09b"; }
    else if (s <= 28) { lbl = "GÜÇLÜ SAT"; col = "#f6465d"; }
    else if (s <= 44) { lbl = "SAT"; col = "#fb7185"; }
    return `<div class="ai-gauge-card">
      <div class="ai-g-title">${title}</div>
      <svg viewBox="0 0 120 70" class="ai-g-svg" aria-label="${title}: ${lbl}">
        <path d="M12 60 A48 48 0 0 1 108 60" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="9" stroke-linecap="round"/>
        <path d="M12 60 A48 48 0 0 1 36 18.4" fill="none" stroke="#f6465d" stroke-width="8" stroke-linecap="round"/>
        <path d="M36 18.4 A48 48 0 0 1 60 12" fill="none" stroke="#fb7185" stroke-width="8"/>
        <path d="M60 12 A48 48 0 0 1 84 18.4" fill="none" stroke="#f0b90b" stroke-width="8"/>
        <path d="M84 18.4 A48 48 0 0 1 108 60" fill="none" stroke="#0ecb81" stroke-width="8" stroke-linecap="round"/>
        <g transform="translate(60,60) rotate(${angle.toFixed(1)})">
          <line x1="0" y1="0" x2="0" y2="-38" stroke="#f8fafc" stroke-width="2.4" stroke-linecap="round"/>
          <circle cx="0" cy="0" r="4.2" fill="#f8fafc" stroke="#0a0c0f" stroke-width="1.5"/>
        </g>
      </svg>
      <div class="ai-g-label" style="color:${col}">${lbl}</div>
      <div class="ai-g-sub">${detail}</div>
    </div>`;
  }

  function runAiChartAnalysis() {
    const candles = st.candles;
    if (!candles || candles.length < 20 || !st.cachedInd) {
      const box = document.getElementById("aiVerdictBox");
      if (box) box.classList.add("hidden");
      return;
    }
    const e = els();
    // Temel indikatörleri otomatik aktif et ki çizgiler grafikte görünsün
    if (e.ovEma20) e.ovEma20.checked = true;
    if (e.ovSupertrend) e.ovSupertrend.checked = true;
    if (e.ovBB) e.ovBB.checked = true;
    if (e.ovVwap) e.ovVwap.checked = true;
    if (e.ovLevels) e.ovLevels.checked = true;
    if (e.ovVol) e.ovVol.checked = true;
    if (e.subPanel && e.subPanel.value === "none") {
      e.subPanel.value = "rsi";
      st.subPanel = "rsi";
    }

    const n = candles.length;
    const i = n - 1;
    const last = candles[i];
    const price = last.close;
    const ind = st.cachedInd;
    const curr = (st.asset && st.asset.currency) || "TRY";

    const ema20 = ind.ema20[i];
    const stDir = ind.stData.dir[i];
    const rsi = ind.rsi[i];
    const macdH = ind.macd.hist[i];
    const macdPrev = i > 0 ? ind.macd.hist[i - 1] : null;
    const vwap = ind.vwap[i];
    const bbU = ind.bb?.up ? ind.bb.up[i] : null;
    const bbL = ind.bb?.lo ? ind.bb.lo[i] : null;
    const atr = ind.atr[i] || (price * 0.03);

    // 20 bar destek / direnç ve trend çizgisi
    const look = Math.min(25, n);
    const slice = candles.slice(n - look);
    let minLow = Infinity, maxHigh = -Infinity, minIdx = n - look, maxIdx = n - look;
    slice.forEach((c, k) => {
      if (c.low < minLow) { minLow = c.low; minIdx = n - look + k; }
      if (c.high > maxHigh) { maxHigh = c.high; maxIdx = n - look + k; }
    });

    let score = 50;
    const reasons = [];

    if (stDir === 1) {
      score += 18;
      reasons.push("Ana trend yukarı gidiyor (Supertrend AL) — yükseliş eğilimi korunuyor.");
    } else if (stDir === -1) {
      score -= 18;
      reasons.push("Ana trend aşağı bakıyor (Supertrend SAT) — düşüş baskısı sürüyor.");
    }

    if (ema20 != null) {
      if (price > ema20) {
        score += 12;
        reasons.push(`Fiyat son 20 günün ortalamasının (${fmtAxis(ema20, curr)}) üstünde — kısa vade güçlü.`);
      } else {
        score -= 12;
        reasons.push(`Fiyat son 20 günün ortalamasının (${fmtAxis(ema20, curr)}) altında — kısa vade zayıf.`);
      }
    }

    if (rsi != null) {
      if (rsi >= 45 && rsi <= 66) {
        score += 10;
        reasons.push(`Alım gücü dengeli (RSI ${rsi.toFixed(1)}) — fiyat aşırı şişmemiş.`);
      } else if (rsi > 72) {
        score -= 12;
        reasons.push(`Fiyat aşırı yükselip şişmiş (RSI ${rsi.toFixed(1)}) — tepeden alma riski yüksek!`);
      } else if (rsi < 32) {
        score += 6;
        reasons.push(`Fiyat çok düşüp ucuzlamış (RSI ${rsi.toFixed(1)}) — tepki yükselişi gelebilir.`);
      } else if (rsi < 45) {
        score -= 5;
        reasons.push(`Alım iştahı zayıf (RSI ${rsi.toFixed(1)}) — satıcılar biraz daha önde.`);
      }
    }

    if (macdH != null) {
      if (macdH > 0 && (macdPrev == null || macdH >= macdPrev)) {
        score += 10;
        reasons.push("Yükseliş hızı (momentum) artıyor — alıcılar güç kazanıyor.");
      } else if (macdH < 0 && (macdPrev == null || macdH <= macdPrev)) {
        score -= 10;
        reasons.push("Düşüş hızı artıyor — şimdilik acele etmemek daha güvenli.");
      } else {
        reasons.push(macdH >= 0 ? "Yükseliş hızı yavaşlamaya başlamış." : "Düşüş hızı azalıyor, toparlanma işareti var.");
      }
    }

    if (vwap != null) {
      if (price >= vwap) {
        score += 5;
        reasons.push("Fiyat, piyasadaki ortalama işlem maliyetinin üstünde (alıcılar kârda).");
      } else {
        score -= 5;
        reasons.push("Fiyat, ortalama işlem maliyetinin altında (satıcılar baskın).");
      }
    }

    if (bbU != null && bbL != null) {
      if (price >= bbU * 0.995) {
        score -= 7;
        reasons.push("Fiyat üst sınıra dayanmış — buradan kısa süreli geri çekilme olabilir.");
      } else if (price <= bbL * 1.01) {
        score += 5;
        reasons.push("Fiyat alt sınıra (destek bölgesine) çok yakın.");
      }
    }

    score = Math.max(0, Math.min(100, Math.round(score)));
    let verdict = "BEKLE";
    let vCls = "wait";
    let fillCol = "#f0b90b";
    let plainMsg = "Göstergeler kararsız: kimi yukarı kimi aşağı diyor. Net yön oluşmadan acele etmeyip beklemek daha güvenli.";
    if (score >= 66) {
      verdict = "ALINIR";
      vCls = "buy";
      fillCol = "#0ecb81";
      plainMsg = "Çoğu gösterge yukarı yönü destekliyor ve fiyat aşırı şişmemiş. Stop koyarak değerlendirmeye uygun görünüyor.";
    } else if (score < 42) {
      verdict = "ALINMAZ";
      vCls = "sell";
      fillCol = "#f6465d";
      plainMsg = "Düşüş baskısı ağır basıyor veya tepeden alma riski yüksek. Şimdilik uzak durup dönüş sinyali beklemek daha güvenli.";
    }

    // AI Destek / Stop / Hedef çizgi hesapları
    const support = Math.min(price * 0.99, Math.max(minLow, price - 1.3 * atr));
    const stop = Math.max(0, Math.min(support * 0.985, price - 1.7 * atr));
    const rawTarget = Math.max(maxHigh, price + 2.4 * atr);
    const target = rawTarget > price * 1.01 ? rawTarget : price * 1.06;
    const risk = Math.max(1e-9, price - stop);
    const reward = Math.max(0, target - price);
    const rr = reward / risk;

    // Trend çizgisi: yükseliş eğiliminde en düşük → son fiyat, düşüşte en yüksek → son fiyat
    const isBullTrend = stDir === 1 || (ema20 != null && price >= ema20);
    st.aiPlan = {
      symbol: st.symbol,
      support,
      stop,
      target,
      verdict,
      score,
      trendStartIdx: isBullTrend ? minIdx : maxIdx,
      trendStartPrice: isBullTrend ? minLow : maxHigh,
      trendEndIdx: i,
      trendEndPrice: price,
    };

    const box = document.getElementById("aiVerdictBox");
    const badge = document.getElementById("aiVerdictBadge");
    const scEl = document.getElementById("aiVerdictScore");
    const fill = document.getElementById("aiScoreFill");
    const lvls = document.getElementById("aiVerdictLevels");
    const rList = document.getElementById("aiVerdictReasons");
    const plainEl = document.getElementById("aiVerdictPlain");
    if (box && badge && scEl && fill && lvls && rList) {
      box.classList.remove("hidden");
      badge.className = `ai-v-badge ${vCls}`;
      badge.textContent = verdict;
      scEl.textContent = `${score} / 100`;
      if (plainEl) plainEl.textContent = plainMsg;
      fill.style.width = `${score}%`;
      fill.style.background = fillCol;
      const upPct = ((target - price) / price * 100).toFixed(1);
      const dnPct = ((stop - price) / price * 100).toFixed(1);

      // TradingView tarzı 3'lü Teknik Özet Kadranları (Osilatörler · AI Genel · Ortalamalar)
      const gRow = document.getElementById("aiGaugeRow");
      if (gRow) {
        let osc = 50, oscVotes = [];
        if (rsi != null) {
          if (rsi >= 45 && rsi <= 66) { osc += 18; oscVotes.push("RSI ✓"); }
          else if (rsi > 72) { osc -= 24; oscVotes.push("RSI şişkin"); }
          else if (rsi < 32) { osc += 14; oscVotes.push("RSI ucuz"); }
          else if (rsi < 45) { osc -= 12; oscVotes.push("RSI zayıf"); }
        }
        if (macdH != null) {
          if (macdH > 0 && (macdPrev == null || macdH >= macdPrev)) { osc += 20; oscVotes.push("MACD ↑"); }
          else if (macdH < 0 && (macdPrev == null || macdH <= macdPrev)) { osc -= 20; oscVotes.push("MACD ↓"); }
          else { osc += macdH >= 0 ? 4 : -4; oscVotes.push("MACD yatay"); }
        }
        if (bbU != null && bbL != null) {
          if (price >= bbU * 0.995) osc -= 14;
          else if (price <= bbL * 1.01) osc += 12;
        }
        let ma = 50, maVotes = [];
        if (stDir === 1) { ma += 24; maVotes.push("ST AL"); }
        else if (stDir === -1) { ma -= 24; maVotes.push("ST SAT"); }
        if (ema20 != null) {
          if (price > ema20) { ma += 18; maVotes.push("EMA20↑"); }
          else { ma -= 18; maVotes.push("EMA20↓"); }
        }
        if (vwap != null) {
          if (price >= vwap) { ma += 10; maVotes.push("VWAP↑"); }
          else { ma -= 10; maVotes.push("VWAP↓"); }
        }
        gRow.innerHTML =
          _gaugeSvg("Osilatörler", osc, oscVotes.slice(0, 2).join(" · ") || "RSI / MACD") +
          _gaugeSvg("AI Genel Özet", score, `${score} / 100 · 6 gösterge`) +
          _gaugeSvg("Ortalamalar & Trend", ma, maVotes.slice(0, 2).join(" · ") || "EMA / ST");
      }

      const paperBtn = document.getElementById("aiSendToPaperBtn");
      if (paperBtn) {
        paperBtn.classList.toggle("hidden", !(st.asset && st.asset.symbol));
      }

      lvls.innerHTML = [
        ["AI Destek", fmtAxis(support, curr), "#34e09b"],
        ["AI Hedef", `${fmtAxis(target, curr)} (+%${upPct})`, "#0ecb81"],
        ["AI Stop", `${fmtAxis(stop, curr)} (%${dnPct})`, "#f6465d"],
        ["Risk / Ödül", `1 : ${rr.toFixed(2)}`, rr >= 1.5 ? "#0ecb81" : "#fcd535"],
      ].map(([l, v, col]) => `<div class="ai-lvl"><span>${l}</span><strong style="color:${col}">${v}</strong></div>`).join("");
      rList.innerHTML = reasons.map((t) => `<li>${t}</li>`).join("");
      box.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    draw();
  }

  window.ChartStudio = {
    async init(allAssets) {
      st.allAssets = allAssets || st.allAssets;
      if (!st.initialized) { st.initialized = true; bindEvents(); }
      populateSymbols();
      await loadChart(st.symbol, st.range);
    },
    async openSymbol(symbol, allAssets, opts = {}) {
      if (allAssets && allAssets.length) st.allAssets = allAssets;
      if (!st.initialized) { st.initialized = true; bindEvents(); }
      st.category = "all"; els().catSel.value = "all"; st.symbol = symbol;
      populateSymbols();
      await loadChart(symbol, st.range);
      if (opts && opts.autoAi) runAiChartAnalysis();
    },
  };
})();
