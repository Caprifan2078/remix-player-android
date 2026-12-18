'use strict';
/* Remix Record Sleeve — Studio: Web Audio EQ, speed, waveform seek, A-B loop, smooth track switch. */
(() => {
  const $ = id => document.getElementById(id);
  const audio = $('audio');
  if (!audio || !$('studio')) return;
  const STORAGE_KEY = 'remix.pc.studio.v1';
  const EQ_PRESETS = {
    flat: [0, 0, 0],
    bass: [8, 0, 1],
    electronic: [5, 2, 4],
    rock: [3, -1, 4],
    vocal: [-2, 4, 1],
    night: [2, 0, -4]
  };
  const state = { eq: { low: 0, mid: 0, high: 0, preset: 'flat' }, speed: 1, crossfade: true };
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const fmtDb = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(Math.round(v * 10) / 10) + ' дБ';
  const fmtSpeed = v => { const s = (Math.round(v * 100) / 100).toFixed(2).replace(/0+$/, '').replace(/\.$/, ''); return s + '×'; };
  const fmtTime = s => {
    if (!Number.isFinite(s) || s < 0) return '0:00';
    return Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
  };

  /* ---------- persisted settings ---------- */
  function loadState() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null');
      if (!raw || typeof raw !== 'object') return;
      if (raw.eq && typeof raw.eq === 'object') {
        const l = Number(raw.eq.low), m = Number(raw.eq.mid), h = Number(raw.eq.high);
        if ([l, m, h].every(Number.isFinite)) {
          state.eq.low = clamp(l, -12, 12);
          state.eq.mid = clamp(m, -12, 12);
          state.eq.high = clamp(h, -12, 12);
        }
        const p = raw.eq.preset;
        state.eq.preset = p === 'custom' || Object.prototype.hasOwnProperty.call(EQ_PRESETS, p) ? p : 'custom';
      }
      const sp = Number(raw.speed);
      if (Number.isFinite(sp)) state.speed = clamp(Math.round(sp * 100) / 100, 0.5, 2);
      if (typeof raw.crossfade === 'boolean') state.crossfade = raw.crossfade;
    } catch (e) { /* localStorage may be unavailable */ }
  }
  function saveState() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) { /* ignore */ }
  }

  /* ---------- Web Audio graph ---------- */
  let actx = null, srcNode = null, low = null, mid = null, high = null, master = null, graphError = '';
  function setGain(node, db, instant) {
    if (!node) return;
    const lin = Math.pow(10, db / 20);
    try {
      if (instant || !actx || actx.state !== 'running') node.gain.value = lin;
      else node.gain.setTargetAtTime(lin, actx.currentTime, 0.02);
    } catch (e) { try { node.gain.value = lin; } catch (e2) { /* ignore */ } }
  }
  function ensureGraph() {
    if (actx || graphError) return;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) { graphError = 'Web Audio API недоступен'; return; }
    try {
      actx = new AC();
      low = actx.createBiquadFilter(); low.type = 'lowshelf'; low.frequency.value = 120;
      mid = actx.createBiquadFilter(); mid.type = 'peaking'; mid.frequency.value = 1000; mid.Q.value = 0.9;
      high = actx.createBiquadFilter(); high.type = 'highshelf'; high.frequency.value = 8000;
      master = actx.createGain(); master.gain.value = 1;
      low.connect(mid); mid.connect(high); high.connect(master); master.connect(actx.destination);
      srcNode = actx.createMediaElementSource(audio);
      srcNode.connect(low);
      setGain(low, state.eq.low, true); setGain(mid, state.eq.mid, true); setGain(high, state.eq.high, true);
    } catch (err) {
      graphError = (err && err.message) ? err.message : 'Web Audio API недоступен';
      try { if (srcNode && actx) srcNode.connect(actx.destination); } catch (e2) { /* ignore */ }
    }
  }
  function armGraph() {
    ensureGraph();
    if (actx && actx.state !== 'running') { try { actx.resume().catch(() => {}); } catch (e) { /* ignore */ } }
  }
  window.addEventListener('pointerdown', armGraph, { capture: true, passive: true });
  window.addEventListener('keydown', armGraph, { capture: true });

  /* ---------- equalizer ---------- */
  function renderEq() {
    const rows = [['low', 'eqLow', 'eqLowOut'], ['mid', 'eqMid', 'eqMidOut'], ['high', 'eqHigh', 'eqHighOut']];
    for (const [key, inputId, outId] of rows) {
      const inp = $(inputId), out = $(outId);
      if (inp) inp.value = String(state.eq[key]);
      if (out) out.textContent = fmtDb(state.eq[key]);
    }
    document.querySelectorAll('#eqPresets button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.preset === state.eq.preset)));
    const note = $('eqNote'), off = !!graphError;
    if (note) { note.hidden = !off; note.textContent = off ? 'Эквалайзер недоступен в этом браузере.' : ''; }
    ['eqLow', 'eqMid', 'eqHigh'].forEach(id => { const e = $(id); if (e) e.disabled = off; });
    document.querySelectorAll('#eqPresets button').forEach(b => { b.disabled = off; });
  }
  function applyEq(instant) {
    setGain(low, state.eq.low, instant);
    setGain(mid, state.eq.mid, instant);
    setGain(high, state.eq.high, instant);
  }
  for (const [key, inputId] of [['low', 'eqLow'], ['mid', 'eqMid'], ['high', 'eqHigh']]) {
    const inp = $(inputId);
    if (!inp) continue;
    inp.addEventListener('input', () => {
      state.eq[key] = clamp(Number(inp.value), -12, 12);
      state.eq.preset = 'custom';
      renderEq(); applyEq(false); saveState();
    });
  }
  document.querySelectorAll('#eqPresets button').forEach(b => b.addEventListener('click', () => {
    const preset = b.dataset.preset, v = EQ_PRESETS[preset];
    if (!v) return;
    state.eq = { low: v[0], mid: v[1], high: v[2], preset };
    renderEq(); applyEq(false); saveState();
  }));

  /* ---------- speed (pitch preserved) ---------- */
  function applySpeed() {
    try {
      audio.defaultPlaybackRate = state.speed;
      audio.playbackRate = state.speed;
      audio.preservesPitch = true;
      if ('webkitPreservesPitch' in audio) audio.webkitPreservesPitch = true;
    } catch (e) { /* ignore */ }
  }
  function renderSpeed() {
    const inp = $('speed'), out = $('speedOut');
    if (inp) inp.value = String(state.speed);
    if (out) out.textContent = fmtSpeed(state.speed);
    document.querySelectorAll('#speedPresets button').forEach(b => b.setAttribute('aria-pressed', String(Math.abs(Number(b.dataset.speed) - state.speed) < 0.001)));
  }
  function setSpeed(v, save) {
    const n = Number(v);
    if (!Number.isFinite(n)) return;
    state.speed = clamp(Math.round(n * 100) / 100, 0.5, 2);
    applySpeed(); renderSpeed();
    if (save !== false) saveState();
  }
  if ($('speed')) $('speed').addEventListener('input', () => setSpeed($('speed').value));
  document.querySelectorAll('#speedPresets button').forEach(b => b.addEventListener('click', () => setSpeed(Number(b.dataset.speed))));
  if ($('speedReset')) $('speedReset').addEventListener('click', () => setSpeed(1));

  /* ---------- A-B loop ---------- */
  let abA = null, abB = null, abNote = '';
  function canMark() { return Number.isFinite(audio.duration) && audio.duration > 0 && audio.readyState >= 1; }
  function renderAB() {
    const st = $('abStatus'), a = $('abA'), b = $('abB');
    let text;
    if (abNote) text = abNote;
    else if (abA != null && abB != null) text = 'Повтор: A ' + fmtTime(abA) + ' → B ' + fmtTime(abB) + ' · ' + (Math.round((abB - abA) * 10) / 10).toString().replace('.', ',') + ' с';
    else if (abA != null) text = 'A ' + fmtTime(abA) + ' · теперь поставьте B';
    else text = 'A и B не заданы';
    if (st) { st.textContent = text; st.classList.toggle('active', !abNote && abA != null && abB != null); }
    if (a) { a.classList.toggle('set', abA != null); a.setAttribute('aria-pressed', String(abA != null)); }
    if (b) { b.classList.toggle('set', abB != null); b.setAttribute('aria-pressed', String(abB != null)); }
  }
  function resetAB() { abA = null; abB = null; abNote = ''; renderAB(); }
  if ($('abA')) $('abA').addEventListener('click', () => {
    if (!canMark()) { abNote = 'Сначала запустите трек'; renderAB(); return; }
    abNote = '';
    abA = clamp(audio.currentTime, 0, audio.duration);
    if (abB != null && abB <= abA + 0.3) abB = null;
    renderAB(); drawWave();
  });
  if ($('abB')) $('abB').addEventListener('click', () => {
    if (!canMark()) { abNote = 'Сначала запустите трек'; renderAB(); return; }
    if (abA == null) { abNote = 'Сначала поставьте точку A'; renderAB(); return; }
    if (audio.currentTime <= abA + 0.3) { abNote = 'B должна быть позже A минимум на 0,3 с'; renderAB(); return; }
    abNote = '';
    abB = clamp(audio.currentTime, 0, audio.duration);
    renderAB(); drawWave();
  });
  if ($('abClear')) $('abClear').addEventListener('click', () => { resetAB(); drawWave(); });
  function checkAB() {
    if (abA == null || abB == null || audio.paused || audio.seeking) return;
    if (audio.currentTime >= abB - 0.03) {
      try { audio.currentTime = abA; } catch (e) { /* ignore */ }
      drawWave();
    }
  }

  /* ---------- smooth track switch (fade out -> fade in) ---------- */
  let fadeTimer = null, fadeToken = 0, pendingIndex = null, origPlayTrack = null;
  function fadeTo(target, dur) {
    if (!actx || !master) return;
    try {
      const now = actx.currentTime, g = master.gain;
      g.cancelScheduledValues(now);
      g.setValueAtTime(g.value, now);
      if (dur <= 0) g.setValueAtTime(target, now);
      else g.linearRampToValueAtTime(target, now + dur);
    } catch (e) { /* ignore */ }
  }
  function cancelPendingFade(runPending) {
    if (!fadeTimer) return;
    clearTimeout(fadeTimer); fadeTimer = null;
    fadeToken++;
    const idx = pendingIndex; pendingIndex = null;
    if (runPending && idx != null && origPlayTrack) { fadeTo(1, 0.02); origPlayTrack.call(window, idx); }
    else fadeTo(1, 0.04);
  }
  function installCrossfade() {
    if (typeof window.playTrack !== 'function' || window.playTrack.__remixStudio) return;
    origPlayTrack = window.playTrack;
    const wrapped = function (i) {
      if (!state.crossfade || !actx || !master || origPlayTrack == null) return origPlayTrack.apply(this, arguments);
      const current = waveId;
      const switching = current != null && !audio.paused && !audio.ended && String(i) !== String(current);
      if (!switching) return origPlayTrack.apply(this, arguments);
      fadeToken++;
      pendingIndex = i;
      if (fadeTimer) clearTimeout(fadeTimer);
      const token = fadeToken;
      fadeTo(0, 0.13);
      fadeTimer = setTimeout(() => {
        fadeTimer = null;
        if (token !== fadeToken) return;
        const idx = pendingIndex; pendingIndex = null;
        if (idx == null) return;
        if (audio.paused) { fadeTo(1, 0.03); return; }
        origPlayTrack.call(window, idx);
      }, 140);
    };
    wrapped.__remixStudio = true;
    window.playTrack = wrapped;
  }
  const cf = $('crossfade');
  if (cf) {
    cf.addEventListener('change', () => {
      state.crossfade = !!cf.checked;
      saveState();
      if (!state.crossfade) cancelPendingFade(true);
    });
  }

  /* ---------- waveform ---------- */
  const waveBox = $('waveBox'), wave = $('wave'), waveMsg = $('waveMsg'), waveTip = $('waveTip');
  const waveCache = new Map();
  let waveId = null, wavePeaks = null, waveState = 'empty', waveReq = 0, waveAbort = null, hoverRatio = null, waveDragging = false, rafId = 0;
  const WAVE_BUCKETS = 560;

  function currentTrackId() {
    try {
      const u = new URL(audio.src, location.href);
      const m = /\/api\/audio\/(\d+)$/.exec(u.pathname);
      return m ? Number(m[1]) : null;
    } catch (e) { return null; }
  }
  function setWaveMsg(text) { if (!waveMsg) return; if (text) { waveMsg.textContent = text; waveMsg.hidden = false; } else waveMsg.hidden = true; }
  function computePeaks(buffer, buckets) {
    const channels = [];
    for (let c = 0; c < Math.min(2, buffer.numberOfChannels); c++) channels.push(buffer.getChannelData(c));
    const len = buffer.length, n = Math.min(buckets, Math.max(1, len)), out = new Float32Array(n);
    const step = len / n;
    let max = 0;
    for (let b = 0; b < n; b++) {
      const start = Math.floor(b * step), end = Math.min(len, Math.floor((b + 1) * step));
      const stride = Math.max(1, Math.floor((end - start) / 48));
      let peak = 0;
      for (let i = start; i < end; i += stride) {
        for (let c = 0; c < channels.length; c++) {
          const v = Math.abs(channels[c][i]);
          if (v > peak) peak = v;
        }
      }
      out[b] = peak;
      if (peak > max) max = peak;
    }
    if (max > 0) for (let b = 0; b < n; b++) out[b] = Math.pow(out[b] / max, 0.72);
    return out;
  }
  function loadWave(id) {
    const token = ++waveReq;
    if (waveAbort) { try { waveAbort.abort(); } catch (e) { /* ignore */ } waveAbort = null; }
    if (id == null) { wavePeaks = null; waveState = 'empty'; setWaveMsg('Волна появится после запуска трека'); drawWave(); return; }
    if (waveCache.has(id)) {
      wavePeaks = waveCache.get(id); waveState = 'ready'; setWaveMsg(''); drawWave(); return;
    }
    wavePeaks = null; waveState = 'loading'; setWaveMsg('Загрузка волны…'); drawWave();
    ensureGraph();
    if (!actx) { waveState = 'error'; setWaveMsg('Волна недоступна в этом браузере'); drawWave(); return; }
    const ac = new AbortController(); waveAbort = ac;
    (async () => {
      try {
        const r = await fetch('api/audio/' + id, { signal: ac.signal });
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const data = await r.arrayBuffer();
        if (token !== waveReq) return;
        const decoded = await actx.decodeAudioData(data);
        if (token !== waveReq) return;
        const peaks = computePeaks(decoded, WAVE_BUCKETS);
        waveCache.set(id, peaks);
        if (waveCache.size > 24) waveCache.delete(waveCache.keys().next().value);
        wavePeaks = peaks; waveState = 'ready'; setWaveMsg(''); drawWave();
      } catch (err) {
        if (token !== waveReq || (err && err.name === 'AbortError')) return;
        waveState = 'error'; wavePeaks = null; setWaveMsg('Волна недоступна для этого файла'); drawWave();
      }
    })();
  }
  function drawWave() {
    if (!wave || !waveBox) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = waveBox.getBoundingClientRect();
    const cw = Math.max(1, Math.round(rect.width * dpr)), ch = Math.max(1, Math.round(rect.height * dpr));
    if (wave.width !== cw || wave.height !== ch) { wave.width = cw; wave.height = ch; }
    const g = wave.getContext('2d');
    if (!g) return;
    g.clearRect(0, 0, cw, ch);
    const mid = ch / 2;
    if (!wavePeaks || !wavePeaks.length) {
      g.fillStyle = 'rgba(197,198,220,.22)';
      const h = Math.max(1, Math.round(1.5 * dpr)), step = Math.max(2, Math.round(6 * dpr)), bw = Math.max(1, Math.round(3 * dpr));
      for (let x = 0; x < cw; x += step) g.fillRect(x, Math.round(mid - h / 2), bw, h);
      return;
    }
    const dur = audio.duration, hasDur = Number.isFinite(dur) && dur > 0;
    const progress = hasDur ? clamp(audio.currentTime / dur, 0, 1) : 0;
    const n = wavePeaks.length, slot = cw / n;
    const barW = Math.max(1, Math.floor(slot * 0.66));
    const played = Math.round(progress * n);
    const hoverIdx = hoverRatio == null ? -1 : Math.min(n - 1, Math.max(0, Math.floor(hoverRatio * n)));
    for (let i = 0; i < n; i++) {
      const bh = Math.max(Math.round(2 * dpr), wavePeaks[i] * (ch - 4 * dpr));
      const x = Math.round(i * slot + (slot - barW) / 2), y = Math.round(mid - bh / 2);
      if (waveDragging && i <= hoverIdx) g.fillStyle = '#e2d8ff';
      else if (i < played) g.fillStyle = '#c6b5fa';
      else if (i === hoverIdx) g.fillStyle = '#7a7b98';
      else g.fillStyle = '#414257';
      g.fillRect(x, y, barW, Math.round(bh));
    }
    if (hasDur && !audio.paused) {
      g.fillStyle = 'rgba(255,255,255,.78)';
      g.fillRect(Math.round(progress * (cw - 1)), 0, Math.max(1, Math.round(dpr)), ch);
    }
    const mark = (ratio, label, color, alignRight) => {
      const x = clamp(Math.round(ratio * (cw - 1)), 0, cw - 1);
      g.fillStyle = color;
      g.fillRect(x, 0, Math.max(2, Math.round(2 * dpr)), ch);
      g.font = '700 ' + Math.round(9 * dpr) + 'px "Segoe UI", sans-serif';
      g.textBaseline = 'top';
      g.textAlign = alignRight ? 'right' : 'left';
      g.fillStyle = '#101116';
      const tx = clamp(x + (alignRight ? -3 * dpr : 3 * dpr), 2 * dpr, cw - 2 * dpr);
      for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) g.fillText(label, tx + dx * dpr * 0.5, 3 * dpr + dy * dpr * 0.5);
      g.fillStyle = color; g.fillText(label, tx, 3 * dpr);
    };
    if (hasDur) {
      if (abA != null) mark(abA / dur, 'A', '#8be9c1', abB != null && Math.abs(abB - abA) / dur < 0.06);
      if (abB != null) mark(abB / dur, 'B', '#ff9ecb', true);
    }
  }
  function ratioFromEvent(e) {
    const r = waveBox.getBoundingClientRect();
    return clamp((e.clientX - r.left) / Math.max(1, r.width), 0, 1);
  }
  function seekToRatio(ratio) {
    if (waveState === 'empty') return;
    const d = audio.duration;
    if (!Number.isFinite(d) || d <= 0) return;
    try { audio.currentTime = clamp(ratio * d, 0, Math.max(0, d - 0.02)); } catch (e) { /* ignore */ }
  }
  function updateTip(e, ratio) {
    if (!waveTip) return;
    const d = audio.duration;
    if (!Number.isFinite(d) || d <= 0 || waveState === 'empty') { waveTip.hidden = true; return; }
    const r = waveBox.getBoundingClientRect();
    waveTip.textContent = fmtTime(ratio * d);
    waveTip.hidden = false;
    waveTip.style.left = clamp(ratio * r.width, 28, Math.max(28, r.width - 28)) + 'px';
  }
  if (waveBox) {
    waveBox.addEventListener('pointerdown', e => {
      if (e.button != null && e.button !== 0) return;
      if (waveState === 'empty') return;
      waveDragging = true;
      hoverRatio = ratioFromEvent(e);
      try { waveBox.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      seekToRatio(hoverRatio); updateTip(e, hoverRatio); drawWave();
      e.preventDefault();
    });
    waveBox.addEventListener('pointermove', e => {
      if (waveState === 'empty') return;
      hoverRatio = ratioFromEvent(e);
      if (waveDragging) seekToRatio(hoverRatio);
      updateTip(e, hoverRatio); drawWave();
    });
    const endDrag = e => {
      if (!waveDragging) return;
      waveDragging = false;
      try { waveBox.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      drawWave();
    };
    waveBox.addEventListener('pointerup', endDrag);
    waveBox.addEventListener('pointercancel', endDrag);
    waveBox.addEventListener('pointerleave', () => {
      if (waveDragging) return;
      hoverRatio = null; if (waveTip) waveTip.hidden = true; drawWave();
    });
  }
  if (typeof ResizeObserver === 'function') new ResizeObserver(() => drawWave()).observe(waveBox);
  window.addEventListener('resize', drawWave);

  /* ---------- playback tick / A-B enforcement ---------- */
  function tick() {
    rafId = 0;
    if (audio.paused || audio.ended) { drawWave(); return; }
    checkAB(); drawWave();
    rafId = requestAnimationFrame(tick);
  }
  function startTick() { if (!rafId) rafId = requestAnimationFrame(tick); }
  function stopTick() { if (rafId) { cancelAnimationFrame(rafId); rafId = 0; } }

  /* ---------- Media Session (hardware keys / lock screen) ---------- */
  function updateMediaMetadata() {
    if (!('mediaSession' in navigator)) return;
    try {
      const title = $('playingTitle') ? $('playingTitle').textContent : '';
      const artistName = $('playingArtist') ? $('playingArtist').textContent : '';
      if (!title || title === 'Ничего не играет') return;
      if (typeof MediaMetadata === 'function') {
        navigator.mediaSession.metadata = new MediaMetadata({
          title, artist: artistName, album: 'Remix',
          artwork: [{ src: new URL('cover.svg', location.href).href, sizes: '512x512', type: 'image/svg+xml' }]
        });
      }
      navigator.mediaSession.playbackState = audio.paused ? 'paused' : 'playing';
    } catch (e) { /* optional API */ }
  }
  function setupMediaSession() {
    if (!('mediaSession' in navigator)) return;
    const set = (name, fn) => { try { navigator.mediaSession.setActionHandler(name, fn); } catch (e) { /* unsupported action */ } };
    set('play', () => { if (typeof window.togglePlay === 'function' && audio.paused) window.togglePlay(); });
    set('pause', () => { if (!audio.paused) audio.pause(); });
    set('previoustrack', () => { if (typeof window.skip === 'function') window.skip(-1); });
    set('nexttrack', () => { if (typeof window.skip === 'function') window.skip(1); });
    set('seekto', d => { if (d && Number.isFinite(d.seekTime) && Number.isFinite(audio.duration)) { try { audio.currentTime = clamp(d.seekTime, 0, audio.duration); } catch (e) { /* ignore */ } } });
    set('seekbackward', () => { try { audio.currentTime = Math.max(0, audio.currentTime - 10); } catch (e) { /* ignore */ } });
    set('seekforward', () => { const end = Number.isFinite(audio.duration) ? audio.duration : audio.currentTime + 10; try { audio.currentTime = Math.min(end, audio.currentTime + 10); } catch (e) { /* ignore */ } });
  }

  /* ---------- audio events ---------- */
  audio.addEventListener('loadstart', () => {
    const id = currentTrackId();
    waveId = id;
    resetAB();
    applySpeed();
    loadWave(id);
  });
  audio.addEventListener('loadedmetadata', () => { applySpeed(); drawWave(); });
  audio.addEventListener('durationchange', drawWave);
  audio.addEventListener('canplay', applySpeed);
  audio.addEventListener('play', () => {
    ensureGraph();
    if (actx && actx.state !== 'running') { try { actx.resume().catch(() => {}); } catch (e) { /* ignore */ } }
    applySpeed();
    fadeTo(1, 0.16);
    updateMediaMetadata();
    startTick(); drawWave();
  });
  audio.addEventListener('playing', () => { applySpeed(); startTick(); });
  audio.addEventListener('pause', () => {
    stopTick();
    cancelPendingFade(false);
    drawWave();
    if ('mediaSession' in navigator) { try { navigator.mediaSession.playbackState = 'paused'; } catch (e) { /* ignore */ } }
  });
  audio.addEventListener('ended', () => { stopTick(); drawWave(); });
  audio.addEventListener('timeupdate', () => { checkAB(); if (audio.paused) drawWave(); });
  audio.addEventListener('seeked', drawWave);

  /* ---------- studio panel ---------- */
  const studio = $('studio'), studioBtn = $('studioBtn');
  function setStudio(open) {
    if (!studio || !studioBtn) return;
    studio.hidden = !open;
    studioBtn.setAttribute('aria-expanded', String(open));
    if (open) { const c = $('studioClose'); if (c) c.focus({ preventScroll: true }); }
    else if (document.activeElement && studio.contains(document.activeElement) && studioBtn.focus) studioBtn.focus({ preventScroll: true });
  }
  if (studioBtn) studioBtn.addEventListener('click', () => setStudio(studio.hidden));
  if ($('studioClose')) $('studioClose').addEventListener('click', () => setStudio(false));
  document.addEventListener('keydown', e => {
    const t = e.target, typing = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable);
    if (e.code === 'Escape' && studio && !studio.hidden) { setStudio(false); return; }
    if (typing || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    if (e.code === 'KeyE') { e.preventDefault(); setStudio(studio.hidden); }
  });

  /* ---------- init ---------- */
  loadState();
  if (cf) cf.checked = state.crossfade;
  ensureGraph();
  applyEq(true);
  applySpeed();
  renderEq();
  renderSpeed();
  renderAB();
  drawWave();
  const onReady = () => { installCrossfade(); setupMediaSession(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', onReady, { once: true });
  else onReady();

  /* diagnostics for QA/tests */
  window.RemixStudio = {
    getState: () => ({ eq: { low: state.eq.low, mid: state.eq.mid, high: state.eq.high, preset: state.eq.preset }, speed: state.speed, crossfade: state.crossfade, ab: { a: abA, b: abB }, wave: { id: waveId, state: waveState } }),
    getGraph: () => ({
      available: !!actx, state: actx ? actx.state : 'none', error: graphError,
      low: low ? Number(low.gain.value.toFixed(2)) : null,
      mid: mid ? Number(mid.gain.value.toFixed(2)) : null,
      high: high ? Number(high.gain.value.toFixed(2)) : null,
      master: master ? Number(master.gain.value.toFixed(2)) : null
    })
  };
})();
