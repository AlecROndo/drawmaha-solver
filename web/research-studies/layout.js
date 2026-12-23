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
 * Two layouts of the same tests on the same angles, however many the
 * generated content map holds (five angles and thirteen tests when this was
 * written):
 *
 *   A  the angles are the planets. One circular orbit each around the floor,
 *      in the order the content map lists them; a planet's size is how many
 *      tests it carries and its moons are those tests. Each planet has its
 *      name under it. The planets go round the floor together on the page
 *      (orbit.css), so the Scene is the pose the turn starts from and
 *      `poseA` is the same arrangement at any later moment; it is laid out
 *      to be clear through the whole turn. The rest of the words stand in two columns beside
 *      the map, a block per angle in the same order: its name, its question,
 *      and every one of its tests by name, date and result.
 *   B  the tests are the planets. Circular rings are dates (the first day of
 *      the month the earliest test finished in inside, the last day of the
 *      latest one's month outside); a test sits on its date inside its
 *      angle's sector, sized by its verdict. The words stand in two columns
 *      beside the wheel: each angle's name, its question, and every one of
 *      its tests by name.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.OrbitLayout = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ------------------------------------------------------------- text */

  /* A character's width in em of Geist at weight 400, by class, then by name
     for the ones no class fits. Set at or above what Chrome paints for each
     (measured one character at a time, 2026-12-23), so a line of two or
     three characters is as safe as a long one. The Greek letters, the
     arrows and the mathematical signs are not in Geist and are painted in
     the system's fallback face; their widths here are that face's on macOS,
     rounded up. */
  const WIDTH = { narrow: 0.35, mid: 0.41, lower: 0.58, round: 0.595, broad: 0.615, digit: 0.62, cap: 0.71, capRound: 0.73, capWide: 0.76, wide: 0.88, other: 0.7 };
  const CLASS = {};
  for (const [name, chars] of Object.entries({
    narrow: "iljI.,:;'|!() ",
    mid: 'tfr[]',
    round: 'adpq',
    broad: 'bgkx',
    capRound: 'CG',
    capWide: 'NOQ',
    wide: 'mw@%',
  })) for (const ch of chars) CLASS[ch] = WIDTH[name];
  const GLYPH = {
    M: 0.9, W: 0.92, '&': 0.73, '=': 0.68, '+': 0.6, '?': 0.6, _: 0.6,
    '×': 0.58, '·': 0.35, '÷': 0.6, '−': 0.6, '–': 0.62, '…': 0.66, '²': 0.62, 'ₒ': 0.58, 'í': 0.35, 'č': 0.58, 'û': 0.6,
    'Π': 0.83, '∏': 0.86, 'Σ': 0.63, 'π': 0.69, 'α': 0.62, 'β': 0.62, 'ε': 0.62, 'μ': 0.62, 'σ': 0.62,
    '√': 0.69, '∈': 0.6, '∞': 0.87, '←': 1.03, '→': 1.03, '↑': 0.74, '↓': 0.74,
  };

  /**
   * One character's width in em of Geist 400: its own entry in `GLYPH`, else its class's.
   * In: a character. Out: em. A letter is 0.58 unless it is narrow, round
   * or broad; a capital 0.71 unless round or wide; a digit 0.62 (the site
   * sets tabular numerals, all one width); any other character with no
   * entry of its own, which is one the copy has not used before, 0.7.
   */
  function glyphWidth(ch) {
    if (ch in GLYPH) return GLYPH[ch];
    if (ch in CLASS) return CLASS[ch];
    if (ch >= 'a' && ch <= 'z') return WIDTH.lower;
    if (ch >= 'A' && ch <= 'Z') return WIDTH.cap;
    if (ch >= '0' && ch <= '9') return WIDTH.digit;
    return ch.charCodeAt(0) < 128 ? WIDTH.lower : WIDTH.other;
  }

  /**
   * The width a string will take, estimated without a browser.
   * In: `text`; `px`, the font size; `face`, 'sans' (Geist) or 'serif'
   * (Newsreader); `weight`, 400–600. Out: pixels: the sum of each
   * character's width (`glyphWidth`), scaled for the face and the weight.
   * The widths are set so the estimate is at or above what Chrome paints
   * in those two faces as /fonts.css serves them; it is an estimate, not a
   * guarantee for another face. Both layouts break lines and size label
   * boxes with it, `charts.js` sizes every tick, value and name with it,
   * and the overlap tests trust those boxes, so it has to err wide.
   *
   * It was first tuned on whole lines of the map, where a narrow letter
   * hid a wide one. The charts set fragments (a category that is the one
   * letter `t`, a name's last line that is `Π`), and on 2026-12-23, with
   * the generated copy in place, those two were painted 4.8 and 9.3 px
   * against estimates of 4.2 and 7.4. Every character the copy uses was
   * then measured alone, in Geist at 400, 500 and 600, and each class
   * raised to cover its widest member. Newsreader was measured at 400
   * the same way: its lowercase is a hundredth narrower than Geist's and
   * its capitals a tenth of an em wider (H is 0.80 em), which is the
   * serif's scale and the allowance for a capital below. No character of
   * the copy is now painted wider than estimated in either face, and no
   * string of it at the sizes the map and the charts set.
   *
   * What absorbs a line a pixel wider than its box on another platform's
   * text rendering is the clearance the overlap test holds in
   * `tests/test_research_studies.py`: `pad` in `_boxes_intersect` between
   * two labels, and `CLEAR` between a label and any body but its own.
   * Where the web fonts have not loaded, a line is painted in the theme's
   * fallback (Inter or the system sans, Georgia), which was not measured:
   * a line may then run past its box, and the test cannot see it.
   */
  function textWidth(text, px, face = 'sans', weight = 400) {
    const serif = face === 'serif';
    let em = 0;
    for (const ch of String(text)) em += glyphWidth(ch) + (serif && ch >= 'A' && ch <= 'Z' ? 0.1 : 0);
    const faceScale = serif ? 0.99 : 1;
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
   * A status as one of four lowercase words.
   * In: a test's status, one of WIN, NULL, NEGATIVE or SETTLED (the
   * generator refuses any other). Out: 'win', 'null', 'negative' or
   * 'settled', which is what a body's colour and size are keyed on and
   * what the sheet's classes are named for.
   */
  function statusWord(status) {
    return String(status).toLowerCase();
  }

  /**
   * An angle's tests in the order they are argued.
   * In: the content map and an angle id. Out: that angle's test records in
   * the content map's own order, which is the order its module lists them
   * in and need not be the order they ran. Both layouts and the reading
   * pane list an angle's tests this way.
   */
  function testsOf(map, angleId) {
    return map.tests.filter((t) => t.angle === angleId);
  }

  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  /** The day a test finished, "2026-12-20", as "Dec 20": what a row and the pane print beside its name. */
  function when(test) {
    return `${MONTHS[+test.date.slice(5, 7) - 1]} ${+test.date.slice(8, 10)}`;
  }

  /* -------------------------------------------------- label building */

  const TYPE = {
    name: { px: 24, face: 'serif', weight: 400, lh: 30 },
    question: { px: 14, face: 'sans', weight: 400, lh: 19 },
    planet: { px: 19, face: 'serif', weight: 400, lh: 24 },
    /* a row is its title on one line or more, 18 px each, with 3 px above and below: 24 px when the title fits on one */
    row: { px: 14.5, face: 'sans', weight: 500, lh: 18, pad: 3 },
    sun: { px: 15, face: 'serif', weight: 400, lh: 17 },
    sunNote: { px: 11, face: 'sans', weight: 400, lh: 14 },
    /* the contents list of study A's focused view, in the theme's rail: a link is its title on lines of 18 px with 5 px above and below */
    contents: { px: 13, face: 'sans', weight: 400, lh: 18, pad: 5 },
  };

  /**
   * A stack of typeset lines as one box.
   * In: `id`; `lines`, each `{ text, role, ... }` with a role from `TYPE`,
   * and `parts` where the text was already broken into several lines (a
   * row's wrapped title); `gapAfter`, extra pixels below named roles. Out:
   * `{ id, w, h, lines }` with every line given its `dy` (top offset), its
   * height `h` and its width (the widest of its parts, with its indent and
   * tail), and no position yet. The caller places the box; the DOM paints
   * one element per line at `dy`, `h` tall, so the height here is the
   * height on screen.
   */
  function block(id, lines, gapAfter = {}) {
    let y = 0;
    let w = 0;
    const out = lines.map((line) => {
      const type = TYPE[line.role];
      const parts = line.parts || [line.text];
      const width = Math.max(...parts.map((part) => textWidth(part, type.px, type.face, type.weight))) + (line.indent || 0) + (line.tail || 0);
      const h = parts.length * type.lh + 2 * (type.pad || 0);
      const placed = { ...line, px: type.px, face: type.face, weight: type.weight, dy: y, lh: type.lh, h, w: width };
      y += h + (gapAfter[line.role] && line.last ? gapAfter[line.role] : 0);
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
   * muted ink. A title too long for the room between the row's dot (the
   * `indent`) and its date is wrapped here into `parts`, and the page
   * prints those parts with a break between them: a technical title runs
   * to 30 characters and more, and a row the browser wrapped by itself
   * would be taller than the box the overlap test was given. Every
   * experiment is named here at rest, so the map reads without a click.
   */
  function columnBlock(angle, tests, width) {
    const lines = [{ text: angle.name, role: 'name', angle: angle.id }];
    const q = wrap(angle.question, TYPE.question.px, 'sans', 400, width);
    q.forEach((text, i) => lines.push({ text, role: 'question', last: i === q.length - 1 }));
    const row = TYPE.row;
    tests.forEach((t) => {
      const date = when(t);
      const indent = 18;
      const tail = textWidth(` ${date}`, 12, 'sans') + 10;
      const parts = wrap(t.title, row.px, row.face, row.weight, width - indent - tail);
      lines.push({ text: t.title, parts, role: 'row', test: t.id, status: statusWord(t.status), date, indent, tail });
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
    height: 664,
    sun: { x: 580, y: 330, r: 8 },
    /* the planets go round the floor together (orbit.css), so the orbits
       are sized for the whole turn and not for one pose. The innermost has
       to carry its planet, ring of moons and name round the floor's label
       without touching it (the label's far corner is 83 px from the
       floor); the outermost has to keep its planet's ring 16 px out of
       both side columns, which start 284 px either side of the floor.
       134 + 4 × 22 = 222 leaves room for one more test on any angle. */
    orbit: { r0: 134, step: 22 },
    moon: { r: 5, off: 11 },
    nameGap: 10,
    /* a planet's name wider than this is broken at its spaces: on one line
       "Variance reduction" is 179 px, and a box that wide carried round
       an orbit reaches into a column at one side and through a neighbour's
       ring on the way */
    nameWidth: 96,
    column: { width: 296, gap: 32 },
    /* the focused view. The camera lands every angle's disc on one centre
       and one radius, high in the column left of the pane (`pane` is where
       the pane starts), so that the contents list fits under the largest
       ring of dots, a two-test angle's, inside the map's height. `back`
       is the link back as orbit.css sets it; `list` the contents list: its
       left edge, its top, its width, the height of its heading and how far
       a title is set in from its left (the rail's padding, the status dot
       and the gap after it). */
    focus: { x: 236, y: 217, r: 88, pane: 440, back: { x: 3, y: 12, h: 34 }, list: { x: 84, y: 396, w: 300, head: 27, indent: 31 } },
    /* innermost first: the order the content map lists the angles in, which
       is also the order their blocks are read in, down the left column and
       then the right.
       Each planet's bearing on its orbit (degrees, 0 = right, counter-
       clockwise) is where it stands at rest, before the turn begins and
       for a reader who has asked for no motion: five bearings 72° apart,
       so the planets keep as far from one another as five can, started
       where the left column's three are left of the floor and the right
       column's two are right of it. `side` is where its name stands, and
       stays, through the turn: below every planet, because a name beside
       one would reach a column when its planet is at that side of its
       orbit. The test walks the whole turn and refuses a placement in
       which anything touches (`test_nothing_overlaps_at_any_moment_of_the_turn`),
       and one that lists a right-column angle before a left-column one:
       the blocks would then be read in another order than the orbits
       (`test_study_a_lists_every_experiment_beside_its_map`). */
    place: [
      { id: 'deepcfr', bearing: 110, side: 'below', column: 'left' },
      { id: 'capacity', bearing: 182, side: 'below', column: 'left' },
      { id: 'regret', bearing: 254, side: 'below', column: 'left' },
      { id: 'sampling', bearing: 38, side: 'below', column: 'right' },
      { id: 'variance', bearing: 326, side: 'below', column: 'right' },
    ],
  };

  /**
   * Layout A: the angles as planets, their tests as moons, the words in two columns.
   * In: the content map. Out: a Scene `{ layout, width, height, sun,
   * orbits, bodies, labels }` in stage pixels. A body is `{ id, kind:
   * 'angle', x, y, r, ring, orbit, moons: [{ id, x, y, r, status }] }`
   * (`ring` is the radius its moons sit at). A label is a placed block `{
   * id, kind, x, y, w, h, lines, owns, side }` of one of three kinds: a
   * 'planet' name beside its planet (its one line carries `parts`, the
   * name as broken at `A.nameWidth`), a 'column' block for an angle (in
   * the planets' order), and the 'sun' label, last. This is the resting
   * pose: where the turn starts and what stands still under reduced
   * motion. `poseA` gives the planets and their names at any other moment.
   */
  function layoutA(map) {
    const { sun } = A;
    const bodies = [];
    const names = [];
    const orbits = [];
    const columns = { left: [], right: [] };
    A.place.forEach((p, k) => {
      const angle = map.angles.find((a) => a.id === p.id);
      if (!angle) throw new Error(`layout A places ${p.id}, which is not a research area in the content map`);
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

      const type = TYPE.planet;
      const b = block(`planet:${p.id}`, [{ text: angle.name, parts: wrap(angle.name, type.px, type.face, type.weight, A.nameWidth), role: 'planet' }]);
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
    const unplaced = map.angles.filter((a) => !A.place.some((p) => p.id === a.id)).map((a) => a.id);
    if (unplaced.length) throw new Error(`layout A has no place for ${unplaced.join(', ')}: add it to A.place`);
    /* both columns start level, at the top of the taller one centred on the floor: two headings side by side read as one list in two parts */
    const tallest = Math.max(columnHeight(columns.left, A.column.gap), columnHeight(columns.right, A.column.gap));
    const stand = { width: A.column.width, gap: A.column.gap, stageWidth: A.width, top: sun.y - tallest / 2 };
    const blocks = [...standColumn(columns.left, 'left', stand), ...standColumn(columns.right, 'right', stand)];
    return { layout: 'A', width: A.width, height: A.height, sun, orbits, bodies, labels: [...names, ...blocks, sunLabel(map, sun, 'below')] };
  }

  /* ------------------------------------------------ layout A, turning */

  /**
   * A point carried round a centre.
   * In: `point` and `centre`, each `{ x, y }` in stage pixels; `degrees`,
   * clockwise on the page, the way CSS's `rotate()` turns. Out: `{ x, y }`,
   * the point after the turn, as far from the centre as before. It is the
   * arithmetic of the `revolve` keyframes in orbit.css restated, so that
   * `poseA` can say where a planet is without a browser.
   */
  function turned(point, centre, degrees) {
    const t = (degrees * Math.PI) / 180;
    const dx = point.x - centre.x;
    const dy = point.y - centre.y;
    return { x: centre.x + dx * Math.cos(t) - dy * Math.sin(t), y: centre.y + dx * Math.sin(t) + dy * Math.cos(t) };
  }

  /**
   * Layout A at one moment of its turn.
   * In: layout A's Scene and `degrees`, how far the planets have gone
   * round the floor together since the resting pose, clockwise. Out: `{
   * turn, bodies, names }`: `turn` is `degrees`; a body is `{ id, x, y, r,
   * ring }`, its centre carried round the floor on its own orbit, its
   * sizes unchanged; a name is `{ id, owns, x, y, w, h }`, the planet
   * label's box moved by exactly what its planet moved, so it is upright
   * and on the same side of its planet at every turn. The moons are not
   * placed: each ring goes round its planet at a period of its own, out
   * of step with the system's turn, so where a moon stands at a given
   * `degrees` is not fixed. A caller that checks clearance takes the ring
   * as the whole circle of radius `ring`: a bound that holds wherever the
   * moons are, not a claim about where they are. The floor, its label and the side
   * columns do not move and are read off the Scene.
   *
   * The page turns by CSS alone (orbit.css: one group of planets and one
   * of names on the same keyframes, each name turned back about its
   * planet); this function is the same motion as numbers. The overlap
   * test walks it through a whole turn, and `orbit.js` asks it where a
   * planet has got to when the camera has to fly there.
   */
  function poseA(scene, degrees) {
    const moved = {};
    const bodies = scene.bodies.map((b) => {
      const at = turned(b, scene.sun, degrees);
      moved[b.id] = { dx: at.x - b.x, dy: at.y - b.y };
      return { id: b.id, x: at.x, y: at.y, r: b.r, ring: b.ring };
    });
    const names = scene.labels.filter((label) => label.kind === 'planet').map((label) => {
      const { dx, dy } = moved[label.owns[0]];
      return { id: label.id, owns: label.owns, x: label.x + dx, y: label.y + dy, w: label.w, h: label.h };
    });
    return { turn: degrees, bodies, names };
  }

  /* ------------------------------------------------ layout A, focused */

  /**
   * Study A's focused view: what stands beside the reading pane.
   * In: the content map and the id of the angle the camera has gone to.
   * Out: `{ planet, back, contents, pane, width, height }` in stage
   * pixels. `planet` is the angle's body where the camera lands it, `{ x,
   * y, r, ring, moons: [{ id, x, y, r, status }] }`, every length scaled
   * by the same factor the camera uses (`A.focus.r` over the body's own
   * radius), so an angle with fewer tests has larger dots. The dots are
   * given where they stand at rest; on the page the ring is wherever its
   * turn was stopped, so a caller that needs clear paper takes the whole
   * circle of radius `ring`. `back` is the
   * box of the link back to the whole map, with its words. `contents` is
   * the list of the angle's tests under the planet, `{ x, y, w, h, head:
   * { text, h }, items: [{ id, title, parts, status, dy, h, w }] }`: each
   * title wrapped to the list's width, each item as tall as its lines.
   * `pane` is the x the reading pane starts at. `orbit.js` writes the
   * list from these numbers, and the test holds the three clear of one
   * another and inside the map's height, which is all of them the window
   * keeps in view while the pane scrolls.
   */
  function focusA(map, angleId) {
    const f = A.focus;
    const body = layoutA(map).bodies.find((b) => b.id === angleId);
    const scale = f.r / body.r;
    const moons = body.moons.map((m) => ({ ...m, x: f.x + scale * (m.x - body.x), y: f.y + scale * (m.y - body.y), r: m.r * scale }));
    const planet = { id: angleId, x: f.x, y: f.y, r: f.r, ring: body.ring * scale, moons };

    const type = TYPE.contents;
    let dy = f.list.head;
    const items = testsOf(map, angleId).map((t) => {
      const parts = wrap(t.title, type.px, type.face, type.weight, f.list.w - f.list.indent);
      const item = { id: t.id, title: t.title, parts, status: statusWord(t.status), dy, h: parts.length * type.lh + 2 * type.pad };
      item.w = f.list.indent + Math.max(...parts.map((part) => textWidth(part, type.px, type.face, type.weight)));
      dy += item.h;
      return item;
    });
    const contents = { x: f.list.x, y: f.list.y, w: f.list.w, h: dy, head: { text: 'Experiments', h: f.list.head }, items };
    const words = '← All research areas';
    const back = { ...f.back, w: Math.ceil(textWidth(words, 13, 'sans') + 24), text: words };
    return { planet, back, contents, pane: f.pane, width: A.width, height: A.height };
  }

  /**
   * Which section of a long page the reader is at.
   * In: `tops`, the sections' tops in viewport pixels, in page order;
   * `line`, the reading line, so a section has been reached once its top
   * is at or above it; `atEnd`, whether the page is scrolled to its end.
   * Out: the index of the last section reached; the first when none has
   * been, because an area just opened is read from its first experiment;
   * the last when the page is at its end, where a short final section's
   * top may never climb to the line; -1 for no sections. It is the live
   * research page's rule (rung3-viz's `contents.ts`) but for the first
   * case, and `orbit.js` marks the contents list and the planet's ring
   * with its answer on every scroll.
   */
  function currentSection(tops, line, atEnd) {
    if (!tops.length) return -1;
    if (atEnd) return tops.length - 1;
    let at = 0;
    tops.forEach((top, i) => {
      if (top <= line) at = i;
    });
    return at;
  }

  /* ---------------------------------------------------------- layout B */

  const B = {
    width: 1160,
    height: 780,
    sun: { x: 580, y: 392, r: 7 },
    ring: { r0: 70, r1: 268 },
    radius: { win: 18, negative: 14, null: 14, settled: 12 },
    minGap: 7,
    minStep: 5,
    /* how far past its predecessor a planet may be stepped, in degrees, before the fan gives up */
    sweep: 200,
    column: { width: 264, gap: 32 },
    /* each angle's sector bearing (degrees, 0 = right, counter-clockwise)
       and the column its words stand in, top to bottom in sector order */
    place: [
      { id: 'deepcfr', bearing: 130, column: 'left' },
      { id: 'capacity', bearing: 185, column: 'left' },
      { id: 'regret', bearing: 240, column: 'left' },
      { id: 'sampling', bearing: 40, column: 'right' },
      { id: 'variance', bearing: 330, column: 'right' },
    ],
  };

  /**
   * The stretch of dates layout B's rings cover.
   * In: the content map. Out: `{ from, to }` in milliseconds: the first
   * day of the month the earliest test finished in and the first day of
   * the month after the latest one's. The rings are read off the tests so
   * that an experiment dated outside a range typed here cannot land on the
   * floor or off the wheel.
   */
  function dateSpan(map) {
    const days = map.tests.map((t) => t.date).sort();
    const first = days[0];
    const last = days[days.length - 1];
    const year = +last.slice(0, 4);
    const month = +last.slice(5, 7);
    return { from: Date.UTC(+first.slice(0, 4), +first.slice(5, 7) - 1, 1), to: Date.UTC(month === 12 ? year + 1 : year, month % 12, 1) };
  }

  /** A day's distance from the floor in layout B: `time` (ms) placed linearly between the inner and the outer ring of `span`. */
  function ringRadius(time, span) {
    return B.ring.r0 + ((time - span.from) / (span.to - span.from)) * (B.ring.r1 - B.ring.r0);
  }

  /**
   * Layout B's rings: one where each month after the first begins, named for it, and the unnamed outer rim.
   * In: the span from `dateSpan`. Out: `[{ r, label }]`, inside out.
   */
  function monthRings(span) {
    const rings = [];
    const start = new Date(span.from);
    for (let m = 1; ; m++) {
      const time = Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + m, 1);
      if (time >= span.to) break;
      rings.push({ r: ringRadius(time, span), label: MONTHS[new Date(time).getUTCMonth()] });
    }
    return [...rings, { r: B.ring.r1, label: '' }];
  }

  /**
   * Fan one angle's tests across its sector without two planets touching.
   * In: the tests in the order they are listed, the sector's centre
   * bearing in degrees, `turn`, +1 or -1, the way the fan opens, and the
   * span of dates the rings cover. Out: one `{ test, bearing, radius, r }`
   * each. A test's radius is its date; its bearing is the smallest step
   * past its predecessor that leaves `B.minGap` px between it and every
   * planet already placed, and the whole fan is then centred on the
   * sector. Tests finished on the same day would otherwise sit on one
   * point. `turn` is chosen so that a test listed later sits lower on the
   * page on both sides of the wheel, the order their names are listed in
   * beside it. Throws, naming the test, when `B.sweep`
   * degrees of stepping find no clear bearing: the sector is full, and a
   * planet drawn on top of another would say so less plainly.
   */
  function fan(tests, centre, turn, span) {
    const placed = [];
    let bearing = 0;
    tests.forEach((test, i) => {
      const radius = ringRadius(Date.parse(test.date), span);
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
   * the date rings `{ r, label }`, a body per test `{ id, kind:
   * 'test', angle, x, y, r, status }`, and two kinds of label: a 'column'
   * block per angle, then the 'sun' label, last.
   */
  function layoutB(map) {
    const { sun } = B;
    const bodies = [];
    const columns = { left: [], right: [] };
    const span = dateSpan(map);
    B.place.forEach((p) => {
      const angle = map.angles.find((a) => a.id === p.id);
      if (!angle) throw new Error(`layout B places ${p.id}, which is not a research area in the content map`);
      const tests = testsOf(map, p.id);
      fan(tests, p.bearing, p.column === 'right' ? -1 : 1, span).forEach(({ test, bearing, radius, r }) => {
        const th = (bearing * Math.PI) / 180;
        bodies.push({ id: test.id, kind: 'test', angle: p.id, x: sun.x + radius * Math.cos(th), y: sun.y - radius * Math.sin(th), r, status: statusWord(test.status) });
      });
      columns[p.column].push(columnBlock(angle, tests, B.column.width));
    });
    /* each column is centred on the floor by itself */
    const stand = (blocks) => ({ width: B.column.width, gap: B.column.gap, stageWidth: B.width, top: sun.y - columnHeight(blocks, B.column.gap) / 2 });
    const labels = [...standColumn(columns.left, 'left', stand(columns.left)), ...standColumn(columns.right, 'right', stand(columns.right))];
    /* above the centre: the earliest experiments sit just below and to the left of it */
    return { layout: 'B', width: B.width, height: B.height, sun, orbits: monthRings(span), bodies, labels: [...labels, sunLabel(map, sun, 'above')] };
  }

  return { layoutA, layoutB, poseA, turned, focusA, currentSection, textWidth, wrap, statusWord, testsOf, when, TYPE, FOCUS_A: A.focus };
});
