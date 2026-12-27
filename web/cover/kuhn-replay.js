/* kuhn-replay.js — the homepage's hero: the committed vanilla-CFR solve of Kuhn poker, replayed on one canvas.

   The page gives it a trace, the Kuhn benchmark's own solve (web/rung1-viz/src/data/solve.json, embedded in the
   homepage by scripts/site/make_static_pages.py): the iterations at which the solve was recorded and, at each,
   the exploitability of the average and of the current strategy and the average strategy's bet probability at
   each of the twelve infosets, with the closed-form equilibrium those probabilities converge to. Nothing is
   solved here; the script reads the trace back at a moving iteration and draws what it reads:

     the chart    exploitability against the iteration on log-log axes, the average strategy's line heavy and in
                  the accent, the current strategy's thin and muted, each drawn up to a pen that carries the
                  line's name and value to its right, where nothing has been drawn yet;
     the tracks   one hairline per infoset from probability 0 to 1, a tick at the closed-form value and a dot at
                  the trace's value, so the dots wander early and settle onto the ticks.

   One cycle is CLOCK: the pens run from the first iteration to the last, the finished solve is held, what was
   drawn fades, and it starts over. It is the one figure on the static pages that moves without being asked
   (web/DESIGN.md), so it holds still whenever moving would be waste or unwelcome: in a hidden tab, once the hero
   is scrolled out of view, and under reduced motion, where it draws the finished solve once and stops (the
   setting is listened to, so switching it with the page open stops the replay or starts it over).

   One way in: mountKuhnReplay(canvas, trace) returns a teardown. Under Node the same functions are exported, and
   tests/test_cover_page.py runs the arithmetic (prepare, sample, readout, phase, layout) against solve.json and
   mounts the replay on a stand-in page to act as a visitor who hides the tab, scrolls away or reduces motion. */
(function () {
'use strict';

/* ---------- the clock and the page of the drawing ---------- */

/* one cycle, in seconds: the pens' run, the finished solve held, the fade, and a beat of empty axes */
const CLOCK = { draw: 14, hold: 4, fade: 1.4, rest: 0.5 };
const CYCLE = CLOCK.draw + CLOCK.hold + CLOCK.fade + CLOCK.rest;
/* how long a new cycle takes to come up from nothing */
const ARRIVE = 0.35;

/* The twelve infosets in the order they are set: a key is the card held, then the betting so far (p = pass,
   b = bet). Two groups per player; with two columns the first player's are the left column. */
const GROUPS = [
  { head: 'first player, to open · bet', keys: ['J', 'Q', 'K'] },
  { head: 'first player, passed then facing a bet · call', keys: ['Jpb', 'Qpb', 'Kpb'] },
  { head: 'second player, after a pass · bet', keys: ['Jp', 'Qp', 'Kp'] },
  { head: 'second player, facing a bet · call', keys: ['Jb', 'Qb', 'Kb'] },
];
const KEYS = GROUPS.flatMap((g) => g.keys);

/* the drawing's fixed measures, in CSS pixels */
const CHART_H = 206;           /* the plot, axis to top */
const LABEL_ROOM = 112;        /* kept clear to the right of the plot for the pens' names and values */
const GUTTER = 28;             /* between the two columns of tracks */
const ROW = 16;                /* one infoset's track to the next */
const GROUP = 3 * ROW + 28;    /* one group of three, head to head */
/* The narrowest canvas on which the tracks stand in two columns: two of the widest group head, which sets 223 px
   in the page's sans at its 11.5 px, and the gutter. It is a fixed measure and not a measurement taken at each
   draw because the first draw comes before that face has loaded: measured in the stand-in face the columns could
   come out one way, and the other once the face arrived, and the canvas's height with them. The heads' widths
   as a browser sets them are on record in tests/test_cover_page.py, which holds this measure to them: a head
   that is changed fails there until it has been measured again. */
const TWO_COLUMNS = 2 * 223 + GUTTER;
/* the exploitability axis, top and bottom, in chips per hand; prepare() refuses a trace that leaves it */
const AXIS = { top: 0.6, bottom: 0.0004 };
const Y_TOP = Math.log10(AXIS.top), Y_BOTTOM = Math.log10(AXIS.bottom);

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const lerp = (a, b, u) => a + (b - a) * u;

/* ---------- the trace, read back ---------- */

/* prepare(trace) -> run. In: the embedded trace, { iterations, exploitabilityAverage, exploitabilityCurrent,
   bet: { infoset: [...] }, closedForm: { infoset: p } }, every list one entry per recorded mark. Out: the same
   solve with its three axes in log10 (lx the iterations, la and lc the two exploitabilities) and `last`, the
   log10 of the final iteration. Throws on a trace the drawing could not read honestly (ragged lists, a missing
   infoset, iterations that do not increase, an exploitability off the chart's fixed axis, which nothing clips
   a line to), so a bad embed is an error in the console and not a wrong curve. */
function prepare(trace) {
  const n = trace.iterations.length;
  if (n < 2) throw new Error('kuhn-replay: the trace needs at least two recorded marks, got ' + n);
  for (const name of ['exploitabilityAverage', 'exploitabilityCurrent']) {
    if (trace[name].length !== n) throw new Error('kuhn-replay: ' + name + ' has ' + trace[name].length + ' entries for ' + n + ' marks');
    const off = trace[name].find((v) => !(v >= AXIS.bottom && v <= AXIS.top));
    if (off !== undefined) throw new Error('kuhn-replay: ' + name + ' has the value ' + off + ', off the chart\'s axis of ' + AXIS.bottom + ' to ' + AXIS.top + ' chips per hand');
  }
  for (let i = 0; i < n; i++) {
    if (!(trace.iterations[i] >= 1) || (i > 0 && trace.iterations[i] <= trace.iterations[i - 1])) throw new Error('kuhn-replay: the iterations are not increasing from 1 at mark ' + i);
  }
  for (const key of KEYS) {
    if (!trace.bet[key] || trace.bet[key].length !== n) throw new Error('kuhn-replay: the bet trace at infoset ' + key + ' is missing or ragged');
    if (typeof trace.closedForm[key] !== 'number') throw new Error('kuhn-replay: no closed-form value at infoset ' + key);
  }
  const lx = trace.iterations.map(Math.log10);
  return { n, lx, la: trace.exploitabilityAverage.map(Math.log10), lc: trace.exploitabilityCurrent.map(Math.log10), last: lx[n - 1], bet: trace.bet, closedForm: trace.closedForm };
}

/* locate(run, lx) -> [i, f]. In: a log10 iteration. Out: the recorded segment it falls in (marks i and i + 1)
   and how far through it, 0 to 1; before the first mark and past the last it stays on the end mark. Every
   reading and the curve's partial polyline go through this, so they agree on where the pen is. */
function locate(run, lx) {
  let i = 0;
  while (i < run.n - 2 && run.lx[i + 1] <= lx) i++;
  return [i, clamp((lx - run.lx[i]) / (run.lx[i + 1] - run.lx[i]), 0, 1)];
}

/* sample(run, lx) -> { average, current, bet }. In: a log10 iteration. Out: the two exploitabilities there in
   chips per hand, interpolated as straight segments on the chart's log-log axes, and each infoset's bet
   probability, interpolated straight along its track. At a recorded mark it returns that mark's numbers. */
function sample(run, lx) {
  const [i, f] = locate(run, lx);
  const bet = {};
  for (const key of KEYS) bet[key] = lerp(run.bet[key][i], run.bet[key][i + 1], f);
  return { average: Math.pow(10, lerp(run.la[i], run.la[i + 1], f)), current: Math.pow(10, lerp(run.lc[i], run.lc[i + 1], f)), bet };
}

/* twoFigures(v) -> text. A positive exploitability to two significant figures and never fewer than two
   decimals (0.23, 0.0042, 0.00063): the precision the pens' labels and the homepage's caption print. */
function twoFigures(v) {
  return v.toFixed(Math.max(2, 1 - Math.floor(Math.log10(v))));
}

/* readout(run, lx) -> { iteration, average, current }: the three numbers the drawing prints at a log10
   iteration, as the text it prints them in, so a test can read what a visitor reads at the last mark. */
function readout(run, lx) {
  const s = sample(run, lx);
  return { iteration: Math.round(Math.pow(10, clamp(lx, run.lx[0], run.last))).toLocaleString('en-US'), average: twoFigures(s.average), current: twoFigures(s.current) };
}

/* phase(seconds) -> { progress, live }. In: seconds since the replay started. Out: where the pens are in the
   current cycle (0 the first iteration, 1 the last, held there through the hold and the fade) and how strongly
   the solve is drawn (0 to 1: up over ARRIVE, down over the fade, nothing through the rest). */
function phase(seconds) {
  const ph = ((seconds % CYCLE) + CYCLE) % CYCLE;
  return { progress: clamp(ph / CLOCK.draw, 0, 1), live: Math.min(clamp(ph / ARRIVE, 0, 1), clamp(1 - (ph - CLOCK.draw - CLOCK.hold) / CLOCK.fade, 0, 1)) };
}

/* layout(width) -> where everything goes on a canvas `width` CSS px wide. The tracks stand in two columns from
   TWO_COLUMNS up, where a group head fits in half the width, and in one below it; on a canvas too narrow to set
   the axis title and the counter on one line the counter drops to its own. `height` is what the drawing then
   needs, and the page's canvas is sized to it. Nothing here is measured in type, so the same width always gives
   the same height, whichever face the browser has to draw with at the time. */
function layout(width) {
  const counterBelow = width < 460;
  const top = counterBelow ? 74 : 46;
  const chart = { l: 46, r: width - LABEL_ROOM, t: top, b: top + CHART_H };
  const columns = width >= TWO_COLUMNS ? 2 : 1;
  const headY = chart.b + 50, firstY = headY + 26;
  return { width, chart, counterY: counterBelow ? 52 : 24, columns, columnWidth: columns === 2 ? (width - GUTTER) / 2 : width, headY, firstY, height: firstY + (GROUPS.length / columns) * GROUP };
}

/* ---------- the drawing ---------- */

/* inks(read) -> the palette. In: a reader of the theme's custom properties ('--ink' -> its value). Out: the
   colours and the two type families the drawing uses, all the theme's own, so the canvas matches the page. */
function inks(read) {
  return { ink: read('--ink'), ink2: read('--ink-2'), ink3: read('--ink-3'), rule: read('--rule'), rule2: read('--rule-2'), accent: read('--accent'), sans: read('--sans'), serif: read('--serif') };
}

/* state() -> what one mounted replay carries between frames: `order`, the eased order of the two pens' labels
   (1 = the current strategy's label above), so the labels change places smoothly where the lines cross. */
function state() {
  return { order: 1 };
}

/* tabular(ctx, text, x, y, paint) -> width. Sets `text` at (x, y) with every digit in the width of a zero, so
   a number that changes each frame does not shake; with paint false it only measures. */
function tabular(ctx, text, x, y, paint) {
  const zero = ctx.measureText('0').width;
  let at = x;
  for (const ch of text) {
    const digit = ch >= '0' && ch <= '9', w = ctx.measureText(ch).width;
    if (paint) ctx.fillText(ch, digit ? at + (zero - w) / 2 : at, y);
    at += digit ? zero : w;
  }
  return at - x;
}

/* draw(ctx, width, run, seconds, dt, ink, st): one frame. In: a 2D context already scaled to CSS pixels, the
   canvas's width, the prepared solve, the replay's clock and the time since the last frame (both seconds), the
   palette and the mount's state. Paints the whole canvas: axes and tracks at full strength always, and the
   solve (curves, pens, counter, dots) as far as the clock has got and as strongly as the phase says. */
function draw(ctx, width, run, seconds, dt, ink, st) {
  const L = layout(width);
  const { progress, live } = phase(seconds);
  const lx = run.lx[0] + progress * (run.last - run.lx[0]);
  const [i, f] = locate(run, lx);
  const now = readout(run, lx);
  const C = L.chart;
  const px = (l) => C.l + ((l - run.lx[0]) / (run.last - run.lx[0])) * (C.r - C.l);
  const py = (l) => C.t + ((Y_TOP - l) / (Y_TOP - Y_BOTTOM)) * (C.b - C.t);

  ctx.clearRect(0, 0, width, L.height);
  ctx.textBaseline = 'alphabetic'; ctx.lineCap = 'butt'; ctx.lineJoin = 'round'; ctx.textAlign = 'left';

  /* the chart's frame: its title, the two axes and their ticks */
  ctx.font = '12px ' + ink.sans; ctx.fillStyle = ink.ink2;
  ctx.fillText('exploitability, chips per hand (lower is better ↓)', 0, 22);
  ctx.strokeStyle = ink.rule2; ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(C.l + 0.5, C.t); ctx.lineTo(C.l + 0.5, C.b + 0.5); ctx.lineTo(C.r, C.b + 0.5);
  ctx.fillStyle = ink.ink3; ctx.font = '11.5px ' + ink.sans; ctx.textAlign = 'right';
  for (const v of [0.1, 0.01, 0.001]) {
    const y = Math.round(py(Math.log10(v))) + 0.5;
    ctx.moveTo(C.l - 4, y); ctx.lineTo(C.l + 0.5, y);
    ctx.fillText(String(v), C.l - 9, y + 4);
  }
  ctx.textAlign = 'center';
  const decades = Math.floor(run.last + 1e-9), compact = (C.r - C.l) / Math.max(1, decades) < 52;
  for (let d = Math.ceil(run.lx[0]); d <= decades; d++) {
    const x = Math.round(px(d)) + 0.5;
    ctx.moveTo(x, C.b + 0.5); ctx.lineTo(x, C.b + 4.5);
    ctx.fillText(compact && d >= 3 ? Math.pow(10, d - 3) + 'k' : Math.pow(10, d).toLocaleString('en-US'), x, C.b + 19);
  }
  ctx.stroke();
  ctx.textAlign = 'left';
  ctx.fillText('iterations', C.r + 36, C.b + 19);

  /* the counter, set from the right edge in the width of its largest value so its label never moves */
  ctx.font = '24px ' + ink.serif;
  const widest = tabular(ctx, readout(run, run.last).iteration, 0, 0, false);
  ctx.fillStyle = ink.ink; ctx.globalAlpha = 0.25 + 0.75 * live;
  tabular(ctx, now.iteration, width - widest, L.counterY, true);
  ctx.globalAlpha = 1;
  ctx.font = '500 11px ' + ink.sans; ctx.fillStyle = ink.ink3; ctx.textAlign = 'right';
  ctx.letterSpacing = '0.08em';
  ctx.fillText('ITERATION', width - widest - 10, L.counterY - 1);
  ctx.letterSpacing = '0px';
  ctx.textAlign = 'left';

  /* the two curves, through every recorded mark the pens have passed and on to the pens themselves */
  ctx.globalAlpha = live;
  const hx = px(lx), hyA = py(lerp(run.la[i], run.la[i + 1], f)), hyC = py(lerp(run.lc[i], run.lc[i + 1], f));
  const curve = (ys, hy, colour, weight) => {
    ctx.strokeStyle = colour; ctx.lineWidth = weight;
    ctx.beginPath(); ctx.moveTo(px(run.lx[0]), py(ys[0]));
    for (let k = 1; k <= i; k++) ctx.lineTo(px(run.lx[k]), py(ys[k]));
    ctx.lineTo(hx, hy); ctx.stroke();
  };
  curve(run.lc, hyC, ink.ink3, 0.9);
  curve(run.la, hyA, ink.accent, 1.7);

  /* The pens, and each line's name and value riding to the right of its pen. When the pens are closer than a
     line of type the two labels part about their midpoint, the upper pen's label above. */
  const want = hyA >= hyC ? 1 : -1;
  st.order = dt > 0 && progress > 0 ? st.order + (want - st.order) * (1 - Math.exp(-dt / 0.07)) : want;
  const half = (st.order * Math.max(Math.abs(hyA - hyC), 15)) / 2, mid = (hyA + hyC) / 2;
  ctx.fillStyle = ink.ink3; ctx.beginPath(); ctx.arc(hx, hyC, 2.5, 0, 2 * Math.PI); ctx.fill();
  ctx.fillStyle = ink.accent; ctx.beginPath(); ctx.arc(hx, hyA, 3, 0, 2 * Math.PI); ctx.fill();
  ctx.font = '12px ' + ink.sans;
  ctx.fillStyle = ink.ink2; tabular(ctx, 'current ' + now.current, hx + 10, mid - half + 4, true);
  ctx.fillStyle = ink.accent; tabular(ctx, 'average ' + now.average, hx + 10, mid + half + 4, true);
  ctx.globalAlpha = 1;

  /* the tracks' heading and, set from the right edge where there is room beside it, the key */
  ctx.font = '12px ' + ink.sans; ctx.fillStyle = ink.ink2;
  const heading = 'the twelve infosets: card held, then p = pass, b = bet';
  ctx.fillText(heading, 0, L.headY);
  const headingEnd = ctx.measureText(heading).width;
  ctx.font = '11.5px ' + ink.sans;
  const keyWidth = ctx.measureText('average strategy').width + ctx.measureText('closed form').width + 44;
  if (width - keyWidth > headingEnd + 16) {
    ctx.textAlign = 'right'; ctx.fillStyle = ink.ink3;
    ctx.fillText('closed form', width, L.headY);
    let kx = width - ctx.measureText('closed form').width - 8;
    ctx.strokeStyle = ink.ink2; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(Math.round(kx) + 0.5, L.headY - 9); ctx.lineTo(Math.round(kx) + 0.5, L.headY + 1); ctx.stroke();
    kx -= 16;
    ctx.fillText('average strategy', kx, L.headY);
    kx -= ctx.measureText('average strategy').width + 8;
    ctx.fillStyle = ink.ink; ctx.beginPath(); ctx.arc(kx, L.headY - 4, 2.5, 0, 2 * Math.PI); ctx.fill();
    ctx.textAlign = 'left';
  }

  /* the twelve tracks: the closed form as a tick across each, the trace's value at this iteration as a dot */
  const perColumn = GROUPS.length / L.columns;
  GROUPS.forEach((g, n) => {
    const x0 = Math.floor(n / perColumn) * (L.columnWidth + GUTTER), t0 = x0 + 38, t1 = x0 + L.columnWidth - 4;
    const gy = L.firstY + (n % perColumn) * GROUP;
    ctx.font = '11.5px ' + ink.sans; ctx.fillStyle = ink.ink3;
    ctx.fillText(g.head, x0, gy);
    g.keys.forEach((key, r) => {
      const y = Math.round(gy + 16 + r * ROW) + 0.5;
      ctx.font = '500 12px ' + ink.sans; ctx.fillStyle = ink.ink;
      const card = ctx.measureText(key[0]).width;
      ctx.fillText(key[0], x0, y + 4);
      if (key.length > 1) { ctx.font = '12px ' + ink.sans; ctx.fillStyle = ink.ink3; ctx.fillText(key.slice(1), x0 + card + 3, y + 4); }
      ctx.strokeStyle = ink.rule; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(t0, y); ctx.lineTo(t1, y); ctx.stroke();
      const tick = Math.round(lerp(t0, t1, run.closedForm[key])) + 0.5;
      ctx.strokeStyle = ink.ink2;
      ctx.beginPath(); ctx.moveTo(tick, y - 5); ctx.lineTo(tick, y + 5); ctx.stroke();
      ctx.globalAlpha = live; ctx.fillStyle = ink.ink;
      ctx.beginPath(); ctx.arc(lerp(t0, t1, lerp(run.bet[key][i], run.bet[key][i + 1], f)), y, 2.5, 0, 2 * Math.PI); ctx.fill();
      ctx.globalAlpha = 1;
    });
    /* the tracks' scale, once under each column's last group */
    if (n % perColumn === perColumn - 1) {
      const sy = gy + GROUP - 6;
      ctx.font = '11.5px ' + ink.sans; ctx.fillStyle = ink.ink3;
      ctx.textAlign = 'left'; ctx.fillText('0', t0 - 3, sy);
      ctx.textAlign = 'center'; ctx.fillText('probability of that action', (t0 + t1) / 2, sy);
      ctx.textAlign = 'right'; ctx.fillText('1', t1 + 3, sy);
      ctx.textAlign = 'left';
    }
  });
}

/* ---------- the mount ---------- */

/* mountKuhnReplay(canvas, trace) -> teardown. In: the hero's canvas and the embedded trace. Sizes the canvas to
   the drawing at the device's pixel ratio (and again on every resize, and once the page's fonts have loaded,
   since what was drawn before then is set in a stand-in face), then draws a frame per animation frame while the
   tab is visible and the canvas is on screen. Under reduced motion it draws the finished solve once and redraws
   only on a resize; the setting is listened to, so a visitor who switches it on mid-replay gets the finished
   solve, held, and one who switches it off gets the replay from its first iteration.
   The returned function stops the frames and removes every listener and observer it added. Throws on a trace
   prepare() refuses and on a canvas that gives no 2D context, in both cases before anything is attached, so a
   mount that fails leaves nothing behind for the teardown its caller never got. */
function mountKuhnReplay(canvas, trace) {
  const run = prepare(trace), ctx = canvas.getContext('2d'), st = state();
  if (!ctx) throw new Error('kuhn-replay: the canvas gave no 2D context to draw on');
  const styles = getComputedStyle(document.documentElement);
  const ink = inks((name) => styles.getPropertyValue(name).trim());
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const HELD = CLOCK.draw + 1; /* a moment inside the hold: the finished solve at full strength */
  let width = 0, still = motion.matches, seconds = still ? HELD : 0, last = 0, raf = 0, onScreen = true, stopped = false;

  const paint = (dt) => { if (width) draw(ctx, width, run, seconds, dt, ink, st); };
  const fit = () => {
    const box = canvas.getBoundingClientRect();
    if (!box.width) return;
    width = box.width;
    const height = layout(width).height;
    if (canvas.style.height !== height + 'px') canvas.style.height = height + 'px';
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    paint(0);
  };
  const tick = (now) => {
    raf = 0;
    /* a frame after a pause counts as no time at all, and a slow frame as at most 50 ms, so nothing jumps */
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 0;
    last = now; seconds += dt;
    paint(dt);
    wake();
  };
  const wake = () => {
    if (stopped || still || raf) return;
    if (document.hidden || !onScreen) { last = 0; return; }
    raf = requestAnimationFrame(tick);
  };
  /* reduced motion was switched with the page open: hold the finished solve, or start the replay over */
  const settle = () => {
    still = motion.matches;
    cancelAnimationFrame(raf); raf = 0; last = 0;
    seconds = still ? HELD : 0;
    paint(0);
    wake();
  };

  const resized = new ResizeObserver(fit);
  resized.observe(canvas);
  const seen = new IntersectionObserver((entries) => { onScreen = entries[entries.length - 1].isIntersecting; wake(); });
  seen.observe(canvas);
  document.addEventListener('visibilitychange', wake);
  motion.addEventListener('change', settle);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (!stopped) fit(); });
  fit();
  wake();

  return () => {
    stopped = true;
    cancelAnimationFrame(raf);
    resized.disconnect(); seen.disconnect();
    document.removeEventListener('visibilitychange', wake);
    motion.removeEventListener('change', settle);
  };
}

if (typeof module !== 'undefined' && module.exports) module.exports = { CLOCK, GROUPS, TWO_COLUMNS, mountKuhnReplay, prepare, sample, readout, phase, layout, inks, state, draw };
else window.mountKuhnReplay = mountKuhnReplay;
})();
