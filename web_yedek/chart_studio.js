/* Gelişmiş Grafik Stüdyosu: Mum/Çizgi + Hacim + SMA/Bollinger + D/D + RSI/MACD alt panel + Trend/Yatay/Bölge/Fibonacci + PNG İndir */
(() => {
  const DRAW_STORAGE_KEY = "piyasa_takip_drawings_v2";
  const FIB_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];

  const st = {
    initialized: false,
    allAssets: [],
    category: "all",
    symbol: "BTC",
    range: "3mo",
    chartType: "candle",
    subPanel: "rsi",
    tool: "cursor",
    candles: [],
    analysis: null,
    asset: null,
    hoverX: -1,
    hoverY: -1,
    pendingPoint: null,
    drawingsBySym: loadAllDrawings(),
    bounds: null,
  };

  function loadAllDrawings() {
    try {
      const raw = localStorage.getItem(DRAW_STORAGE_KEY) || localStorage.getItem("piyasa_takip_drawings_v1");
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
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
    if (n > 0 && n < 0.001) maxF = 8;
    else if (n > 0 && n < 0.1) maxF = 5;
    else if (n > 0 && n < 10) maxF = 4;
    const s = n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: maxF });
    if (curr === "TRY") return `${s} ₺`;
    if (curr === "USD") return `$${s}`;
    return s;
  }

  function els() {
    return {
      catSel: document.getElementById("studioCategorySelect"),
      symSel: document.getElementById("studioSymbolSelect"),
      rangeBar: document.getElementById("studioRangeBar"),
      typeBar: document.getElementById("studioTypeBar"),
      subPanel: document.getElementById("studioSubPanel"),
      drawBar: document.getElementById("drawToolBar"),
      drawHint: document.getElementById("studioDrawHint"),
      undoBtn: document.getElementById("studioUndoBtn"),
      clearBtn: document.getElementById("studioClearBtn"),
      pngBtn: document.getElementById("studioPngBtn"),
      ovSma20: document.getElementById("ovSma20"),
      ovSma50: document.getElementById("ovSma50"),
      ovBB: document.getElementById("ovBB"),
      ovVol: document.getElementById("ovVol"),
      ovLevels: document.getElementById("ovLevels"),
      title: document.getElementById("studioAssetTitle"),
      ohlcInfo: document.getElementById("studioOhlcInfo"),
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
  }

  function calcSMA(values, p) {
    const out = new Array(values.length).fill(null);
    let sum = 0;
    for (let i = 0; i < values.length; i++) {
      sum += values[i];
      if (i >= p) sum -= values[i - p];
      if (i >= p - 1) out[i] = sum / p;
    }
    return out;
  }

  function calcEMA(values, p) {
    const out = new Array(values.length).fill(null);
    if (values.length < p) return out;
    const k = 2 / (p + 1);
    let e = values.slice(0, p).reduce((a, b) => a + b, 0) / p;
    out[p - 1] = e;
    for (let i = p; i < values.length; i++) {
      e = values[i] * k + e * (1 - k);
      out[i] = e;
    }
    return out;
  }

  function calcRSI(values, p = 14) {
    const out = new Array(values.length).fill(null);
    if (values.length <= p) return out;
    let avgG = 0, avgL = 0;
    for (let i = 1; i <= p; i++) {
      const d = values[i] - values[i - 1];
      if (d >= 0) avgG += d; else avgL += -d;
    }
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
    const e12 = calcEMA(values, 12);
    const e26 = calcEMA(values, 26);
    const line = values.map((_, i) => (e12[i] !== null && e26[i] !== null ? e12[i] - e26[i] : null));
    const valid = [];
    const validIdx = [];
    line.forEach((v, i) => { if (v !== null) { valid.push(v); validIdx.push(i); } });
    const sigShort = calcEMA(valid, 9);
    const signal = new Array(values.length).fill(null);
    validIdx.forEach((origI, k) => { signal[origI] = sigShort[k]; });
    const hist = values.map((_, i) => (line[i] !== null && signal[i] !== null ? line[i] - signal[i] : null));
    return { line, signal, hist };
  }

  function calcBB(values, p = 20, k = 2) {
    const lo = new Array(values.length).fill(null);
    const up = new Array(values.length).fill(null);
    for (let i = p - 1; i < values.length; i++) {
      const sl = values.slice(i - p + 1, i + 1);
      const mean = sl.reduce((a, b) => a + b, 0) / p;
      const sd = Math.sqrt(sl.reduce((a, b) => a + (b - mean) ** 2, 0) / p);
      lo[i] = mean - k * sd;
      up[i] = mean + k * sd;
    }
    return { lo, up };
  }

  async function loadChart(symbol, range) {
    if (symbol) st.symbol = symbol;
    if (range) st.range = range;
    st.pendingPoint = null;
    const e = els();
    e.title.textContent = st.symbol;
    e.ohlcInfo.textContent = "Yükleniyor…";
    try {
      const res = await fetch(`/api/chart/${encodeURIComponent(st.symbol)}?range=${encodeURIComponent(st.range)}`);
      if (!res.ok) throw new Error("Grafik alınamadı");
      const data = await res.json();
      st.asset = data.asset;
      st.candles = data.candles || [];
      st.analysis = data.analysis || null;
      e.title.textContent = `${data.asset.symbol} · ${data.asset.name}`;
      updateSidebar();
      draw();
      if (st.candles.length) showCandleInfo(st.candles.length - 1);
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
    const col = score >= 68 ? "#10b981" : score >= 55 ? "#3b82f6" : score <= 38 ? "#f59e0b" : "#64748b";
    e.sideScore.textContent = `${score.toFixed(0)}/100`;
    e.sideSignal.textContent = a.signal || "—";
    e.sideSignal.className = `signal-badge ${a.signal_key || "neutral"}`;
    e.sideScoreFill.style.width = `${score}%`;
    e.sideScoreFill.style.background = col;
    e.sideSupport.textContent = `${fmt(a.support_low, curr)} – ${fmt(a.support_high, curr)}`;
    e.sideResistance.textContent = `${fmt(a.resistance_low, curr)} – ${fmt(a.resistance_high, curr)}`;
    e.sideStop.textContent = fmt(a.stop_ref, curr);
    const metrics = [
      ["RSI (14)", a.rsi14 != null ? Number(a.rsi14).toFixed(1) : "—"],
      ["R / Ö", a.rr_ratio != null ? `${Number(a.rr_ratio).toFixed(2)}x` : "—"],
      ["SMA 20", fmt(a.sma20, curr)],
      ["SMA 50", fmt(a.sma50, curr)],
      ["BB Alt", fmt(a.bb_lower, curr)],
      ["BB Üst", fmt(a.bb_upper, curr)],
    ];
    e.sideMetrics.innerHTML = metrics.map(([k, v]) => `<div class="side-m-item"><span>${k}</span><strong>${v}</strong></div>`).join("");
    e.sideSummary.textContent = a.summary_tr || "—";
  }

  function showCandleInfo(idx) {
    const e = els();
    const c = st.candles[idx];
    if (!c) return;
    const curr = (st.asset && st.asset.currency) || "TRY";
    const col = c.close >= c.open ? "#10b981" : "#ef4444";
    e.ohlcInfo.innerHTML =
      `<span style="color:var(--text-dim)">${c.date}</span> · ` +
      `A <b>${fmt(c.open, curr)}</b> · Y <b style="color:#6ee7b7">${fmt(c.high, curr)}</b> · ` +
      `D <b style="color:#fca5a5">${fmt(c.low, curr)}</b> · K <b style="color:${col}">${fmt(c.close, curr)}</b>`;
  }

  function drawLineSeries(ctx, arr, xAt, yAt, color, width) {
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.beginPath();
    let started = false;
    for (let i = 0; i < arr.length; i++) {
      if (arr[i] === null || arr[i] === undefined) continue;
      const x = xAt(i), y = yAt(arr[i]);
      if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  function draw() {
    const e = els();
    const rect = e.wrap.getBoundingClientRect();
    const w = Math.max(320, Math.floor(rect.width - 12));
    const h = Math.max(320, Math.floor(rect.height - 10));
    const dpr = window.devicePixelRatio || 1;

    e.canvas.width = Math.floor(w * dpr);
    e.canvas.height = Math.floor(h * dpr);
    e.canvas.style.width = `${w}px`;
    e.canvas.style.height = `${h}px`;

    const ctx = e.canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#0f141d";
    ctx.fillRect(0, 0, w, h);

    const candles = st.candles;
    if (!candles.length) return;

    const showSub = st.subPanel !== "none";
    const subH = showSub ? 112 : 0;
    const subGap = showSub ? 18 : 0;
    const pad = { l: 12, r: 84, t: 16, b: 26 + subH + subGap };
    const cw = w - pad.l - pad.r;
    const ch = h - pad.t - pad.b;

    const closes = candles.map((c) => c.close);
    const sma20 = e.ovSma20.checked ? calcSMA(closes, 20) : null;
    const sma50 = e.ovSma50.checked ? calcSMA(closes, 50) : null;
    const bb = e.ovBB.checked ? calcBB(closes, 20, 2) : null;

    let minP = Infinity, maxP = -Infinity;
    for (const c of candles) { if (c.low < minP) minP = c.low; if (c.high > maxP) maxP = c.high; }
    if (bb) {
      bb.lo.forEach((v) => { if (v !== null && v < minP) minP = v; });
      bb.up.forEach((v) => { if (v !== null && v > maxP) maxP = v; });
    }
    if (e.ovLevels.checked && st.analysis) {
      const a = st.analysis;
      [a.support_low, a.resistance_high, a.stop_ref].forEach((v) => {
        if (v != null && v > 0) {
          if (v > minP * 0.72 && v < minP) minP = v;
          if (v < maxP * 1.28 && v > maxP) maxP = v;
        }
      });
    }
    const margin = (maxP - minP || maxP * 0.02 || 1) * 0.08;
    minP -= margin; maxP += margin;
    const span = maxP - minP || 1;
    const n = candles.length;
    const xAt = (i) => pad.l + (n === 1 ? cw / 2 : (i / (n - 1)) * cw);
    const yAt = (p) => pad.t + ((maxP - p) / span) * ch;
    const idxAtX = (x) => Math.max(0, Math.min(n - 1, Math.round(((x - pad.l) / cw) * (n - 1))));
    const priceAtY = (y) => maxP - ((y - pad.t) / ch) * span;

    st.bounds = { pad, cw, ch, w, h, xAt, yAt, idxAtX, priceAtY };
    const curr = (st.asset && st.asset.currency) || "TRY";

    // Main grid
    ctx.strokeStyle = "rgba(255,255,255,0.045)";
    ctx.lineWidth = 1;
    ctx.font = "10.5px Inter, Segoe UI, sans-serif";
    ctx.fillStyle = "#5c6a80";
    ctx.textAlign = "left";
    for (let i = 0; i <= 5; i++) {
      const p = minP + (span * i) / 5;
      const y = yAt(p);
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillText(fmt(p, curr).replace(" ₺", "").replace("$", ""), w - pad.r + 7, y + 3.5);
    }

    // Volume bars (bottom 18% of main panel)
    if (e.ovVol.checked) {
      const maxVol = Math.max(...candles.map((c) => c.volume || 0));
      if (maxVol > 0) {
        const bw = Math.max(2, Math.min(10, (cw / Math.max(10, n)) * 0.56));
        const vMaxH = ch * 0.2;
        for (let i = 0; i < n; i++) {
          const v = candles[i].volume || 0;
          if (!v) continue;
          const bh = (v / maxVol) * vMaxH;
          ctx.fillStyle = candles[i].close >= candles[i].open ? "rgba(16,185,129,0.22)" : "rgba(239,68,68,0.22)";
          ctx.fillRect(xAt(i) - bw / 2, pad.t + ch - bh, bw, bh);
        }
      }
    }

    // Support / Resistance bands
    if (e.ovLevels.checked && st.analysis) {
      const a = st.analysis;
      if (a.support_low != null && a.support_high != null) {
        const y1 = yAt(a.support_high), y2 = yAt(a.support_low);
        ctx.fillStyle = "rgba(16,185,129,0.08)";
        ctx.fillRect(pad.l, Math.min(y1, y2), cw, Math.max(3, Math.abs(y2 - y1)));
        ctx.strokeStyle = "rgba(16,185,129,0.5)";
        ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(pad.l, yAt(a.support_high)); ctx.lineTo(w - pad.r, yAt(a.support_high)); ctx.stroke();
        ctx.setLineDash([]);
      }
      if (a.resistance_low != null && a.resistance_high != null) {
        const y1 = yAt(a.resistance_high), y2 = yAt(a.resistance_low);
        ctx.fillStyle = "rgba(245,158,11,0.08)";
        ctx.fillRect(pad.l, Math.min(y1, y2), cw, Math.max(3, Math.abs(y2 - y1)));
        ctx.strokeStyle = "rgba(245,158,11,0.5)";
        ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(pad.l, yAt(a.resistance_low)); ctx.lineTo(w - pad.r, yAt(a.resistance_low)); ctx.stroke();
        ctx.setLineDash([]);
      }
      if (a.stop_ref != null && a.stop_ref >= minP && a.stop_ref <= maxP) {
        ctx.strokeStyle = "rgba(239,68,68,0.5)";
        ctx.setLineDash([2, 4]);
        ctx.beginPath(); ctx.moveTo(pad.l, yAt(a.stop_ref)); ctx.lineTo(w - pad.r, yAt(a.stop_ref)); ctx.stroke();
        ctx.setLineDash([]);
      }
    }

    if (bb) {
      drawLineSeries(ctx, bb.up, xAt, yAt, "rgba(148,163,184,0.42)", 1);
      drawLineSeries(ctx, bb.lo, xAt, yAt, "rgba(148,163,184,0.42)", 1);
    }

    if (st.chartType === "candle") {
      const bw = Math.max(2, Math.min(11, (cw / Math.max(10, n)) * 0.62));
      for (let i = 0; i < n; i++) {
        const c = candles[i], x = xAt(i), up = c.close >= c.open;
        const col = up ? "#10b981" : "#ef4444";
        ctx.strokeStyle = col; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(x, yAt(c.high)); ctx.lineTo(x, yAt(c.low)); ctx.stroke();
        const top = yAt(Math.max(c.open, c.close)), bot = yAt(Math.min(c.open, c.close));
        ctx.fillStyle = col;
        ctx.fillRect(x - bw / 2, top, bw, Math.max(1.5, bot - top));
      }
    } else {
      drawLineSeries(ctx, closes, xAt, yAt, closes[n - 1] >= closes[0] ? "#10b981" : "#ef4444", 2);
    }

    if (sma20) drawLineSeries(ctx, sma20, xAt, yAt, "#3b82f6", 1.4);
    if (sma50) drawLineSeries(ctx, sma50, xAt, yAt, "#a855f7", 1.4);

    // User drawings
    const dateIdx = new Map(candles.map((c, i) => [c.date, i]));
    const resolveX = (pt) => pt.date && dateIdx.has(pt.date) ? xAt(dateIdx.get(pt.date)) : xAt(Math.max(0, Math.min(n - 1, Math.round(pt.frac * (n - 1)))));
    for (const sh of getDrawings(st.symbol)) drawShape(ctx, sh, resolveX, yAt, pad, w, curr, false);
    if (st.pendingPoint && st.hoverX >= pad.l && st.hoverX <= w - pad.r) {
      drawShape(ctx, { type: st.tool, p1: st.pendingPoint, p2: { date: candles[idxAtX(st.hoverX)]?.date, frac: (st.hoverX - pad.l) / cw, price: priceAtY(st.hoverY) } }, resolveX, yAt, pad, w, curr, true);
    }

    // Current price pill
    const ly = yAt(candles[n - 1].close);
    ctx.fillStyle = "#2563eb";
    ctx.fillRect(w - pad.r + 2, ly - 8.5, pad.r - 6, 17);
    ctx.fillStyle = "#fff";
    ctx.font = "bold 10px Inter, Segoe UI, sans-serif";
    ctx.fillText(fmt(candles[n - 1].close, curr).replace(" ₺", "").replace("$", ""), w - pad.r + 6, ly + 3.2);

    // Sub-panel (RSI or MACD)
    if (showSub) {
      const subTop = pad.t + ch + subGap;
      ctx.strokeStyle = "rgba(255,255,255,0.08)";
      ctx.beginPath(); ctx.moveTo(pad.l, subTop); ctx.lineTo(w - pad.r, subTop); ctx.stroke();

      if (st.subPanel === "rsi") {
        const rsiArr = calcRSI(closes, 14);
        const ry = (v) => subTop + ((100 - v) / 100) * subH;
        ctx.fillStyle = "rgba(59,130,246,0.05)";
        ctx.fillRect(pad.l, ry(70), cw, ry(30) - ry(70));
        ctx.strokeStyle = "rgba(255,255,255,0.1)";
        ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(pad.l, ry(70)); ctx.lineTo(w - pad.r, ry(70)); ctx.moveTo(pad.l, ry(30)); ctx.lineTo(w - pad.r, ry(30)); ctx.stroke();
        ctx.setLineDash([]);
        drawLineSeries(ctx, rsiArr, xAt, ry, "#60a5fa", 1.5);
        ctx.fillStyle = "#5c6a80"; ctx.font = "10px Inter, Segoe UI, sans-serif"; ctx.textAlign = "left";
        ctx.fillText("RSI(14)", pad.l + 4, subTop + 12);
        ctx.fillText("70", w - pad.r + 7, ry(70) + 3);
        ctx.fillText("30", w - pad.r + 7, ry(30) + 3);
        const lastR = [...rsiArr].reverse().find((v) => v !== null);
        if (lastR != null) { ctx.fillStyle = "#93c5fd"; ctx.fillText(lastR.toFixed(1), w - pad.r + 7, ry(lastR) + 3); }
      } else if (st.subPanel === "macd") {
        const { line, signal, hist } = calcMACD(closes);
        const allV = [...line, ...signal, ...hist].filter((v) => v !== null);
        const absMax = Math.max(...allV.map(Math.abs), 1e-6);
        const my = (v) => subTop + subH / 2 - (v / (absMax * 1.15)) * (subH / 2 - 4);
        const bw = Math.max(2, Math.min(8, (cw / Math.max(10, n)) * 0.5));
        ctx.strokeStyle = "rgba(255,255,255,0.08)";
        ctx.beginPath(); ctx.moveTo(pad.l, my(0)); ctx.lineTo(w - pad.r, my(0)); ctx.stroke();
        for (let i = 0; i < n; i++) {
          if (hist[i] === null) continue;
          const y0 = my(0), yv = my(hist[i]);
          ctx.fillStyle = hist[i] >= 0 ? "rgba(16,185,129,0.55)" : "rgba(239,68,68,0.55)";
          ctx.fillRect(xAt(i) - bw / 2, Math.min(y0, yv), bw, Math.max(1, Math.abs(yv - y0)));
        }
        drawLineSeries(ctx, line, xAt, my, "#60a5fa", 1.3);
        drawLineSeries(ctx, signal, xAt, my, "#f59e0b", 1.3);
        ctx.fillStyle = "#5c6a80"; ctx.font = "10px Inter, Segoe UI, sans-serif"; ctx.textAlign = "left";
        ctx.fillText("MACD (12,26,9)", pad.l + 4, subTop + 12);
      }
    }

    // Dates along bottom
    ctx.fillStyle = "#5c6a80"; ctx.font = "10.5px Inter, Segoe UI, sans-serif"; ctx.textAlign = "center";
    const lc = Math.min(6, n);
    for (let i = 0; i < lc; i++) {
      const idx = Math.floor((i / Math.max(1, lc - 1)) * (n - 1));
      ctx.fillText(candles[idx].date.slice(5), xAt(idx), h - 8);
    }

    // Crosshair
    if (st.hoverX >= pad.l && st.hoverX <= w - pad.r && st.hoverY >= pad.t && st.hoverY <= h - 22) {
      ctx.strokeStyle = "rgba(148,163,184,0.3)";
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(st.hoverX, pad.t); ctx.lineTo(st.hoverX, h - 22);
      if (st.hoverY <= pad.t + ch) { ctx.moveTo(pad.l, st.hoverY); ctx.lineTo(w - pad.r, st.hoverY); }
      ctx.stroke();
      ctx.setLineDash([]);
      if (st.hoverY <= pad.t + ch) {
        const hp = priceAtY(st.hoverY);
        ctx.fillStyle = "#1e293b";
        ctx.fillRect(w - pad.r + 2, st.hoverY - 8.5, pad.r - 6, 17);
        ctx.fillStyle = "#e2e8f0"; ctx.font = "10px Inter, Segoe UI, sans-serif"; ctx.textAlign = "left";
        ctx.fillText(fmt(hp, curr).replace(" ₺", "").replace("$", ""), w - pad.r + 6, st.hoverY + 3.2);
      }
    }
  }

  function drawShape(ctx, sh, resolveX, yAt, pad, w, curr, isPreview) {
    ctx.save();
    if (isPreview) ctx.globalAlpha = 0.72;
    if (sh.type === "hline") {
      const y = yAt(sh.price);
      ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillStyle = "#0ea5e9"; ctx.fillRect(w - pad.r + 2, y - 8, pad.r - 6, 16);
      ctx.fillStyle = "#fff"; ctx.font = "bold 9.5px Inter, sans-serif"; ctx.textAlign = "left";
      ctx.fillText(fmt(sh.price, curr).replace(" ₺", "").replace("$", ""), w - pad.r + 6, y + 3);
    } else if (sh.type === "trend" && sh.p1 && sh.p2) {
      const x1 = resolveX(sh.p1), y1 = yAt(sh.p1.price), x2 = resolveX(sh.p2), y2 = yAt(sh.p2.price);
      ctx.strokeStyle = "#facc15"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      [[x1, y1], [x2, y2]].forEach(([px, py]) => { ctx.fillStyle = "#facc15"; ctx.beginPath(); ctx.arc(px, py, 3.2, 0, Math.PI * 2); ctx.fill(); });
    } else if (sh.type === "rect" && sh.p1 && sh.p2) {
      const x1 = resolveX(sh.p1), y1 = yAt(sh.p1.price), x2 = resolveX(sh.p2), y2 = yAt(sh.p2.price);
      ctx.fillStyle = "rgba(59,130,246,0.14)"; ctx.strokeStyle = "rgba(96,165,250,0.8)"; ctx.lineWidth = 1.3;
      ctx.fillRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
      ctx.strokeRect(Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1));
    } else if (sh.type === "fib" && sh.p1 && sh.p2) {
      const x1 = Math.min(resolveX(sh.p1), resolveX(sh.p2));
      const x2 = Math.max(resolveX(sh.p1), resolveX(sh.p2), x1 + 60);
      const pHigh = sh.p1.price, pLow = sh.p2.price;
      const diff = pHigh - pLow;
      const colors = ["#94a3b8", "#f472b6", "#fbbf24", "#38bdf8", "#34d399", "#a78bfa", "#94a3b8"];
      FIB_LEVELS.forEach((lvl, i) => {
        const price = pHigh - diff * lvl;
        const y = yAt(price);
        ctx.strokeStyle = colors[i % colors.length];
        ctx.lineWidth = lvl === 0.618 || lvl === 0.5 ? 1.5 : 1;
        ctx.setLineDash([4, 3]);
        ctx.beginPath(); ctx.moveTo(x1, y); ctx.lineTo(Math.min(x2, w - pad.r), y); ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = colors[i % colors.length];
        ctx.font = "bold 9.5px Inter, sans-serif";
        ctx.textAlign = "left";
        ctx.fillText(`%${(lvl * 100).toFixed(1)} (${fmt(price, curr).replace(" ₺", "").replace("$", "")})`, x1 + 4, y - 3);
      });
    }
    ctx.restore();
  }

  function updateToolHint() {
    const hints = {
      cursor: "Gezinerek mum detaylarını gör",
      trend: st.pendingPoint ? "Bitiş noktasına tıkla" : "Trend başlangıcına tıkla",
      hline: "Fiyat seviyesine tıkla",
      rect: st.pendingPoint ? "Karşı köşeye tıkla" : "İlk köşeye tıkla",
      fib: st.pendingPoint ? "Dip / 2. noktaya tıkla" : "Tepe / 1. noktaya tıkla",
    };
    els().drawHint.textContent = hints[st.tool] || "";
  }

  function bindEvents() {
    const e = els();
    e.catSel.addEventListener("change", () => { st.category = e.catSel.value; populateSymbols(); loadChart(st.symbol, st.range); });
    e.symSel.addEventListener("change", () => { if (e.symSel.value) loadChart(e.symSel.value, st.range); });
    e.subPanel.addEventListener("change", () => { st.subPanel = e.subPanel.value; draw(); });
    e.rangeBar.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      e.rangeBar.querySelectorAll("button").forEach((x) => x.classList.remove("active")); b.classList.add("active");
      loadChart(st.symbol, b.dataset.range);
    }));
    e.typeBar.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      e.typeBar.querySelectorAll("button").forEach((x) => x.classList.remove("active")); b.classList.add("active");
      st.chartType = b.dataset.ctype; draw();
    }));
    [e.ovSma20, e.ovSma50, e.ovBB, e.ovVol, e.ovLevels].forEach((cb) => cb.addEventListener("change", draw));
    e.drawBar.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      e.drawBar.querySelectorAll("button").forEach((x) => x.classList.remove("active")); b.classList.add("active");
      st.tool = b.dataset.tool; st.pendingPoint = null; updateToolHint(); draw();
    }));
    e.undoBtn.addEventListener("click", () => { const arr = getDrawings(st.symbol); if (arr.length) { arr.pop(); saveAllDrawings(); draw(); } });
    e.clearBtn.addEventListener("click", () => { st.drawingsBySym[st.symbol] = []; st.pendingPoint = null; saveAllDrawings(); draw(); });
    e.pngBtn.addEventListener("click", () => {
      const link = document.createElement("a");
      link.download = `${st.symbol}_${st.range}.png`;
      link.href = e.canvas.toDataURL("image/png");
      link.click();
    });
    e.canvas.addEventListener("mousemove", (evt) => {
      if (!st.bounds || !st.candles.length) return;
      const r = e.canvas.getBoundingClientRect();
      st.hoverX = evt.clientX - r.left; st.hoverY = evt.clientY - r.top;
      showCandleInfo(st.bounds.idxAtX(st.hoverX));
      draw();
    });
    e.canvas.addEventListener("mouseleave", () => { st.hoverX = -1; st.hoverY = -1; draw(); });
    e.canvas.addEventListener("click", (evt) => {
      if (!st.bounds || !st.candles.length || st.tool === "cursor") return;
      const r = e.canvas.getBoundingClientRect();
      const x = evt.clientX - r.left, y = evt.clientY - r.top;
      const { pad, cw, ch, idxAtX, priceAtY, w } = st.bounds;
      if (x < pad.l || x > w - pad.r || y < pad.t || y > pad.t + ch) return;
      const pt = { date: st.candles[idxAtX(x)].date, frac: (x - pad.l) / cw, price: priceAtY(y) };
      if (st.tool === "hline") {
        getDrawings(st.symbol).push({ type: "hline", price: pt.price });
        saveAllDrawings(); draw();
      } else if (["trend", "rect", "fib"].includes(st.tool)) {
        if (!st.pendingPoint) { st.pendingPoint = pt; updateToolHint(); draw(); }
        else { getDrawings(st.symbol).push({ type: st.tool, p1: st.pendingPoint, p2: pt }); st.pendingPoint = null; saveAllDrawings(); updateToolHint(); draw(); }
      }
    });
    window.addEventListener("resize", () => {
      const p = document.getElementById("view-studio");
      if (p && !p.classList.contains("hidden")) draw();
    });
  }

  window.ChartStudio = {
    async init(allAssets) {
      st.allAssets = allAssets || st.allAssets;
      if (!st.initialized) { st.initialized = true; bindEvents(); }
      populateSymbols();
      await loadChart(st.symbol, st.range);
    },
    async openSymbol(symbol, allAssets) {
      if (allAssets && allAssets.length) st.allAssets = allAssets;
      if (!st.initialized) { st.initialized = true; bindEvents(); }
      st.category = "all"; els().catSel.value = "all"; st.symbol = symbol;
      populateSymbols();
      await loadChart(symbol, st.range);
    },
  };
})();
