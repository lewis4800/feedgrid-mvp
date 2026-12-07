/* FeedGrid — 인스타 피드 9컷 그리드 & 톤앤매너 시뮬레이터
 * 순수 JS + Canvas. 이미지는 브라우저를 벗어나지 않습니다.
 */
(() => {
  'use strict';

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;

  /* ─────────────────────────── 데이터 ─────────────────────────── */
  const DEMO = {
    vintage: { label: '빈티지 레드', dir: 'assets/demo/vintage/' },
    beige: { label: '미니멀 베이지', dir: 'assets/demo/beige/' },
    dark: { label: '딥다크 뷰티', dir: 'assets/demo/dark/' },
  };

  const RATIOS = { '1': { w: 1080, h: 1080 }, '0.8': { w: 1080, h: 1350 } };

  const PRESETS = {
    original: {
      label: '원본', contrast: 1, brightness: 1, sat: 1, temp: 0, lift: 0, fade: 0,
      fadeCol: [255, 255, 255], grain: 0, vignette: 0, frame: 0, frameCol: '#ffffff',
      sw: 'linear-gradient(135deg,#3a3733,#1b1a1e)',
    },
    vintage: {
      label: '빈티지 필름', contrast: 1.08, brightness: 1.03, sat: .84, temp: .30, lift: .10, fade: .22,
      fadeCol: [126, 62, 44], grain: 24, vignette: 26, frame: 0, frameCol: '#f6ecdd',
      sw: 'linear-gradient(135deg,#8a4a3a,#3a1a16 70%)',
    },
    cream: {
      label: '크림 베이지', contrast: .97, brightness: 1.05, sat: .78, temp: .30, lift: .12, fade: .15,
      fadeCol: [246, 226, 198], grain: 12, vignette: 10, frame: 3.2, frameCol: '#fbf4e6',
      sw: 'linear-gradient(135deg,#f2e3ca,#c9b295)',
    },
    editorial: {
      label: '딥 에디토리얼', contrast: 1.30, brightness: .86, sat: .66, temp: -.28, lift: .04, fade: .10,
      fadeCol: [22, 26, 36], grain: 30, vignette: 52, frame: 2.0, frameCol: '#f4efe4',
      sw: 'linear-gradient(135deg,#3b4250,#0c0d10 72%)',
    },
    cool: {
      label: '쿨 모던', contrast: 1.12, brightness: 1.05, sat: .96, temp: -.42, lift: .06, fade: .08,
      fadeCol: [206, 220, 240], grain: 8, vignette: 16, frame: 0, frameCol: '#f2f5f9',
      sw: 'linear-gradient(135deg,#cfd9e6,#8fa3bd)',
    },
  };
  const PRESET_KEYS = Object.keys(PRESETS);

  const TEXT_COLORS = {
    cream: '#f6ecdd',
    white: '#ffffff',
    ink: '#1b1a18',
  };

  const state = {
    images: new Array(9).fill(null),   // { img, url }
    ratio: '1',
    preset: 'vintage',
    strength: 100,
    frame: 0,
    grain: 24,
    vig: 26,
    overlays: new Array(9).fill(null), // { text, style, pos, color }
    autoBalance: true,
    adj: null,                          // 컷별 노출·색온도 보정값
    selected: -1,
    fmt: 'png',
    pack: 'vintage',
    username: '@your.feed',
    bio: '한 장보다 한 면.\n매일의 톤을 하나로 맞춥니다',
    loading: false,
  };

  const STORE_KEY = 'feedgrid.v1';

  /* ─────────────────────────── 톤 처리 ─────────────────────────── */
  const GRAIN_TILE = (() => {
    const n = 256;
    const arr = new Float32Array(n * n);
    let seed = 20261207;
    const rnd = () => {
      seed = (seed * 1664525 + 1013904223) % 4294967296;
      return seed / 4294967296;
    };
    for (let i = 0; i < arr.length; i++) arr[i] = (rnd() - .5) * 2;
    return { n, arr };
  })();

  const vigCache = new Map();
  function vignetteMap(w, h, amount) {
    const key = `${w}x${h}:${amount.toFixed(2)}`;
    if (vigCache.has(key)) return vigCache.get(key);
    const m = new Float32Array(w * h);
    const cx = (w - 1) / 2, cy = (h - 1) / 2;
    const rx = w * .78, ry = h * .78;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const dx = (x - cx) / rx, dy = (y - cy) / ry;
        const d = Math.sqrt(dx * dx + dy * dy);
        m[y * w + x] = 1 - amount * Math.pow(clamp(d, 0, 1.6), 2.0);
      }
    }
    if (vigCache.size > 24) vigCache.clear();
    vigCache.set(key, m);
    return m;
  }

  function resolveTone() {
    const p = PRESETS[state.preset];
    const s = state.strength / 100;
    return {
      contrast: lerp(1, p.contrast, s),
      brightness: lerp(1, p.brightness, s),
      sat: lerp(1, p.sat, s),
      temp: p.temp * s,
      lift: p.lift * s,
      fade: p.fade * s,
      fadeCol: p.fadeCol,
      grain: state.grain / 100,
      vig: state.vig / 100,
      frame: state.frame / 100,
      frameCol: p.frameCol,
    };
  }

  const baseStatCache = new Map();

  /* 원본 이미지의 평균 밝기·색온도 (자동 정렬용, 이미지당 1회) */
  function baseStats(i) {
    const entry = state.images[i];
    if (!entry) return null;
    const key = entry.url || entry.img.src;
    if (baseStatCache.has(key)) return baseStatCache.get(key);
    const s = 48;
    const off = offCanvas(s, s);
    const ctx = off.getContext('2d', { willReadFrequently: true });
    ctx.clearRect(0, 0, s, s);
    drawCover(ctx, entry.img, s, s);
    const d = ctx.getImageData(0, 0, s, s).data;
    let L = 0, W = 0;
    const n = s * s;
    for (let p = 0, i2 = 0; p < n; p++, i2 += 4) {
      L += (.299 * d[i2] + .587 * d[i2 + 1] + .114 * d[i2 + 2]);
      W += d[i2] - d[i2 + 2];
    }
    const out = { L: L / n / 255, warm: W / n / 255 };
    baseStatCache.set(key, out);
    return out;
  }

  function median(arr) {
    const a = arr.slice().sort((x, y) => x - y);
    const m = a.length >> 1;
    return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
  }

  /* 9컷의 노출·색온도를 서로 맞추는 보정값 계산 */
  function computeAdj() {
    if (!state.autoBalance) return null;
    const arr = [];
    for (let i = 0; i < 9; i++) {
      const st = baseStats(i);
      if (st) arr.push({ i, ...st });
    }
    if (arr.length < 3) return null;
    const medL = median(arr.map(a => a.L));
    const medW = median(arr.map(a => a.warm));
    const out = {};
    arr.forEach(a => {
      const gain = clamp(medL / Math.max(.09, a.L), .82, 1.24);
      const dT = clamp((medW - a.warm) * 2.6, -.55, .55);
      out[a.i] = { gain, dT };
    });
    return out;
  }

  function refreshAdj() {
    baseStatCache.clear();
    state.adj = computeAdj();
  }

  /* 셀 하나에 실제로 적용할 톤 값 */
  function toneFor(i, lut) {
    const t = resolveTone();
    const adj = state.adj && state.adj[i];
    let out = t;
    if (adj) {
      out = Object.assign({}, t, {
        brightness: t.brightness * adj.gain,
        temp: t.temp + adj.dT,
      });
    }
    if (lut) out.lut = buildLUT(out);
    return out;
  }

  function buildLUT(t) {
    const rL = new Uint8ClampedArray(256);
    const gL = new Uint8ClampedArray(256);
    const bL = new Uint8ClampedArray(256);
    for (let i = 0; i < 256; i++) {
      let x = i / 255;
      // 색온도 (양수 = 따뜻하게)
      let r = x * (1 + t.temp * .12);
      let g = x * (1 + t.temp * .015);
      let b = x * (1 - t.temp * .12);
      // 대비
      r = (r - .5) * t.contrast + .5;
      g = (g - .5) * t.contrast + .5;
      b = (b - .5) * t.contrast + .5;
      // 밝기
      r *= t.brightness; g *= t.brightness; b *= t.brightness;
      // 섀도 리프트(암부를 살짝 들어올림)
      r = r * (1 - t.lift * .28) + t.lift * .30;
      g = g * (1 - t.lift * .28) + t.lift * .29;
      b = b * (1 - t.lift * .28) + t.lift * .26;
      rL[i] = clamp(r, 0, 1) * 255;
      gL[i] = clamp(g, 0, 1) * 255;
      bL[i] = clamp(b, 0, 1) * 255;
    }
    return { rL, gL, bL };
  }

  function toneImageData(data, w, h, t, lutCache) {
    const { rL, gL, bL } = lutCache;
    const sat = t.sat;
    const fade = t.fade;
    const [fr, fg, fb] = t.fadeCol;
    const grain = t.grain;
    const grainAmp = grain * 34;
    const gn = GRAIN_TILE.n, gArr = GRAIN_TILE.arr;
    const vig = t.vig > .001 ? vignetteMap(w, h, t.vig) : null;

    for (let y = 0; y < h; y++) {
      const rowOff = y * w;
      const gy = (y & (gn - 1)) * gn;
      for (let x = 0; x < w; x++) {
        const i = (rowOff + x) << 2;
        let r = rL[data[i]], g = gL[data[i + 1]], b = bL[data[i + 2]];
        // 채도
        if (sat !== 1) {
          const l = .299 * r + .587 * g + .114 * b;
          r = l + (r - l) * sat;
          g = l + (g - l) * sat;
          b = l + (b - l) * sat;
        }
        // 페이드(암부에 색을 얹음)
        if (fade > .001) {
          const l = (.299 * r + .587 * g + .114 * b) / 255;
          const k = fade * (1 - l) * (1 - l);
          r += (fr - r) * k;
          g += (fg - g) * k;
          b += (fb - b) * k;
        }
        // 그레인
        if (grainAmp > .01) {
          const n = gArr[gy + (x & (gn - 1))] * grainAmp;
          r += n; g += n; b += n;
        }
        // 비네트
        if (vig) {
          const v = vig[rowOff + x];
          r *= v; g *= v; b *= v;
        }
        data[i] = r; data[i + 1] = g; data[i + 2] = b;
      }
    }
    return data;
  }

  const offCache = new Map();
  function offCanvas(w, h) {
    const key = w + 'x' + h;
    let c = offCache.get(key);
    if (!c) {
      c = document.createElement('canvas');
      c.width = w; c.height = h;
      if (offCache.size > 30) offCache.clear();
      offCache.set(key, c);
    }
    return c;
  }

  function drawCover(ctx, img, w, h, zoom = 1) {
    const ir = img.naturalWidth / img.naturalHeight;
    const tr = w / h;
    let sw, sh;
    if (ir > tr) { sh = img.naturalHeight / zoom; sw = sh * tr; }
    else { sw = img.naturalWidth / zoom; sh = sw / tr; }
    const sx = (img.naturalWidth - sw) / 2;
    const sy = (img.naturalHeight - sh) / 2;
    ctx.drawImage(img, sx, sy, sw, sh, 0, 0, w, h);
  }

  /* 한 칸을 최종 캔버스에 그린다. */
  function paintCell(ctx, index, W, H, opts = {}) {
    const entry = state.images[index];
    const t = toneFor(index);
    const useFrame = opts.frame !== false && t.frame > 0;
    const fr = useFrame ? Math.round(t.frame * W) : 0;
    const iw = Math.max(1, W - fr * 2);
    const ih = Math.max(1, H - fr * 2);

    ctx.clearRect(0, 0, W, H);
    if (useFrame) {
      ctx.fillStyle = t.frameCol;
      ctx.fillRect(0, 0, W, H);
    }
    if (!entry) return;

    const off = offCanvas(iw, ih);
    const octx = off.getContext('2d', { willReadFrequently: true });
    octx.clearRect(0, 0, iw, ih);
    drawCover(octx, entry.img, iw, ih, opts.zoom || 1);
    const imgData = octx.getImageData(0, 0, iw, ih);
    toneImageData(imgData.data, iw, ih, t, opts.lut || buildLUT(t));
    octx.putImageData(imgData, 0, 0);
    ctx.drawImage(off, fr, fr);

    if (opts.overlay !== false) drawOverlay(ctx, index, W, H, fr);
  }

  /* ─────────────────────────── 타이포 오버레이 ─────────────────────────── */
  function drawOverlay(ctx, index, W, H, fr) {
    const ov = state.overlays[index];
    if (!ov || !ov.text) return;
    const color = TEXT_COLORS[ov.color] || TEXT_COLORS.cream;
    const pad = fr + W * 0.075;
    let y;
    if (ov.pos === 'top') y = pad + W * .085;
    else if (ov.pos === 'bot') y = H - pad - W * .04;
    else y = H * .5;

    ctx.save();
    ctx.fillStyle = color;
    ctx.textBaseline = 'alphabetic';
    ctx.textAlign = 'center';
    ctx.shadowColor = ov.color === 'ink' ? 'rgba(255,255,255,.35)' : 'rgba(0,0,0,.45)';
    ctx.shadowBlur = W * .012;

    if (ov.style === 'serif') {
      const size = W * .088;
      ctx.font = `italic 600 ${size}px "Playfair Display", "Noto Serif KR", Georgia, serif`;
      ctx.fillText(ov.text, W / 2, y);
    } else if (ov.style === 'caps') {
      const size = W * .042;
      ctx.font = `600 ${size}px "Pretendard Variable", Pretendard, sans-serif`;
      const txt = ov.text.toUpperCase();
      const track = size * .38;
      const total = measureTracked(ctx, txt, track);
      let x = W / 2 - total / 2;
      for (const ch of txt) {
        ctx.fillText(ch, x + ctx.measureText(ch).width / 2, y);
        x += ctx.measureText(ch).width + track;
      }
    } else {
      const size = W * .031;
      ctx.font = `400 ${size}px "Pretendard Variable", Pretendard, sans-serif`;
      ctx.globalAlpha = .92;
      ctx.fillText(ov.text, W / 2, y);
    }
    ctx.restore();
  }

  function measureTracked(ctx, txt, track) {
    let w = 0;
    for (const ch of txt) w += ctx.measureText(ch).width + track;
    return w - track;
  }

  /* ─────────────────────────── 그리드 ─────────────────────────── */
  const gridEl = $('#grid');
  const cells = [];

  function buildGrid() {
    gridEl.innerHTML = '';
    for (let i = 0; i < 9; i++) {
      const cell = document.createElement('div');
      cell.className = 'cell is-empty';
      cell.dataset.i = String(i);
      cell.dataset.ratio = state.ratio;
      cell.tabIndex = 0;
      cell.draggable = true;
      cell.setAttribute('role', 'button');
      cell.setAttribute('aria-label', `${i + 1}번 칸`);
      const cv = document.createElement('canvas');
      cell.appendChild(cv);
      const num = document.createElement('span');
      num.className = 'num';
      num.textContent = String(i + 1);
      cell.appendChild(num);

      cell.addEventListener('click', () => onCellClick(i));
      cell.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onCellClick(i); }
      });
      cell.addEventListener('dragstart', (e) => {
        dragFrom = i;
        cell.classList.add('is-drag');
        try { e.dataTransfer.setData('text/plain', String(i)); e.dataTransfer.effectAllowed = 'move'; } catch (_) {}
      });
      cell.addEventListener('dragend', () => {
        cell.classList.remove('is-drag');
        $$('.cell.is-over').forEach(c => c.classList.remove('is-over'));
      });
      cell.addEventListener('dragover', (e) => { e.preventDefault(); cell.classList.add('is-over'); });
      cell.addEventListener('dragleave', () => cell.classList.remove('is-over'));
      cell.addEventListener('drop', (e) => {
        e.preventDefault();
        cell.classList.remove('is-over');
        const from = Number(e.dataTransfer.getData('text/plain'));
        if (!Number.isNaN(from) && from !== i) swapCells(from, i);
      });

      gridEl.appendChild(cell);
      cells.push({ el: cell, canvas: cv });
    }
  }

  let dragFrom = -1;

  function onCellClick(i) {
    if (state.selected === -1) {
      if (!state.images[i]) { pickFiles(); return; }
      state.selected = i;
      syncSelection();
      updateSelNote();
      return;
    }
    if (state.selected === i) {
      state.selected = -1;
      syncSelection();
      updateSelNote();
      return;
    }
    swapCells(state.selected, i);
    state.selected = -1;
    syncSelection();
    updateSelNote();
  }

  function swapCells(a, b) {
    const t = state.images[a];
    state.images[a] = state.images[b];
    state.images[b] = t;
    state.adj = computeAdj();
    const o = state.overlays[a];
    state.overlays[a] = state.overlays[b];
    state.overlays[b] = o;
    renderAll();
    scheduleScore();
    save();
    toast(`${a + 1}번 ↔ ${b + 1}번 순서를 바꿨습니다`);
  }

  function syncSelection() {
    cells.forEach((c, i) => c.el.classList.toggle('is-sel', state.selected === i));
  }

  function updateSelNote() {
    const el = $('#selNote');
    const sel = state.selected;
    el.textContent = sel === -1
      ? '그리드에서 칸을 눌러 선택하세요. (선택 없음)'
      : `${sel + 1}번 칸 선택됨 — 문구를 넣고 ‘선택 칸’을 누르세요.`;
  }

  /* ─────────────────────────── 렌더 ─────────────────────────── */
  let rafId = 0;
  function renderAll() {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = requestAnimationFrame(() => {
      rafId = 0;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      cells.forEach((c, i) => {
        const rect = c.el.getBoundingClientRect();
        if (!rect.width) return;
        const W = Math.max(1, Math.round(rect.width * dpr));
        const H = Math.max(1, Math.round(rect.height * dpr));
        if (c.canvas.width !== W || c.canvas.height !== H) {
          c.canvas.width = W; c.canvas.height = H;
        }
        const ctx = c.canvas.getContext('2d');
        paintCell(ctx, i, W, H, {});
        c.el.classList.toggle('is-empty', !state.images[i]);
      });
      updateAvatar();
      updateCounts();
    });
  }

  function updateAvatar() {
    const cv = $('#avatarCanvas');
    const ctx = cv.getContext('2d');
    ctx.clearRect(0, 0, cv.width, cv.height);
    const first = state.images.find(Boolean);
    if (!first) {
      const g = ctx.createLinearGradient(0, 0, cv.width, cv.height);
      g.addColorStop(0, '#efe8dc'); g.addColorStop(1, '#cfc3b1');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, cv.width, cv.height);
      return;
    }
    drawCover(ctx, first.img, cv.width, cv.height);
    const t = toneFor(state.images.findIndex(Boolean));
    const imgData = ctx.getImageData(0, 0, cv.width, cv.height);
    toneImageData(imgData.data, cv.width, cv.height, t, buildLUT(t));
    ctx.putImageData(imgData, 0, 0);
  }

  function updateCounts() {
    const n = state.images.filter(Boolean).length;
    $('#postCount').innerHTML = `<b>${n}</b>게시물`;
  }

  /* ─────────────────────────── 점수 ─────────────────────────── */
  const scoreEls = {
    num: $('#scoreNum'), ring: $('#ringFg'), grade: $('#gradeLine'), tips: $('#tips'),
    tone: $('#barTone'), light: $('#barLight'), flow: $('#barFlow'),
    valTone: $('#valTone'), valLight: $('#valLight'), valFlow: $('#valFlow'),
  };

  let scoreTimer = 0;
  function scheduleScore() {
    clearTimeout(scoreTimer);
    scoreTimer = setTimeout(computeScore, 130);
  }

  function cellStats(index) {
    const s = 84;
    const off = offCanvas(s, s);
    const ctx = off.getContext('2d', { willReadFrequently: true });
    ctx.clearRect(0, 0, s, s);
    const entry = state.images[index];
    if (!entry) return null;
    drawCover(ctx, entry.img, s, s);
    const d = ctx.getImageData(0, 0, s, s).data;
    const t = toneFor(index);
    toneImageData(d, s, s, t, buildLUT(t));

    const n = s * s;
    const lum = new Float32Array(n);
    let sumLum = 0;
    let sumSat = 0, sumWarm = 0;
    let hx = 0, hy = 0, hueW = 0;
    for (let p = 0, i = 0; p < n; p++, i += 4) {
      const r = d[i], g = d[i + 1], b = d[i + 2];
      const l = .299 * r + .587 * g + .114 * b;
      lum[p] = l;
      sumLum += l;
      const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
      const sat = mx === 0 ? 0 : (mx - mn) / mx;
      sumWarm += (r - b) / 255;
      if (sat > .12) {
        let h;
        if (mx === r) h = ((g - b) / (mx - mn)) % 6;
        else if (mx === g) h = (b - r) / (mx - mn) + 2;
        else h = (r - g) / (mx - mn) + 4;
        h *= 60;
        const rad = h * Math.PI / 180;
        const wgt = sat;
        hx += Math.cos(rad) * wgt;
        hy += Math.sin(rad) * wgt;
        hueW += wgt;
      }
      sumSat += sat;
    }
    const meanL = sumLum / n / 255;
    let varL = 0;
    for (let p = 0; p < n; p++) { const d2 = lum[p] - sumLum / n; varL += d2 * d2; }
    const stdL = Math.sqrt(varL / n) / 255;

    const meanSat = sumSat / n;
    const meanWarm = sumWarm / n;
    let meanHue = 0, hueConc = 0;
    if (hueW > 0) {
      const mhx = hx / hueW, mhy = hy / hueW;
      meanHue = (Math.atan2(mhy, mhx) * 180 / Math.PI + 360) % 360;
      hueConc = Math.hypot(mhx, mhy);
    }

    // 에지 에너지 (다운샘플 소벨)
    let edges = 0;
    for (let y = 1; y < s - 1; y++) {
      for (let x = 1; x < s - 1; x++) {
        const i = y * s + x;
        const gx = -lum[i - s - 1] - 2 * lum[i - 1] - lum[i + s - 1] + lum[i - s + 1] + 2 * lum[i + 1] + lum[i + s + 1];
        const gy = -lum[i - s - 1] - 2 * lum[i - s] - lum[i - s + 1] + lum[i + s - 1] + 2 * lum[i + s] + lum[i + s + 1];
        edges += Math.hypot(gx, gy);
      }
    }
    return { meanL, stdL, meanSat, meanWarm, meanHue, hueConc, edge: edges / n / 255 };
  }

  function computeScore() {
    const stats = [];
    for (let i = 0; i < 9; i++) {
      const st = cellStats(i);
      if (st) stats.push({ i, ...st });
    }
    if (stats.length < 2) {
      scoreEls.num.textContent = '–';
      scoreEls.ring.style.strokeDashoffset = 327;
      scoreEls.tone.style.width = '0%';
      scoreEls.light.style.width = '0%';
      scoreEls.flow.style.width = '0%';
      scoreEls.valTone.textContent = '–';
      scoreEls.valLight.textContent = '–';
      scoreEls.valFlow.textContent = '–';
      scoreEls.grade.textContent = '사진을 2장 이상 올리면 진단이 시작됩니다.';
      scoreEls.tips.innerHTML = '';
      return;
    }

    const avg = (f) => stats.reduce((a, s) => a + f(s), 0) / stats.length;
    const std = (f) => {
      const m = avg(f);
      return Math.sqrt(stats.reduce((a, s) => a + (f(s) - m) ** 2, 0) / stats.length);
    };

    /* 색감 편차 — 색조 원형 분산 + 채도/색온도 편차 */
    let hx = 0, hy = 0;
    stats.forEach(s => {
      const r = s.meanHue * Math.PI / 180;
      hx += Math.cos(r) * (s.meanSat + .05);
      hy += Math.sin(r) * (s.meanSat + .05);
    });
    const conc = Math.hypot(hx, hy) / stats.reduce((a, s) => a + s.meanSat + .05, 0);
    const hueSpread = (1 - clamp(conc, 0, 1)) * 180;           // 0(같은 색조) ~ 180
    const satStd = std(s => s.meanSat);
    const warmStd = std(s => s.meanWarm);

    const huePart = clamp(1 - hueSpread / 46, 0, 1);
    const satPart = clamp(1 - satStd / .13, 0, 1);
    const warmPart = clamp(1 - warmStd / .11, 0, 1);
    const toneScore = 100 * (.40 * huePart + .32 * satPart + .28 * warmPart);

    /* 명도 균형 */
    const lStd = std(s => s.meanL);
    const lMean = avg(s => s.meanL);
    const balance = clamp(1 - lStd / .17, 0, 1);
    // 어두운 무드도 하나의 톤이다 — 0.30~0.62 구간은 만점, 그 밖만 감점
    const exposure = lMean < .30 ? clamp(1 - (.30 - lMean) / .22, 0, 1)
      : lMean > .62 ? clamp(1 - (lMean - .62) / .22, 0, 1) : 1;
    const lightScore = 100 * (.6 * balance + .4 * exposure);

    /* 시선 흐름 */
    const eMean = avg(s => s.edge);
    const eStd = std(s => s.edge);
    const eCv = eMean > 0 ? eStd / eMean : 1;
    const totalEdge = stats.reduce((a, s) => a + s.edge, 0) || 1;
    const maxShare = Math.max(...stats.map(s => s.edge)) / totalEdge;
    const flowBalance = clamp(1 - eCv / 1.05, 0, 1);
    const flowFocus = clamp(1 - Math.abs(maxShare - .16) / .22, 0, 1);
    const flowScore = 100 * (.55 * flowBalance + .45 * flowFocus);

    const total = Math.round(clamp(.40 * toneScore + .34 * lightScore + .26 * flowScore, 0, 100));

    scoreEls.num.textContent = total;
    const dash = 327;
    scoreEls.ring.style.strokeDashoffset = String(dash - dash * total / 100);
    scoreEls.ring.style.stroke = total >= 85 ? 'var(--ok)' : total >= 70 ? 'var(--sand)' : 'var(--accent)';

    const setBar = (el, val, numEl) => {
      el.style.width = `${Math.round(val)}%`;
      el.style.background = val >= 80 ? 'var(--ok)' : val >= 60 ? 'var(--sand)' : 'var(--accent)';
      numEl.textContent = Math.round(val);
    };
    setBar(scoreEls.tone, toneScore, scoreEls.valTone);
    setBar(scoreEls.light, lightScore, scoreEls.valLight);
    setBar(scoreEls.flow, flowScore, scoreEls.valFlow);

    scoreEls.grade.textContent = total >= 92 ? `${total}점 · 완성형 피드입니다. 지금 톤 그대로 올려도 좋아요.`
      : total >= 84 ? `${total}점 · 톤이 잘 정돈됐습니다. 세부만 다듬으면 완성형입니다.`
      : total >= 72 ? `${total}점 · 거의 다 왔어요. 아래 두 가지만 손보면 한 단계 올라갑니다.`
      : total >= 60 ? `${total}점 · 톤이 조금 흩어져 있습니다. 프리셋 강도를 올려 통일해 보세요.`
      : `${total}점 · 컷마다 색과 밝기가 따로 놉니다. 같은 프리셋으로 9장을 한 번에 보정해 보세요.`;

    /* 개선 팁 2가지 */
    const tips = [];
    const cellNo = (s) => `${s.i + 1}번`;

    if (toneScore <= lightScore && toneScore <= flowScore) {
      const warmest = [...stats].sort((a, b) => b.meanWarm - a.meanWarm)[0];
      const coolest = [...stats].sort((a, b) => a.meanWarm - b.meanWarm)[0];
      tips.push(`<b>${cellNo(warmest)}</b>·<b>${cellNo(coolest)}</b> 컷의 색온도 차이가 가장 큽니다. 프리셋 ‘강도’를 80% 이상으로 올리면 9장이 같은 빛으로 묶입니다.`);
      const satHi = [...stats].sort((a, b) => b.meanSat - a.meanSat)[0];
      tips.push(`<b>${cellNo(satHi)}</b> 컷의 채도가 평균보다 높습니다. 그 컷만 살짝 낮추거나 프레임 여백을 3% 정도 주면 눈에 덜 튑니다.`);
    } else if (lightScore <= flowScore) {
      const darkest = [...stats].sort((a, b) => a.meanL - b.meanL)[0];
      const brightest = [...stats].sort((a, b) => b.meanL - a.meanL)[0];
      tips.push(`<b>${cellNo(darkest)}</b> 컷이 가장 어둡고 <b>${cellNo(brightest)}</b> 컷이 가장 밝습니다. 두 컷을 서로 먼 칸에 두면 밝기 편차가 덜 보입니다.`);
      tips.push(`전체 평균 밝기는 ${Math.round(lMean * 100)}%입니다. 50~60% 구간이 가장 안정적이니 프리셋 강도를 조금 올려 보세요.`);
    } else {
      const busiest = [...stats].sort((a, b) => b.edge - a.edge)[0];
      const calmest = [...stats].sort((a, b) => a.edge - b.edge)[0];
      tips.push(`<b>${cellNo(busiest)}</b> 컷에 디테일이 몰려 있고 <b>${cellNo(calmest)}</b> 컷은 비어 보입니다. 강조 컷을 가운데(5번)로 옮겨 보세요.`);
      tips.push(`여백이 많은 컷은 위·아래 줄에, 인물·제품 컷은 중앙에 배치하면 시선이 자연스럽게 흐릅니다.`);
    }
    scoreEls.tips.innerHTML = tips.map(t => `<li>${t}</li>`).join('');
  }

  /* ─────────────────────────── 데모 팩 / 업로드 ─────────────────────────── */
  function loadImage(src) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = reject;
      img.src = src;
    });
  }

  async function loadDemo(pack, announce = true, keepOverlays = false) {
    if (state.loading) return;
    if (!DEMO[pack]) pack = 'vintage';
    state.loading = true;
    const dir = DEMO[pack].dir;
    const tasks = [];
    for (let i = 0; i < 9; i++) {
      const p = `${dir}${String(i + 1).padStart(2, '0')}.jpg`;
      tasks.push(loadImage(p).then(img => ({ img, url: p })).catch(() => null));
    }
    const res = await Promise.all(tasks);
    state.images = res;
    if (!keepOverlays) state.overlays = new Array(9).fill(null);
    state.pack = pack;
    state.selected = -1;
    state.loading = false;
    syncSelection();
    updateSelNote();
    $('#stageSub').textContent = `${DEMO[pack].label} 데모 팩`;
    $$('.pack').forEach(b => b.classList.toggle('is-on', b.dataset.pack === pack));
    refreshAdj();
    renderAll();
    scheduleScore();
    save();
    if (announce) toast(`${DEMO[pack].label} 데모 팩 9컷을 불러왔습니다`);
  }

  async function addFiles(fileList) {
    const files = Array.from(fileList).filter(f => f.type.startsWith('image/'));
    if (!files.length) return;
    const slots = [];
    for (let i = 0; i < 9; i++) if (!state.images[i]) slots.push(i);
    const use = files.slice(0, 9);
    let idx = 0;
    for (const file of use) {
      const target = slots[idx] !== undefined ? slots[idx] : idx;
      idx++;
      if (target > 8) break;
      const url = URL.createObjectURL(file);
      try {
        let img = await loadImage(url);
        img = await downscale(img, 1800);
        state.images[target] = { img, url };
        state.overlays[target] = null;
      } catch (e) {
        /* 무시 */
      }
    }
    state.pack = 'custom';
    $$('.pack').forEach(b => b.classList.remove('is-on'));
    const n = state.images.filter(Boolean).length;
    $('#stageSub').textContent = '내 사진';
    $('#srcNote').textContent = `내 사진 ${n}장을 불러왔습니다. 나머지 칸은 눌러서 추가할 수 있습니다.`;
    refreshAdj();
    renderAll();
    scheduleScore();
    save();
    toast(`사진 ${use.length}장을 불러왔습니다`);
  }

  function downscale(img, maxSide) {
    const w = img.naturalWidth, h = img.naturalHeight;
    const m = Math.max(w, h);
    if (m <= maxSide) return Promise.resolve(img);
    const k = maxSide / m;
    const c = document.createElement('canvas');
    c.width = Math.round(w * k); c.height = Math.round(h * k);
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    return new Promise(res => {
      const out = new Image();
      out.onload = () => res(out);
      out.src = c.toDataURL('image/jpeg', .92);
    });
  }

  function pickFiles() {
    $('#fileInput').click();
  }

  /* ─────────────────────────── ZIP 내려받기 ─────────────────────────── */
  async function downloadZip() {
    const filled = state.images.filter(Boolean).length;
    if (!filled) { toast('먼저 사진을 올려 주세요'); return; }
    if (typeof JSZip === 'undefined') { toast('압축 라이브러리를 불러오지 못했습니다. 새로고침 후 다시 시도해 주세요'); return; }
    const btn = $('#zipBtn');
    const prog = $('#zipProgress');
    const bar = prog.querySelector('i');
    const label = btn.querySelector('.btn-label');
    btn.disabled = true;
    prog.hidden = false;
    btn.classList.add('is-busy');

    const { w: W, h: H } = RATIOS[state.ratio];
    const zip = new JSZip();
    const cv = document.createElement('canvas');
    cv.width = W; cv.height = H;
    const ctx = cv.getContext('2d');
    let done = 0;

    for (let i = 0; i < 9; i++) {
      if (!state.images[i]) continue;
      paintCell(ctx, i, W, H, {});
      const isJpg = state.fmt === 'jpg';
      const blob = await new Promise(res => cv.toBlob(res, isJpg ? 'image/jpeg' : 'image/png', .92));
      zip.file(`${String(i + 1).padStart(2, '0')}.${isJpg ? 'jpg' : 'png'}`, blob);
      done++;
      bar.style.width = `${Math.round(done / filled * 82)}%`;
      label.textContent = `${done}/${filled}장 렌더링…`;
      await new Promise(r => setTimeout(r, 0));
    }

    label.textContent = 'ZIP 만드는 중…';
    const blob = await zip.generateAsync({ type: 'blob', compression: 'STORE' }, (meta) => {
      bar.style.width = `${82 + Math.round(meta.percent * .18)}%`;
    });

    const d = new Date();
    const stamp = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `feedgrid_9cut_${W}x${H}_${state.fmt}_${stamp}.zip`;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);

    label.textContent = '보정된 9컷 ZIP 받기';
    prog.hidden = true;
    bar.style.width = '0%';
    btn.disabled = false;
    btn.classList.remove('is-busy');
    toast(`${done}장을 ZIP으로 내려받았습니다 (${W}×${H} · ${state.fmt.toUpperCase()})`);
  }

  /* ─────────────────────────── UI 배선 ─────────────────────────── */
  function buildPresets() {
    const wrap = $('#presetGrid');
    wrap.innerHTML = '';
    PRESET_KEYS.forEach(key => {
      const p = PRESETS[key];
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'preset' + (key === state.preset ? ' is-on' : '');
      b.dataset.preset = key;
      b.innerHTML = `<span class="sw" style="background:${p.sw}"></span><b>${p.label}</b>`;
      b.addEventListener('click', () => applyPreset(key));
      wrap.appendChild(b);
    });
  }

  function applyPreset(key) {
    const p = PRESETS[key];
    state.preset = key;
    state.strength = 100;
    state.frame = Math.round((p.frame || 0) * 10) / 10;
    state.grain = p.grain || 0;
    state.vig = p.vignette || 0;
    $('#strength').value = '100';
    $('#strengthVal').textContent = '100%';
    $('#frameRange').value = String(state.frame);
    $('#frameVal').textContent = `${state.frame}%`;
    $('#grainRange').value = String(state.grain);
    $('#grainVal').textContent = fmtPct(state.grain);
    $('#vigRange').value = String(state.vig);
    $('#vigVal').textContent = fmtPct(state.vig);
    $$('.preset').forEach(b => b.classList.toggle('is-on', b.dataset.preset === key));
    renderAll();
    scheduleScore();
    save();
  }

  const fmtPct = (v) => (v <= 0 ? '–' : `${Math.round(v)}%`);

  function initControls() {
    $$('.pack').forEach(b => b.addEventListener('click', () => loadDemo(b.dataset.pack)));

    $('#pickBtn').addEventListener('click', pickFiles);
    $('#fileInput').addEventListener('change', (e) => {
      addFiles(e.target.files);
      e.target.value = '';
    });
    $('#clearBtn').addEventListener('click', () => {
      state.images = new Array(9).fill(null);
      state.overlays = new Array(9).fill(null);
      state.selected = -1;
      state.pack = 'custom';
      $$('.pack').forEach(b => b.classList.remove('is-on'));
      syncSelection();
      updateSelNote();
      $('#stageSub').textContent = '빈 피드';
      $('#srcNote').textContent = '빈 피드입니다. 데모 팩을 고르거나 내 사진 9장을 올려 보세요.';
      refreshAdj();
      renderAll();
      scheduleScore();
      save();
    });

    $$('.ratio-btn[data-ratio]').forEach(b => b.addEventListener('click', () => {
      state.ratio = b.dataset.ratio;
      $$('.ratio-btn[data-ratio]').forEach(x => x.classList.toggle('is-on', x === b));
      cells.forEach(c => { c.el.dataset.ratio = state.ratio; });
      const dim = RATIOS[state.ratio];
      $('#ratioLabel').textContent = `${dim.w} × ${dim.h}`;
      $('#saveSize').textContent = `${dim.w} × ${dim.h}`;
      setTimeout(renderAll, 30);
      save();
    }));

    const bindRange = (id, key, labelId, fmt) => {
      const el = $(id);
      el.addEventListener('input', () => {
        state[key] = Number(el.value);
        $(labelId).textContent = fmt(state[key]);
        renderAll();
        scheduleScore();
      });
      el.addEventListener('change', save);
    };
    const autoEl = $('#autoBalance');
    if (autoEl) {
      autoEl.checked = state.autoBalance;
      autoEl.addEventListener('change', () => {
        state.autoBalance = autoEl.checked;
        refreshAdj();
        renderAll();
        scheduleScore();
        save();
      });
    }

    bindRange('#strength', 'strength', '#strengthVal', v => `${v}%`);
    bindRange('#frameRange', 'frame', '#frameVal', v => `${v}%`);
    bindRange('#grainRange', 'grain', '#grainVal', fmtPct);
    bindRange('#vigRange', 'vig', '#vigVal', fmtPct);

    // 텍스트
    const textBody = $('#textBody');
    $('#textOn').addEventListener('change', (e) => {
      textBody.classList.toggle('is-on', e.target.checked);
      textBody.setAttribute('aria-hidden', String(!e.target.checked));
      if (e.target.checked && state.selected === -1) {
        const first = state.images.findIndex(Boolean);
        if (first >= 0) { state.selected = first; syncSelection(); updateSelNote(); }
      }
    });

    const ovInputs = {
      text: $('#textInput'), style: $('#textStyle'), pos: $('#textPos'), color: $('#textColor'),
    };
    const syncControlsFromCell = () => {
      const ov = state.overlays[state.selected] || null;
      ovInputs.text.value = ov ? ov.text : '';
      ovInputs.style.value = ov ? ov.style : 'serif';
      ovInputs.pos.value = ov ? ov.pos : 'bot';
      ovInputs.color.value = ov ? ov.color : 'cream';
    };
    Object.values(ovInputs).forEach(el => el.addEventListener('change', () => {
      if (state.selected > -1 && state.overlays[state.selected]) {
        writeOverlay(state.selected);
      }
    }));

    $('#applyOne').addEventListener('click', () => {
      if (state.selected === -1) { toast('먼저 그리드에서 칸을 선택하세요'); return; }
      if (!state.images[state.selected]) { toast('빈 칸입니다. 사진을 넣어 주세요'); return; }
      writeOverlay(state.selected);
      toast(`${state.selected + 1}번 칸에 문구를 넣었습니다`);
    });
    $('#applyAll').addEventListener('click', () => {
      const txt = ovInputs.text.value.trim();
      if (!txt) { toast('문구를 입력해 주세요'); return; }
      for (let i = 0; i < 9; i++) {
        if (state.images[i]) {
          state.overlays[i] = {
            text: txt, style: ovInputs.style.value, pos: ovInputs.pos.value, color: ovInputs.color.value,
          };
        }
      }
      renderAll(); save();
      toast('9칸에 같은 문구를 넣었습니다');
    });
    $('#applyClear').addEventListener('click', () => {
      state.overlays = new Array(9).fill(null);
      ovInputs.text.value = '';
      renderAll(); save();
      toast('문구를 모두 지웠습니다');
    });

    $('#zipBtn').addEventListener('click', downloadZip);

    $$('.fmt-btn').forEach(b => b.addEventListener('click', () => {
      state.fmt = b.dataset.fmt;
      $$('.fmt-btn').forEach(x => x.classList.toggle('is-on', x === b));
      $('#saveNote').textContent = state.fmt === 'png'
        ? '01.png ~ 09.png · PNG 무손실 · 용량이 큽니다(9컷 약 25MB)'
        : '01.jpg ~ 09.jpg · JPG 92% · PNG의 약 1/6 용량';
      save();
    }));

    // 그리드 선택 변경 시 텍스트 컨트롤 동기화
    const origSync = syncSelection;
    syncSelection = () => {
      origSync();
      if (typeof syncControlsFromCell === 'function') syncControlsFromCell();
    };

    // 이름/바이오 편집 저장
    $$('[data-store]').forEach(el => {
      el.addEventListener('blur', () => {
        const k = el.dataset.store;
        state[k] = el.innerText.replace(/\n{3,}/g, '\n\n').trim();
        save();
      });
      el.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); el.blur(); }
      });
    });

    // 파일 드래그&드롭 (페이지 전체)
    const wrap = $('.phone-wrap');
    let dragDepth = 0;
    ['dragenter', 'dragover'].forEach(ev => document.addEventListener(ev, (e) => {
      if (!e.dataTransfer || !Array.from(e.dataTransfer.types || []).includes('Files')) return;
      e.preventDefault();
      if (ev === 'dragenter') dragDepth++;
      $('#dropHint').hidden = false;
    }));
    ['dragleave', 'drop'].forEach(ev => document.addEventListener(ev, (e) => {
      if (ev === 'dragleave') dragDepth = Math.max(0, dragDepth - 1);
      if (ev === 'drop') {
        e.preventDefault();
        if (e.dataTransfer.files && e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
        dragDepth = 0;
      }
      if (dragDepth === 0) $('#dropHint').hidden = true;
    }));
    document.addEventListener('dragover', (e) => e.preventDefault());
  }

  function writeOverlay(i) {
    const txt = $('#textInput').value.trim();
    if (!txt) { state.overlays[i] = null; }
    else {
      state.overlays[i] = {
        text: txt, style: $('#textStyle').value, pos: $('#textPos').value, color: $('#textColor').value,
      };
    }
    renderAll();
    save();
  }

  /* ─────────────────────────── 저장/복원 ─────────────────────────── */
  let saveTimer = 0;
  function save() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      try {
        const data = {
          preset: state.preset, strength: state.strength, frame: state.frame,
          grain: state.grain, vig: state.vig, ratio: state.ratio,
          overlays: state.overlays, pack: state.pack, username: state.username, bio: state.bio, fmt: state.fmt,
          autoBalance: state.autoBalance,
        };
        localStorage.setItem(STORE_KEY, JSON.stringify(data));
      } catch (e) { /* 저장 공간 부족 등 무시 */ }
    }, 250);
  }

  function restore() {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (!raw) return false;
      const d = JSON.parse(raw);
      if (d.preset && PRESETS[d.preset]) state.preset = d.preset;
      if (typeof d.strength === 'number') state.strength = d.strength;
      if (typeof d.frame === 'number') state.frame = d.frame;
      if (typeof d.grain === 'number') state.grain = d.grain;
      if (typeof d.vig === 'number') state.vig = d.vig;
      if (d.ratio === '1' || d.ratio === '0.8') state.ratio = d.ratio;
      if (d.fmt === 'png' || d.fmt === 'jpg') state.fmt = d.fmt;
      if (Array.isArray(d.overlays)) state.overlays = d.overlays.slice(0, 9).concat(new Array(9).fill(null)).slice(0, 9);
      if (d.pack && DEMO[d.pack]) state.pack = d.pack;
      if (typeof d.autoBalance === 'boolean') state.autoBalance = d.autoBalance;
      if (d.username) state.username = d.username;
      if (d.bio) state.bio = d.bio;
      return true;
    } catch (e) { return false; }
  }

  function applyRestoredUI() {
    $('#strength').value = String(state.strength);
    $('#strengthVal').textContent = `${state.strength}%`;
    $('#frameRange').value = String(state.frame);
    $('#frameVal').textContent = `${state.frame}%`;
    $('#grainRange').value = String(state.grain);
    $('#grainVal').textContent = fmtPct(state.grain);
    $('#vigRange').value = String(state.vig);
    $('#vigVal').textContent = fmtPct(state.vig);
    $$('.preset').forEach(b => b.classList.toggle('is-on', b.dataset.preset === state.preset));
    $$('.ratio-btn[data-ratio]').forEach(b => b.classList.toggle('is-on', b.dataset.ratio === state.ratio));
    $$('.fmt-btn').forEach(b => b.classList.toggle('is-on', b.dataset.fmt === state.fmt));
    const dim = RATIOS[state.ratio];
    $('#ratioLabel').textContent = `${dim.w} × ${dim.h}`;
    $('#saveSize').textContent = `${dim.w} × ${dim.h}`;
    const u = $('[data-store="username"]');
    const b = $('[data-store="bio"]');
    if (u) u.textContent = state.username;
    if (b) b.textContent = state.bio;
    // 바이오 줄바꿈 유지
    if (b) b.innerHTML = state.bio.split('\n').map(esc).join('<br>');
  }

  const esc = (s) => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  /* ─────────────────────────── 토스트 ─────────────────────────── */
  let toastEl, toastTimer;
  function toast(msg) {
    if (!toastEl) {
      toastEl = document.createElement('div');
      toastEl.className = 'toast';
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = msg;
    toastEl.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('is-on'), 2600);
  }

  /* ─────────────────────────── 시작 ─────────────────────────── */
  function init() {
    buildGrid();
    buildPresets();
    initControls();

    const had = restore();
    applyRestoredUI();
    if ($('#autoBalance')) $('#autoBalance').checked = state.autoBalance;
    updateSelNote();

    // 비율에 맞춰 셀 aspect 갱신
    cells.forEach(c => { c.el.dataset.ratio = state.ratio; });

    loadDemo(state.pack || 'vintage', false, had).then(() => {
      if (had) renderAll();
    });
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => renderAll());
    }

    let rz;
    window.addEventListener('resize', () => {
      clearTimeout(rz);
      rz = setTimeout(renderAll, 160);
    });
    if ('ResizeObserver' in window) {
      let first = true;
      const ro = new ResizeObserver(() => { if (!first) renderAll(); first = false; });
      ro.observe(gridEl);
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
