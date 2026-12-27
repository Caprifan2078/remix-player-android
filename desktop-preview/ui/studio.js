'use strict';
/* Remix Record Sleeve — Studio: Web Audio EQ, speed, waveform, A-B loop, DJ transitions, remix presets, local AI analysis. */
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
  const TRANSITIONS = ['crossfade', 'fade', 'echo', 'filter', 'vinyl', 'cut'];
  const TRANSITION_MS = { fade: 140, echo: 120, filter: 175, vinyl: 275, cut: 0 };
  const REMIX_PRESETS = {
    nightcore: { speed: 1.25, eq: [3, 0, 5], transition: 'filter', tapePitch: true, echo: 0, reverb: 0, eightD: false, karaoke: false, note: 'Nightcore: 1.25×, тон выше, яркие высокие, фильтр-свип.' },
    slowed: { speed: 0.85, eq: [4, 0, -2], transition: 'crossfade', tapePitch: true, echo: 0.1, reverb: 0.2, eightD: false, karaoke: false, note: 'Slowed: 0.85×, тон ниже, глубокий бас, лёгкий реверб.' },
    bass: { speed: 1, eq: [8, 0, 1], transition: 'crossfade', tapePitch: false, echo: 0, reverb: 0, eightD: false, karaoke: false, note: 'Bass Boost: усиленный бас без изменения скорости.' },
    phonk: { speed: 1.1, eq: [7, -1, 3], transition: 'echo', tapePitch: true, echo: 0.35, reverb: 0.1, eightD: false, karaoke: false, note: 'Phonk: 1.1×, плотный бас, эхо-переход и эхо-хвост.' },
    eightd: { speed: 1, eq: [2, 0, 2], transition: 'crossfade', tapePitch: false, echo: 0, reverb: 0.15, eightD: true, karaoke: false, note: '8D: звук плавно кружит вокруг головы, мягкий реверб.' },
    karaoke: { speed: 1, eq: [0, 0, 0], transition: 'crossfade', tapePitch: false, echo: 0, reverb: 0.12, eightD: false, karaoke: true, note: 'Караоке: центр (вокал) вычитается, остаётся минус.' },
    reverb: { speed: 1, eq: [0, 0, -1], transition: 'echo', tapePitch: false, echo: 0.25, reverb: 0.5, eightD: false, karaoke: false, note: 'Реверб-вечер: большой зал, эхо-переход.' },
    original: { speed: 1, eq: [0, 0, 0], transition: 'crossfade', tapePitch: false, echo: 0, reverb: 0, eightD: false, karaoke: false, note: 'Оригинал: скорость 1×, ровный эквалайзер, чистый звук и кроссфейд.' },
    lofi: { speed: 0.92, eq: [2, 0, -3], transition: 'fade', tapePitch: true, echo: 0.1, reverb: 0.15, eightD: false, karaoke: false, fx: { vinyl: 0.55, bitcrush: 0.4, compressor: 0.3, radio: 0.15 }, note: 'Lo-Fi: винил, 8-бит, мягкая компрессия и тёплый бас.' },
    telephone: { speed: 1, eq: [-4, 4, -6], transition: 'cut', tapePitch: false, echo: 0, reverb: 0.05, eightD: false, karaoke: false, fx: { radio: 0.85, compressor: 0.4, distortion: 0.25 }, note: 'Телефон / радио: узкая полоса частот и лёгкий перегруз.' },
    club: { speed: 1.03, eq: [5, -1, 3], transition: 'crossfade', tapePitch: false, echo: 0.15, reverb: 0.2, eightD: false, karaoke: false, fx: { width: 150, compressor: 0.65, chorus: 0.15 }, note: 'Клуб: шире стерео, компрессор и плотный бас.' },
    dream: { speed: 0.95, eq: [1, 1, 3], transition: 'crossfade', tapePitch: true, echo: 0.3, reverb: 0.45, eightD: true, karaoke: false, fx: { chorus: 0.65, flanger: 0.15, width: 140, compressor: 0.25 }, note: 'Dream: хорус, реверб, 8D и мягкий флэнжер.' }
  };
  const FX_KEYS = ['chorus', 'flanger', 'phaser', 'tremolo', 'distortion', 'bitcrush', 'radio', 'vinyl', 'compressor'];
  const state = { eq: { low: 0, mid: 0, high: 0, preset: 'flat' }, speed: 1, transition: 'crossfade', remix: '', tapePitch: false, echo: 0, reverb: 0, eightD: false, karaoke: false, fx: { width: 100, chorus: 0, flanger: 0, phaser: 0, tremolo: 0, distortion: 0, bitcrush: 0, radio: 0, vinyl: 0, compressor: 0 } };
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const FX_DEFS = [
    { id: 'reverb', name: 'Реверберация', kind: 'range', on: 0.35, neutral: 0, get: () => state.reverb, set: v => { state.reverb = clamp(v, 0, 1); } },
    { id: 'echo', name: 'Эхо', kind: 'range', on: 0.35, neutral: 0, get: () => state.echo, set: v => { state.echo = clamp(v, 0, 1); } },
    { id: 'eightD', name: '8D-панорама', kind: 'toggle', neutral: 0, get: () => (state.eightD ? 1 : 0), set: v => { state.eightD = v > 0; } },
    { id: 'width', name: 'Стерео-ширина', kind: 'range', on: 135, neutral: 100, get: () => state.fx.width, set: v => { state.fx.width = clamp(Math.round(v), 0, 200); } },
    { id: 'chorus', name: 'Хорус', kind: 'range', on: 0.55, neutral: 0, get: () => state.fx.chorus, set: v => { state.fx.chorus = clamp(v, 0, 1); } },
    { id: 'flanger', name: 'Флэнжер', kind: 'range', on: 0.55, neutral: 0, get: () => state.fx.flanger, set: v => { state.fx.flanger = clamp(v, 0, 1); } },
    { id: 'phaser', name: 'Фейзер', kind: 'range', on: 0.55, neutral: 0, get: () => state.fx.phaser, set: v => { state.fx.phaser = clamp(v, 0, 1); } },
    { id: 'tremolo', name: 'Тремоло', kind: 'range', on: 0.6, neutral: 0, get: () => state.fx.tremolo, set: v => { state.fx.tremolo = clamp(v, 0, 1); } },
    { id: 'distortion', name: 'Дисторшн', kind: 'range', on: 0.5, neutral: 0, get: () => state.fx.distortion, set: v => { state.fx.distortion = clamp(v, 0, 1); } },
    { id: 'bitcrush', name: 'Lo-Fi 8-бит', kind: 'range', on: 0.5, neutral: 0, get: () => state.fx.bitcrush, set: v => { state.fx.bitcrush = clamp(v, 0, 1); } },
    { id: 'radio', name: 'Радио / телефон', kind: 'range', on: 0.6, neutral: 0, get: () => state.fx.radio, set: v => { state.fx.radio = clamp(v, 0, 1); } },
    { id: 'vinyl', name: 'Винил', kind: 'range', on: 0.5, neutral: 0, get: () => state.fx.vinyl, set: v => { state.fx.vinyl = clamp(v, 0, 1); } },
    { id: 'compressor', name: 'Компрессор', kind: 'range', on: 0.6, neutral: 0, get: () => state.fx.compressor, set: v => { state.fx.compressor = clamp(v, 0, 1); } },
    { id: 'karaoke', name: 'Караоке (минус)', kind: 'toggle', neutral: 0, get: () => (state.karaoke ? 1 : 0), set: v => { state.karaoke = v > 0; } }
  ];
  const FX_BY_ID = Object.fromEntries(FX_DEFS.map(d => [d.id, d]));
  function fxIsOn(def) { const v = Number(def.get()); if (def.id === 'width') return Math.abs(v - 100) > 0.5; return v > 0.001; }
  function fxToUI(def) { return def.id === 'width' ? Math.round(Number(def.get())) : Math.round(Number(def.get()) * 100); }
  function fxFromUI(def, v) { return def.id === 'width' ? clamp(Number(v), 0, 200) : clamp(Number(v) / 100, 0, 1); }

  /* ---------- full preset catalog (ported from Remix Android AudioCore.Presets) ---------- */
  const PRESET_META = [
    { id: 'original', label: 'Оригинал', group: 'base' }, { id: 'nightcore', label: 'Nightcore', group: 'base' },
    { id: 'slowed', label: 'Slowed', group: 'base' }, { id: 'bass', label: 'Bass Boost', group: 'base' },
    { id: 'eightd', label: '8D', group: 'base' }, { id: 'karaoke', label: 'Караоке', group: 'base' },
    { id: 'phonk', label: 'Phonk', group: 'base' }, { id: 'reverb', label: 'Реверб', group: 'base' },
    { id: 'club', label: 'Клуб', group: 'base' }, { id: 'lofi', label: 'Lo-Fi', group: 'base' },
    { id: 'telephone', label: 'Телефон', group: 'base' }, { id: 'dream', label: 'Dream', group: 'base' }
  ];
  const PRESET_GROUPS = { base: 'Основные', speed: 'Скорость', slow: 'Замедление', space: 'Пространство и бас', character: 'Характер', motion: 'Движение и эхо' };
  const PRESET_ICONS = { original: '💿', nightcore: '⚡', slowed: '🌙', bass: '🔊', eightd: '🎧', karaoke: '🎤', phonk: '👻', reverb: '🌫️', club: '🪩', lofi: '📼', telephone: '📞', dream: '💫', spedup: '⏩', superspedup: '⏩', ultraspedup: '🚀', daycore: '☁️', slowedreverb: '🌧️', superslowed: '🐢', superslowedreverb: '🌧️', ultraslowed: '🧊', extremeslowed: '🧊', slowdream: '💤', orbit8d: '🎧', spedupreverb: '⚡', nightcorereverb: '⚡', daycoreecho: '🌀', sloworbit: '🪐', fastorbit: '🪐', deepbass: '🔊', softbass: '🔈', bassreverb: '🔊', subbass: '🔊', concerthall: '🏛️', cathedral: '⛪', smallroom: '🚪', deepspace: '🌌', dreamy: '✨', nextroom: '🚪', underwater: '🌊', vintage: '🎞️', distorted: '🔥', overdrive: '🔥', extremedistortion: '💥', darkedit: '🌑', gymedit: '🏋️', vaporwave: '🌴', lofifilter: '📼', cassettefilter: '📼', radiofilter: '📻' };
  const GROUP_ICONS = { base: '♫', speed: '⏩', slow: '🐢', space: '✨', character: '🎛️', motion: '🌀' };
  function quickIcon(m) { return PRESET_ICONS[m.id] || GROUP_ICONS[m.group] || '♫'; }
  const ANDROID_PRESETS = [
    ['spedup', 'Sped Up', 1.25, 1, 0, 0, 0, 0, 0, 'speed'],
    ['superspedup', 'Super Sped Up', 1.45, 1.12, 0, 0, 0, 0, 0, 'speed'],
    ['ultraspedup', 'Ultra Sped Up', 1.7, 1.35, 0, 0, 0, 0, 0, 'speed'],
    ['daycore', 'Daycore', 0.85, 0.85, 0, 0, 0, 0, 0, 'slow'],
    ['slowedreverb', 'Slowed + Reverb', 0.85, 0.9, 0, 0.35, 0, 0, 0, 'slow'],
    ['superslowed', 'Super Slowed', 0.65, 0.75, 0, 0, 0, 0, 0, 'slow'],
    ['superslowedreverb', 'Super Slowed + Reverb', 0.65, 0.75, 0, 0.5, 0, 0, 0, 'slow'],
    ['ultraslowed', 'Ultra Slowed', 0.5, 0.65, 0, 0.25, 0, 0, 0, 'slow'],
    ['extremeslowed', 'Extreme Slowed', 0.5, 0.55, 0, 0.4, 0, 0, 0, 'slow'],
    ['slowdream', 'Slow Dream', 0.78, 0.9, 0, 0.65, 0, 0, 0, 'slow'],
    ['orbit8d', '8D Audio', 1, 1, 0, 0.15, 0.8, 0, 0, 'motion'],
    ['spedupreverb', 'Sped Up + Reverb', 1.25, 1.1, 0, 0.3, 0, 0, 0, 'motion'],
    ['nightcorereverb', 'Nightcore Reverb', 1.32, 1.3, 0, 0.35, 0, 0, 0, 'motion'],
    ['daycoreecho', 'Daycore Echo', 0.72, 0.75, 0, 0.6, 0, 0, 0, 'motion'],
    ['sloworbit', 'Slow Stereo Orbit', 0.8, 0.9, 0, 0.3, 0.95, 0, 0, 'motion'],
    ['fastorbit', 'Fast Stereo Orbit', 1.2, 1.05, 0, 0.15, 0.95, 0, 0, 'motion'],
    ['deepbass', 'Deep Bass', 1, 1, 0.9, 0, 0, 0, 0, 'space'],
    ['softbass', 'Soft Bass', 1, 1, 0.25, 0, 0, 0, 0, 'space'],
    ['bassreverb', 'Bass + Reverb', 1, 1, 0.65, 0.45, 0, 0, 0, 'space'],
    ['subbass', 'Sub Bass', 1, 1, 1.15, 0, 0, 0, 0.15, 'space'],
    ['concerthall', 'Concert Hall', 1, 1, 0, 0.55, 0, 0, 0, 'space'],
    ['cathedral', 'Cathedral', 1, 1, 0, 0.92, 0, 0, 0, 'space'],
    ['smallroom', 'Small Room', 1, 1, 0, 0.18, 0, 0, 0, 'space'],
    ['deepspace', 'Deep Space', 1, 1, 0, 0.85, 0.4, 0, 0, 'space'],
    ['dreamy', 'Dreamy', 1, 1, 0, 0.45, 0, 0, 0.2, 'space'],
    ['nextroom', 'Next Room', 1, 1, 0, 0.18, 0, 0, 0.92, 'character'],
    ['underwater', 'Underwater', 1, 1, 0, 0, 0, 0, 0.85, 'character'],
    ['vintage', 'Vintage', 1, 1, 0, 0, 0, 0.15, 0.45, 'character'],
    ['distorted', 'Distorted', 1, 1, 0, 0, 0, 0.6, 0, 'character'],
    ['overdrive', 'Overdrive', 1, 1, 0, 0, 0, 0.35, 0, 'character'],
    ['extremedistortion', 'Extreme Distortion', 1, 1, 0, 0, 0, 0.95, 0, 'character'],
    ['darkedit', 'Dark Edit', 0.9, 0.9, 0.5, 0, 0, 0.25, 0, 'character'],
    ['gymedit', 'Gym Edit', 1.12, 1, 0.45, 0, 0, 0.1, 0, 'character'],
    ['vaporwave', 'Vaporwave', 0.8, 0.8, 0, 0.35, 0, 0, 0.35, 'character'],
    ['lofifilter', 'Lo-Fi Filter', 1, 1, 0, 0.12, 0, 0.08, 0.55, 'character'],
    ['cassettefilter', 'Cassette Filter', 1, 1, 0, 0, 0, 0.18, 0.65, 'character'],
    ['radiofilter', 'Radio Filter', 1, 1, 0, 0, 0, 0.3, 0.7, 'character']
  ];
  for (const [id, label, speed, pitch, bass, room, pan, drive, muffled, group] of ANDROID_PRESETS) {
    const low = clamp(Math.round(bass * 10), -12, 12);
    const extraFx = {};
    if (id === 'vintage') extraFx.vinyl = 0.35;
    if (id === 'lofifilter') extraFx.vinyl = 0.25;
    if (id === 'cassettefilter') extraFx.vinyl = 0.4;
    if (id === 'sloworbit' || id === 'fastorbit' || id === 'orbit8d') extraFx.width = 150;
    REMIX_PRESETS[id] = {
      speed: clamp(speed, 0.5, 2), eq: [low, 0, Math.round(low * 0.1)], transition: speed < 0.95 ? 'fade' : 'crossfade',
      tapePitch: pitch !== 1 && Math.abs(pitch - speed) <= 0.15, echo: id === 'daycoreecho' ? 0.35 : 0,
      reverb: clamp(room, 0, 1), eightD: pan > 0, karaoke: false,
      fx: { distortion: clamp(drive, 0, 1), radio: clamp(muffled, 0, 1), ...extraFx },
      note: label + ' — режим из мобильной версии Remix, адаптирован для ПК.'
    };
    PRESET_META.push({ id, label, group });
  }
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
      if (TRANSITIONS.includes(raw.transition)) state.transition = raw.transition;
      else if (raw.crossfade === false) state.transition = 'cut';
      if (typeof raw.remix === 'string' && Object.prototype.hasOwnProperty.call(REMIX_PRESETS, raw.remix)) state.remix = raw.remix;
      if (typeof raw.tapePitch === 'boolean') state.tapePitch = raw.tapePitch;
      if (typeof raw.eightD === 'boolean') state.eightD = raw.eightD;
      if (typeof raw.karaoke === 'boolean') state.karaoke = raw.karaoke;
      const ec = Number(raw.echo), rv = Number(raw.reverb);
      if (Number.isFinite(ec)) state.echo = clamp(ec, 0, 1);
      if (Number.isFinite(rv)) state.reverb = clamp(rv, 0, 1);
      if (raw.fx && typeof raw.fx === 'object') {
        const w = Number(raw.fx.width);
        if (Number.isFinite(w)) state.fx.width = clamp(Math.round(w), 0, 200);
        for (const k of ['chorus', 'flanger', 'phaser', 'tremolo', 'distortion', 'bitcrush', 'radio', 'vinyl', 'compressor']) {
          const v = Number(raw.fx[k]);
          if (Number.isFinite(v)) state.fx[k] = clamp(v, 0, 1);
        }
      }
    } catch (e) { /* localStorage may be unavailable */ }
  }
  function saveState() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) { /* ignore */ }
  }

  /* ---------- Web Audio graph ---------- */
  let actx = null, srcNode = null, low = null, mid = null, high = null, sweep = null, master = null, delay = null, feedback = null, wet = null, graphError = '';
  let panner = null, lfo = null, lfoGain = null, convolver = null, reverbGain = null, normalGain = null, karaokeGain = null, mainGate = null, analyser = null, vizData = null;
  const fxNodes = { oscs: [] };
  const vizVals = new Float32Array(28);
  function rampParam(param, value, instant) {
    if (!param) return;
    try {
      if (instant || !actx || actx.state !== 'running') param.value = value;
      else param.setTargetAtTime(value, actx.currentTime, 0.03);
    } catch (e) { try { param.value = value; } catch (e2) { /* ignore */ } }
  }
  function setGain(node, db, instant) {
    if (!node) return;
    rampParam(node.gain, Math.pow(10, db / 20), instant);
  }
  function makeImpulse(seconds, decay) {
    const rate = actx.sampleRate, len = Math.floor(rate * seconds), buf = actx.createBuffer(2, len, rate);
    for (let c = 0; c < 2; c++) {
      const data = buf.getChannelData(c);
      for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, decay);
    }
    return buf;
  }
  function applyEchoGraph(instant) { rampParam(wet ? wet.gain : null, state.echo * 0.85, instant); }
  function applyReverbGraph(instant) { rampParam(reverbGain ? reverbGain.gain : null, state.reverb * 1.1, instant); }
  function applyEightDGraph(instant) { rampParam(lfoGain ? lfoGain.gain : null, state.eightD ? 0.92 : 0, instant); if (!state.eightD && instant && panner) { try { panner.pan.value = 0; } catch (e) { /* ignore */ } } }
  function applyKaraokeGraph(instant) {
    rampParam(normalGain ? normalGain.gain : null, state.karaoke ? 0 : 1, instant);
    rampParam(karaokeGain ? karaokeGain.gain : null, state.karaoke ? 1 : 0, instant);
  }
  function buildVinylBuffer() {
    const rate = actx.sampleRate, len = Math.floor(rate * 3), buf = actx.createBuffer(1, len, rate), d = buf.getChannelData(0);
    let lp = 0;
    for (let i = 0; i < len; i++) {
      const w = Math.random() * 2 - 1;
      lp = lp * 0.72 + w * 0.28;
      let s = lp * 0.16;
      if (Math.random() < 0.00035) s += (Math.random() * 2 - 1) * 0.9;
      d[i] = clamp(s, -1, 1);
    }
    return buf;
  }
  function makeDistCurve(amt) {
    const n = 2048, c = new Float32Array(n), k = 1 + amt * 18, mix = amt, norm = Math.tanh(k);
    for (let i = 0; i < n; i++) { const x = i / (n - 1) * 2 - 1; c[i] = x * (1 - mix) + (Math.tanh(k * x) / norm) * mix; }
    return c;
  }
  function makeCrushCurve(amt) {
    const n = 2048, c = new Float32Array(n), levels = Math.max(2, Math.round(32 - amt * 27)), mix = amt;
    for (let i = 0; i < n; i++) { const x = i / (n - 1) * 2 - 1; c[i] = x * (1 - mix) + (Math.round(x * levels) / levels) * mix; }
    return c;
  }
  function buildFxChain() {
    const osc = (freq, type) => { const o = actx.createOscillator(); o.type = type || 'sine'; o.frequency.value = freq; fxNodes.oscs.push(o); return o; };
    fxNodes.tremGain = actx.createGain(); fxNodes.tremGain.gain.value = 1;
    fxNodes.tremDepth = actx.createGain(); fxNodes.tremDepth.gain.value = 0;
    fxNodes.tremLfo = osc(5.2); fxNodes.tremLfo.connect(fxNodes.tremDepth); fxNodes.tremDepth.connect(fxNodes.tremGain.gain);
    fxNodes.distortion = actx.createWaveShaper(); fxNodes.distortion.curve = makeDistCurve(0);
    fxNodes.bitcrush = actx.createWaveShaper(); fxNodes.bitcrush.curve = makeCrushCurve(0);
    fxNodes.radioIn = actx.createGain(); fxNodes.radioDry = actx.createGain(); fxNodes.radioDry.gain.value = 1; fxNodes.radioWet = actx.createGain(); fxNodes.radioWet.gain.value = 0; fxNodes.radioOut = actx.createGain();
    fxNodes.radioHP = actx.createBiquadFilter(); fxNodes.radioHP.type = 'highpass'; fxNodes.radioHP.frequency.value = 500; fxNodes.radioHP.Q.value = 0.7;
    fxNodes.radioLP = actx.createBiquadFilter(); fxNodes.radioLP.type = 'lowpass'; fxNodes.radioLP.frequency.value = 3200; fxNodes.radioLP.Q.value = 0.9;
    fxNodes.comp = actx.createDynamicsCompressor(); fxNodes.comp.threshold.value = 0; fxNodes.comp.ratio.value = 1; fxNodes.comp.knee.value = 0; fxNodes.comp.attack.value = 0.006; fxNodes.comp.release.value = 0.22;
    fxNodes.compMakeup = actx.createGain(); fxNodes.compMakeup.gain.value = 1;
    fxNodes.wSplit = actx.createChannelSplitter(2); fxNodes.wMerge = actx.createChannelMerger(2);
    fxNodes.wLL = actx.createGain(); fxNodes.wLR = actx.createGain(); fxNodes.wRL = actx.createGain(); fxNodes.wRR = actx.createGain();
    fxNodes.wLL.gain.value = 1; fxNodes.wRR.gain.value = 1; fxNodes.wLR.gain.value = 0; fxNodes.wRL.gain.value = 0;
    fxNodes.chorusIn = actx.createGain(); fxNodes.chorusDry = actx.createGain(); fxNodes.chorusOut = actx.createGain(); fxNodes.chorusWet = actx.createGain(); fxNodes.chorusWet.gain.value = 0;
    fxNodes.chorusDelay = actx.createDelay(0.1); fxNodes.chorusDelay.delayTime.value = 0.022;
    fxNodes.chorusLfo = osc(0.72); fxNodes.chorusLfoGain = actx.createGain(); fxNodes.chorusLfoGain.gain.value = 0.004; fxNodes.chorusLfo.connect(fxNodes.chorusLfoGain); fxNodes.chorusLfoGain.connect(fxNodes.chorusDelay.delayTime);
    fxNodes.flIn = actx.createGain(); fxNodes.flDry = actx.createGain(); fxNodes.flOut = actx.createGain(); fxNodes.flWet = actx.createGain(); fxNodes.flWet.gain.value = 0;
    fxNodes.flDelay = actx.createDelay(0.05); fxNodes.flDelay.delayTime.value = 0.004; fxNodes.flFeedback = actx.createGain(); fxNodes.flFeedback.gain.value = 0;
    fxNodes.flLfo = osc(0.27); fxNodes.flLfoGain = actx.createGain(); fxNodes.flLfoGain.gain.value = 0.002; fxNodes.flLfo.connect(fxNodes.flLfoGain); fxNodes.flLfoGain.connect(fxNodes.flDelay.delayTime);
    fxNodes.phIn = actx.createGain(); fxNodes.phDry = actx.createGain(); fxNodes.phOut = actx.createGain(); fxNodes.phWet = actx.createGain(); fxNodes.phWet.gain.value = 0;
    fxNodes.ap = [];
    for (let i = 0; i < 4; i++) { const f = actx.createBiquadFilter(); f.type = 'allpass'; f.frequency.value = 900 + i * 180; f.Q.value = 0.8; fxNodes.ap.push(f); }
    fxNodes.phLfo = osc(0.36); fxNodes.phLfoGain = actx.createGain(); fxNodes.phLfoGain.gain.value = 0; fxNodes.phLfo.connect(fxNodes.phLfoGain); for (const f of fxNodes.ap) fxNodes.phLfoGain.connect(f.frequency);
    fxNodes.vinylGain = actx.createGain(); fxNodes.vinylGain.gain.value = 0;
    try { const vs = actx.createBufferSource(); vs.buffer = buildVinylBuffer(); vs.loop = true; vs.connect(fxNodes.vinylGain); vs.start(); } catch (e) { /* ignore */ }
    panner.connect(fxNodes.tremGain); fxNodes.tremGain.connect(fxNodes.distortion); fxNodes.distortion.connect(fxNodes.bitcrush); fxNodes.bitcrush.connect(fxNodes.radioIn);
    fxNodes.radioIn.connect(fxNodes.radioDry); fxNodes.radioDry.connect(fxNodes.radioOut);
    fxNodes.radioIn.connect(fxNodes.radioHP); fxNodes.radioHP.connect(fxNodes.radioLP); fxNodes.radioLP.connect(fxNodes.radioWet); fxNodes.radioWet.connect(fxNodes.radioOut);
    fxNodes.radioOut.connect(fxNodes.comp); fxNodes.comp.connect(fxNodes.compMakeup); fxNodes.compMakeup.connect(fxNodes.wSplit);
    fxNodes.wSplit.connect(fxNodes.wLL, 0); fxNodes.wSplit.connect(fxNodes.wRL, 0); fxNodes.wSplit.connect(fxNodes.wLR, 1); fxNodes.wSplit.connect(fxNodes.wRR, 1);
    fxNodes.wLL.connect(fxNodes.wMerge, 0, 0); fxNodes.wLR.connect(fxNodes.wMerge, 0, 0); fxNodes.wRL.connect(fxNodes.wMerge, 0, 1); fxNodes.wRR.connect(fxNodes.wMerge, 0, 1);
    fxNodes.wMerge.connect(fxNodes.chorusIn);
    fxNodes.chorusIn.connect(fxNodes.chorusDry); fxNodes.chorusDry.connect(fxNodes.chorusOut);
    fxNodes.chorusIn.connect(fxNodes.chorusDelay); fxNodes.chorusDelay.connect(fxNodes.chorusWet); fxNodes.chorusWet.connect(fxNodes.chorusOut);
    fxNodes.chorusOut.connect(fxNodes.flIn);
    fxNodes.flIn.connect(fxNodes.flDry); fxNodes.flDry.connect(fxNodes.flOut);
    fxNodes.flIn.connect(fxNodes.flDelay); fxNodes.flDelay.connect(fxNodes.flFeedback); fxNodes.flFeedback.connect(fxNodes.flDelay); fxNodes.flDelay.connect(fxNodes.flWet); fxNodes.flWet.connect(fxNodes.flOut);
    fxNodes.flOut.connect(fxNodes.phIn);
    fxNodes.phIn.connect(fxNodes.phDry); fxNodes.phDry.connect(fxNodes.phOut);
    fxNodes.phIn.connect(fxNodes.ap[0]); fxNodes.ap[0].connect(fxNodes.ap[1]); fxNodes.ap[1].connect(fxNodes.ap[2]); fxNodes.ap[2].connect(fxNodes.ap[3]); fxNodes.ap[3].connect(fxNodes.phWet); fxNodes.phWet.connect(fxNodes.phOut);
    fxNodes.phOut.connect(master);
    fxNodes.vinylGain.connect(master);
    for (const o of fxNodes.oscs) { try { o.start(); } catch (e) { /* ignore */ } }
    fxNodes.built = true;
  }
  function applyFxGraph(instant) {
    if (!actx || !fxNodes.built) return;
    const fx = state.fx;
    rampParam(fxNodes.tremDepth ? fxNodes.tremDepth.gain : null, fx.tremolo * 0.45, instant);
    rampParam(fxNodes.tremGain ? fxNodes.tremGain.gain : null, 1 - fx.tremolo * 0.45, instant);
    try { if (fxNodes.distortion) fxNodes.distortion.curve = makeDistCurve(fx.distortion); } catch (e) { /* ignore */ }
    try { if (fxNodes.bitcrush) fxNodes.bitcrush.curve = makeCrushCurve(fx.bitcrush); } catch (e) { /* ignore */ }
    rampParam(fxNodes.radioWet ? fxNodes.radioWet.gain : null, fx.radio, instant);
    rampParam(fxNodes.radioDry ? fxNodes.radioDry.gain : null, 1 - fx.radio * 0.8, instant);
    if (fxNodes.radioHP) { try { fxNodes.radioHP.frequency.value = 400 + fx.radio * 1200; } catch (e) { /* ignore */ } }
    if (fxNodes.radioLP) { try { fxNodes.radioLP.frequency.value = 5000 - fx.radio * 3300; } catch (e) { /* ignore */ } }
    if (fxNodes.comp) {
      try { fxNodes.comp.threshold.value = -fx.compressor * 28; fxNodes.comp.ratio.value = fx.compressor > 0 ? 2 + fx.compressor * 8 : 1; fxNodes.comp.knee.value = fx.compressor > 0 ? 8 : 0; } catch (e) { /* ignore */ }
    }
    rampParam(fxNodes.compMakeup ? fxNodes.compMakeup.gain : null, 1 + fx.compressor * 0.4, instant);
    const w = fx.width / 100, a = (1 + w) / 2, b = (1 - w) / 2;
    rampParam(fxNodes.wLL ? fxNodes.wLL.gain : null, a, instant); rampParam(fxNodes.wRR ? fxNodes.wRR.gain : null, a, instant);
    rampParam(fxNodes.wLR ? fxNodes.wLR.gain : null, b, instant); rampParam(fxNodes.wRL ? fxNodes.wRL.gain : null, b, instant);
    rampParam(fxNodes.chorusWet ? fxNodes.chorusWet.gain : null, fx.chorus * 0.65, instant);
    rampParam(fxNodes.chorusLfoGain ? fxNodes.chorusLfoGain.gain : null, 0.002 + fx.chorus * 0.004, instant);
    rampParam(fxNodes.flWet ? fxNodes.flWet.gain : null, fx.flanger * 0.8, instant);
    rampParam(fxNodes.flFeedback ? fxNodes.flFeedback.gain : null, fx.flanger * 0.5, instant);
    rampParam(fxNodes.flLfoGain ? fxNodes.flLfoGain.gain : null, 0.0008 + fx.flanger * 0.002, instant);
    rampParam(fxNodes.phWet ? fxNodes.phWet.gain : null, fx.phaser * 0.7, instant);
    rampParam(fxNodes.phLfoGain ? fxNodes.phLfoGain.gain : null, fx.phaser * 700, instant);
    rampParam(fxNodes.vinylGain ? fxNodes.vinylGain.gain : null, fx.vinyl * 0.22, instant);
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
      sweep = actx.createBiquadFilter(); sweep.type = 'lowpass'; sweep.frequency.value = 20000; sweep.Q.value = 0.7;
      panner = actx.createStereoPanner(); panner.pan.value = 0;
      master = actx.createGain(); master.gain.value = 1;
      lfo = actx.createOscillator(); lfo.type = 'sine'; lfo.frequency.value = 0.12;
      lfoGain = actx.createGain(); lfoGain.gain.value = state.eightD ? 0.92 : 0;
      lfo.connect(lfoGain); lfoGain.connect(panner.pan); try { lfo.start(); } catch (e) { /* ignore */ }
      delay = actx.createDelay(1); delay.delayTime.value = 0.26;
      feedback = actx.createGain(); feedback.gain.value = 0.34;
      wet = actx.createGain(); wet.gain.value = state.echo * 0.85;
      low.connect(mid); mid.connect(high); high.connect(sweep); sweep.connect(panner); master.connect(actx.destination);
      sweep.connect(delay); delay.connect(feedback); feedback.connect(delay); delay.connect(wet); wet.connect(actx.destination);
      convolver = actx.createConvolver(); convolver.buffer = makeImpulse(2.4, 2.6);
      reverbGain = actx.createGain(); reverbGain.gain.value = state.reverb * 1.1;
      sweep.connect(convolver); convolver.connect(reverbGain); reverbGain.connect(master);
      normalGain = actx.createGain(); normalGain.gain.value = state.karaoke ? 0 : 1;
      karaokeGain = actx.createGain(); karaokeGain.gain.value = state.karaoke ? 1 : 0;
      mainGate = actx.createGain(); mainGate.gain.value = 1; mainGate.connect(low);
      const splitter = actx.createChannelSplitter(2), ksL = actx.createGain(), ksR = actx.createGain(), kmerge = actx.createChannelMerger(1);
      ksL.gain.value = 1; ksR.gain.value = -1;
      srcNode = actx.createMediaElementSource(audio);
      srcNode.connect(normalGain); normalGain.connect(mainGate);
      try { srcNode.connect(splitter); splitter.connect(ksL, 0); splitter.connect(ksR, 1); ksL.connect(kmerge, 0, 0); ksR.connect(kmerge, 0, 0); kmerge.connect(karaokeGain); karaokeGain.connect(mainGate); } catch (e) { /* karaoke path optional */ }
      analyser = actx.createAnalyser(); analyser.fftSize = 256; analyser.smoothingTimeConstant = 0.8; analyser.minDecibels = -85; analyser.maxDecibels = -15;
      vizData = new Uint8Array(analyser.frequencyBinCount);
      master.connect(analyser);
      const vizSink = actx.createGain(); vizSink.gain.value = 0; analyser.connect(vizSink); vizSink.connect(actx.destination);
      setGain(low, state.eq.low, true); setGain(mid, state.eq.mid, true); setGain(high, state.eq.high, true);
      buildFxChain(); applyFxGraph(true);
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
  function clearRemixPreset() {
    if (!state.remix) return;
    state.remix = '';
    renderRemixPresets();
  }
  for (const [key, inputId] of [['low', 'eqLow'], ['mid', 'eqMid'], ['high', 'eqHigh']]) {
    const inp = $(inputId);
    if (!inp) continue;
    inp.addEventListener('input', () => {
      state.eq[key] = clamp(Number(inp.value), -12, 12);
      state.eq.preset = 'custom';
      clearRemixPreset();
      renderEq(); applyEq(false); saveState();
    });
  }
  document.querySelectorAll('#eqPresets button').forEach(b => b.addEventListener('click', () => {
    const preset = b.dataset.preset, v = EQ_PRESETS[preset];
    if (!v) return;
    state.eq = { low: v[0], mid: v[1], high: v[2], preset };
    clearRemixPreset();
    renderEq(); applyEq(false); saveState();
  }));

  /* ---------- speed (pitch preserved) ---------- */
  function applySpeed() {
    try {
      audio.defaultPlaybackRate = state.speed;
      audio.playbackRate = state.speed;
      const preserve = !state.tapePitch;
      audio.preservesPitch = preserve;
      if ('webkitPreservesPitch' in audio) audio.webkitPreservesPitch = preserve;
    } catch (e) { /* ignore */ }
  }
  function renderSpeed() {
    const inp = $('speed'), out = $('speedOut');
    if (inp) inp.value = String(state.speed);
    if (out) out.textContent = fmtSpeed(state.speed);
    document.querySelectorAll('#speedPresets button').forEach(b => b.setAttribute('aria-pressed', String(Math.abs(Number(b.dataset.speed) - state.speed) < 0.001)));
    syncQuickControls();
  }
  function setSpeed(v, save) {
    const n = Number(v);
    if (!Number.isFinite(n)) return;
    state.speed = clamp(Math.round(n * 100) / 100, 0.5, 2);
    applySpeed(); renderSpeed();
    if (save !== false) saveState();
  }
  if ($('speed')) $('speed').addEventListener('input', () => { clearRemixPreset(); setSpeed($('speed').value); });
  document.querySelectorAll('#speedPresets button').forEach(b => b.addEventListener('click', () => { clearRemixPreset(); setSpeed(Number(b.dataset.speed)); }));
  if ($('speedReset')) $('speedReset').addEventListener('click', () => { clearRemixPreset(); setSpeed(1); });

  /* ---------- effects UI ---------- */
  function renderEffects() {
    if ($('tapePitch')) $('tapePitch').checked = state.tapePitch;
    if ($('eightD')) $('eightD').checked = state.eightD;
    if ($('karaokeMode')) $('karaokeMode').checked = state.karaoke;
    if ($('reverb')) $('reverb').value = String(Math.round(state.reverb * 100));
    if ($('reverbOut')) $('reverbOut').textContent = Math.round(state.reverb * 100) + '%';
    if ($('echoLevel')) $('echoLevel').value = String(Math.round(state.echo * 100));
    if ($('echoOut')) $('echoOut').textContent = Math.round(state.echo * 100) + '%';
    renderFxRack();
  }
  if ($('tapePitch')) $('tapePitch').addEventListener('change', () => { state.tapePitch = !!$('tapePitch').checked; clearRemixPreset(); applySpeed(); saveState(); });
  if ($('eightD')) $('eightD').addEventListener('change', () => { state.eightD = !!$('eightD').checked; clearRemixPreset(); applyEightDGraph(false); saveState(); });
  if ($('karaokeMode')) $('karaokeMode').addEventListener('change', () => { state.karaoke = !!$('karaokeMode').checked; clearRemixPreset(); applyKaraokeGraph(false); saveState(); toast(state.karaoke ? 'Караоке: вокал в центре вычитается' : 'Караоке выключено'); });
  if ($('reverb')) $('reverb').addEventListener('input', () => { state.reverb = clamp(Number($('reverb').value) / 100, 0, 1); clearRemixPreset(); renderEffects(); applyReverbGraph(false); saveState(); });
  if ($('echoLevel')) $('echoLevel').addEventListener('input', () => { state.echo = clamp(Number($('echoLevel').value) / 100, 0, 1); clearRemixPreset(); renderEffects(); if (!fadeTimer) applyEchoGraph(false); saveState(); });

  /* ---------- FX rack: one-click tiles + compact parameter inspector ---------- */
  const fxInspRows = {};
  function buildFxInspector() {
    const box = $('fxInspector'); if (!box) return;
    for (const def of FX_DEFS) {
      if (def.kind !== 'range') continue;
      const row = document.createElement('label'); row.className = 'fx-slider-row'; row.hidden = true;
      const name = document.createElement('span'); name.textContent = def.name;
      const input = document.createElement('input'); input.type = 'range'; input.dataset.fxParam = def.id;
      input.min = '0'; input.max = def.id === 'width' ? '200' : '100'; input.step = '5'; input.value = String(fxToUI(def));
      input.setAttribute('aria-label', def.name);
      const out = document.createElement('output');
      row.append(name, input, out); box.append(row);
      fxInspRows[def.id] = { row, input, out };
      input.addEventListener('input', () => { def.set(fxFromUI(def, input.value)); fxAfterChange(def.id); });
    }
  }
  function fxAfterChange(id) {
    clearRemixPreset();
    if (id === 'reverb') applyReverbGraph(false);
    else if (id === 'echo') { if (!fadeTimer) applyEchoGraph(false); }
    else if (id === 'eightD') applyEightDGraph(false);
    else if (id === 'karaoke') applyKaraokeGraph(false);
    applyFxGraph(false);
    renderEffects(); saveState();
  }
  function renderFxRack() {
    const grid = $('fxGrid');
    if (grid) grid.querySelectorAll('input[data-fx]').forEach(inp => {
      const def = FX_BY_ID[inp.dataset.fx]; if (!def) return;
      const on = fxIsOn(def);
      inp.checked = on;
      const tile = inp.closest('.fx-tile'); if (tile) tile.classList.toggle('on', on);
    });
    const pop = $('fxGrid');
    if (pop) pop.querySelectorAll('[data-fx-quick]').forEach(btn => {
      const def = FX_BY_ID[btn.dataset.fxQuick]; if (!def) return;
      const on = fxIsOn(def); btn.classList.toggle('on', on); btn.setAttribute('aria-pressed', String(on));
    });
    const cnt = $('fxOnCount'), sfc = $('soundFxCount');
    const activeFx = String(FX_DEFS.filter(fxIsOn).length);
    if (cnt) cnt.textContent = activeFx;
    if (sfc) sfc.textContent = activeFx;
    syncQuickControls();
    let any = false;
    for (const def of FX_DEFS) {
      const r = fxInspRows[def.id]; if (!r) continue;
      const on = fxIsOn(def); r.row.hidden = !on; if (!on) continue;
      any = true;
      const val = String(fxToUI(def));
      if (document.activeElement !== r.input) r.input.value = val;
      r.out.textContent = val + '%';
    }
    if ($('fxInspHint')) $('fxInspHint').hidden = any;
  }
  function fxToggle(id, on) {
    const def = FX_BY_ID[id]; if (!def) return;
    const target = on ? (def.on !== undefined ? def.on : 1) : (def.neutral !== undefined ? def.neutral : 0);
    def.set(target);
    fxAfterChange(id);
  }
  function resetAllFx() {
    state.echo = 0; state.reverb = 0; state.eightD = false; state.karaoke = false;
    state.fx = { width: 100, chorus: 0, flanger: 0, phaser: 0, tremolo: 0, distortion: 0, bitcrush: 0, radio: 0, vinyl: 0, compressor: 0 };
    applyEchoGraph(false); applyReverbGraph(false); applyEightDGraph(false); applyKaraokeGraph(false); applyFxGraph(false);
    renderEffects(); saveState();
  }
  buildFxInspector();
  document.querySelectorAll('#fxGrid input[data-fx]').forEach(inp => {
    inp.addEventListener('change', () => {
      const id = inp.dataset.fx;
      if (id === 'eightD' || id === 'karaoke') { renderFxRack(); return; }
      fxToggle(id, inp.checked);
    });
  });
  document.querySelectorAll('#fxGrid [data-fx-quick]').forEach(btn => btn.addEventListener('click', () => {
    const id = btn.dataset.fxQuick, def = FX_BY_ID[id];
    if (def) fxToggle(id, !fxIsOn(def));
  }));
  if ($('fxReset')) $('fxReset').addEventListener('click', () => { resetAllFx(); clearRemixPreset(); toast('Эффекты сброшены'); });

  /* ---------- remix presets ---------- */
  function renderRemixPresets() {
    document.querySelectorAll('#remixPresets button').forEach(b => { const m = quickMeta(b.dataset.remix); b.setAttribute('aria-pressed', String(b.dataset.remix === state.remix)); if (m && b.dataset.iconSet !== '1') { b.dataset.iconSet = '1'; b.textContent = quickIcon(m) + ' ' + m.label; } });
    const note = $('remixNote');
    if (note) note.textContent = REMIX_PRESETS[state.remix] ? REMIX_PRESETS[state.remix].note : 'Готовые сочетания скорости, эквалайзера, эффектов и перехода — можно докрутить вручную.';
    renderQuickModesActive();
  }
  function applyTransitionUI() {
    if ($('transition')) $('transition').value = state.transition;
  }
  function applyRemixPreset(name) {
    const p = REMIX_PRESETS[name];
    if (!p) return;
    state.remix = name;
    state.eq = { low: p.eq[0], mid: p.eq[1], high: p.eq[2], preset: name === 'original' ? 'flat' : name === 'bass' ? 'bass' : 'custom' };
    state.speed = clamp(Number(p.speed) || 1, 0.5, 2);
    state.transition = p.transition;
    state.tapePitch = !!p.tapePitch;
    state.echo = clamp(Number(p.echo) || 0, 0, 1);
    state.reverb = clamp(Number(p.reverb) || 0, 0, 1);
    state.eightD = !!p.eightD;
    state.karaoke = !!p.karaoke;
    const pf = p.fx || {};
    for (const k of FX_KEYS) state.fx[k] = clamp(Number(pf[k]) || 0, 0, 1);
    state.fx.width = Number.isFinite(Number(pf.width)) ? clamp(Number(pf.width), 0, 200) : 100;
    applyEq(false); applySpeed(); applyEchoGraph(false); applyReverbGraph(false); applyEightDGraph(false); applyKaraokeGraph(false); applyFxGraph(false);
    renderEq(); renderSpeed(); renderEffects(); applyTransitionUI(); renderRemixPresets(); renderQuickModesActive(); saveState();
  }
  (function ensureExtraPresetButtons() {
    const box = $('remixPresets'); if (!box) return;
    for (const meta of PRESET_META) {
      if (box.querySelector('button[data-remix="' + meta.id + '"]')) continue;
      const b = document.createElement('button'); b.type = 'button'; b.dataset.remix = meta.id; b.setAttribute('aria-pressed', 'false'); b.textContent = meta.label; box.append(b);
    }
  })();
  document.querySelectorAll('#remixPresets button').forEach(b => b.addEventListener('click', () => applyRemixPreset(b.dataset.remix)));

  /* ---------- quick modes on the main panel (one click, no studio needed) ---------- */
  const QUICK_KEY = 'remix.pc.quickmodes', QUICK_VER_KEY = 'remix.pc.quickmodes.v', QUICK_VERSION = '2';
  const DEFAULT_QUICK_MODES = ['original', 'nightcore', 'slowed', 'slowedreverb', 'bass', 'eightd', 'karaoke', 'lofi', 'dream'];
  function quickOrder(id) { const d = DEFAULT_QUICK_MODES.indexOf(id); if (d >= 0) return d; return 1000 + PRESET_META.findIndex(x => x.id === id); }
  let quickModes = [];
  try { const q = JSON.parse(localStorage.getItem(QUICK_KEY) || 'null'); if (Array.isArray(q)) quickModes = q.filter(id => REMIX_PRESETS[id]); } catch (e) { /* ignore */ }
  if (!quickModes.length) quickModes = DEFAULT_QUICK_MODES.slice();
  try {
    if (localStorage.getItem(QUICK_VER_KEY) !== QUICK_VERSION) {
      // one-time migration for existing profiles: add the ready "Slowed + Reverb" mode to the bar
      if (!quickModes.includes('slowedreverb')) {
        const at = quickModes.indexOf('slowed');
        if (at >= 0) quickModes.splice(at + 1, 0, 'slowedreverb'); else quickModes.push('slowedreverb');
      }
      localStorage.setItem(QUICK_VER_KEY, QUICK_VERSION);
      saveQuickModes();
    }
  } catch (e) { /* ignore */ }
  quickModes.sort((a, b) => quickOrder(a) - quickOrder(b));
  function saveQuickModes() { try { localStorage.setItem(QUICK_KEY, JSON.stringify(quickModes)); } catch (e) { /* ignore */ } }
  function quickMeta(id) { return PRESET_META.find(m => m.id === id); }
  function setModeContent(el, icon, text) {
    if (!el) return;
    el.replaceChildren();
    const ic = document.createElement('span'); ic.className = 'quick-ico'; ic.setAttribute('aria-hidden', 'true'); ic.textContent = icon;
    const tx = document.createElement('span'); tx.textContent = text;
    el.append(ic, tx);
  }
  function renderQuickModesActive() {
    document.querySelectorAll('#quickModeList .quick-chip').forEach(b => { const on = state.remix === b.dataset.quickMode; b.setAttribute('aria-pressed', String(on)); b.classList.toggle('on', on); });
    const act = $('quickModeActive');
    if (act) {
      const m = state.remix ? quickMeta(state.remix) : null;
      setModeContent(act, m ? quickIcon(m) : '🎛️', state.remix ? (m ? m.label : state.remix) : 'Свой режим');
      act.classList.toggle('custom', !state.remix || !quickModes.includes(state.remix));
    }
  }
  function renderQuickModes() {
    const list = $('quickModeList'); if (!list) return;
    list.replaceChildren();
    for (const id of quickModes) {
      const m = quickMeta(id); if (!m || !REMIX_PRESETS[id]) continue;
      const b = document.createElement('button'); b.type = 'button'; b.className = 'quick-chip'; b.dataset.quickMode = id; b.dataset.label = m.label; b.title = 'Режим: ' + m.label;
      setModeContent(b, quickIcon(m), m.label);
      b.addEventListener('click', () => applyRemixPreset(id));
      list.append(b);
    }
    const add = document.createElement('button');
    add.type = 'button'; add.className = 'quick-add'; add.textContent = '＋'; add.title = 'Добавить или убрать режимы в этой строке'; add.setAttribute('aria-label', 'Добавить режимы в строку');
    add.addEventListener('click', openQuickEditor);
    list.append(add);
    renderQuickModesActive();
  }
  function buildQuickModesEditor() {
    const grid = $('quickModesGrid'); if (!grid) return;
    grid.replaceChildren();
    for (const g of ['base', 'speed', 'slow', 'space', 'character', 'motion']) {
      const metas = PRESET_META.filter(m => m.group === g); if (!metas.length) continue;
      const sec = document.createElement('div'); sec.className = 'quickmodes-group';
      const h = document.createElement('span'); h.className = 'fx-cat-title'; h.textContent = PRESET_GROUPS[g];
      const box = document.createElement('div'); box.className = 'quickmodes-chips';
      for (const m of metas) {
        const label = document.createElement('label'); label.className = 'pin-chip' + (quickModes.includes(m.id) ? ' on' : '');
        const inp = document.createElement('input'); inp.type = 'checkbox'; inp.dataset.pin = m.id; inp.checked = quickModes.includes(m.id);
        inp.addEventListener('change', () => {
          if (inp.checked) { if (!quickModes.includes(m.id)) quickModes.push(m.id); }
          else {
            quickModes = quickModes.filter(x => x !== m.id);
            if (!quickModes.length) { quickModes = [m.id]; inp.checked = true; toast('Хотя бы один режим должен остаться на панели', true); }
          }
          quickModes.sort((a, b) => quickOrder(a) - quickOrder(b));
          label.classList.toggle('on', inp.checked); saveQuickModes(); renderQuickModes();
        });
        const span = document.createElement('span'); span.textContent = quickIcon(m) + ' ' + m.label; label.append(inp, span); box.append(label);
      }
      sec.append(h, box); grid.append(sec);
    }
  }
  function openQuickEditor() { buildQuickModesEditor(); const m = $('quickModesModal'); if (m) m.hidden = false; const c = $('quickModesClose'); if (c) c.focus({ preventScroll: true }); }
  function closeQuickEditor() { const m = $('quickModesModal'); if (m) m.hidden = true; }
  function openStudioFx() {
    const st = $('studio'); if (st && st.hidden) setStudio(true);
    const tabs = $('studioTabs'), tr = $('studioTrack');
    if (tabs && tr) {
      tabs.querySelectorAll('button[data-tab]').forEach((b, i) => b.setAttribute('aria-selected', String(i === 0)));
      try { tr.scrollTo({ left: 0, behavior: 'smooth' }); } catch (e) { tr.scrollLeft = 0; }
    }
  }
  function syncQuickControls() {
    const rb = $('quickReverbBtn');
    if (!rb) return;
    const on = state.reverb > 0.001;
    rb.classList.toggle('on', on);
    rb.setAttribute('aria-pressed', String(on));
    rb.title = on ? 'Реверб: ' + Math.round(state.reverb * 100) + '% — клик, чтобы выключить' : 'Реверб выключен — клик, чтобы включить 35%';
  }
  if ($('quickReverbBtn')) $('quickReverbBtn').addEventListener('click', () => {
    const on = state.reverb > 0.001;
    state.reverb = on ? 0 : 0.35;
    clearRemixPreset(); applyReverbGraph(false); renderEffects(); saveState();
  });
  if ($('quickModesEdit')) $('quickModesEdit').addEventListener('click', openQuickEditor);
  if ($('quickFxBtn')) $('quickFxBtn').addEventListener('click', openStudioFx);
  if ($('quickModesClose')) $('quickModesClose').addEventListener('click', closeQuickEditor);
  if ($('quickModesDone')) $('quickModesDone').addEventListener('click', closeQuickEditor);
  document.addEventListener('keydown', e => { if (e.code === 'Escape' && $('quickModesModal') && !$('quickModesModal').hidden) { e.preventDefault(); e.stopImmediatePropagation(); closeQuickEditor(); } }, true);

  /* ---------- transitions between tracks ---------- */
  function setSweep(freq, dur) {
    if (!actx || !sweep) return;
    try {
      const now = actx.currentTime, p = sweep.frequency;
      p.cancelScheduledValues(now);
      p.setValueAtTime(Math.max(40, p.value), now);
      const target = Math.max(40, freq);
      if (dur <= 0) p.setValueAtTime(target, now);
      else p.exponentialRampToValueAtTime(target, now + dur);
    } catch (e) { /* ignore */ }
  }
  function pulseEcho() {
    if (!actx || !wet) return;
    try {
      const now = actx.currentTime, g = wet.gain, base = state.echo * 0.85, peak = Math.max(0.62, base);
      g.cancelScheduledValues(now);
      g.setValueAtTime(base, now);
      g.linearRampToValueAtTime(peak, now + 0.04);
      g.linearRampToValueAtTime(base, now + 0.95);
    } catch (e) { /* ignore */ }
  }
  function resetEffects() {
    setSweep(20000, 0);
    applyEchoGraph(true);
    applySpeed();
  }
  let tailsActive = 0;
  function startCrossfadeTail() {
    try {
      if (!actx || !audio.src) return;
      // With stems active the main mix is muted via mainGate; a full-track tail would leak over the stems.
      if (stemActive) return;
      const tail = new Audio();
      tail.src = audio.src;
      tail.preload = 'auto';
      const pos = audio.currentTime, rate = audio.playbackRate, vol = audio.muted ? 0 : audio.volume;
      tail.volume = vol;
      tail.playbackRate = rate;
      try { tail.preservesPitch = audio.preservesPitch; } catch (e) { /* ignore */ }
      try { tail.currentTime = pos; } catch (e) { /* ignore */ }
      let ts = null, tg = null;
      try { ts = actx.createMediaElementSource(tail); tg = actx.createGain(); tg.gain.value = 1; ts.connect(tg); tg.connect(actx.destination); } catch (e) { ts = null; tg = null; }
      const dur = 1.2;
      if (tg) {
        try { const now = actx.currentTime, g = tg.gain; g.cancelScheduledValues(now); g.setValueAtTime(1, now); g.linearRampToValueAtTime(0, now + dur); } catch (e) { /* ignore */ }
      }
      tail.play().catch(() => {});
      tailsActive++;
      let done = false;
      const cleanup = () => {
        if (done) return;
        done = true;
        tailsActive = Math.max(0, tailsActive - 1);
        try { tail.pause(); tail.removeAttribute('src'); tail.load(); } catch (e) { /* ignore */ }
        try { if (ts) ts.disconnect(); if (tg) tg.disconnect(); } catch (e) { /* ignore */ }
      };
      const timer = setTimeout(cleanup, (dur + 0.25) * 1000);
      tail.addEventListener('ended', () => { clearTimeout(timer); cleanup(); }, { once: true });
    } catch (e) { /* crossfade tail is best-effort */ }
  }
  function vinylStop(token) {
    try {
      audio.preservesPitch = false;
      if ('webkitPreservesPitch' in audio) audio.webkitPreservesPitch = false;
    } catch (e) { /* ignore */ }
    const start = performance.now(), from = state.speed, dur = 250;
    const step = now => {
      if (token !== fadeToken) return;
      const k = Math.min(1, (now - start) / dur), ease = k * k;
      try { audio.playbackRate = Math.max(0.08, from * (1 - ease * 0.92)); } catch (e) { /* ignore */ }
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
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
    if (!fadeTimer) { return; }
    clearTimeout(fadeTimer); fadeTimer = null;
    fadeToken++;
    const idx = pendingIndex; pendingIndex = null;
    resetEffects();
    if (runPending && idx != null && origPlayTrack) { fadeTo(1, 0.02); origPlayTrack.call(window, idx); }
    else fadeTo(1, 0.04);
  }
  function installCrossfade() {
    if (typeof window.playTrack !== 'function' || window.playTrack.__remixStudio) return;
    origPlayTrack = window.playTrack;
    const wrapped = function (i) {
      const tr = TRANSITIONS.includes(state.transition) ? state.transition : 'fade';
      if (tr === 'cut' || !actx || !master || origPlayTrack == null) return origPlayTrack.apply(this, arguments);
      const current = waveId;
      const switching = current != null && !audio.paused && !audio.ended && String(i) !== String(current);
      if (!switching) return origPlayTrack.apply(this, arguments);
      if (tr === 'crossfade') {
        if (fadeTimer) { clearTimeout(fadeTimer); fadeTimer = null; pendingIndex = null; }
        fadeToken++;
        resetEffects();
        startCrossfadeTail();
        try { const now = actx.currentTime, g = master.gain; g.cancelScheduledValues(now); g.setValueAtTime(0.45, now); } catch (e) { /* ignore */ }
        applySpeed();
        return origPlayTrack.apply(this, arguments);
      }
      if (fadeTimer) { clearTimeout(fadeTimer); fadeTimer = null; }
      fadeToken++;
      const token = fadeToken;
      pendingIndex = i;
      resetEffects();
      if (tr === 'echo') { pulseEcho(); fadeTo(0, 0.08); }
      else if (tr === 'filter') { setSweep(320, 0.16); fadeTo(0, 0.16); }
      else if (tr === 'vinyl') { fadeTo(0, 0.25); vinylStop(token); }
      else { fadeTo(0, 0.13); }
      fadeTimer = setTimeout(() => {
        fadeTimer = null;
        if (token !== fadeToken) return;
        const idx = pendingIndex; pendingIndex = null;
        if (idx == null) return;
        if (audio.paused) { resetEffects(); fadeTo(1, 0.03); return; }
        applySpeed();
        origPlayTrack.call(window, idx);
      }, TRANSITION_MS[tr] || 140);
    };
    wrapped.__remixStudio = true;
    window.playTrack = wrapped;
  }
  if ($('transition')) {
    $('transition').addEventListener('change', () => {
      const v = $('transition').value;
      if (!TRANSITIONS.includes(v)) return;
      state.transition = v;
      clearRemixPreset();
      saveState();
      if (!fadeTimer) { resetEffects(); fadeTo(1, 0); }
      if (!TRANSITIONS.includes(v)) return;
      cancelPendingFade(true);
    });
  }

  /* ---------- waveform + audio features ---------- */
  const waveBox = $('waveBox'), wave = $('wave'), waveMsg = $('waveMsg'), waveTip = $('waveTip');
  const waveCache = new Map(), waveFeatures = new Map(), featurePromises = new Map();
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
  function analyzeAudioBuffer(buf) {
    const sr = buf.sampleRate, ch = buf.getChannelData(0), len = buf.length;
    const maxLen = Math.min(len, Math.floor(sr * 120));
    const step = Math.max(1, Math.floor(sr / 22050));
    let sumsq = 0, zc = 0, prev = 0, cnt = 0;
    for (let i = 0; i < maxLen; i += step) {
      const v = ch[i];
      sumsq += v * v;
      if ((v >= 0) !== (prev >= 0)) zc++;
      prev = v; cnt++;
    }
    const rms = Math.sqrt(sumsq / Math.max(1, cnt));
    const zcr = zc / Math.max(1, cnt);
    const fps = 50, hop = Math.max(1, Math.floor(sr / fps));
    const frames = Math.min(Math.floor(maxLen / hop), fps * 120);
    const env = new Float32Array(frames);
    let mean = 0;
    for (let f = 0; f < frames; f++) {
      const s = f * hop, n = Math.min(hop, maxLen - s);
      let acc = 0, c2 = 0;
      for (let i = 0; i < n; i += 4) { acc += Math.abs(ch[s + i]); c2++; }
      env[f] = acc / Math.max(1, c2); mean += env[f];
    }
    mean /= Math.max(1, frames);
    const onset = new Float32Array(frames);
    for (let f = 1; f < frames; f++) {
      const d = env[f] - env[f - 1];
      onset[f] = d > 0 ? Math.max(0, d - mean * 0.02) : 0;
    }
    let bestLag = 0, bestVal = 0, totalVal = 0;
    for (let lag = 15; lag <= 75; lag++) {
      let s = 0;
      for (let f = 0; f + lag < frames; f++) s += onset[f] * onset[f + lag];
      if (s > bestVal) { bestVal = s; bestLag = lag; }
      totalVal += s;
    }
    let bpm = bestLag ? 60 * fps / bestLag : 0;
    while (bpm > 0 && bpm < 70) bpm *= 2;
    while (bpm > 180) bpm /= 2;
    const confidence = totalVal > 0 ? clamp((bestVal / (totalVal / 61) - 1) / 3, 0, 1) : 0;
    const energy = clamp(rms / 0.22, 0, 1);
    const brightness = clamp(zcr / 0.18, 0, 1);
    const dance = clamp((energy * 0.6 + brightness * 0.2) * clamp(1 - Math.abs(bpm - 115) / 120, 0, 1), 0, 1);
    const r2 = x => Math.round(x * 100) / 100;
    return { bpm: Math.round(bpm), confidence: r2(confidence), energy: r2(energy), brightness: r2(brightness), dance: r2(dance), duration: Math.round(buf.duration * 10) / 10 };
  }
  async function decodeTrack(id, signal) {
    const r = await fetch('api/audio/' + id, { signal });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const data = await r.arrayBuffer();
    return await actx.decodeAudioData(data);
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
        const decoded = await decodeTrack(id, ac.signal);
        if (token !== waveReq) return;
        const peaks = computePeaks(decoded, WAVE_BUCKETS);
        if (!waveFeatures.has(id)) waveFeatures.set(id, analyzeAudioBuffer(decoded));
        waveCache.set(id, peaks);
        if (waveCache.size > 24) waveCache.delete(waveCache.keys().next().value);
        wavePeaks = peaks; waveState = 'ready'; setWaveMsg(''); drawWave();
      } catch (err) {
        if (token !== waveReq || (err && err.name === 'AbortError')) return;
        waveState = 'error'; wavePeaks = null; setWaveMsg('Волна недоступна для этого файла'); drawWave();
      }
    })();
  }
  async function ensureFeatures(id) {
    if (waveFeatures.has(id)) return waveFeatures.get(id);
    if (featurePromises.has(id)) return featurePromises.get(id);
    ensureGraph();
    if (!actx) throw new Error('Web Audio API недоступен');
    const p = (async () => {
      const decoded = await decodeTrack(id);
      const f = analyzeAudioBuffer(decoded);
      waveFeatures.set(id, f);
      if (!waveCache.has(id)) waveCache.set(id, computePeaks(decoded, WAVE_BUCKETS));
      return f;
    })();
    featurePromises.set(id, p);
    try { return await p; } finally { featurePromises.delete(id); }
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
      const tx = clamp(x + (alignRight ? -3 * dpr : 3 * dpr), 2 * dpr, cw - 2 * dpr);
      g.fillStyle = '#101116';
      for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) g.fillText(label, tx + dx * dpr * 0.5, 3 * dpr + dy * dpr * 0.5);
      g.fillStyle = color; g.fillText(label, tx, 3 * dpr);
    };
    if (hasDur) {
      if (abA != null) mark(abA / dur, 'A', '#8be9c1', abB != null && Math.abs(abB - abA) / dur < 0.06);
      if (abB != null) mark(abB / dur, 'B', '#ff9ecb', true);
    }
  }
  function drawViz() {
    const c = $('viz'), box = c && c.parentElement;
    if (!c || !box) return;
    const rect = box.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const cw = Math.round(rect.width * dpr), chh = Math.round(rect.height * dpr);
    if (c.width !== cw || c.height !== chh) { c.width = cw; c.height = chh; }
    const g = c.getContext('2d');
    if (!g) return;
    g.clearRect(0, 0, cw, chh);
    const n = vizVals.length, slot = cw / n, bw = Math.max(1, Math.floor(slot * 0.56)), mid = chh / 2;
    const active = !!analyser && !audio.paused && !audio.ended;
    if (active) {
      analyser.getByteFrequencyData(vizData);
      const step = Math.max(1, Math.floor(vizData.length / n));
      for (let i = 0; i < n; i++) {
        let sum = 0;
        for (let k = 0; k < step; k++) sum += vizData[i * step + k] || 0;
        const v = Math.min(1, (sum / step) / 210);
        vizVals[i] = Math.max(v, vizVals[i] * 0.84);
      }
    } else {
      for (let i = 0; i < n; i++) vizVals[i] *= 0.72;
    }
    for (let i = 0; i < n; i++) {
      const v = vizVals[i];
      const bh = Math.max(2 * dpr, v * (chh - 6 * dpr));
      const x = Math.round(i * slot + (slot - bw) / 2), y = Math.round(mid - bh / 2);
      const grd = g.createLinearGradient(0, mid - bh / 2, 0, mid + bh / 2);
      grd.addColorStop(0, 'rgba(198,181,250,' + (0.35 + v * 0.65).toFixed(2) + ')');
      grd.addColorStop(0.5, 'rgba(198,181,250,' + (0.18 + v * 0.5).toFixed(2) + ')');
      grd.addColorStop(1, 'rgba(198,181,250,' + (0.35 + v * 0.65).toFixed(2) + ')');
      g.fillStyle = grd;
      g.fillRect(x, y, bw, Math.round(bh));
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
  if (typeof ResizeObserver === 'function' && $('viz') && $('viz').parentElement) new ResizeObserver(() => drawViz()).observe($('viz').parentElement);
  window.addEventListener('resize', drawViz);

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

  /* ---------- playback tick ---------- */
  let tickFrames = 0;
  function tick() {
    rafId = 0;
    if (audio.paused || audio.ended) { if (studio && !studio.hidden) { drawWave(); drawViz(); } return; }
    checkAB();
    tickFrames++;
    if ((studio && !studio.hidden) || tickFrames % 6 === 0) { drawWave(); drawViz(); }
    rafId = requestAnimationFrame(tick);
  }
  function startTick() { if (!rafId) rafId = requestAnimationFrame(tick); }
  function stopTick() { if (rafId) { cancelAnimationFrame(rafId); rafId = 0; } }

  /* ---------- local AI analysis ---------- */
  const AI_STOP = new Set(['этот','эта','это','эти','тот','того','когда','тогда','только','себя','свою','свой','свои','меня','тебя','тебе','себе','него','нее','них','ними','нами','вами','вас','нас','как','так','что','чтобы','все','всё','всех','всем','всей','ещё','еще','уже','было','были','быть','есть','нет','или','для','при','про','под','над','без','через','после','перед','между','даже','если','тоже','также','очень','просто','можно','надо','нужно','меня','тебя','мой','моя','мои','твой','твоя','твои','наш','наша','наши','ваш','ваша','ваши','его','её','ее','их','они','она','оно','мы','вы','ты','я','the','and','you','your','that','this','with','for','are','was','were','have','has','had','not','but','all','can','out','get','got','just','like','love','from','they','them','she','her','his','him','its','our','one','now','how','why','who','will','when','what','dont','aint','gonna','wanna','yeah','oh','ah','uh','baby']);
  const AI_MOODS = [
    { key: 'Энергичный', words: ['танц','вечер','огонь','двигай','беги','вперёд','вперед','громче','прыгай','dance','fire','party','tonight','alive','jump','run','louder','move'] },
    { key: 'О любви', words: ['любов','любл','сердц','сердце','поцел','нежн','love','heart','kiss','forever','together','romance','baby'] },
    { key: 'Грустный', words: ['слез','слёз','боль','одинок','прощай','уходит','плач','разбит','потер','cry','tears','alone','goodbye','broken','sad','miss','pain','lost'] },
    { key: 'Тёмный', words: ['тьма','темн','тёмн','ночь','тени','страх','смерть','кров','война','dark','night','shadow','fear','death','blood','war','enemy'] },
    { key: 'Дерзкий', words: ['власть','сила','враг','удар','огонь','взрыв','быстрей','fight','power','enemy','attack','strong','rage','hit','bang'] },
    { key: 'Ночной / chill', words: ['ночь','тихо','мечта','сон','звезд','звёзд','луна','dream','sleep','moon','stars','chill','slow','calm','quiet'] }
  ];
  function aiNorm(s) { return (s || '').toLocaleLowerCase().replace(/ё/g, 'е').replace(/[^\p{L}\p{N}]+/gu, ' ').replace(/\s+/g, ' ').trim(); }
  function aiTokenize(text) { return aiNorm(text).split(' ').filter(w => w.length >= 4 && !AI_STOP.has(w)); }
  function keyThemes(lyrics) {
    const words = aiTokenize(lyrics), counts = new Map();
    for (const w of words) counts.set(w, (counts.get(w) || 0) + 1);
    return [...counts.entries()].filter(([, c]) => c >= 2).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([w]) => w);
  }
  function moodScores(lyrics) {
    const t = aiNorm(lyrics);
    if (!t) return [];
    return AI_MOODS.map(m => ({ key: m.key, score: m.words.reduce((n, w) => { let idx = 0, c = 0; while ((idx = t.indexOf(w, idx)) !== -1) { c++; idx += w.length; } return n + c; }, 0) })).filter(x => x.score > 0).sort((a, b) => b.score - a.score);
  }
  function guessGenre(feat, title, artist) {
    const t = aiNorm(title + ' ' + artist);
    if (/phonk|фонк/.test(t)) return 'Фонк';
    if (/nightcore|speed\s*up|night core/.test(t)) return 'Nightcore';
    if (/slowed|reverb/.test(t)) return 'Slowed & Reverb';
    if (/hardstyle|hard bass|hardbass/.test(t)) return 'Hardstyle';
    if (/mashup|mash up|\b x \b/.test(t)) return 'Мэшап';
    if (/cover|кавер/.test(t)) return 'Кавер';
    if (/remix|ремикс/.test(t)) return 'Ремикс';
    if (!feat) return 'Не определён (нужен звук)';
    if (feat.bpm >= 150 && feat.energy >= 0.35) return 'Быстрая электроника / EDM / Phonk';
    if (feat.bpm >= 95 && feat.bpm <= 150 && feat.energy >= 0.35) return feat.dance >= 0.4 ? 'Танцевальная поп-музыка / хип-хоп' : 'Поп / современный трек';
    if (feat.bpm < 95 && feat.energy < 0.35) return 'Лирика / баллада / chill';
    if (feat.brightness > 0.5 && feat.energy > 0.45) return 'Электроника / рок';
    return 'Поп / современный ремикс';
  }
  function getAppLib() { try { return lib; } catch (e) { return { tracks: [] }; } }
  function getSelected() { try { return selected; } catch (e) { return -1; } }
  function renderAI(result) {
    const tags = $('aiTags'), text = $('aiText'), list = $('aiSimilarList');
    if (tags) {
      tags.replaceChildren();
      (result.tags || []).forEach((label, i) => {
        const s = el('span', 'ai-tag' + (i === 0 ? ' accent' : ''));
        s.textContent = label; tags.append(s);
      });
    }
    if (text) text.textContent = result.text || '';
    if (list) {
      list.replaceChildren();
      (result.similar || []).forEach(item => {
        const b = el('button', 'ai-similar');
        b.type = 'button';
        const strong = document.createElement('strong'); strong.textContent = item.title;
        const small = document.createElement('small'); small.textContent = item.artist + ' · совпадение ' + Math.round(item.score * 100) + '%';
        b.append(strong, small);
        b.title = 'Включить похожий трек';
        b.addEventListener('click', () => {
          try { const L = getAppLib(); if (window.selectRoot) window.selectRoot(L.tracks[item.idx].Root); if (window.playTrack) window.playTrack(item.idx); } catch (e) { /* ignore */ }
        });
        list.append(b);
      });
    }
  }
  function similarTracks(idx) {
    const L = getAppLib(), tracks = L.tracks || [];
    if (!tracks[idx]) return [];
    const docs = tracks.map(t => {
      const m = new Map();
      for (const w of aiTokenize((t.Title || '') + ' ' + (t.Artist || '') + ' ' + (t.Title || ''))) m.set(w, (m.get(w) || 0) + 1);
      const a = aiNorm(t.Artist || '');
      return { m, artist: /неизвест/.test(a) ? '' : a };
    });
    const df = new Map();
    docs.forEach(d => { for (const w of d.m.keys()) df.set(w, (df.get(w) || 0) + 1); });
    const N = docs.length, idf = w => Math.log(1 + N / (1 + (df.get(w) || 0)));
    const tfidf = d => { const v = new Map(); for (const [w, c] of d.m) v.set(w, (1 + Math.log(c)) * idf(w)); return v; };
    const q = tfidf(docs[idx]);
    const qn = Math.sqrt([...q.values()].reduce((s, x) => s + x * x, 0)) || 1;
    const out = [];
    for (let j = 0; j < tracks.length; j++) {
      if (j === idx) continue;
      const d = docs[j], v = tfidf(d);
      let dot = 0;
      for (const [w, x] of q) if (v.has(w)) dot += x * v.get(w);
      const dn = Math.sqrt([...v.values()].reduce((s, x) => s + x * x, 0)) || 1;
      let score = dot / (qn * dn);
      if (docs[idx].artist && docs[idx].artist === d.artist) score += 0.25;
      if (score > 0.05) out.push({ idx: j, score: Math.min(1, score), title: tracks[j].Title || 'Без названия', artist: tracks[j].Artist || 'Неизвестный исполнитель' });
    }
    out.sort((a, b) => b.score - a.score);
    return out.slice(0, 5);
  }
  let aiBusy = false;
  async function runAI(withAudio) {
    const idx = getSelected();
    if (idx < 0) { if ($('aiText')) $('aiText').textContent = 'Сначала выбери трек в медиатеке.'; return; }
    if (aiBusy) return;
    aiBusy = true;
    const L = getAppLib(), t = (L.tracks || [])[idx] || {};
    const btn = $('aiAnalyze'), btnS = $('aiSimilar');
    if (btn) btn.disabled = true; if (btnS) btnS.disabled = true;
    try {
      const similar = similarTracks(idx);
      if (!withAudio) {
        renderAI({ tags: [], text: 'Похожие треки по названию, исполнителю и ключевым словам (локальная TF-IDF модель по твоей медиатеке).', similar });
        return;
      }
      if ($('aiText')) $('aiText').textContent = 'Слушаю трек и читаю текст…';
      let feat = waveFeatures.get(idx);
      if (!feat) feat = await ensureFeatures(idx);
      let d = {};
      try { const r = await fetch('api/track/' + idx); if (r.ok) d = await r.json(); } catch (e) { /* ignore */ }
      const lyrics = (d && d.lyrics) || '';
      const moods = moodScores(lyrics);
      let moodLabels = moods.slice(0, 2).map(m => m.key);
      if (!moodLabels.length) moodLabels = [feat.energy >= 0.5 ? 'Энергичный' : (feat.brightness < 0.25 && feat.energy < 0.4 ? 'Спокойный' : 'Сбалансированный')];
      const genre = guessGenre(feat, t.Title || '', t.Artist || '');
      const themes = keyThemes(lyrics);
      const tags = ['~' + feat.bpm + ' BPM', 'Энергия ' + Math.round(feat.energy * 100) + '%', 'Танец ' + Math.round(feat.dance * 100) + '%', ...moodLabels, genre, ...themes.slice(0, 4).map(w => '#' + w)];
      const title = t.Title || 'Без названия', artist = t.Artist || 'Неизвестный исполнитель';
      const text = 'Это «' + title + '» — ' + artist + '. Длительность ' + fmtTime(feat.duration) + ', темп ~' + feat.bpm + ' BPM (уверенность ' + Math.round(feat.confidence * 100) + '%), яркость ' + Math.round(feat.brightness * 100) + '%. Настроение: ' + moodLabels.join(', ') + '. Жанр (оценка): ' + genre + '. ' + (lyrics ? 'Текст изучен: ' + (themes.length ? 'главные темы — ' + themes.join(', ') + '.' : 'явных повторяющихся тем мало.') : 'Текст пока не найден — разбор по звуку и метаданным, текст можно добавить во вкладке «Текст».');
      renderAI({ tags, text, similar });
    } catch (err) {
      if ($('aiText')) $('aiText').textContent = 'Не удалось разобрать трек: ' + (err && err.message ? err.message : err);
    } finally {
      aiBusy = false;
      if (btn) btn.disabled = false; if (btnS) btnS.disabled = false;
    }
  }
  if ($('aiAnalyze')) $('aiAnalyze').addEventListener('click', () => runAI(true));
  if ($('aiSimilar')) $('aiSimilar').addEventListener('click', () => runAI(false));

  /* ---------- remix recording (MediaRecorder on Web Audio output) ---------- */
  let recorder = null, recChunks = [], recDest = null, recTimer = null, recStart = 0, recUrl = null, lastRecBlob = null, lastRecName = 'remix', ffmpegOk = false, exportBusy = false;
  fetch('api/export/status').then(r => r.ok ? r.json() : null).then(d => {
    ffmpegOk = !!(d && d.available);
    if (!ffmpegOk) for (const id of ['recMp3', 'recFlac']) { const b = $(id); if (b) { b.hidden = true; b.disabled = true; b.title = 'ffmpeg не установлен (models/ffmpeg/ffmpeg.exe)'; } }
  }).catch(() => {});
  function startRecording() {
    if (!actx || !master) { toast('Сначала запустите воспроизведение — звук ещё не активен', true); return; }
    if (recorder && recorder.state === 'recording') return;
    if (typeof MediaRecorder !== 'function') { toast('Запись не поддерживается этим браузером', true); return; }
    try {
      if (!recDest) { recDest = actx.createMediaStreamDestination(); master.connect(recDest); }
      const types = ['audio/webm;codecs=opus', 'audio/webm'];
      const mt = types.find(t => MediaRecorder.isTypeSupported(t)) || '';
      recorder = new MediaRecorder(recDest.stream, mt ? { mimeType: mt } : undefined);
      recChunks = [];
      recorder.ondataavailable = e => { if (e.data && e.data.size) recChunks.push(e.data); };
      recorder.onstop = () => {
        const blob = new Blob(recChunks, { type: (recorder && recorder.mimeType) || 'audio/webm' });
        if (recUrl) { try { URL.revokeObjectURL(recUrl); } catch (e) { /* ignore */ } }
        recUrl = URL.createObjectURL(blob);
        const title = $('playingTitle') ? $('playingTitle').textContent : 'remix';
        lastRecName = 'remix-' + (title || 'track').replace(/[\\/:*?"<>|]+/g, ' ').trim().slice(0, 60);
        lastRecBlob = blob;
        const a = $('recDownload');
        if (a) { a.href = recUrl; a.download = lastRecName + '.webm'; a.hidden = false; }
        if (ffmpegOk) for (const id of ['recMp3', 'recFlac']) { const b = $(id); if (b) b.hidden = false; }
        if ($('recNote')) $('recNote').textContent = 'Ремикс записан: ' + (blob.size / 1024).toFixed(0) + ' КБ · скачайте webm или конвертируйте в MP3/FLAC.';
        if (typeof toast === 'function') toast('Ремикс записан — можно скачать');
      };
      recorder.start(250);
      recStart = Date.now();
      if ($('recBtn')) { $('recBtn').classList.add('recording'); $('recBtn').textContent = '■ Остановить'; }
      for (const id of ['recDownload', 'recMp3', 'recFlac']) { const b = $(id); if (b) b.hidden = true; }
      if ($('recNote')) $('recNote').textContent = 'Идёт запись… трек играет со всеми эффектами.';
      if (recTimer) clearInterval(recTimer);
      recTimer = setInterval(() => { if ($('recTime')) $('recTime').textContent = fmtTime((Date.now() - recStart) / 1000); }, 250);
      if (typeof toast === 'function') toast('Запись ремикса началась');
    } catch (e) {
      if (typeof toast === 'function') toast('Не удалось начать запись: ' + e.message, true);
    }
  }
  function stopRecording() {
    if (!recorder) return;
    try { if (recorder.state !== 'inactive') recorder.stop(); } catch (e) { /* ignore */ }
    if (recTimer) { clearInterval(recTimer); recTimer = null; }
    if ($('recBtn')) { $('recBtn').classList.remove('recording'); $('recBtn').textContent = '● Записать'; }
  }
  if ($('recBtn')) $('recBtn').addEventListener('click', () => { if (recorder && recorder.state === 'recording') stopRecording(); else startRecording(); });
  async function exportFormat(fmt) {
    if (!lastRecBlob) { if (typeof toast === 'function') toast('Сначала запишите ремикс', true); return; }
    if (exportBusy) return;
    exportBusy = true;
    const btn = fmt === 'mp3' ? $('recMp3') : $('recFlac');
    const old = btn ? btn.textContent : fmt.toUpperCase();
    if (btn) { btn.disabled = true; btn.textContent = '…'; }
    if ($('recNote')) $('recNote').textContent = 'Конвертирую в ' + fmt.toUpperCase() + '…';
    try {
      const r = await fetch('api/export/convert?format=' + fmt, { method: 'POST', headers: { 'X-Remix-Request': '1', 'Content-Type': 'audio/webm' }, body: lastRecBlob });
      if (!r.ok) { let msg = ''; try { msg = (await r.json()).error; } catch (e) { /* ignore */ } throw new Error(msg || ('Ошибка ' + r.status)); }
      const out = await r.blob();
      const url = URL.createObjectURL(out);
      const a = document.createElement('a');
      a.href = url; a.download = lastRecName + '.' + fmt;
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => { try { URL.revokeObjectURL(url); } catch (e) { /* ignore */ } }, 60000);
      if ($('recNote')) $('recNote').textContent = 'Готово: ' + lastRecName + '.' + fmt + ' · ' + Math.round(out.size / 1024) + ' КБ';
      if (typeof toast === 'function') toast('Скачан ' + fmt.toUpperCase() + ' (' + Math.round(out.size / 1024) + ' КБ)');
    } catch (e) {
      if ($('recNote')) $('recNote').textContent = 'Экспорт ' + fmt.toUpperCase() + ': ' + e.message;
      if (typeof toast === 'function') toast('Экспорт ' + fmt.toUpperCase() + ': ' + e.message, true);
    } finally {
      exportBusy = false;
      if (btn) { btn.disabled = false; btn.textContent = old; }
    }
  }
  if ($('recMp3')) $('recMp3').addEventListener('click', () => exportFormat('mp3'));
  if ($('recFlac')) $('recFlac').addEventListener('click', () => exportFormat('flac'));

  /* ---------- HT-Demucs stems mixer ---------- */
  const STEM_IDS = ['vocals', 'drums', 'bass', 'other'];
  const stemLevels = { vocals: 100, drums: 100, bass: 100, other: 100 };
  let stemId = null, stemReady = false, stemActive = false, stemBusy = false, stemNodesId = null, stemDriftTimer = null, stemsCheckSeq = 0;
  const stemAudios = {}, stemNodes = {};
  try { const saved = JSON.parse(localStorage.getItem('remix.pc.stems') || 'null'); if (saved) for (const sid of STEM_IDS) { const v = Number(saved[sid]); if (Number.isFinite(v)) stemLevels[sid] = clamp(v, 0, 100); } } catch (e) { /* ignore */ }
  function saveStemLevels() { try { localStorage.setItem('remix.pc.stems', JSON.stringify(stemLevels)); } catch (e) { /* ignore */ } }
  function stemKey(sid) { return 'stem' + sid[0].toUpperCase() + sid.slice(1); }
  function renderStemLevels() {
    for (const sid of STEM_IDS) {
      const inp = $(stemKey(sid)), out = $(stemKey(sid) + 'Out');
      if (inp) inp.value = String(Math.round(stemLevels[sid]));
      if (out) out.textContent = Math.round(stemLevels[sid]) + '%';
    }
  }
  function updateStemGain(sid, instant) { const n = stemNodes[sid]; if (n && n.g) rampParam(n.g.gain, stemLevels[sid] / 100, instant); }
  function disposeStems() {
    for (const sid of STEM_IDS) {
      const a = stemAudios[sid];
      if (a) { try { a.pause(); a.removeAttribute('src'); a.load(); } catch (e) { /* ignore */ } delete stemAudios[sid]; }
      const n = stemNodes[sid];
      if (n) { try { if (n.src) n.src.disconnect(); if (n.g) n.g.disconnect(); } catch (e) { /* ignore */ } delete stemNodes[sid]; }
    }
    stemNodesId = null;
  }
  function buildStemNodes() {
    if (stemId == null) return;
    if (stemNodesId === stemId && stemAudios.vocals) return;
    disposeStems();
    ensureGraph();
    if (!actx || !master) return;
    for (const sid of STEM_IDS) {
      const a = new Audio();
      a.preload = 'auto';
      a.src = 'api/stems/' + stemId + '/' + sid;
      a.volume = audio.muted ? 0 : audio.volume;
      try { a.preservesPitch = true; } catch (e) { /* ignore */ }
      const src = actx.createMediaElementSource(a);
      const g = actx.createGain();
      g.gain.value = stemLevels[sid] / 100;
      src.connect(g); g.connect(master);
      stemAudios[sid] = a; stemNodes[sid] = { src, g };
    }
    stemNodesId = stemId;
  }
  function startStemsSync() {
    if (!stemActive) return;
    const t = audio.currentTime;
    for (const sid of STEM_IDS) {
      const a = stemAudios[sid];
      if (!a) continue;
      try {
        if (Math.abs(a.currentTime - t) > 0.05) a.currentTime = t;
        a.volume = audio.muted ? 0 : audio.volume;
        a.playbackRate = audio.playbackRate; a.preservesPitch = audio.preservesPitch;
        const p = a.play(); if (p && p.catch) p.catch(() => {});
      } catch (e) { /* ignore */ }
    }
  }
  function pauseStems() { for (const sid of STEM_IDS) { const a = stemAudios[sid]; if (a) { try { a.pause(); } catch (e) { /* ignore */ } } } }
  function seekStems() { const t = audio.currentTime; for (const sid of STEM_IDS) { const a = stemAudios[sid]; if (a) { try { a.currentTime = t; } catch (e) { /* ignore */ } } } }
  function driftStems() {
    if (!stemActive || audio.paused || audio.seeking) return;
    const t = audio.currentTime;
    for (const sid of STEM_IDS) {
      const a = stemAudios[sid];
      if (!a) continue;
      try {
        if (a.paused) { a.currentTime = t; const p = a.play(); if (p && p.catch) p.catch(() => {}); }
        else if (Math.abs(a.currentTime - t) > 0.18) a.currentTime = t;
        const v = audio.muted ? 0 : audio.volume;
        if (a.volume !== v) a.volume = v;
      } catch (e) { /* ignore */ }
    }
  }
  function setStemsEnabled(on) {
    if (on) {
      if (!stemReady || stemId == null) { toast('Сначала разделите трек на стемы', true); return; }
      ensureGraph();
      if (!actx || !master || !mainGate) { toast('Звук ещё не запущен — нажмите Play', true); return; }
      const cur = currentTrackId();
      buildStemNodes();
      stemActive = true;
      rampParam(mainGate.gain, 0, false);
      if ($('stemsEnable')) { $('stemsEnable').textContent = 'Выключить стемы'; $('stemsEnable').classList.add('on'); }
      if (cur !== stemId) {
        const L = getAppLib();
        try { if (window.selectRoot && L.tracks[stemId]) window.selectRoot(L.tracks[stemId].Root); if (window.playTrack) window.playTrack(stemId); } catch (e) { /* ignore */ }
      } else if (!audio.paused) { seekStems(); startStemsSync(); }
      if (stemDriftTimer) clearInterval(stemDriftTimer);
      stemDriftTimer = setInterval(driftStems, 500);
      toast('Стемы-режим включён: микшируйте дорожки');
    } else {
      stemActive = false;
      pauseStems();
      if (stemDriftTimer) { clearInterval(stemDriftTimer); stemDriftTimer = null; }
      if (mainGate) rampParam(mainGate.gain, 1, false);
      if ($('stemsEnable')) { $('stemsEnable').textContent = 'Включить стемы'; $('stemsEnable').classList.remove('on'); }
      toast('Стемы выключены');
    }
  }
  async function checkStemStatus(id) {
    if (id == null) return;
    const seq = ++stemsCheckSeq;
    try {
      const r = await fetch('api/stems/' + id);
      if (!r.ok) return;
      const d = await r.json();
      if (seq !== stemsCheckSeq) return;
      if (d.ready) {
        stemId = id; stemReady = true;
        if ($('stemsEnable')) $('stemsEnable').hidden = false;
        if ($('stemMixer')) $('stemMixer').hidden = false;
        if ($('stemsState')) $('stemsState').textContent = 'Готово (кэш)';
      }
    } catch (e) { /* ignore */ }
  }
  function onStemTrackChange(id) {
    if (stemActive && id !== stemId) setStemsEnabled(false);
    if (stemId !== id) {
      stemId = null; stemReady = false;
      disposeStems();
      if ($('stemsEnable')) { $('stemsEnable').hidden = true; $('stemsEnable').textContent = 'Включить стемы'; $('stemsEnable').classList.remove('on'); }
      if ($('stemMixer')) $('stemMixer').hidden = true;
      if ($('stemsState')) $('stemsState').textContent = '';
    }
    checkStemStatus(id);
  }
  async function splitStems() {
    const idx = getSelected();
    if (idx < 0) { toast('Выберите трек', true); return; }
    if (stemBusy) return;
    stemBusy = true;
    const btn = $('stemsSplit'), old = btn ? btn.textContent : 'Разделить на стемы';
    if (btn) { btn.disabled = true; btn.textContent = 'Разделяю…'; }
    if ($('stemsState')) $('stemsState').textContent = 'HT-Demucs работает…';
    try {
      const r = await fetch('api/stems/' + idx, { method: 'POST', headers: { 'X-Remix-Request': '1' } });
      let d = {}; try { d = await r.json(); } catch (e) { /* ignore */ }
      if (!r.ok) throw new Error(d.error || ('Ошибка ' + r.status));
      if (stemActive) setStemsEnabled(false);
      disposeStems();
      stemId = idx; stemReady = true;
      if ($('stemsEnable')) $('stemsEnable').hidden = false;
      if ($('stemMixer')) $('stemMixer').hidden = false;
      if ($('stemsState')) $('stemsState').textContent = d.cached ? 'Готово (кэш)' : 'Готово за ' + ((d.elapsedMs || 0) / 1000).toFixed(1) + ' с';
      toast('Стемы готовы: вокал, барабаны, бас, другое');
    } catch (e) {
      if ($('stemsState')) $('stemsState').textContent = 'Ошибка: ' + e.message;
      toast('Стемы: ' + e.message, true);
    } finally {
      stemBusy = false;
      if (btn) { btn.disabled = false; btn.textContent = old; }
    }
  }
  for (const sid of STEM_IDS) {
    const inp = $(stemKey(sid));
    if (!inp) continue;
    inp.addEventListener('input', () => { stemLevels[sid] = clamp(Number(inp.value), 0, 100); updateStemGain(sid, false); saveStemLevels(); renderStemLevels(); });
  }
  document.querySelectorAll('#stemPresets button').forEach(b => b.addEventListener('click', () => {
    const p = b.dataset.stemPreset;
    const set = (v, d, bs, o) => { stemLevels.vocals = v; stemLevels.drums = d; stemLevels.bass = bs; stemLevels.other = o; for (const sid of STEM_IDS) updateStemGain(sid, false); saveStemLevels(); renderStemLevels(); };
    if (p === 'minus') set(0, 100, 100, 100);
    else if (p === 'acapella') set(100, 0, 0, 0);
    else if (p === 'drums') set(0, 100, 100, 0);
    else set(100, 100, 100, 100);
    toast('Стемы: ' + b.textContent);
  }));
  if ($('stemsSplit')) $('stemsSplit').addEventListener('click', splitStems);
  if ($('stemsEnable')) $('stemsEnable').addEventListener('click', () => setStemsEnabled(!stemActive));
  audio.addEventListener('play', () => { if (stemActive) startStemsSync(); });
  audio.addEventListener('pause', () => { if (stemActive) pauseStems(); });
  audio.addEventListener('seeked', () => { if (stemActive) seekStems(); });
  audio.addEventListener('volumechange', () => { if (!stemActive) return; const v = audio.muted ? 0 : audio.volume; for (const sid of STEM_IDS) { const a = stemAudios[sid]; if (a) { try { a.volume = v; } catch (e) { /* ignore */ } } } });
  audio.addEventListener('ratechange', () => { if (!stemActive) return; for (const sid of STEM_IDS) { const a = stemAudios[sid]; if (a) { try { a.playbackRate = audio.playbackRate; a.preservesPitch = audio.preservesPitch; } catch (e) { /* ignore */ } } } });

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
    onStemTrackChange(id);
  });
  audio.addEventListener('loadedmetadata', () => { applySpeed(); drawWave(); });
  audio.addEventListener('durationchange', drawWave);
  audio.addEventListener('canplay', applySpeed);
  let vizDecayId = 0;
  function decayViz() {
    if (vizDecayId) return;
    const step = () => { vizDecayId = 0; drawViz(); if (vizVals.some(v => v > 0.01)) vizDecayId = requestAnimationFrame(step); };
    vizDecayId = requestAnimationFrame(step);
  }
  audio.addEventListener('play', () => {
    ensureGraph();
    if (actx && actx.state !== 'running') { try { actx.resume().catch(() => {}); } catch (e) { /* ignore */ } }
    applySpeed();
    if (sweep && sweep.frequency.value < 15000) setSweep(20000, 0.3);
    fadeTo(1, 0.16);
    document.body.classList.add('is-playing');
    if (vizDecayId) { cancelAnimationFrame(vizDecayId); vizDecayId = 0; }
    updateMediaMetadata();
    startTick(); drawWave();
  });
  audio.addEventListener('playing', () => { applySpeed(); startTick(); });
  audio.addEventListener('pause', () => {
    stopTick();
    cancelPendingFade(false);
    document.body.classList.remove('is-playing');
    drawWave(); decayViz();
    if ('mediaSession' in navigator) { try { navigator.mediaSession.playbackState = 'paused'; } catch (e) { /* ignore */ } }
  });
  audio.addEventListener('ended', () => { stopTick(); document.body.classList.remove('is-playing'); drawWave(); decayViz(); });
  audio.addEventListener('timeupdate', () => { checkAB(); if (audio.paused) drawWave(); });
  audio.addEventListener('seeked', drawWave);

  /* ---------- studio panel ---------- */
  const studio = $('studio'), studioBtn = $('studioBtn');
  function setStudio(open) {
    if (!studio || !studioBtn) return;
    studio.hidden = !open;
    studioBtn.setAttribute('aria-expanded', String(open));
    if (open) { drawWave(); drawViz(); const c = $('studioClose'); if (c) c.focus({ preventScroll: true }); }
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

  /* ---------- tabbed studio layout: FX rack / tone & tempo / tools ---------- */
  const STUDIO_SLIDES = [
    { id: 'fx', cards: ['studioEffects', 'studioRemix'] },
    { id: 'tone', cards: ['studioEq', 'studioSpeed', 'studioLoop'] },
    { id: 'tools', cards: ['studioStems', 'studioRec', 'studioAI'] }
  ];
  function setupStudioSlides() {
    const studio = $('studio'); if (!studio) return;
    const oldGrid = studio.querySelector('.studio-grid'), oldTrack = $('studioTrack');
    if (oldGrid && !oldTrack) {
      const track = document.createElement('div'); track.className = 'studio-track'; track.id = 'studioTrack';
      for (const sl of STUDIO_SLIDES) {
        const sec = document.createElement('section'); sec.className = 'studio-slide'; sec.dataset.slide = sl.id; sec.setAttribute('role', 'tabpanel');
        const g = document.createElement('div'); g.className = 'studio-grid';
        for (const cid of sl.cards) { const card = $(cid); if (card) g.append(card); }
        sec.append(g); track.append(sec);
      }
      oldGrid.replaceWith(track);
    }
    const tabs = $('studioTabs'), trackEl = $('studioTrack'); if (!tabs || !trackEl) return;
    tabs.querySelectorAll('button[data-tab]').forEach((btn, idx) => {
      btn.addEventListener('click', () => {
        tabs.querySelectorAll('button[data-tab]').forEach(b => b.setAttribute('aria-selected', String(b === btn)));
        try { trackEl.scrollTo({ left: trackEl.clientWidth * idx, behavior: 'smooth' }); } catch (e) { trackEl.scrollLeft = trackEl.clientWidth * idx; }
      });
    });
    trackEl.addEventListener('scroll', () => {
      const idx = Math.max(0, Math.min(STUDIO_SLIDES.length - 1, Math.round(trackEl.scrollLeft / Math.max(1, trackEl.clientWidth))));
      tabs.querySelectorAll('button[data-tab]').forEach((b, i) => b.setAttribute('aria-selected', String(i === idx)));
    }, { passive: true });
  }

  /* ---------- init ---------- */
  setupStudioSlides();
  loadState();
  applyTransitionUI();
  ensureGraph();
  applyEq(true);
  applySpeed();
  renderEq();
  renderSpeed();
  renderEffects();
  renderRemixPresets();
  renderQuickModes();
  syncQuickControls();
  renderStemLevels();
  renderAB();
  drawWave();
  drawViz();
  const onReady = () => { installCrossfade(); setupMediaSession(); };
  if (document.readyState === 'complete') onReady();
  else document.addEventListener('DOMContentLoaded', onReady, { once: true });

  /* diagnostics for QA/tests */
  window.RemixStudio = {
    getStems: () => ({
      id: stemId, ready: stemReady, active: stemActive, busy: stemBusy, levels: { ...stemLevels },
      mainGate: mainGate ? Number(mainGate.gain.value.toFixed(2)) : null,
      playing: STEM_IDS.map(sid => stemAudios[sid] ? { id: sid, paused: stemAudios[sid].paused, t: Number(stemAudios[sid].currentTime.toFixed(2)), rate: stemAudios[sid].playbackRate, volume: stemAudios[sid].volume, gain: stemNodes[sid] && stemNodes[sid].g ? Number(stemNodes[sid].g.gain.value.toFixed(2)) : null } : null)
    }),
    getState: () => ({ eq: { low: state.eq.low, mid: state.eq.mid, high: state.eq.high, preset: state.eq.preset }, speed: state.speed, transition: state.transition, remix: state.remix, tapePitch: state.tapePitch, echo: state.echo, reverb: state.reverb, eightD: state.eightD, karaoke: state.karaoke, fx: { ...state.fx }, ab: { a: abA, b: abB }, wave: { id: waveId, state: waveState }, features: waveFeatures.get(waveId) || null }),
    getFx: () => ({
      state: { echo: state.echo, reverb: state.reverb, eightD: state.eightD, karaoke: state.karaoke, ...state.fx },
      graph: fxNodes.built ? {
        widthA: fxNodes.wLL ? Number(fxNodes.wLL.gain.value.toFixed(3)) : null, widthB: fxNodes.wLR ? Number(fxNodes.wLR.gain.value.toFixed(3)) : null,
        chorus: Number(fxNodes.chorusWet.gain.value.toFixed(2)), flanger: Number(fxNodes.flWet.gain.value.toFixed(2)), feedback: Number(fxNodes.flFeedback.gain.value.toFixed(2)), phaser: Number(fxNodes.phWet.gain.value.toFixed(2)), phaserLfo: Math.round(fxNodes.phLfoGain.gain.value),
        tremolo: Number(fxNodes.tremDepth.gain.value.toFixed(2)), tremBase: Number(fxNodes.tremGain.gain.value.toFixed(2)), radio: Number(fxNodes.radioWet.gain.value.toFixed(2)), radioDry: Number(fxNodes.radioDry.gain.value.toFixed(2)), radioLP: Math.round(fxNodes.radioLP.frequency.value),
        vinyl: Number(fxNodes.vinylGain.gain.value.toFixed(2)), compRatio: Number(fxNodes.comp.ratio.value.toFixed(1)), compThreshold: Math.round(fxNodes.comp.threshold.value), makeup: Number(fxNodes.compMakeup.gain.value.toFixed(2)),
        distCurveLen: fxNodes.distortion.curve ? fxNodes.distortion.curve.length : 0, crushCurveLen: fxNodes.bitcrush.curve ? fxNodes.bitcrush.curve.length : 0, built: true
      } : null
    }),
    getGraph: () => ({
      available: !!actx, state: actx ? actx.state : 'none', error: graphError,
      low: low ? Number(low.gain.value.toFixed(2)) : null,
      mid: mid ? Number(mid.gain.value.toFixed(2)) : null,
      high: high ? Number(high.gain.value.toFixed(2)) : null,
      sweep: sweep ? Math.round(sweep.frequency.value) : null,
      wet: wet ? Number(wet.gain.value.toFixed(2)) : null,
      reverb: reverbGain ? Number(reverbGain.gain.value.toFixed(2)) : null,
      lfo: lfoGain ? Number(lfoGain.gain.value.toFixed(2)) : null,
      pan: panner ? Number(panner.pan.value.toFixed(2)) : null,
      karaoke: karaokeGain ? Number(karaokeGain.gain.value.toFixed(2)) : null,
      normal: normalGain ? Number(normalGain.gain.value.toFixed(2)) : null,
      master: master ? Number(master.gain.value.toFixed(2)) : null,
      tails: tailsActive,
      vizMax: vizData ? Math.max(...vizData) : null,
      vizValsMax: Math.max(...vizVals),
      playing: !audio.paused
    })
  };
})();
