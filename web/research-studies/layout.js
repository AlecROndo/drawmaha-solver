/*
 * layout.js — where everything on the two research maps sits.
 *
 * Pure geometry, no DOM: given the content map it returns a Scene, the stage
 * size and every body and label box in stage pixels. `orbit.js` draws a
 * Scene; `tests/test_research_studies.py` runs this file under Node and
 * refuses a Scene in which a label touches another label or another body
 * (moons included), or in which the floor is not smaller than every planet. Keeping the
 * positions here is what lets a copy edit fail a test instead of an eye.
 *
 * Two layouts of the same 27 tests on seven angles:
 *
 *   A  the angles are the planets. Seven circular orbits around the floor,
 *      one planet each, in the order the angles began; a planet's size is how
 *      many tests it carries and its moons are those tests. Each planet has
 *      its name beside it. The rest of the words stand in two columns beside
 *      the map, a block per angle in the same order: its name, its question,
 *      and every one of its tests by name, date and result.
 *   B  the tests are the planets. Circular rings are dates (1 October inside,
 *      31 December outside, a dashed rim for what is planned); a test sits on
 *      its date inside its angle's sector, sized by its verdict. The words
 *      stand in two columns beside the wheel: each angle's name, its
 *      question, and every one of its tests by name.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.OrbitLayout = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ------------------------------------------------------------- text */

  const NARROW = new Set("iljtfrI.,:;'|!()[] ".split(''));
  const WIDE = new Set('mwMW@%'.split(''));

  /**
   * The width a string will take, estimated without a browser.
   * In: `text`; `px`, the font size; `face`, 'sans' (Geist) or 'serif'
   * (Newsreader); `weight`, 400–600. Out: pixels. The per-character
   * widths are set so the estimate is at or above what Chrome paints for
   * every line on these two maps (measured in the browser) in those two
   * faces, as /fonts.css serves them; it is an estimate, not a guarantee
   * for arbitrary text or for another face. Both layouts break lines and
   * size label boxes with it, and the overlap test trusts the boxes, so it
   * has to err wide. The widths are tuned to the copy as it stands and are
   * re-measured when it changes: on 2026-12-23, after the rewrite in plain
   * words, the tightest of the 86 lines the two maps draw was `compared`
   * (the last line of a question, 14 px Geist), painted 65.4 px wide in
   * Chrome on macOS and estimated 65.9. That line is why the default
   * width, a lowercase letter's, is 0.58 em; at 0.57 its estimate is 65.1,
   * under what is painted. Half a pixel is no margin for another
   * platform's text rendering, and is not meant as one: what absorbs a
   * line a pixel wider than its box is the clearance the overlap test
   * holds in `tests/test_research_studies.py`: `pad` in `_boxes_intersect`
   * between two labels, and `CLEAR` between a label and any body but its
   * own.
   * Where the web fonts have not loaded, a line is painted
   * in the theme's fallback (Inter or the system sans, Georgia), which was
   * not measured: a line may then run past its box, and the test cannot
   * see it.
   */
  function textWidth(text, px, face = 'sans', weight = 400) {
    let em = 0;
    for (const ch of String(text)) {
      if (NARROW.has(ch)) em += 0.35;
      else if (WIDE.has(ch)) em += 0.88;
      else if (ch >= 'A' && ch <= 'Z') em += 0.69;
      else if (ch >= '0' && ch <= '9') em += 0.62;
      else em += 0.58;
    }
    const faceScale = face === 'serif' ? 0.98 : 1;
    const weightScale = weight >= 600 ? 1.05 : weight >= 500 ? 1.02 : 1;
    return em * px * faceScale * weightScale;
  }

  /**
   * Break a sentence into lines no wider than `maxWidth`.
   * In: `text`, the font as in `textWidth`, `maxWidth` in pixels. Out: the
   * lines, in order, split only at spaces. A question such as "How regrets
   * and strategies are weighted over time" is wrapped here rather than by
   * the browser, so the box the test checks is the box that is painted.
   */
  function wrap(text, px, face, weight, maxWidth) {
    const lines = [];
    let line = '';
    for (const word of String(text).split(' ')) {
      const trial = line ? `${line} ${word}` : word;
      if (line && textWidth(trial, px, face, weight) > maxWidth) {
        lines.push(line);
        line = word;
      } else line = trial;
    }
    if (line) lines.push(line);
    return lines;
  }

  /* ----------------------------------------------------- the content */

  /**
   * A status string as one of eight lowercase words.
   * In: the proposal's status ("WIN at equal hands, LEVEL at equal clock",
   * "RUNNING (smoke) / PLANNED"). Out: 'win', 'level', 'null', 'negative',
   * 'settled', 'running', 'planned' or 'parked', the first word that
   * applies, which is what a body's colour and size are keyed on.
   */
  function statusWord(status) {
    const s = String(status).toUpperCase();
    for (const word of ['WIN', 'LEVEL', 'NULL', 'NEGATIVE', 'RUNNING', 'PLANNED', 'PARKED']) {
      if (s.startsWith(word)) return word.toLowerCase();
    }
    return 'settled';
  }

  /**
   * An angle's tests in the order they ran.
   * In: the content map and an angle id. Out: that angle's test records,
   * dated ones first by date, undated (planned) ones last in file order.
   * Both layouts and the reading pane list an angle's tests this way.
   */
  function testsOf(map, angleId) {
    return map.tests
      .filter((t) => t.angle === angleId)
      .map((t, i) => ({ t, key: `${t.date || '9999'}-${String(i).padStart(3, '0')}` }))
      .sort((a, b) => a.key.localeCompare(b.key))
      .map((x) => x.t);
  }

  /** "2026-12-20" as "Dec 20"; an undated test as "running" or "planned". */
  function when(test) {
    if (!test.date) return statusWord(test.status) === 'running' ? 'running' : 'planned';
    const month = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][+test.date.slice(5, 7) - 1];
    return `${month} ${+test.date.slice(8, 10)}`;
  }

  /* -------------------------------------------------- label building */

  const TYPE = {
    name: { px: 24, face: 'serif', weight: 400, lh: 30 },
    question: { px: 14, face: 'sans', weight: 400, lh: 19 },
    planet: { px: 19, face: 'serif', weight: 400, lh: 24 },
    row: { px: 14.5, face: 'sans', weight: 500, lh: 24 },
    sun: { px: 15, face: 'serif', weight: 400, lh: 17 },
    sunNote: { px: 11, face: 'sans', weight: 400, lh: 14 },
  };

  /**
   * A stack of typeset lines as one box.
   * In: `id`; `lines`, each `{ text, role, ... }` with a role from `TYPE`;
   * `gapAfter`, extra pixels below named roles. Out: `{ id, w, h, lines }`
   * with every line given its `dy` (top offset) and width, and no position
   * yet. The caller places the box; the DOM paints one element per line at
   * `dy`, so the height here is the height on screen.
   */
  function block(id, lines, gapAfter = {}) {
    let y = 0;
    let w = 0;
    const out = lines.map((line) => {
      const type = TYPE[line.role];
      const width = textWidth(line.text, type.px, type.face, type.weight) + (line.indent || 0) + (line.tail || 0);
      const placed = { ...line, px: type.px, face: type.face, weight: type.weight, dy: y, lh: type.lh, w: width };
      y += type.lh + (gapAfter[line.role] && line.last ? gapAfter[line.role] : 0);
      w = Math.max(w, width);
      return placed;
    });
    return { id, w: Math.ceil(w), h: Math.ceil(y), lines: out };
  }

  /* ------------------------------------------------- the side columns */

  /**
   * The words for one angle in a side column.
   * In: the angle, its tests and the column's width in pixels. Out: an
   * unplaced block: the name, the question wrapped to the column, then one
   * row per test, its title with its date as a `tail` the DOM sets in the
   * muted ink. Every experiment is named here at rest, so the map reads
   * without a click.
   */
  function columnBlock(angle, tests, width) {
    const lines = [{ text: angle.name, role: 'name', angle: angle.id }];
    const q = wrap(angle.question, TYPE.question.px, 'sans', 400, width);
    q.forEach((text, i) => lines.push({ text, role: 'question', last: i === q.length - 1 }));
    tests.forEach((t) => {
      const date = when(t);
      lines.push({ text: t.title, role: 'row', test: t.id, status: statusWord(t.status), date, indent: 18, tail: textWidth(` ${date}`, 12, 'sans') + 10 });
    });
    return { ...block(`column:${angle.id}`, lines, { question: 8 }), kind: 'column', owns: [] };
  }

  /** The height of a column of blocks with `gap` px between them. */
  function columnHeight(blocks, gap) {
    return blocks.reduce((sum, b) => sum + b.h, 0) + gap * (blocks.length - 1);
  }

  /**
   * Stand a list of blocks in the left or right column of a stage.
   * In: the blocks top to bottom, the side, and `{ width, gap, stageWidth,
   * top }`: the column's width, the space between blocks, the stage's
   * width and the y of the first block's top. Out: the blocks placed, each
   * as wide as the column. Both studies stack their columns this way.
   */
  function standColumn(blocks, side, { width, gap, stageWidth, top }) {
    let y = Math.round(top);
    return blocks.map((b) => {
      const placed = { ...b, x: side === 'left' ? 0 : stageWidth - width, y, w: width, side };
      y += b.h + gap;
      return placed;
    });
  }

  /** The floor's own two lines (its value, what it is), placed `above` or `below` the sun. */
  function sunLabel(map, sun, side) {
    const b = block('sun', [{ text: map.root.value, role: 'sun' }, { text: map.root.note, role: 'sunNote' }]);
    const y = side === 'above' ? sun.y - sun.r - 11 - b.h : sun.y + sun.r + 11;
    return { ...b, kind: 'sun', x: Math.round(sun.x - b.w / 2), y, owns: ['sun'], side };
  }

  /* ---------------------------------------------------------- layout A */

  const A = {
    width: 1160,
    height: 780,
    sun: { x: 580, y: 392, r: 8 },
    orbit: { r0: 84, step: 32 },
    moon: { r: 5, off: 11 },
    nameGap: 10,
    column: { width: 252, gap: 28 },
    /* innermost first: the order the angles began, which is also the order
       their blocks are read in, down the left column and then the right.
       Each planet's bearing on its orbit (degrees, 0 = right, counter-
       clockwise) and the side its name stands on were placed by hand: the
       left column's planets on the left of the floor, the right column's on
       the right, every name on clear paper. The test refuses a placement
       that is not, and one that lists a right-column angle before a
       left-column one: the blocks would then be read in another order than
       the orbits (`test_study_a_lists_every_experiment_beside_its_map`). */
    place: [
      { id: 'foundation', bearing: 120, side: 'above', column: 'left' },
      { id: 'net', bearing: 188, side: 'left', column: 'left' },
      { id: 'averaging', bearing: 243, side: 'below', column: 'left' },
      { id: 'sampling', bearing: 38, side: 'right', column: 'right' },
      { id: 'rigor', bearing: 350, side: 'below', column: 'right' },
      { id: 'variance', bearing: 300, side: 'below', column: 'right' },
      { id: 'sizing', bearing: 72, side: 'right', column: 'right' },
    ],
  };

  /**
   * Layout A: the angles as planets, their tests as moons, the words in two columns.
   * In: the content map. Out: a Scene `{ layout, width, height, sun,
   * orbits, bodies, labels }` in stage pixels. A body is `{ id, kind:
   * 'angle', x, y, r, ring, orbit, moons: [{ id, x, y, r, status }] }`
   * (`ring` is the radius its moons sit at). A label is a placed block `{
   * id, kind, x, y, w, h, lines, owns, side }` of one of three kinds: a
   * 'planet' name beside its planet, a 'column' block for an angle (in the
   * planets' order), and the 'sun' label, last.
   */
  function layoutA(map) {
    const { sun } = A;
    const bodies = [];
    const names = [];
    const orbits = [];
    const columns = { left: [], right: [] };
    A.place.forEach((p, k) => {
      const angle = map.angles.find((a) => a.id === p.id);
      const tests = testsOf(map, p.id);
      const radius = A.orbit.r0 + k * A.orbit.step;
      const th = (p.bearing * Math.PI) / 180;
      const x = sun.x + radius * Math.cos(th);
      const y = sun.y - radius * Math.sin(th);
      const r = 12 + 4.5 * tests.length;
      orbits.push({ r: radius });
      const ring = r + A.moon.off;
      const moons = tests.map((t, i) => {
        const a = -Math.PI / 2 + (i * 2 * Math.PI) / tests.length;
        return { id: t.id, x: x + ring * Math.cos(a), y: y + ring * Math.sin(a), r: A.moon.r, status: statusWord(t.status) };
      });
      bodies.push({ id: p.id, kind: 'angle', x, y, r, ring, orbit: k, moons });

      const b = block(`planet:${p.id}`, [{ text: angle.name, role: 'planet' }]);
      const reach = ring + A.moon.r + A.nameGap;
      const pos = {
        right: { x: x + reach, y: y - b.h / 2 },
        left: { x: x - reach - b.w, y: y - b.h / 2 },
        above: { x: x - b.w / 2, y: y - reach - b.h },
        below: { x: x - b.w / 2, y: y + reach },
      }[p.side];
      names.push({ ...b, kind: 'planet', x: Math.round(pos.x), y: Math.round(pos.y), owns: [p.id], side: p.side });
      columns[p.column].push(columnBlock(angle, tests, A.column.width));
    });
    /* both columns start level, at the top of the taller one centred on the floor: two headings side by side read as one list in two parts */
    const tallest = Math.max(columnHeight(columns.left, A.column.gap), columnHeight(columns.right, A.column.gap));
    const stand = { width: A.column.width, gap: A.column.gap, stageWidth: A.width, top: sun.y - tallest / 2 };
    const blocks = [...standColumn(columns.left, 'left', stand), ...standColumn(columns.right, 'right', stand)];
    return { layout: 'A', width: A.width, height: A.height, sun, orbits, bodies, labels: [...names, ...blocks, sunLabel(map, sun, 'below')] };
  }

  /* ---------------------------------------------------------- layout B */

  const B = {
    width: 1160,
    height: 780,
    sun: { x: 580, y: 392, r: 7 },
    ring: { r0: 70, r1: 268, planned: 304 },
    from: '2026-10-01',
    to: '2026-12-31',
    radius: { win: 18, negative: 14, null: 14, level: 14, settled: 12, running: 12, planned: 9, parked: 9 },
    minGap: 7,
    minStep: 5,
    /* how far past its predecessor a planet may be stepped, in degrees, before the fan gives up */
    sweep: 200,
    column: { width: 252, gap: 30 },
    /* each angle's sector bearing (degrees, 0 = right, counter-clockwise)
       and the column its words stand in, top to bottom in sector order */
    place: [
      { id: 'variance', bearing: 125, column: 'left' },
      { id: 'net', bearing: 172, column: 'left' },
      { id: 'foundation', bearing: 218, column: 'left' },
      { id: 'sizing', bearing: 258, column: 'left' },
      { id: 'sampling', bearing: 55, column: 'right' },
      { id: 'averaging', bearing: 5, column: 'right' },
      { id: 'rigor', bearing: 312, column: 'right' },
    ],
  };

  /** A test's distance from the floor in layout B: its date on the rings, or the planned rim. */
  function ringRadius(test) {
    if (!test.date) return B.ring.planned;
    const t0 = Date.parse(B.from);
    const t1 = Date.parse(B.to);
    return B.ring.r0 + ((Date.parse(test.date) - t0) / (t1 - t0)) * (B.ring.r1 - B.ring.r0);
  }

  /**
   * Fan one angle's tests across its sector without two planets touching.
   * In: the tests in time order, the sector's centre bearing in degrees,
   * and `turn`, +1 or -1, the way the fan opens. Out: one `{ test, bearing,
   * radius, r }` each. A test's radius is its date; its bearing is the
   * smallest step past its predecessor that leaves `B.minGap` px between it
   * and every planet already placed, and the whole fan is then centred on
   * the sector. Three tests finished on the same day (the VR trio) would
   * otherwise sit on one point. `turn` is chosen so that later tests sit
   * lower on the page on both sides of the wheel, the order their names
   * are listed in beside it. Throws, naming the test, when `B.sweep`
   * degrees of stepping find no clear bearing: the sector is full, and a
   * planet drawn on top of another would say so less plainly.
   */
  function fan(tests, centre, turn) {
    const placed = [];
    let bearing = 0;
    tests.forEach((test, i) => {
      const radius = ringRadius(test);
      const r = B.radius[statusWord(test.status)];
      if (i > 0) {
        bearing += B.minStep;
        let clear = false;
        for (let guard = 0; guard <= B.sweep / 0.5; guard++) {
          const th = (bearing * Math.PI) / 180;
          clear = placed.every((p) => {
            const pt = (p.bearing * Math.PI) / 180;
            const d = Math.hypot(radius * Math.cos(th) - p.radius * Math.cos(pt), radius * Math.sin(th) - p.radius * Math.sin(pt));
            return d >= r + p.r + B.minGap;
          });
          if (clear) break;
          bearing += 0.5;
        }
        if (!clear) {
          throw new Error(`layout B: no room for ${test.id} in the ${test.angle} sector: ${B.sweep}° past its predecessor it is still within ${B.minGap} px of a planet already placed`);
        }
      }
      placed.push({ test, bearing, radius, r });
    });
    return placed.map((p) => ({ ...p, bearing: centre + turn * (p.bearing - bearing / 2) }));
  }

  /**
   * Layout B: every test a planet on dated rings, the words in two columns.
   * In: the content map. Out: a Scene like `layoutA`'s, with `orbits` as
   * the date rings `{ r, label, dashed }`, a body per test `{ id, kind:
   * 'test', angle, x, y, r, status }`, and two kinds of label: a 'column'
   * block per angle, then the 'sun' label, last.
   */
  function layoutB(map) {
    const { sun } = B;
    const bodies = [];
    const columns = { left: [], right: [] };
    B.place.forEach((p) => {
      const angle = map.angles.find((a) => a.id === p.id);
      const tests = testsOf(map, p.id);
      fan(tests, p.bearing, p.column === 'right' ? -1 : 1).forEach(({ test, bearing, radius, r }) => {
        const th = (bearing * Math.PI) / 180;
        bodies.push({ id: test.id, kind: 'test', angle: p.id, x: sun.x + radius * Math.cos(th), y: sun.y - radius * Math.sin(th), r, status: statusWord(test.status) });
      });
      columns[p.column].push(columnBlock(angle, tests, B.column.width));
    });
    /* each column is centred on the floor by itself */
    const stand = (blocks) => ({ width: B.column.width, gap: B.column.gap, stageWidth: B.width, top: sun.y - columnHeight(blocks, B.column.gap) / 2 });
    const labels = [...standColumn(columns.left, 'left', stand(columns.left)), ...standColumn(columns.right, 'right', stand(columns.right))];
    const date = (d) => ringRadius({ date: d });
    const orbits = [
      { r: date('2026-11-01'), label: 'Nov' },
      { r: date('2026-12-01'), label: 'Dec' },
      { r: B.ring.r1, label: '' },
      { r: B.ring.planned, label: 'next', dashed: true },
    ];
    /* above the centre: the earliest experiments sit just below and to the left of it */
    return { layout: 'B', width: B.width, height: B.height, sun, orbits, bodies, labels: [...labels, sunLabel(map, sun, 'above')] };
  }

  return { layoutA, layoutB, textWidth, wrap, statusWord, testsOf, when, TYPE };
});
