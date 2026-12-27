/*
 * charts.js — one figure of the research map, as SVG markup.
 *
 * Pure like `layout.js`, and built on its text estimate: a figure record
 * from `content-map.js` goes in, a Chart (every mark and every piece of text
 * as numbers in the chart's own pixels) or the finished SVG string comes
 * out. No DOM and no colour: a series is written as a class, `tone-1` to
 * `tone-4`, and `orbit.css` maps each to the theme's series ink, so a chart
 * cannot drift from the site's palette. `orbit.js` sets the SVG under the
 * figure's title in the reading pane; `tests/test_research_studies.py` runs
 * this file under Node on every figure in the content map and refuses
 * markup that is not well-formed, a series with no mark, an axis that hides
 * which way is better, and any piece of text on another.
 *
 * Two kinds of figure, as the generator's schema defines them:
 *
 *   line  up to four series over a numeric x (log or linear) and y. Each
 *         line is named at its own end: in the margin to the right when it
 *         reaches the plot's edge, beside its last point when it stops
 *         short. Names that would collide, or that a line would run
 *         through, are moved apart and joined back to their lines. A
 *         series may carry a shaded band, the range of several seeds.
 *   bars  one group of bars per category, one bar per series, the value
 *         printed over every bar. More than one series gets a key above.
 *
 * Nothing in a chart is turned on its side: the y axis's label is a line of
 * text above the plot, and a category's name wraps under its bars.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./layout.js'));
  else root.OrbitCharts = factory(root.OrbitLayout);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';

  /* the drawing's width and each kind's plot height, in px. The pane sets a chart at this width, one px to one, so the type below is the size it is read at */
  const SIZE = { width: 640, linePlot: 216, barsPlot: 168 };

  /* every piece of text a chart sets: Geist throughout, its size, its line height and its weight */
  const TYPE = {
    caption: { px: 12.5, lh: 16, weight: 400 },
    axis: { px: 12.5, lh: 16, weight: 400 },
    tick: { px: 11.5, lh: 14, weight: 400 },
    series: { px: 12.5, lh: 15, weight: 500 },
    value: { px: 11.5, lh: 14, weight: 500 },
    category: { px: 12, lh: 15, weight: 400 },
    legend: { px: 12, lh: 16, weight: 400 },
  };

  const DIRECTION = { lower: 'lower is better', higher: 'higher is better' };
  const ARROW = { lower: '↓', higher: '↑' };

  /* ------------------------------------------------------------ numbers */

  /**
   * A number as a tick or a value prints it.
   * In: `value`; `digits`, how many significant digits to keep (3 unless a
   * crowded bar chart asks for 2). Out: text: 100000 as "100k", 20000000
   * as "20M", 0.0684 as "0.0684", -2.5 as "−2.5" with a true minus sign.
   * Every number a chart prints goes through here, so an axis and the
   * values over its bars are written one way.
   */
  function fmt(value, digits = 3) {
    const trim = (n) => String(parseFloat(n.toPrecision(digits)));
    const a = Math.abs(value);
    const text = a >= 1e6 ? `${trim(a / 1e6)}M` : a >= 1e3 ? `${trim(a / 1e3)}k` : trim(a);
    return value < 0 && parseFloat(text) !== 0 ? `−${text}` : text;
  }

  /**
   * How a bar chart prints the values over its bars: one function for all of them.
   * In: every value the chart holds and `digits`, the significant digits
   * the largest is given. Out: value → text, every value to the same
   * number of decimals (0.068, 0.152 and 0.382; 13, 17 and 15), so a row
   * of bars is compared digit for digit. Values in the thousands and
   * above go through `fmt` as they are (12k, 1.5M).
   */
  function valueFormat(values, digits) {
    const largest = Math.max(...values.map(Math.abs));
    if (largest >= 1e3 || largest === 0) return (v) => fmt(v, digits);
    const most = Math.max(0, digits - 1 - Math.floor(Math.log10(largest)));
    const used = Math.max(...values.map((v) => (v.toFixed(most).replace(/0+$/, '').split('.')[1] || '').length));
    return (v) => {
      const text = Math.abs(v).toFixed(used);
      return v < 0 && parseFloat(text) !== 0 ? `−${text}` : text;
    };
  }

  /**
   * The 1, 2 or 5 times a power of ten nearest a positive number.
   * In: `value` > 0. Out: that number: 0.13 gives 0.1, 37 gives 50. A
   * linear axis steps by one, so its ticks are numbers a reader can add.
   */
  function oneTwoFive(value) {
    const power = 10 ** Math.floor(Math.log10(value));
    const m = value / power;
    return power * [1, 2, 5, 10].reduce((best, s) => (Math.abs(s - m) < Math.abs(best - m) ? s : best));
  }

  /**
   * A linear axis: where it starts and ends and where its ticks fall.
   * In: `lo` and `hi`, the data's extent; `{ enclose, zero }`: `enclose`
   * widens the axis to whole steps (a y axis, so the top gridline is above
   * the top value), and `zero` starts it at zero when the data sits near it
   * (always for bars, which are lengths). Out: `{ lo, hi, ticks }`.
   */
  function linearAxis(lo, hi, { enclose = false, zero = false } = {}) {
    if (zero && lo > 0) lo = 0;
    if (zero && hi < 0) hi = 0;
    if (hi === lo) {
      hi += Math.abs(hi) || 1;
      lo -= enclose && lo !== 0 ? Math.abs(lo) : 0;
    }
    const step = oneTwoFive((hi - lo) / 5);
    const clean = (n) => parseFloat(n.toPrecision(12));
    if (enclose) {
      lo = clean(Math.floor(lo / step + 1e-9) * step);
      hi = clean(Math.ceil(hi / step - 1e-9) * step);
    }
    const ticks = [];
    for (let k = Math.ceil(lo / step - 1e-9); clean(k * step) <= hi * (1 + 1e-12) + 1e-12; k++) ticks.push(clean(k * step));
    return { lo, hi, ticks };
  }

  /**
   * A logarithmic axis: where it starts and ends and where its ticks fall.
   * In: `lo` and `hi` > 0; `{ pad, dense, foot }`: `pad` leaves a twentieth
   * of the data's span clear at each end (a y axis, so no line runs along
   * the plot's edge; rounding out to the next 1, 2 or 5 instead can leave a
   * third of the plot empty); `foot` starts the axis on the power of ten
   * at or under `lo` instead (bars, which are lengths and need a named
   * value to stand on); `dense` ticks at every 1, 2 and 5 where the axis
   * has the room (a y axis under two and a half decades), otherwise only
   * at the powers of ten, which is what prints a hands axis as 100k, 1M,
   * 10M. An axis too short to hold two powers of ten is ticked at 1, 2 and
   * 5 either way, and one too short to hold three of those at 1, 1.5, 2,
   * 3, 5 and 7. Out: `{ lo, hi, ticks }`.
   */
  function logAxis(lo, hi, { pad = false, dense = false, foot = false } = {}) {
    if (hi === lo) {
      lo /= 2;
      hi *= 2;
    }
    const margin = pad ? (hi / lo) ** 0.05 : 1;
    hi *= margin;
    lo = foot ? 10 ** Math.floor(Math.log10(lo) + 1e-9) : lo / margin;
    const within = (mantissas) => {
      const out = [];
      for (let k = Math.floor(Math.log10(lo)) - 1; k <= Math.ceil(Math.log10(hi)); k++) {
        for (const m of mantissas) {
          const v = parseFloat((m * 10 ** k).toPrecision(12));
          if (v >= lo * (1 - 1e-9) && v <= hi * (1 + 1e-9)) out.push(v);
        }
      }
      return out;
    };
    const decades = within([1]);
    if (decades.length >= 2 && !(dense && Math.log10(hi / lo) <= 2.5)) return { lo, hi, ticks: decades };
    const fine = within([1, 2, 5]);
    return { lo, hi, ticks: fine.length < 3 ? within([1, 1.5, 2, 3, 5, 7]) : fine };
  }

  /**
   * The function that puts a value on an axis.
   * In: the axis's scale ('log' or 'linear'), its ends `lo` and `hi`, and
   * the pixels `a` and `b` those ends are drawn at. Out: value → pixel.
   */
  function scaler(scale, lo, hi, a, b) {
    const f = scale === 'log' ? Math.log10 : (v) => v;
    return (v) => a + ((f(v) - f(lo)) / (f(hi) - f(lo))) * (b - a);
  }

  /* --------------------------------------------------------------- text */

  /**
   * Break a label into lines, as few as fit and as even as they can be.
   * In: the text, its entry in `TYPE` and the width no line may pass. Out:
   * the lines. `layout.js`'s `wrap` fills each line before starting the
   * next, which leaves a last line of one word ("Deep CFR exact average,
   * 4 ×" over "256"). This asks for the same number of lines at the
   * narrowest width that still gives it, so the break falls near the
   * middle and the label's box is no wider than it needs to be.
   */
  function balance(text, type, maxWidth) {
    const fill = (width) => L.wrap(text, type.px, 'sans', type.weight, width);
    const filled = fill(maxWidth);
    if (filled.length < 2) return filled;
    for (let width = L.textWidth(text, type.px, 'sans', type.weight) / filled.length; width < maxWidth; width += 3) {
      const lines = fill(width);
      if (lines.length <= filled.length) return lines;
    }
    return filled;
  }

  /**
   * One piece of a chart's text as a box.
   * In: `kind`, a role from `TYPE` ('x-tick' and 'y-tick' are set as
   * 'tick'); the `text`; `{ x, y, anchor, maxWidth }`: the point it is
   * anchored at ('start' puts the box's left edge at x, 'middle' its
   * centre, 'end' its right edge), the box's top, and a width past which it
   * is wrapped at its spaces (`balance`). Out: `{ kind, text, lines, x, y, w, h,
   * anchor, px, lh, weight }`, the box from its top-left. `draw` sets one
   * line of type per entry of `lines`, and the test holds every box clear
   * of every other; the width is `layout.js`'s estimate, at or above what
   * Chrome paints, so a box that clears another on paper clears it on
   * screen.
   */
  function label(kind, text, { x, y, anchor = 'start', maxWidth = Infinity }) {
    const type = TYPE[kind.endsWith('tick') ? 'tick' : kind];
    const lines = balance(text, type, maxWidth);
    const w = Math.ceil(Math.max(...lines.map((line) => L.textWidth(line, type.px, 'sans', type.weight))));
    const left = anchor === 'start' ? x : anchor === 'middle' ? x - w / 2 : x - w;
    return { kind, text: String(text), lines, x: left, y, w, h: lines.length * type.lh, anchor, px: type.px, lh: type.lh, weight: type.weight };
  }

  /**
   * An axis's label with its better direction said.
   * In: an axis `{ label, better }`. Out: the label as given, or with
   * " (lower is better ↓)" added when the axis has a better direction and
   * its label does not already say so. The generator refuses such a label;
   * the drawing does not rely on that.
   */
  function axisLabel(axis) {
    if (!axis.better || axis.label.includes(DIRECTION[axis.better])) return axis.label;
    return `${axis.label} (${DIRECTION[axis.better]} ${ARROW[axis.better]})`;
  }

  /**
   * Move a column of boxes apart until none touches the next.
   * In: `boxes`, each `{ at, h }` with `at` the y its centre wants; `lo`
   * and `hi`, the top and bottom they must stay inside; `gap`, the clear
   * pixels between two. Out: the same boxes, each with `y`, its top, in
   * the order of `at`. A box keeps the height it asked for when it can;
   * one pushed off the bottom pushes its neighbours back up. This is what
   * keeps the names of lines that end together from being set on one
   * another.
   */
  function spread(boxes, lo, hi, gap) {
    const order = [...boxes].sort((a, b) => a.at - b.at);
    let next = lo;
    for (const box of order) {
      box.y = Math.max(box.at - box.h / 2, next);
      next = box.y + box.h + gap;
    }
    let limit = hi;
    for (const box of [...order].reverse()) {
      box.y = Math.min(box.y, limit - box.h);
      limit = box.y - gap;
    }
    return order;
  }

  /* --------------------------------------------------------- line chart */

  /* how far a name inside the plot may be moved off the level of its line's end, in px, in the order tried */
  const NUDGES = [0, -8, 8, -16, 16, -24, 24, -32, 32, -40, 40];

  /**
   * Whether a straight stroke passes within `pad` px of a box.
   * In: the stroke's two ends `p` and `q` (each `{ x, y }`), a box `{ x,
   * y, w, h }` from its top-left, and `pad`. Out: true or false, by Liang
   * and Barsky's clipping: the stroke is cut down to what lies inside each
   * edge of the padded box in turn, and crosses it if anything is left. A
   * name is only set inside the plot where no series' line does this to it.
   */
  function crosses(p, q, box, pad) {
    const dx = q.x - p.x;
    const dy = q.y - p.y;
    let enter = 0;
    let leave = 1;
    const edges = [[-dx, p.x - (box.x - pad)], [dx, box.x + box.w + pad - p.x], [-dy, p.y - (box.y - pad)], [dy, box.y + box.h + pad - p.y]];
    for (const [step, room] of edges) {
      if (step === 0) {
        if (room < 0) return false;
      } else if (step < 0) enter = Math.max(enter, room / step);
      else leave = Math.min(leave, room / step);
    }
    return enter <= leave;
  }

  /**
   * The dotted stroke that joins a line's end to a name that could not stand level with it.
   * In: the end `{ x, y }` and the name's box. Out: `{ x1, y1, x2, y2 }`,
   * from just clear of the end's dot, in the direction of the name, to
   * just short of the middle of the name's left edge.
   */
  function leaderTo(end, box) {
    const to = { x: box.x - 4, y: box.y + box.h / 2 };
    const length = Math.hypot(to.x - end.x, to.y - end.y) || 1;
    return { x1: end.x + (6 * (to.x - end.x)) / length, y1: end.y + (6 * (to.y - end.y)) / length, x2: to.x, y2: to.y };
  }

  /**
   * One pass at a line figure: the Chart, and which names it had to set in the margin.
   * In: the figure, and `margin`, the indexes of the series whose names
   * the right margin is made wide enough for (null for every series).
   * Out: `{ chart, inMargin }`. `lineChart` documents the Chart. A series
   * that reaches the plot's right edge is always named in the margin. One
   * that stops short is named beside its own last point, inside the plot:
   * the names of lines that stop at the same x are kept apart by `spread`,
   * then moved together through `NUDGES` until none is crossed by any
   * line, touches a name already set or leaves the plot. A group with no
   * such place goes to the margin with the rest, each name joined to its
   * line by a leader across the plot.
   */
  function lineLayout(figure, margin) {
    const width = SIZE.width;
    const texts = [];
    const caption = label('caption', axisLabel(figure.y), { x: 0, y: 0, maxWidth: width });
    texts.push(caption);

    const sorted = figure.series.map((s) => ({ ...s, points: [...s.points].sort((a, b) => a[0] - b[0]) }));
    const xs = sorted.flatMap((s) => s.points.map((p) => p[0]));
    const ys = sorted.flatMap((s) => [...s.points.map((p) => p[1]), ...(s.band || []).flatMap((b) => [b[1], b[2]])]);
    const xAxis = figure.x.scale === 'log' ? logAxis(Math.min(...xs), Math.max(...xs)) : linearAxis(Math.min(...xs), Math.max(...xs));
    const yLo = Math.min(...ys);
    const yHi = Math.max(...ys);
    const yAxis = figure.y.scale === 'log'
      ? logAxis(yLo, yHi, { pad: true, dense: true })
      : linearAxis(yLo, yHi, { enclose: true, zero: yLo >= 0 && yLo <= 0.5 * yHi });

    const names = sorted.map((s) => label('series', s.name, { x: 0, y: 0, maxWidth: 0.31 * width }));
    const reaches = sorted.map((s) => s.points[s.points.length - 1][0] >= xAxis.hi);
    const roomFor = names.filter((name, i) => reaches[i] || !margin || margin.includes(i));
    const tickWidth = Math.max(...yAxis.ticks.map((v) => L.textWidth(fmt(v), TYPE.tick.px, 'sans')));
    const plot = { x: Math.ceil(tickWidth) + 10, y: caption.h + 14, h: SIZE.linePlot };
    plot.w = width - plot.x - 14 - Math.max(...roomFor.map((name) => name.w)) - 2;
    const px = scaler(figure.x.scale, xAxis.lo, xAxis.hi, plot.x, plot.x + plot.w);
    const py = scaler(figure.y.scale, yAxis.lo, yAxis.hi, plot.y + plot.h, plot.y);

    yAxis.ticks.forEach((v) => texts.push(label('y-tick', fmt(v), { x: plot.x - 8, y: py(v) - TYPE.tick.lh / 2, anchor: 'end' })));
    const bottom = plot.y + plot.h;
    const right = plot.x + plot.w;
    xAxis.ticks.forEach((v) => texts.push(label('x-tick', fmt(v), { x: px(v), y: bottom + 9, anchor: 'middle' })));
    const xLabel = label('axis', axisLabel(figure.x), { x: plot.x + plot.w / 2, y: bottom + 9 + TYPE.tick.lh + 6, anchor: 'middle', maxWidth: plot.w });
    texts.push(xLabel);

    const series = sorted.map((s) => {
      const points = s.points.map(([x, y]) => ({ x: px(x), y: py(y), title: `${s.name}, ${fmt(x)}: ${fmt(y)}` }));
      const band = (s.band || []).map(([x, lo, hi]) => ({ x: px(x), lo: py(lo), hi: py(hi) }));
      return { name: s.name, tone: s.tone, points, marked: points.length <= 24, band, end: points[points.length - 1] };
    });
    /* two names of one line each stand 3 px apart; a name on two lines needs more, or the stack reads as one paragraph */
    const gap = names.some((name) => name.lines.length > 1) ? 7 : 3;
    const strokes = series.flatMap((s) => s.points.slice(1).map((q, k) => [s.points[k], q]));
    const set = [];
    const inMargin = series.map((s, i) => i).filter((i) => reaches[i]);

    /* the lines that stop short, grouped by where they stop, rightmost group first */
    const stops = [...new Set(series.filter((s, i) => !reaches[i]).map((s) => Math.round(s.end.x)))].sort((a, b) => b - a);
    for (const stop of stops) {
      const group = series.map((s, i) => i).filter((i) => !reaches[i] && Math.round(series[i].end.x) === stop);
      const stack = spread(group.map((i) => ({ at: series[i].end.y, h: names[i].h, i })), plot.y - 4, bottom - 2, gap);
      const placed = NUDGES.map((nudge) => stack.map((box) => ({ ...names[box.i], x: series[box.i].end.x + 10, y: box.y + nudge, i: box.i }))).find((boxes) => boxes.every((box) =>
        box.y >= plot.y - 4 && box.y + box.h <= bottom - 2 && box.x + box.w <= right - 2
        && !strokes.some(([p, q]) => crosses(p, q, box, 3))
        && !set.some((other) => !(box.x + box.w + 2 <= other.x || other.x + other.w + 2 <= box.x || box.y + box.h + 2 <= other.y || other.y + other.h + 2 <= box.y))));
      if (!placed) {
        inMargin.push(...group);
        continue;
      }
      placed.forEach(({ i, ...box }) => {
        set.push(box);
        if (Math.abs(box.y + box.h / 2 - series[i].end.y) > 2) series[i].leader = leaderTo(series[i].end, box);
      });
    }

    const nameX = right + 14;
    spread(inMargin.map((i) => ({ at: series[i].end.y, h: names[i].h, i })), plot.y - 4, bottom + 4, gap).forEach((slot) => {
      const s = series[slot.i];
      const box = { ...names[slot.i], x: nameX, y: slot.y };
      set.push(box);
      if (Math.abs(slot.y + slot.h / 2 - s.end.y) > 2 || s.end.x < right - 2) s.leader = leaderTo(s.end, box);
    });
    texts.push(...set);
    const chart = { kind: 'line', width, height: xLabel.y + xLabel.h + 2, plot, grid: yAxis.ticks.map(py), ticks: xAxis.ticks.map(px), series, texts };
    return { chart, inMargin };
  }

  /**
   * A line figure as a Chart.
   * In: a figure of kind 'line'. Out: `{ kind, width, height, plot: { x,
   * y, w, h }, grid: [y…], ticks: [x…], series, texts }` in pixels.
   * A series is `{ name, tone, points: [{ x, y, title }], band: [{ x, lo,
   * hi }], end: { x, y }, leader }`, in the data's order: its points and
   * shaded range on the plot, the point it ends at, and, where its name
   * could not stand level with that end, the two ends of the dotted
   * stroke that joins them. `texts` holds every label as a box (`label`):
   * the y axis's label above the plot, the ticks, the x axis's label and
   * one name per series, in the right margin for a line that reaches the
   * plot's right edge and beside its last point for one that stops short
   * (`lineLayout`). The figure is laid out twice: once with a margin wide
   * enough for every name, to learn which names need the margin, and once
   * with a margin only as wide as those, which gives the plot the room a
   * long name set inside it no longer takes. The second is kept unless the
   * narrower plot pushed a further name out to the margin.
   */
  function lineChart(figure) {
    const first = lineLayout(figure, null);
    const second = lineLayout(figure, first.inMargin);
    return second.inMargin.every((i) => first.inMargin.includes(i)) ? second.chart : first.chart;
  }

  /* ---------------------------------------------------------- bar chart */

  /**
   * A bar figure as a Chart.
   * In: a figure of kind 'bars', each series' points `[category, value]`.
   * Out: a Chart like `lineChart`'s, its series `{ name, tone, bars: [{ x,
   * y, w, h, title }] }` and with `zero`, the y of the line the bars stand
   * on, and `key`, a swatch `{ x, y, tone }` per series when there is more
   * than one. Categories keep the order they first appear in, and every
   * category any series has is drawn; within a category the series stand
   * side by side in theirs, each in the same place in every group, so a
   * series with no value for a category leaves its place empty. On a log
   * axis the bars stand on the power of ten under the smallest value.
   * Every bar has its value over it (under it when negative), each category its name wrapped
   * under its group, and the x axis its label under those. Throws, naming
   * the figure, when the bars are too many for a value to be printed over
   * each without touching the next: the data asked for a table.
   */
  function barChart(figure) {
    const width = SIZE.width;
    const texts = [];
    const caption = label('caption', axisLabel(figure.y), { x: 0, y: 0, maxWidth: width });
    texts.push(caption);

    let top = caption.h;
    const key = [];
    if (figure.series.length > 1) {
      let x = 0;
      top += 8;
      figure.series.forEach((s) => {
        const w = L.textWidth(s.name, TYPE.legend.px, 'sans');
        if (x > 0 && x + 16 + w > width) {
          x = 0;
          top += TYPE.legend.lh + 4;
        }
        key.push({ x, y: top + 3, tone: s.tone });
        texts.push(label('legend', s.name, { x: x + 16, y: top }));
        x += 16 + Math.ceil(w) + 20;
      });
      top += TYPE.legend.lh;
    }

    const categories = [...new Set(figure.series.flatMap((s) => s.points.map((p) => String(p[0]))))];
    const values = figure.series.flatMap((s) => s.points.map((p) => p[1]));
    const lo = Math.min(...values);
    const hi = Math.max(...values);
    const yAxis = figure.y.scale === 'log' ? logAxis(lo, hi, { pad: true, dense: true, foot: true }) : linearAxis(lo, hi, { enclose: true, zero: true });
    const tickWidth = Math.max(...yAxis.ticks.map((v) => L.textWidth(fmt(v), TYPE.tick.px, 'sans')));
    const below = lo < 0 && figure.y.scale !== 'log';
    /* room over the plot for the value on its tallest bar, and under it for the value on a bar that points down */
    const plot = { x: Math.ceil(tickWidth) + 10, y: top + 8 + TYPE.value.lh + 4, h: SIZE.barsPlot };
    plot.w = width - plot.x;
    const py = scaler(figure.y.scale, yAxis.lo, yAxis.hi, plot.y + plot.h, plot.y);
    const zero = py(figure.y.scale === 'log' ? yAxis.lo : 0);
    yAxis.ticks.forEach((v) => texts.push(label('y-tick', fmt(v), { x: plot.x - 8, y: py(v) - TYPE.tick.lh / 2, anchor: 'end' })));

    const band = plot.w / categories.length;
    const n = figure.series.length;
    const widest = (digits) => Math.max(...values.map((v) => L.textWidth(valueFormat(values, digits)(v), TYPE.value.px, 'sans', TYPE.value.weight)));
    const room = (0.94 * band) / n;
    const digits = [3, 2].find((d) => widest(d) + 3 <= room);
    if (!digits) {
      throw new Error(`chart "${figure.title}": no room to print a value over each of its ${values.length} bars (${Math.floor(room)} px a bar); it wants fewer bars or a table`);
    }
    const slot = Math.min(room, Math.max(30, widest(digits) + 5));
    const bar = Math.min(28, slot - 2);
    const print = valueFormat(values, digits);

    const series = figure.series.map((s, j) => ({
      name: s.name,
      tone: s.tone,
      bars: s.points.map(([category, value]) => {
        const centre = plot.x + band * (categories.indexOf(String(category)) + 0.5) + slot * (j - (n - 1) / 2);
        const tip = py(value);
        const up = tip <= zero;
        texts.push(label('value', print(value), { x: centre, y: up ? tip - 3 - TYPE.value.lh : tip + 3, anchor: 'middle' }));
        return { x: centre - bar / 2, y: Math.min(tip, zero), w: bar, h: Math.abs(zero - tip), title: `${category}, ${s.name}: ${fmt(value)}` };
      }),
    }));

    const under = plot.y + plot.h + (below ? TYPE.value.lh + 5 : 0) + 8;
    const names = categories.map((c, i) => label('category', c, { x: plot.x + band * (i + 0.5), y: under, anchor: 'middle', maxWidth: band - 10 }));
    texts.push(...names);
    const xLabel = label('axis', axisLabel(figure.x), { x: plot.x + plot.w / 2, y: under + Math.max(...names.map((nm) => nm.h)) + 8, anchor: 'middle', maxWidth: plot.w });
    texts.push(xLabel);
    return { kind: 'bars', width, height: xLabel.y + xLabel.h + 2, plot, grid: yAxis.ticks.map(py), ticks: [], zero, key, series, texts };
  }

  /* ----------------------------------------------------------- the SVG */

  /** Escape a string for SVG text or an attribute value. */
  function esc(text) {
    return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  }

  /** A pixel as markup writes it: one decimal, no trailing zero. */
  function n(value) {
    return String(Math.round(value * 10) / 10);
  }

  /**
   * One label box as SVG text, a `<text>` per line.
   * In: a box from `label`. Out: markup, at the size and weight the box
   * was measured in. The type is set at the point the box was anchored on
   * (its left edge, centre or right edge) so that an estimate a pixel wide
   * of the painted width still leaves a tick centred under its mark and a
   * y tick flush against the plot.
   */
  function textMarkup(box) {
    const x = box.anchor === 'start' ? box.x : box.anchor === 'middle' ? box.x + box.w / 2 : box.x + box.w;
    return box.lines
      .map((line, i) => `<text class="t-${box.kind}" x="${n(x)}" y="${n(box.y + i * box.lh + box.lh / 2 + box.px * 0.36)}" font-size="${box.px}" font-weight="${box.weight}" text-anchor="${box.anchor}">${esc(line)}</text>`)
      .join('');
  }

  /**
   * A figure laid out: every mark and label as numbers, nothing drawn.
   * In: a figure record from the content map (`kind` 'line' or 'bars').
   * Out: the Chart `lineChart` or `barChart` returns. `draw` turns it into
   * markup, and the test reads its `texts` to hold every label clear of
   * every other.
   */
  function layout(figure) {
    return figure.kind === 'bars' ? barChart(figure) : lineChart(figure);
  }

  /**
   * A figure as an SVG string.
   * In: a figure record. Out: `<svg class="chart" role="img">` at the
   * Chart's own size: the gridlines and the axis, then one `<g
   * class="series tone-N" data-series="i">` per series, holding its
   * shaded range, its one line and its points (or its bars), then every
   * label. The groups are in the data's order except that the accent
   * series, tone 2, is last, so it is painted over the others. No colour is written: `orbit.css` paints each tone from the
   * theme's series tokens. A point or a bar carries a `<title>`, so
   * pointing at it gives its exact value.
   */
  function draw(figure) {
    const c = layout(figure);
    const { plot } = c;
    const right = plot.x + plot.w;
    const bottom = plot.y + plot.h;
    /* the accent is the experiment's subject: painted last, it is on top wherever it runs along another series */
    const order = c.series.map((s, i) => i).sort((a, b) => (c.series[a].tone === 2) - (c.series[b].tone === 2));
    const out = [];
    c.grid.forEach((y) => out.push(`<line class="grid" x1="${n(plot.x)}" y1="${n(y)}" x2="${n(right)}" y2="${n(y)}"/>`));
    if (c.kind === 'line') {
      c.ticks.forEach((x) => out.push(`<line class="tick" x1="${n(x)}" y1="${n(bottom)}" x2="${n(x)}" y2="${n(bottom + 4)}"/>`));
      out.push(`<line class="axis" x1="${n(plot.x)}" y1="${n(bottom)}" x2="${n(right)}" y2="${n(bottom)}"/>`);
      order.forEach((i) => {
        const s = c.series[i];
        const parts = [];
        if (s.band.length) {
          const over = s.band.map((b, i) => `${i ? 'L' : 'M'}${n(b.x)},${n(b.hi)}`).join(' ');
          const back = [...s.band].reverse().map((b) => `L${n(b.x)},${n(b.lo)}`).join(' ');
          parts.push(`<path class="band" d="${over} ${back} Z"/>`);
        }
        parts.push(`<path class="line" d="${s.points.map((p, i) => `${i ? 'L' : 'M'}${n(p.x)},${n(p.y)}`).join(' ')}"/>`);
        if (s.leader) parts.push(`<path class="leader" d="M${n(s.leader.x1)},${n(s.leader.y1)} L${n(s.leader.x2)},${n(s.leader.y2)}"/>`);
        if (s.marked) {
          s.points.slice(0, -1).forEach((p) => parts.push(`<circle class="dot" cx="${n(p.x)}" cy="${n(p.y)}" r="2.5"/>`));
        }
        parts.push(`<circle class="dot end" cx="${n(s.end.x)}" cy="${n(s.end.y)}" r="3.5"/>`);
        if (s.marked) {
          s.points.forEach((p) => parts.push(`<circle class="hit" cx="${n(p.x)}" cy="${n(p.y)}" r="8"><title>${esc(p.title)}</title></circle>`));
        }
        out.push(`<g class="series tone-${s.tone}" data-series="${i}">${parts.join('')}</g>`);
      });
    } else {
      order.forEach((i) => {
        const s = c.series[i];
        const bars = s.bars.map((b) => `<rect class="bar" x="${n(b.x)}" y="${n(b.y)}" width="${n(b.w)}" height="${n(Math.max(b.h, 0.5))}"><title>${esc(b.title)}</title></rect>`);
        out.push(`<g class="series tone-${s.tone}" data-series="${i}">${bars.join('')}</g>`);
      });
      out.push(`<line class="axis" x1="${n(plot.x)}" y1="${n(c.zero)}" x2="${n(right)}" y2="${n(c.zero)}"/>`);
      c.key.forEach((k) => out.push(`<g class="tone-${k.tone}"><rect class="bar" x="${n(k.x + 0.5)}" y="${n(k.y + 0.5)}" width="9" height="9"/></g>`));
    }
    c.texts.forEach((box) => out.push(textMarkup(box)));
    return `<svg xmlns="http://www.w3.org/2000/svg" class="chart chart-${c.kind}" viewBox="0 0 ${c.width} ${n(c.height)}" width="${c.width}" height="${n(c.height)}" role="img" aria-label="${esc(figure.title)}">${out.join('')}</svg>`;
  }

  return { layout, draw, fmt, SIZE, TYPE };
});
