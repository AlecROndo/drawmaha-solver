/*
 * orbit.js — draws a research map, moves the camera, writes the reading pane.
 *
 * One entry point for a page, `OrbitStudy.mount(stage, { layout })`, used
 * by both studies (the functions that write the markup are exported beside
 * it for the test, which reads their words under Node).
 * `layout.js` says where everything sits and `charts.js` draws a figure;
 * this file turns the Scene into three layers inside the stage and keeps
 * them in step with one piece of state, the URL's hash:
 *
 *   the sky    an SVG whose single group, the world, holds orbits, the floor
 *              and the bodies. The camera is that group's transform. In
 *              study A the planets are in a group of their own inside it,
 *              the system, which orbit.css turns about the floor at rest.
 *   the words  HTML over the sky, moved by the same camera: a name beside
 *              each planet (A), a block per angle in the two side columns
 *              and the floor's value, one element per line at the offsets
 *              the layout computed. A's names are in a group that turns
 *              with the system, each turned back so it stays upright.
 *   the focus  what the camera lands on: what is written on the planet, and
 *              the reading pane beside it, which holds each experiment's
 *              method, result, charts, argument and references. In study
 *              A the pane holds every experiment of the area, one section
 *              after another, and a contents list under the planet links
 *              them and marks the one being read.
 *
 * The sky and the words are the view, a box the height of the map. The
 * pane is in the page's flow and is usually far taller: the stage grows to
 * hold it, the page scrolls, and the view stays beside it as it does.
 *
 * The hash names the focused body (`#sampling`, `#pcs`); no hash is the
 * whole map. A click is therefore a link: the browser's back button undoes
 * it, and a deep link arrives already focused with no flight to sit through.
 * In study A a test's hash is its section of its area's pane: following it
 * scrolls there, as a link to a heading does on any page, and scrolling past
 * a section moves the contents list's marker and leaves the address alone.
 * Escape and the "←" link also return to the whole map, but as a step
 * forward, a new history entry and not a popped one (a deep link has no
 * entry behind it to pop), so Back after either flies to the body just left.
 */
(function (root) {
  'use strict';

  const L = root.OrbitLayout;
  const C = root.OrbitCharts;
  const MAP = root.CONTENT_MAP;

  /* what a reader is told each of the generator's four statuses means: the method beat its
     reference, made no difference beyond noise, was worse, or was a measurement with no winner to name */
  const STATUS_NAME = { win: 'Better', null: 'No real change', negative: 'Worse', settled: 'Completed' };

  /* where the camera puts a focused body, its radius there, and the pane's left edge (stage px). A's is
     `layout.js`'s, which also lays out what stands under the planet there and is tested with it */
  const FOCUS = {
    A: L.FOCUS_A,
    B: { x: 220, y: 196, r: 74, pane: 452 },
  };

  /* ------------------------------------------------------------ small tools */

  /** Escape a string for use as HTML text or an attribute value. */
  function esc(text) {
    return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  }

  /** A test record by id, or undefined. Every lookup from a hash or a link goes through here. */
  function testById(id) {
    return MAP.tests.find((t) => t.id === id);
  }

  /** An angle record by id, or undefined. */
  function angleById(id) {
    return MAP.angles.find((a) => a.id === id);
  }

  /** The tests that grew out of `id`: its children on the map, in file order. */
  function childrenOf(id) {
    return MAP.tests.filter((t) => t.from.includes(id));
  }

  /* --------------------------------------------------------- the reading pane */

  /**
   * The line beside a test's name: its result in a word, the day it finished and what it rests on.
   * In: a test. Out: text, "Completed · Oct 27 · 1 seed". The seed count
   * is printed as a fact about the result, so a one-seed finding never
   * reads like a three-seed one; nothing else about how the experiment
   * was conducted is said here or anywhere in the pane.
   */
  function metaLine(test) {
    return `${STATUS_NAME[L.statusWord(test.status)]} · ${L.when(test)} · ${test.seeds} seed${test.seeds === 1 ? '' : 's'}`;
  }

  /**
   * A test's headline numbers, as tiles.
   * In: a test whose `stats` is up to three `{ value, label }`, each
   * computed by its module from a result file. Out: HTML tiles, or ''
   * when the test has none.
   */
  function statTiles(test) {
    const tiles = (test.stats || []).map((s) => `<div><p class="v">${esc(s.value)}</p><p class="l">${esc(s.label)}</p></div>`);
    return tiles.length ? `<div class="nums">${tiles.join('')}</div>` : '';
  }

  /**
   * One figure as the pane sets it: its finding, its chart, and where the chart came from.
   * In: a figure record. Out: a `<figure>`: the title, which states what
   * the chart shows, as its caption; the chart `charts.js` draws from the
   * record's points; the note, where there is one; and "Read from" with
   * each file the points were read out of, as a path. A path is marked
   * `<code class="src">` because it is a file's name and not prose: the
   * test that refuses a metaphor in the page's words lets a path through.
   * Up to four paths are printed in the line. More than that (a mean over
   * three seeds of five arms is fifteen files) would be a block of file
   * names taller than the note above it, so they fold under a line that
   * counts them and opens to the same list.
   */
  function figureMarkup(figure) {
    const paths = figure.sources.map((path) => `<code class="src">${esc(path)}</code>`).join(', ');
    const sources = figure.sources.length > 4
      ? `<details class="fig-src"><summary>Read from ${figure.sources.length} result files</summary><p>${paths}</p></details>`
      : `<p class="fig-src">Read from ${paths}</p>`;
    return `<figure class="fig">
      <figcaption class="fig-title">${esc(figure.title)}</figcaption>
      <div class="fig-body">${C.draw(figure)}</div>
      ${figure.note ? `<p class="fig-cap">${esc(figure.note)}</p>` : ''}
      ${sources}
    </figure>`;
  }

  /**
   * A test's papers as a reference list.
   * In: a test whose `cites` are `{ authors, year, title, venue, arxiv,
   * url }`. Out: HTML: one entry per paper, "Authors (year). Title.
   * Venue." with the title in italics and a link in a new tab, so
   * following a reference does not lose the reader's place on the map:
   * `arXiv:<id>` to its abstract where the paper has an arXiv identifier;
   * otherwise, where it has a `url`, that address, named for what it
   * opens ("PDF" for a `.pdf`, else the site's host). A paper with
   * neither is printed unlinked. `cited_in`, the source file that makes
   * the same citation, is not printed.
   */
  function references(test) {
    const stop = (text) => `${String(text).replace(/\.$/, '')}.`;
    const anchor = (href, text) => ` <a href="${esc(href)}" target="_blank" rel="noopener">${esc(text)}</a>`;
    const entries = test.cites.map((c) => {
      const link = c.arxiv
        ? anchor(`https://arxiv.org/abs/${c.arxiv}`, `arXiv:${c.arxiv}`)
        : c.url
          ? anchor(c.url, /\.pdf$/i.test(c.url.split('?')[0]) ? 'PDF' : c.url.replace(/^https?:\/\//, '').split('/')[0])
          : '';
      return `<li>${esc(c.authors)} (${esc(c.year)}). <cite>${esc(c.title)}</cite>. ${esc(stop(c.venue))}${link}</li>`;
    });
    return `<section class="refs"><h4>Reference${entries.length === 1 ? '' : 's'}</h4><ol>${entries.join('')}</ol></section>`;
  }

  /**
   * One experiment, read in full.
   * In: a test. Out: HTML, in the order the argument runs: the method by
   * its full name as the heading, what was run, the result under its
   * headline (every test states its result in one line of its own, so
   * the status word is never printed here; it stays in the meta line),
   * the stat tiles, every figure drawn at the pane's width, the
   * paragraphs that argue why the result has this shape, and the papers
   * the method comes from. Study A sets this as the body of a test's
   * section and study B as the body of its pane.
   */
  function testDetail(test) {
    const why = (test.why || []).map((paragraph) => `<p>${esc(paragraph)}</p>`).join('');
    return [
      `<h3 class="method">${esc(test.method)}</h3>`,
      `<p class="what">${esc(test.what)}</p>`,
      `<p class="verdict"><b>${esc(test.headline)}</b>${esc(test.result)}</p>`,
      statTiles(test),
      `<div class="figs">${test.figures.map(figureMarkup).join('')}</div>`,
      why ? `<div class="why">${why}</div>` : '',
      references(test),
    ].join('');
  }

  const SOURCED = '<p class="sourced">Every number and chart on this page is read from a committed result file by <code>scripts/site/make_research_map.py</code>; the files are named under each chart.</p>';

  /**
   * Study A's focus scene: one angle, all of its tests, and a contents list of them.
   * In: the angle id. Out: HTML for the focus layer. Beside the map, at
   * the places `layout.js` gives (`focusA` there): the back link, the
   * angle's name on the planet, and under the planet a contents list, the
   * theme's rail, with a link to each test's section, its status dot and
   * its title as the layout broke it. Then the pane: the angle's
   * question, the paragraph that opens it, and one `<section>` per test
   * in the map's order, each with its head (dot, title, and status, date
   * and seeds) and the test in full (`testDetail`). Nothing is folded:
   * the pane was an accordion, one row open at a time, and going from one
   * experiment to the next meant closing what was being read. The list is
   * written before the pane, so Tab reaches it first; `mount` marks the
   * section being read in it as the page scrolls.
   */
  function focusA(angleId) {
    const angle = angleById(angleId);
    const tests = L.testsOf(MAP, angleId);
    const { planet, back, contents, pane } = L.focusA(MAP, angleId);
    const index = MAP.angles.findIndex((a) => a.id === angleId) + 1;
    const sections = tests.map((t) => {
      const outside = t.from.filter((p) => p !== 'root' && testById(p).angle !== angleId).map((p) => testById(p));
      const grew = outside.length
        ? `<p class="grew">Follows from ${outside.map((p) => `<a href="#${p.id}">${esc(p.title)}</a> in ${esc(angleById(p.angle).name)}`).join(' and ')}.</p>`
        : '';
      return `<section class="test" id="${t.id}" data-test="${t.id}" aria-labelledby="name-${t.id}">
        <header class="test-head"><span class="dot ${L.statusWord(t.status)}"></span><span class="t" id="name-${t.id}">${esc(t.title)}</span><span class="s">${esc(metaLine(t))}</span></header>
        <div class="body-in">${testDetail(t)}${grew}</div>
      </section>`;
    });
    const links = contents.items.map((item) => `<li><a href="#${item.id}" data-test="${item.id}" style="height:${item.h}px"><span class="dot ${item.status}"></span><span>${item.parts.map(esc).join('<br>')}</span></a></li>`);
    return `
      <div class="beside" style="--list-top:${contents.y}px;--pane-left:${pane}px">
        <a class="back" href="#">${esc(back.text)}</a>
        <div class="on-planet" style="left:${planet.x}px;top:${planet.y}px;font-size:26px">${esc(angle.name)}<small>${tests.length} experiment${tests.length === 1 ? '' : 's'}</small></div>
        <nav class="rail" aria-label="Experiments in this area" style="left:${contents.x}px;top:${contents.y}px;width:${contents.w}px">
          <p class="k">${esc(contents.head.text)}</p>
          <ol>${links.join('')}</ol>
        </nav>
      </div>
      <article class="pane" style="margin-left:${pane}px">
        <p class="eyebrow">Research area ${index} of ${MAP.angles.length}</p>
        <h2>${esc(angle.question)}</h2>
        <p class="lede">${esc(angle.blurb)}</p>
        <div class="tests-list">${sections.join('')}</div>
        ${SOURCED}
      </article>`;
  }

  /**
   * Study B's focus scene: one test, read in full, with where it came from.
   * In: the test id and the focus geometry. Out: HTML for the focus layer:
   * beside the map, the back link, the result's word on the planet and the
   * lineage under it (what it grew out of, what it led to, each a link the
   * camera can fly along); and a pane with the test in full (`testDetail`)
   * and the rest of its angle.
   */
  function focusB(testId, f) {
    const test = testById(testId);
    const word = L.statusWord(test.status);
    const angle = angleById(test.angle);
    const link = (t) => `<a href="#${t.id}"><span class="dot ${L.statusWord(t.status)}"></span>${esc(t.title)}<small>${esc(angleById(t.angle).name)}</small></a>`;
    const parents = test.from.map((p) => (p === 'root' ? `<p><span class="dot negative"></span>${esc(MAP.root.note)}, ${esc(MAP.root.value)}</p>` : link(testById(p))));
    const children = childrenOf(testId).map(link);
    const siblings = L.testsOf(MAP, test.angle).map(
      (t) => `<a href="#${t.id}"${t.id === testId ? ' class="here" aria-current="true"' : ''}><span class="dot ${L.statusWord(t.status)}"></span>${esc(t.title)}<small>${esc(L.when(t))}</small></a>`,
    );
    return `
      <div class="beside">
        <a class="back" href="#">← The whole map</a>
        <div class="on-planet" style="left:${f.x}px;top:${f.y}px;font-size:26px">${STATUS_NAME[word]}<small>${esc(L.when(test))}</small></div>
        <div class="lineage" style="left:${f.x - 150}px;top:${f.y + f.r + 48}px;width:330px">
          <h4>Follows from</h4>${parents.join('')}
          <h4>Led to</h4>${children.length ? children.join('') : '<p>Nothing yet</p>'}
        </div>
      </div>
      <article class="pane" style="margin-left:${f.pane}px">
        <p class="eyebrow">${esc(angle.name)} · ${esc(metaLine(test))}</p>
        <h2>${esc(test.title)}</h2>
        ${testDetail(test)}
        ${SOURCED}
        <div class="siblings"><h4>${esc(angle.name)}: ${esc(angle.question)}</h4>${siblings.join('')}</div>
      </article>`;
  }

  /* ----------------------------------------------------------- the drawing */

  /**
   * A gentle arc between two points, bowed to one side: an SVG path `d`.
   * In: the two ends `{ x, y }`; `bow`, how far the curve's control point
   * stands off the straight line, in px; and optionally `from`, a point
   * `{ x, y }` to bow away from. Out: a quadratic, `M a Q c b`. Without
   * `from` the bow is to the left of the way from `a` to `b`, which is
   * what study B draws. Study A gives the floor: its arcs turn with the
   * planets while the floor's label stays put, so an arc bowed toward the
   * floor would sweep through that label once a turn.
   */
  function arc(a, b, bow, from) {
    const mx = (a.x + b.x) / 2;
    const my = (a.y + b.y) / 2;
    const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    let nx = -(b.y - a.y) / len;
    let ny = (b.x - a.x) / len;
    if (from && nx * (mx - from.x) + ny * (my - from.y) < 0) {
      nx = -nx;
      ny = -ny;
    }
    return `M${a.x.toFixed(1)},${a.y.toFixed(1)} Q${(mx + nx * bow).toFixed(1)},${(my + ny * bow).toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}`;
  }

  /**
   * The world of study A as SVG markup.
   * In: layout A's Scene. Out: the inside of the world group: the
   * orbits and the floor, then the system, one group holding the dashed
   * arcs between angles where one fed another (hidden until a planet is
   * hot) and a link per angle with its disc and its ring of moons. The
   * system is what orbit.css turns about the floor at rest, so its origin
   * is the floor and everything that has to go round together is inside
   * it: a planet, its moons, and the arcs, which therefore join the
   * planets wherever the turn has carried them. The orbits and the floor
   * look the same turned and stay outside. A planet's moons are in two
   * nested groups about its centre: `.dots`, which goes round at rest at
   * a period set by `--orbit` (the planet's orbit, innermost 0), and
   * inside it `.moons`, which spins while the planet is pointed at.
   */
  function worldA(scene) {
    const { sun } = scene;
    const at = Object.fromEntries(scene.bodies.map((b) => [b.id, b]));
    const orbits = scene.orbits.map((o, k) => `<circle class="orbit" data-orbit="${k}" cx="${sun.x}" cy="${sun.y}" r="${o.r}"/>`);
    const pairs = new Set();
    MAP.tests.forEach((t) => t.from.forEach((p) => {
      if (p !== 'root' && testById(p).angle !== t.angle) pairs.add(`${testById(p).angle}>${t.angle}`);
    }));
    const feeds = [...pairs].map((pair) => {
      const [from, to] = pair.split('>');
      return `<path class="edge fed" data-ends="${from} ${to}" d="${arc(at[from], at[to], 34, sun)}"/>`;
    });
    const bodies = scene.bodies.map((b) => {
      const angle = angleById(b.id);
      const about = `transform-origin:${b.x.toFixed(1)}px ${b.y.toFixed(1)}px`;
      const moons = b.moons.map((m) => `<circle class="moon ${m.status}" data-test="${m.id}" cx="${m.x.toFixed(1)}" cy="${m.y.toFixed(1)}" r="${m.r}"><title>${esc(testById(m.id).title)}</title></circle>`);
      return `<a class="body" href="#${b.id}" data-id="${b.id}" aria-label="${esc(`${angle.name}: ${angle.question}. ${b.moons.length} experiments.`)}">
        <circle class="moon-ring" cx="${b.x.toFixed(1)}" cy="${b.y.toFixed(1)}" r="${b.ring.toFixed(1)}"/>
        <circle class="disc" cx="${b.x.toFixed(1)}" cy="${b.y.toFixed(1)}" r="${b.r}"/>
        <g class="dots" style="${about};--orbit:${b.orbit}"><g class="moons" style="${about}">${moons.join('')}</g></g>
      </a>`;
    });
    return `${orbits.join('')}${sunMarkup(sun)}<g class="system" style="transform-origin:${sun.x}px ${sun.y}px">${feeds.join('')}${bodies.join('')}</g>`;
  }

  /**
   * The world of study B as SVG markup.
   * In: layout B's Scene. Out: the date rings, an arc for every "grew out
   * of" (hidden until an end of it is hot; dashed in the accent when it
   * crosses angles), the floor, and a link per test holding its disc and a
   * larger transparent disc that makes an 8 px planet easy to point at.
   */
  function worldB(scene) {
    const { sun } = scene;
    const at = Object.fromEntries(scene.bodies.map((b) => [b.id, b]));
    const rings = scene.orbits.map((o) => `<circle class="orbit" cx="${sun.x}" cy="${sun.y}" r="${o.r.toFixed(1)}"/>`);
    const edges = [];
    MAP.tests.forEach((t) => t.from.forEach((p) => {
      const a = p === 'root' ? sun : at[p];
      const cross = p !== 'root' && testById(p).angle !== t.angle;
      edges.push(`<path class="edge${cross ? ' fed' : ''}" data-ends="${p} ${t.id}" d="${arc(a, at[t.id], cross ? 30 : 0)}"/>`);
    }));
    const bodies = scene.bodies.map((b) => {
      const t = testById(b.id);
      return `<a class="body" href="#${b.id}" data-id="${b.id}" data-angle="${b.angle}" aria-label="${esc(`${t.title}, ${STATUS_NAME[b.status]}, ${L.when(t)}`)}">
        <circle class="hit" cx="${b.x.toFixed(1)}" cy="${b.y.toFixed(1)}" r="${b.r + 8}" fill="transparent"/>
        <circle class="disc ${b.status}" cx="${b.x.toFixed(1)}" cy="${b.y.toFixed(1)}" r="${b.r}"/>
      </a>`;
    });
    return [...rings, ...edges, sunMarkup(sun), ...bodies].join('');
  }

  /** The floor: a small accent disc with a faint ring, the one coloured mark at the centre. */
  function sunMarkup(sun) {
    return `<circle class="sun-halo" cx="${sun.x}" cy="${sun.y}" r="${sun.r + 7}"/><circle class="sun" cx="${sun.x}" cy="${sun.y}" r="${sun.r}"/>`;
  }

  /**
   * The words layer as HTML.
   * In: a Scene. Out: one positioned element per label box, holding one
   * child per line at the line's `dy`. A label is one of three kinds: a
   * planet's name beside it (A), an angle's column block with a linked row
   * per test (both studies), and the floor's value; in B the ring names are
   * set on the rings as well. In A a block's name and a planet's name are
   * links to the angle, and a row is a link to its test, which opens the
   * angle with that test's row open. Both names are `tabindex="-1"`: a
   * pointer can press them, but Tab's one stop for an angle is its planet
   * in the sky, which says the name, the question and the count, and Tab
   * then goes through the rows without stopping at a name
   * (`test_study_a_gives_the_keyboard_one_stop_per_area`). They are still
   * links to a screen reader, which lists each angle three times. In A the
   * planets' names go round with their planets: they are written last,
   * inside one `.turn`, a point at the floor that orbit.css turns as it
   * turns the system; each is in an `.upright`, a point at its planet's
   * centre that is turned back by as much, so the name keeps its place
   * under its planet and its words stay level. The three offsets (the
   * floor, the planet from the floor, the name from the planet) add up to
   * the place the layout gave the name. Sizes
   * come from the Scene, so what is painted is what the overlap test
   * measured: a row is as tall as the layout made it, and a title the
   * layout wrapped is printed as those same lines with a break between
   * them, never left for the browser to wrap.
   */
  function wordsMarkup(scene) {
    const { sun } = scene;
    const turning = [];
    const out = scene.labels.map((label) => {
      const id = label.id.replace(/^(planet|column):/, '');
      const lines = label.lines.map((line) => {
        const style = `top:${line.dy}px;font-size:${line.px}px;line-height:${line.lh}px;font-weight:${line.weight}`;
        if (line.role === 'row') {
          return `<a class="row" href="#${line.test}" data-id="${line.test}" style="${style};height:${line.h}px"><i class="${line.status}"></i><span class="row-title">${line.parts.map(esc).join('<br>')}</span><small>${esc(line.date)}</small></a>`;
        }
        if (line.role === 'name' && scene.layout === 'A') {
          return `<a class="name" href="#${id}" data-id="${id}" tabindex="-1" style="${style}">${esc(line.text)}</a>`;
        }
        const cls = { name: 'name', planet: 'name', question: 'question', sun: 'floor-value', sunNote: 'floor-note' }[line.role];
        return `<span class="${cls}" style="${style}">${(line.parts || [line.text]).map(esc).join('<br>')}</span>`;
      });
      if (label.kind === 'planet') {
        const body = scene.bodies.find((b) => b.id === id);
        const box = `left:${(label.x - body.x).toFixed(2)}px;top:${(label.y - body.y).toFixed(2)}px;width:${label.w}px;height:${label.h}px`;
        turning.push(`<div class="upright" style="left:${(body.x - sun.x).toFixed(2)}px;top:${(body.y - sun.y).toFixed(2)}px"><a class="label planet-name side-${label.side}" href="#${id}" data-id="${id}" tabindex="-1" style="${box}">${lines.join('')}</a></div>`);
        return '';
      }
      const box = `left:${label.x}px;top:${label.y}px;width:${label.w}px;height:${label.h}px`;
      if (label.kind === 'sun') return `<div class="label sun-label" style="${box}">${lines.join('')}</div>`;
      return `<div class="label column" data-angle="${id}" style="${box}">${lines.join('')}</div>`;
    });
    if (turning.length) out.push(`<div class="turn" style="left:${sun.x}px;top:${sun.y}px">${turning.join('')}</div>`);
    if (scene.layout === 'B') {
      scene.orbits.filter((o) => o.label).forEach((o) => out.push(`<span class="ring-label" style="left:${scene.sun.x}px;top:${(scene.sun.y - o.r).toFixed(1)}px">${o.label}</span>`));
    }
    return out.join('');
  }

  /* ------------------------------------------------------------- the study */

  /**
   * Draw a research map into `stage` and keep it in step with the hash.
   * In: `stage`, an empty element; `{ layout }`, 'A' or 'B'. Out: nothing;
   * the stage now holds the sky, the words and the focus layer, answers a
   * pointer and the keyboard, and follows `location.hash` from then on.
   * Each study page calls this once.
   */
  function mount(stage, { layout }) {
    const scene = layout === 'A' ? L.layoutA(MAP) : L.layoutB(MAP);
    const f = FOCUS[layout];
    const bodyAt = Object.fromEntries(scene.bodies.map((b) => [b.id, b]));

    stage.dataset.layout = layout;
    stage.style.setProperty('--map-h', scene.height);
    stage.innerHTML = `<div class="stage-inner">
      <div class="map-view">
        <svg class="sky" viewBox="0 0 ${scene.width} ${scene.height}" role="group" aria-label="The research map"><g class="world">${layout === 'A' ? worldA(scene) : worldB(scene)}</g></svg>
        <div class="words">${wordsMarkup(scene)}</div>
      </div>
      <div class="focus"></div>
    </div>`;
    const world = stage.querySelector('.world');
    /* study A's planets, the group orbit.css turns about the floor; B has none */
    const system = stage.querySelector('.system');
    const words = stage.querySelector('.words');
    const focus = stage.querySelector('.focus');
    const all = (selector) => [...stage.querySelectorAll(selector)];

    /* the scene is drawn at its own width and scaled as one piece to the room there is */
    const fit = () => stage.style.setProperty('--k', Math.min(1, stage.clientWidth / scene.width).toFixed(4));
    new ResizeObserver(fit).observe(stage);
    fit();

    /* ---- hot: what the pointer or the keyboard is on ---- */

    /**
     * Mark one thing hot and let the rest recede, or clear it with `null`.
     * In A the id is an angle or one of its tests. The angle's planet, its
     * name, its block in the column, its orbit and the arcs to the angles
     * it fed or was fed by are hot; if the id is a test, so are that test's
     * row and its dot on the planet's ring. In B the id is a test: its
     * planet, its row and its angle's block, the arcs to what it grew out
     * of and led to, with those kin kept at full strength.
     */
    function setHot(id) {
      all('.hot').forEach((el) => el.classList.remove('hot'));
      all('.kin').forEach((el) => el.classList.remove('kin'));
      stage.classList.toggle('lit', id != null);
      if (id == null) return;
      const mark = (selector, cls = 'hot') => all(selector).forEach((el) => el.classList.add(cls));
      if (layout === 'A') {
        const test = testById(id);
        const angle = test ? test.angle : id;
        mark(`.body[data-id="${angle}"], .label[data-id="${angle}"], .label[data-angle="${angle}"], .orbit[data-orbit="${bodyAt[angle].orbit}"]`);
        if (test) mark(`.row[data-id="${id}"], .moon[data-test="${id}"]`);
        all('.edge').filter((e) => e.dataset.ends.split(' ').includes(angle)).forEach((e) => {
          e.classList.add('hot');
          e.dataset.ends.split(' ').filter((end) => end !== angle).forEach((end) => mark(`.body[data-id="${end}"], .label[data-id="${end}"], .label[data-angle="${end}"]`, 'kin'));
        });
      } else {
        const test = testById(id);
        mark(`.body[data-id="${id}"], .row[data-id="${id}"], .label[data-angle="${test.angle}"]`);
        all('.edge').filter((e) => e.dataset.ends.split(' ').includes(id)).forEach((e) => {
          e.classList.add('hot');
          e.dataset.ends.split(' ').filter((end) => end !== id && end !== 'root').forEach((end) => mark(`.body[data-id="${end}"]`, 'kin'));
        });
      }
    }
    /* `.label[data-id]` and `.label .name[data-id]` are study A's two name links (beside a planet, at the head of a block);
       B's names are spans with no `data-id`, so nothing there is bound twice */
    all('.body, .label[data-id], .label .name[data-id], .row').forEach((el) => {
      const enter = () => { if (!stage.classList.contains('zoomed')) setHot(el.dataset.id); };
      el.addEventListener('mouseenter', enter);
      el.addEventListener('focus', enter);
      el.addEventListener('mouseleave', () => { if (!stage.classList.contains('zoomed')) setHot(null); });
      el.addEventListener('blur', () => { if (!stage.classList.contains('zoomed')) setHot(null); });
    });

    /* ---- the camera and the focus scene ---- */

    /** A hash fragment decoded, or null when it is not valid percent-encoding (`#%`). */
    const decoded = (fragment) => {
      try {
        return decodeURIComponent(fragment);
      } catch {
        return null;
      }
    };

    /**
     * Keep the keyboard out of what the camera has left behind.
     * In: `zoomed`. While zoomed the words are inert and every body but the
     * focused one leaves the tab order, so Tab goes from the planet to the
     * pane and not through two dozen links that cannot be seen.
     */
    function fence(zoomed) {
      words.inert = zoomed;
      all('.body').forEach((el) => {
        if (zoomed && !el.classList.contains('focused')) el.setAttribute('tabindex', '-1');
        else el.removeAttribute('tabindex');
      });
    }

    /**
     * Whether the reader has put the keyboard somewhere since the click.
     * Out: false while focus is where a route leaves it: on nothing (a
     * deep link, a row that went inert, a link the pane was rewritten
     * under) or on a body in the sky (the planet clicked or entered).
     * True once it is inside the focus scene (a row tabbed to or clicked
     * while the pane faded in) or anywhere outside the stage. `route` waits
     * up to 760 ms before it focuses the back link, and must not pull the
     * keyboard back from either.
     */
    function readerMovedOn() {
      const at = document.activeElement;
      if (!at || at === document.body) return false;
      return focus.contains(at) || !stage.contains(at);
    }

    /**
     * How far study A's planets have gone round the floor, as painted.
     * Out: degrees clockwise from the resting pose, in (-180, 180]; 0 in
     * study B, and in A under reduced motion, where nothing turns. Read
     * off the system's computed transform, a rotation about the floor, so
     * it is the turn the reader is looking at whatever the period is and
     * however long the turn has been paused. One style read, made when a
     * route needs it and never per frame.
     */
    function turnNow() {
      if (!system) return 0;
      const m = new DOMMatrixReadOnly(getComputedStyle(system).transform);
      return (Math.atan2(m.b, m.a) * 180) / Math.PI;
    }

    /**
     * Where a body is on the stage at this moment.
     * In: a body's id. Out: `{ x, y, r }` in stage pixels: in B, and in A
     * with nothing turning, its place in the Scene; in A at rest, where
     * the turn has carried it (`poseA` in `layout.js`, at `turnNow`). The
     * camera aims here, so a flight starts from the planet the reader
     * pressed and not from where it stood when the page opened.
     */
    function whereNow(id) {
      return layout === 'A' ? L.poseA(scene, turnNow()).bodies.find((b) => b.id === id) : bodyAt[id];
    }

    /**
     * Point the camera.
     * In: a CSS transform, or '' for the whole map. The world and the words
     * over it take the same one, on the same timing (orbit.css), so a label
     * keeps its place beside its planet at every frame of a flight. Setting
     * either without the other is what made the labels sit still while the
     * map moved under them.
     *
     * It also keeps `away` on the stage for as long as the camera is
     * anywhere but home: from the moment it is sent to a body until the
     * flight back has landed (at once where no flight runs: reduced
     * motion). orbit.css needs to know, because a stroke told to keep its
     * width under the camera is repainted by the browser on every frame
     * the system turns, and is only needed while the camera's scale is
     * not 1.
     */
    function aim(transform) {
      world.style.transform = transform;
      words.style.transform = transform;
      if (transform) {
        stage.classList.add('away');
        return;
      }
      const home = () => { if (!world.style.transform) stage.classList.remove('away'); };
      const flight = world.getAnimations().find((a) => a.transitionProperty === 'transform');
      if (flight) flight.finished.then(home, () => {});
      else home();
    }

    /**
     * Put a test's section, or failing that the stage, at the top of the window.
     * In: the id of a test whose section is in the pane, or null for the
     * top of the stage; and `instant`, true to cut there. Out: nothing.
     * Without `instant` the page scrolls as the theme says a page does
     * (smoothly, and at once under reduced motion), which is how a link
     * to a section on the live research page lands too. The stage is only
     * scrolled to when the page has gone past its top: a pane is long, and
     * a link at the foot of one (or Escape pressed there) would otherwise
     * change the stage above the window.
     */
    function settle(testId, instant) {
      const section = testId && focus.querySelector(`section[data-test="${testId}"]`);
      if (!section && stage.getBoundingClientRect().top >= 0) return;
      (section || stage).scrollIntoView(instant ? { behavior: 'instant' } : undefined);
    }

    /**
     * Mark the section being read, in study A's focused view.
     * The test whose section the reading line is in (`currentSection` in
     * `layout.js`; the line is 30% of the way down the window, as on the
     * live research page) becomes the current item of the contents list
     * and its dot on the planet's ring takes the ring. Run on every
     * scroll, resize and change of the pane's height, one layout read per
     * section, at most once a frame. It marks and does nothing else: the
     * address is only ever changed by following a link.
     */
    function spy() {
      frame = 0;
      const sections = layout === 'A' && stage.classList.contains('zoomed') ? [...focus.querySelectorAll('section[data-test]')] : [];
      const line = Math.max(root.innerHeight * 0.3, 120);
      const atEnd = root.scrollY > 0 && root.scrollY + root.innerHeight >= document.documentElement.scrollHeight - 2;
      const at = L.currentSection(sections.map((s) => s.getBoundingClientRect().top), line, atEnd);
      const id = at < 0 ? null : sections[at].dataset.test;
      focus.querySelectorAll('.rail a').forEach((a) => {
        if (a.dataset.test === id) a.setAttribute('aria-current', 'true');
        else a.removeAttribute('aria-current');
      });
      all('.moon').forEach((m) => m.classList.toggle('open', id != null && m.dataset.test === id && !!m.closest('.body.focused')));
    }
    let frame = 0;
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(spy);
    };
    root.addEventListener('scroll', schedule, { passive: true });
    root.addEventListener('resize', schedule);
    new ResizeObserver(schedule).observe(focus);

    let seq = 0;
    let routed = null;
    let focusedId = null;
    let returnTo = null;

    /**
     * What a hash asks for.
     * In: the hash without '#'. Out: `{ body, test }`: the id of the body
     * to fly to and, in A, the test whose section to go to; or null for the
     * whole map (also for a hash that names nothing here, or that could not
     * be decoded). In A a test's id focuses its angle, so a link to PCS
     * lands on Sampling with PCS open; in B only a test can be focused.
     */
    function resolve(hash) {
      if (hash == null) return null;
      if (layout === 'A') {
        if (angleById(hash)) return { body: hash, test: null };
        const test = testById(hash);
        return test ? { body: test.angle, test: test.id } : null;
      }
      return testById(hash) ? { body: hash, test: hash } : null;
    }

    /**
     * Bring the stage to the state the hash names.
     * In: `cut`, true to arrive without the flight (first paint of a deep
     * link). Sets the world's transform so the focused body lands on the
     * focus point at the focus radius, writes the focus scene, and when
     * flying between two bodies holds the pane back until the camera has
     * arrived; a later call supersedes an earlier one's timer by `seq`.
     * In study A the planets are turning until this runs: the body is
     * taken where the turn has carried it (`whereNow`), and from the
     * moment the stage is `zoomed` the turn is held there by orbit.css, so
     * the camera, the focused planet and its ring of moons stay put until
     * the reader returns to the whole map, where the turn goes on from the
     * same pose.
     */
    function route(cut = false) {
      /* a link to a fragment fires both hashchange and popstate; the second call has nothing to do */
      if (!cut && location.hash === routed) return;
      routed = location.hash;
      const want = resolve(decoded(location.hash.slice(1)));
      const mine = ++seq;
      /* study A, already reading this area: the hash is another of its sections (a contents link, a dot on the
         ring) or a step back or forward among them. The camera is where it should be and the pane is written.
         The page is the browser's to move, as for any link to an id: it scrolls a followed link's section to the
         top, and on Back it returns to where the reader was. Scrolling here as well would undo the second */
      if (want && !cut && layout === 'A' && stage.classList.contains('zoomed') && focusedId === want.body) return;
      stage.classList.toggle('cut', cut);
      if (cut) requestAnimationFrame(() => requestAnimationFrame(() => stage.classList.remove('cut')));
      all('.body.focused').forEach((el) => el.classList.remove('focused'));
      if (!want) {
        settle(null, false);
        stage.classList.remove('zoomed', 'travelling');
        aim('');
        all('.moon.open, .moon.hot').forEach((m) => m.classList.remove('open', 'hot'));
        fence(false);
        focusedId = null;
        /* once it has faded, what was read is taken out: its sections carry the ids the map's own links point at */
        setTimeout(() => { if (mine === seq) focus.innerHTML = ''; }, 140);
        const left = returnTo && stage.querySelector(`.body[data-id="${returnTo}"]`);
        returnTo = null;
        if (left) {
          left.focus({ preventScroll: true });
          /* focusing it lights it, which is right for a keyboard and wrong for a mouse that has moved on */
          if (!left.matches(':focus-visible')) setHot(null);
        }
        return;
      }
      /* read before anything that is hot is cleared: the turn is paused while the stage is `lit` or `zoomed` (orbit.css),
         and a style read between `lit` going and `zoomed` arriving would let it run on from under the camera */
      const body = whereNow(want.body);
      setHot(null);
      const scale = f.r / body.r;
      aim(`translate(${(f.x - scale * body.x).toFixed(2)}px, ${(f.y - scale * body.y).toFixed(2)}px) scale(${scale.toFixed(4)})`);
      const flying = stage.classList.contains('zoomed') && focusedId !== want.body;
      stage.classList.add('zoomed');
      stage.classList.toggle('travelling', flying && !cut);
      stage.querySelector(`.body[data-id="${want.body}"]`).classList.add('focused');
      fence(true);
      const write = () => {
        focus.innerHTML = layout === 'A' ? focusA(want.body) : focusB(want.body, f);
        focus.querySelector('.back').addEventListener('click', (e) => { e.preventDefault(); back(); });
        /* a link to a test lands on its section, a link to an area on the top of the stage. At once on a deep
           link's first paint. At once, too, on a flight from far down another pane: the map is stuck to the
           window there and the new pane has yet to fade in, so nothing is seen to jump, where a scroll back
           up through thousands of pixels would still be running when the pane appeared. Otherwise the page scrolls */
        settle(layout === 'A' ? want.test : null, cut || (flying && stage.getBoundingClientRect().top < 0));
        spy();
      };
      /* the pane fades in 540 ms after `travelling` lifts (orbit.css), so lifting it at 160 ms lands the pane with the camera at 700 */
      if (flying && !cut) {
        setTimeout(() => {
          if (mine !== seq) return;
          write();
          stage.classList.remove('travelling');
        }, 160);
      } else write();
      /* a deep link is placed before the fonts are in; when they land the text above the section is another height. Put it
         back on its section, unless the reader has scrolled since */
      if (cut && layout === 'A' && want.test) {
        const placed = root.scrollY;
        document.fonts.ready.then(() => { if (mine === seq && Math.abs(root.scrollY - placed) < 2) settle(want.test, true); });
      }
      /* once the pane can be seen, the keyboard starts at its way out, unless the reader has already taken it somewhere */
      setTimeout(() => {
        if (mine === seq && !readerMovedOn()) focus.querySelector('.back')?.focus({ preventScroll: true });
      }, cut ? 60 : flying ? 760 : 600);
      returnTo = returnTo || want.body;
      focusedId = want.body;
    }

    /**
     * Leave the focus for the whole map: drop the hash without a jump to
     * the top of the page, then route. Escape, the "←" link and a click on
     * empty sky all come here. It pushes a history entry instead of calling
     * `history.back()`: a deep link has nothing of this page behind it, and
     * after a flight from one body to another the entry behind is the other
     * body, not the map. The price is that Back after it returns to the
     * body just left.
     */
    function back() {
      history.pushState(null, '', location.pathname + location.search);
      route();
    }

    /* a click on the sky while zoomed: a moon of the focused planet goes to its test's section, as its link in the contents
       list does (the address becomes that test's, and where it already is, the page is scrolled back to the section); the
       planet itself does nothing, and empty sky steps back out.
       The other bodies take no pointer while zoomed (`.stage.zoomed .body:not(.focused)` in orbit.css) and are out of the tab order (`fence`),
       so a click where one is drawn lands on the sky. One reached anyway is left to be the link it is: its hash flies the camera there in one step. */
    stage.querySelector('.sky').addEventListener('click', (e) => {
      if (!stage.classList.contains('zoomed')) return;
      const body = e.target.closest('.body');
      if (!body) { back(); return; }
      if (!body.classList.contains('focused')) return;
      e.preventDefault();
      const test = e.target.closest('.moon')?.dataset.test;
      if (!test || layout !== 'A') return;
      if (location.hash === `#${test}`) settle(test, false);
      else location.hash = test;
    });
    /* zoomed, a moon and its link in the contents list answer one another: whichever the pointer is on, both are hot.
       At rest the moons belong to `setHot`: a row in a side column lights its own, and this handler, which
       clears every hot moon on each mouseover, put that one out as the pointer crossed from the row's title to its date */
    stage.addEventListener('mouseover', (e) => {
      if (!stage.classList.contains('zoomed')) return;
      const id = e.target.closest?.('.body.focused .moon')?.dataset.test || e.target.closest?.('.rail a')?.dataset.test || null;
      all('.moon.hot').forEach((m) => m.classList.remove('hot'));
      focus.querySelectorAll('.rail a.hot').forEach((a) => a.classList.remove('hot'));
      if (!id) return;
      stage.querySelector(`.body.focused .moon[data-test="${id}"]`)?.classList.add('hot');
      focus.querySelector(`.rail a[data-test="${id}"]`)?.classList.add('hot');
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && stage.classList.contains('zoomed')) back(); });
    root.addEventListener('hashchange', () => route());
    root.addEventListener('popstate', () => route());
    route(true);
  }

  /* `mount` is what a page calls. `write` is the five functions that turn data
     into markup (the charts included, through `charts.js`), and `FOCUS` the
     geometry two of them take: none touches the document, so
     `tests/test_research_studies.py` runs them under Node and reads the
     words they write without opening a browser. */
  root.OrbitStudy = { mount, write: { worldA, worldB, wordsMarkup, focusA, focusB }, FOCUS };
})(typeof self !== 'undefined' ? self : this);
