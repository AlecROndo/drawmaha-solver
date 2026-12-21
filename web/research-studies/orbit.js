/*
 * orbit.js — draws a research map, moves the camera, writes the reading pane.
 *
 * One entry point, `OrbitStudy.mount(stage, { layout })`, used by both
 * studies. `layout.js` says where everything sits; this file turns that
 * Scene into three layers inside the stage and keeps them in step with one
 * piece of state, the URL's hash:
 *
 *   the sky    an SVG whose single group, the world, holds orbits, the floor
 *              and the bodies. The camera is that group's transform.
 *   the words  HTML over the sky: a label block per body or per angle, one
 *              element per line at the offsets the layout computed.
 *   the focus  what the camera lands on: what is written on the planet, and
 *              the reading pane beside it.
 *
 * The hash names the focused body (`#sampling`, `#pcs`); no hash is the
 * whole map. A click is therefore a link: the browser's back button undoes
 * it, and a deep link arrives already focused with no flight to sit through.
 * Escape and the "←" link also return to the whole map, but as a step
 * forward, a new history entry and not a popped one (a deep link has no
 * entry behind it to pop), so Back after either flies to the body just left.
 */
(function (root) {
  'use strict';

  const L = root.OrbitLayout;
  const MAP = root.CONTENT_MAP;
  const SVG_NS = 'http://www.w3.org/2000/svg';

  const STATUS_NAME = {
    win: 'Win', level: 'Level', null: 'Null', negative: 'Negative',
    settled: 'Settled', running: 'Running', planned: 'Planned', parked: 'Parked',
  };

  /* where the camera puts a focused body, its radius there, and the pane's left edge (stage px) */
  const FOCUS = {
    A: { x: 236, y: 384, r: 104, pane: 440 },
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

  /** First letter upper-cased; the proposal's lines begin in lower case. */
  function sentence(text) {
    const s = String(text).trim();
    return s.charAt(0).toUpperCase() + s.slice(1) + (/[.!?]$/.test(s) ? '' : '.');
  }

  /**
   * A status as a readable phrase.
   * In: the proposal's status ("WIN at equal hands, LEVEL at equal clock").
   * Out: the same words in sentence case ("Win at equal hands, level at
   * equal clock"), which is the verdict's headline in the pane. A slash
   * with a space on both sides separates two statuses and becomes a comma
   * ("RUNNING (smoke) / PLANNED" reads "Running (smoke), planned"); a slash
   * inside a phrase ("hands/clock") is left as written.
   */
  function statusPhrase(status) {
    const lowered = String(status)
      .replace(/\b(WIN|LEVEL|NULL|NEGATIVE|SETTLED|RUNNING|PLANNED|PARKED)\b/g, (w) => w.toLowerCase())
      .replace(/\s+\/\s+/g, ', ');
    return lowered.charAt(0).toUpperCase() + lowered.slice(1);
  }

  /**
   * One number as it is printed.
   * In: a number or a string. Out: a grade under 1 with exactly three
   * decimals (0.14 prints 0.140, so a column of grades lines up); anything
   * of 1 or more rounded to three decimals with trailing zeros dropped
   * (1.121, 6.5, 9); a string unchanged.
   */
  function formatNumber(value) {
    if (typeof value !== 'number') return String(value);
    if (Math.abs(value) < 1) return value.toFixed(3);
    return String(Math.round(value * 1000) / 1000);
  }

  /* --------------------------------------------------------- the reading pane */

  /**
   * The rigor strip: how much a verdict has been earned.
   * In: a test. Out: HTML for one uppercase line ("3 seeds · pre-registered
   * · equal clock read · placebo passed"), or a muted line saying the test
   * is a measurement or has not run. It sits under every verdict so a
   * one-seed finding never reads like a three-seed one.
   */
  function rigorStrip(test) {
    const parts = [];
    if (test.seeds) parts.push(`${test.seeds} seed${String(test.seeds) === '1' ? '' : 's'}`);
    if (test.prereg) parts.push(test.prereg === true ? 'pre-registered' : `pre-registered ${test.prereg}`);
    if (test.equal_clock) parts.push('equal clock read');
    if (test.placebo) parts.push('placebo passed');
    if (parts.length) return `<p class="rigor">${esc(parts.join(' · '))}</p>`;
    const word = L.statusWord(test.status);
    const idle = word === 'planned' || word === 'parked' ? 'Not run yet' : word === 'running' ? 'Running: no verdict yet' : 'A measurement, not a race';
    return `<p class="rigor none">${idle}</p>`;
  }

  /**
   * Up to three headline numbers of a test, as tiles.
   * In: a test whose `numbers` maps a name to a number, a per-seed list of
   * numbers, or a string. Out: HTML tiles (a per-seed list prints its mean
   * with the seeds beneath), or '' when the test quotes none. Nested
   * records in the proposal (a gain by iteration, a leak by stage) are
   * skipped: they are figures, not headline numbers.
   */
  function numberTiles(test) {
    const tiles = [];
    for (const [key, value] of Object.entries(test.numbers || {})) {
      const label = key.replace(/_/g, ' ');
      if (Array.isArray(value) && value.every((v) => typeof v === 'number')) {
        const mean = value.reduce((a, b) => a + b, 0) / value.length;
        tiles.push(`<div><p class="v">${formatNumber(mean)}</p><p class="l">${esc(label)}, mean of ${value.length} seeds: ${value.map(formatNumber).join(' / ')}</p></div>`);
      } else if (typeof value === 'number' || typeof value === 'string') {
        tiles.push(`<div><p class="v">${esc(formatNumber(value))}</p><p class="l">${esc(label)}</p></div>`);
      }
      if (tiles.length === 3) break;
    }
    return tiles.length ? `<div class="nums">${tiles.join('')}</div>` : '';
  }

  /**
   * The body of a test's TL;DR: verdict, numbers, rigor, the two figure slots.
   * In: a test. Out: HTML. The figure slots are named, empty recesses: the
   * proposal names each test's two figures, and the study draws no chart
   * from invented points.
   */
  function testDetail(test) {
    const slots = (test.figures || []).slice(0, 2).map((name, i) => `<div class="slot"><b>Figure ${i + 1}</b>${esc(sentence(name).replace(/\.$/, ''))}</div>`);
    return [
      `<p class="verdict"><b>${esc(statusPhrase(test.status))}</b>${esc(sentence(test.line))}</p>`,
      numberTiles(test),
      rigorStrip(test),
      slots.length ? `<div class="slots">${slots.join('')}</div>` : '',
    ].join('');
  }

  const QUOTED = '<p class="quoted">Numbers are quoted from the content-map proposal of 22 Dec 2026; several come from results not yet committed. No figure is drawn yet: each slot names the figure that will go there.</p>';

  /**
   * Study A's focus scene: one angle, its tests as rows that open.
   * In: the angle id, the test to open (or null for the default: the first
   * win, else the newest dated test, marked `data-default` so that opening
   * it by default does not replace the angle's hash), and the focus
   * geometry. Out: HTML
   * for the focus layer: the back link, the angle's name on the planet,
   * and a pane with its question, what it means in plain words, and a row
   * per test holding that test's TL;DR.
   */
  function focusA(angleId, openId, f) {
    const angle = angleById(angleId);
    const tests = L.testsOf(MAP, angleId);
    const dated = tests.filter((t) => t.date);
    const open = openId || (tests.find((t) => L.statusWord(t.status) === 'win') || dated[dated.length - 1] || tests[0]).id;
    const index = MAP.angles.findIndex((a) => a.id === angleId) + 1;
    const rows = tests.map((t) => {
      const word = L.statusWord(t.status);
      const outside = t.from.filter((p) => p !== 'root' && testById(p).angle !== angleId).map((p) => testById(p));
      const grew = outside.length
        ? `<p class="grew">Grew out of ${outside.map((p) => `<a href="#${p.id}">${esc(p.title)}</a> on ${esc(angleById(p.angle).name)}`).join(' and ')}.</p>`
        : '';
      return `<details data-test="${t.id}"${t.id === open ? ` open${openId ? '' : ' data-default'}` : ''}>
        <summary><span class="dot ${word}"></span><span class="t">${esc(t.title)}</span><span class="s">${STATUS_NAME[word]} · ${esc(L.when(t))}</span><span class="w">${esc(t.what)}</span></summary>
        <div class="body-in">${testDetail(t)}${grew}</div>
      </details>`;
    });
    return `
      <a class="back" href="#">← All seven angles</a>
      <div class="on-planet" style="left:${f.x}px;top:${f.y}px;font-size:31px">${esc(angle.name)}<small>${tests.length} test${tests.length === 1 ? '' : 's'}</small></div>
      <article class="pane" style="left:${f.pane}px">
        <p class="eyebrow">Angle ${index} of ${MAP.angles.length}${dated.length ? ` · since ${esc(L.when(dated[0]))}` : ''}</p>
        <h2>${esc(angle.question)}</h2>
        <p class="lede">${esc(angle.blurb)}</p>
        <div class="tests-list">${rows.join('')}</div>
        ${QUOTED}
      </article>`;
  }

  /**
   * Study B's focus scene: one test, read in full, with where it came from.
   * In: the test id and the focus geometry. Out: HTML for the focus layer:
   * the back link, the verdict word on the planet, the lineage under it
   * (what it grew out of, what it led to, each a link the camera can fly
   * along), and a pane with the test's TL;DR and the rest of its angle.
   */
  function focusB(testId, f) {
    const test = testById(testId);
    const word = L.statusWord(test.status);
    const angle = angleById(test.angle);
    const link = (t) => `<a href="#${t.id}"><span class="dot ${L.statusWord(t.status)}"></span>${esc(t.title)}<small>${esc(angleById(t.angle).name)}</small></a>`;
    const parents = test.from.map((p) => (p === 'root' ? `<p><span class="dot negative"></span>The floor, ${esc(MAP.root.value)}</p>` : link(testById(p))));
    const children = childrenOf(testId).map(link);
    const hollow = word === 'planned' || word === 'parked';
    const siblings = L.testsOf(MAP, test.angle).map(
      (t) => `<a href="#${t.id}"${t.id === testId ? ' class="here" aria-current="true"' : ''}><span class="dot ${L.statusWord(t.status)}"></span>${esc(t.title)}<small>${esc(L.when(t))}</small></a>`,
    );
    return `
      <a class="back" href="#">← The whole map</a>
      <div class="on-planet${hollow ? ' hollow' : ''}" style="left:${f.x}px;top:${f.y}px;font-size:26px">${STATUS_NAME[word]}<small>${esc(L.when(test))}</small></div>
      <div class="lineage" style="left:${f.x - 150}px;top:${f.y + f.r + 48}px;width:330px">
        <h4>Grew out of</h4>${parents.join('')}
        <h4>Led to</h4>${children.length ? children.join('') : '<p>Nothing yet</p>'}
      </div>
      <article class="pane" style="left:${f.pane}px">
        <p class="eyebrow">${esc(angle.name)} · ${esc(L.when(test))}${test.pr ? ` · PR #${test.pr}` : ''}</p>
        <h2>${esc(test.title)}</h2>
        <p class="lede">${esc(test.what)}</p>
        ${testDetail(test)}
        ${QUOTED}
        <div class="siblings"><h4>${esc(angle.name)}: ${esc(angle.question)}</h4>${siblings.join('')}</div>
      </article>`;
  }

  /* ----------------------------------------------------------- the drawing */

  /** A gentle arc between two points, bowed `bow` px to one side: an SVG path `d`. */
  function arc(a, b, bow) {
    const mx = (a.x + b.x) / 2;
    const my = (a.y + b.y) / 2;
    const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    const nx = -(b.y - a.y) / len;
    const ny = (b.x - a.x) / len;
    return `M${a.x.toFixed(1)},${a.y.toFixed(1)} Q${(mx + nx * bow).toFixed(1)},${(my + ny * bow).toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}`;
  }

  /**
   * The world of study A as SVG markup.
   * In: layout A's Scene. Out: the inside of the world group: the seven
   * orbits, the dashed arcs between angles where one fed another (hidden
   * until a planet is hot), the floor, and a link per angle holding its
   * disc and its ring of moons.
   */
  function worldA(scene) {
    const { sun } = scene;
    const at = Object.fromEntries(scene.bodies.map((b) => [b.id, b]));
    const orbits = scene.orbits.map((o, k) => `<ellipse class="orbit" data-orbit="${k}" cx="${sun.x}" cy="${sun.y}" rx="${o.rx}" ry="${o.ry.toFixed(1)}"/>`);
    const pairs = new Set();
    MAP.tests.forEach((t) => t.from.forEach((p) => {
      if (p !== 'root' && testById(p).angle !== t.angle) pairs.add(`${testById(p).angle}>${t.angle}`);
    }));
    const feeds = [...pairs].map((pair) => {
      const [from, to] = pair.split('>');
      return `<path class="edge fed" data-ends="${from} ${to}" d="${arc(at[from], at[to], 34)}"/>`;
    });
    const bodies = scene.bodies.map((b) => {
      const angle = angleById(b.id);
      const moons = b.moons.map((m) => `<circle class="moon ${m.status}" data-test="${m.id}" cx="${m.x.toFixed(1)}" cy="${m.y.toFixed(1)}" r="${m.r}"><title>${esc(testById(m.id).title)}</title></circle>`);
      return `<a class="body" href="#${b.id}" data-id="${b.id}" aria-label="${esc(`${angle.name}: ${angle.question}. ${b.moons.length} tests.`)}">
        <circle class="moon-ring" cx="${b.x.toFixed(1)}" cy="${b.y.toFixed(1)}" r="${b.ring.toFixed(1)}"/>
        <circle class="disc" cx="${b.x.toFixed(1)}" cy="${b.y.toFixed(1)}" r="${b.r}"/>
        <g class="moons" style="transform-origin:${b.x.toFixed(1)}px ${b.y.toFixed(1)}px">${moons.join('')}</g>
      </a>`;
    });
    return [...orbits, ...feeds, sunMarkup(sun), ...bodies].join('');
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
    const rings = scene.orbits.map((o) => `<circle class="orbit${o.dashed ? ' dashed' : ''}" cx="${sun.x}" cy="${sun.y}" r="${o.r.toFixed(1)}"/>`);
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
   * child per line at the line's `dy`: the block beside a planet (A), an
   * angle's column block with a linked row per test (B), the floor's value,
   * and in B the ring names set on the rings. Sizes come from the Scene so
   * what is painted is what the overlap test measured.
   */
  function wordsMarkup(scene) {
    const out = scene.labels.map((label) => {
      const lines = label.lines.map((line) => {
        const style = `top:${line.dy}px;font-size:${line.px}px;line-height:${line.lh}px;font-weight:${line.weight}`;
        if (line.role === 'row') {
          return `<a class="row" href="#${line.test}" data-id="${line.test}" style="${style};height:${line.lh}px"><i class="${line.status}"></i>${esc(line.text)}<small>${esc(line.date)}</small></a>`;
        }
        const cls = { name: 'name', question: 'question', tests: 'tests', sun: 'floor-value', sunNote: 'floor-note' }[line.role];
        return `<span class="${cls}" style="${style}">${esc(line.text)}</span>`;
      });
      const box = `left:${label.x}px;top:${label.y}px;width:${label.w}px;height:${label.h}px`;
      if (label.id === 'sun') return `<div class="label sun-label" style="${box}">${lines.join('')}</div>`;
      const id = label.id.replace('angle:', '');
      if (scene.layout === 'A') return `<a class="label side-${label.side}" href="#${id}" data-id="${id}" tabindex="-1" style="${box}">${lines.join('')}</a>`;
      return `<div class="label" data-angle="${id}" style="${box}">${lines.join('')}</div>`;
    });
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
    stage.style.setProperty('--h', scene.height);
    stage.innerHTML = `<div class="stage-inner">
      <svg class="sky" viewBox="0 0 ${scene.width} ${scene.height}" role="group" aria-label="The research map"><g class="world">${layout === 'A' ? worldA(scene) : worldB(scene)}</g></svg>
      <div class="words">${wordsMarkup(scene)}</div>
      <div class="focus" aria-live="polite"></div>
    </div>`;
    const world = stage.querySelector('.world');
    const focus = stage.querySelector('.focus');
    const all = (selector) => [...stage.querySelectorAll(selector)];

    /* the scene is drawn at its own width and scaled as one piece to the room there is */
    const fit = () => stage.style.setProperty('--k', Math.min(1, stage.clientWidth / scene.width).toFixed(4));
    new ResizeObserver(fit).observe(stage);
    fit();

    /* ---- hot: what the pointer or the keyboard is on ---- */

    /**
     * Mark one thing hot and let the rest recede, or clear it with `null`.
     * In A the id is an angle: its planet, its words, its orbit and the arcs
     * to the angles it fed or was fed by. In B the id is a test: its planet,
     * its row and its angle's block, the arcs to what it grew out of and led
     * to, with those kin kept at full strength.
     */
    function setHot(id) {
      all('.hot').forEach((el) => el.classList.remove('hot'));
      all('.kin').forEach((el) => el.classList.remove('kin'));
      stage.classList.toggle('lit', id != null);
      if (id == null) return;
      const mark = (selector, cls = 'hot') => all(selector).forEach((el) => el.classList.add(cls));
      if (layout === 'A') {
        mark(`.body[data-id="${id}"], .label[data-id="${id}"], .orbit[data-orbit="${bodyAt[id].orbit}"]`);
        all('.edge').filter((e) => e.dataset.ends.split(' ').includes(id)).forEach((e) => {
          e.classList.add('hot');
          e.dataset.ends.split(' ').forEach((end) => mark(`.body[data-id="${end}"], .label[data-id="${end}"]`, end === id ? 'hot' : 'kin'));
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
    all('.body, .label[data-id], .row').forEach((el) => {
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
      stage.querySelector('.words').inert = zoomed;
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

    let seq = 0;
    let routed = null;
    let focusedId = null;
    let returnTo = null;

    /**
     * What a hash asks for.
     * In: the hash without '#'. Out: `{ body, test }`: the id of the body
     * to fly to and, in A, the test whose row to open; or null for the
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
     */
    function route(cut = false) {
      /* a link to a fragment fires both hashchange and popstate; the second call has nothing to do */
      if (!cut && location.hash === routed) return;
      routed = location.hash;
      const want = resolve(decoded(location.hash.slice(1)));
      const mine = ++seq;
      stage.classList.toggle('cut', cut);
      if (cut) requestAnimationFrame(() => requestAnimationFrame(() => stage.classList.remove('cut')));
      all('.body.focused').forEach((el) => el.classList.remove('focused'));
      if (!want) {
        stage.classList.remove('zoomed', 'travelling');
        world.style.transform = '';
        all('.moon.open, .moon.hot').forEach((m) => m.classList.remove('open', 'hot'));
        fence(false);
        focusedId = null;
        const left = returnTo && stage.querySelector(`.body[data-id="${returnTo}"]`);
        returnTo = null;
        if (left) {
          left.focus({ preventScroll: true });
          /* focusing it lights it, which is right for a keyboard and wrong for a mouse that has moved on */
          if (!left.matches(':focus-visible')) setHot(null);
        }
        return;
      }
      setHot(null);
      const body = bodyAt[want.body];
      const scale = f.r / body.r;
      world.style.transform = `translate(${(f.x - scale * body.x).toFixed(2)}px, ${(f.y - scale * body.y).toFixed(2)}px) scale(${scale.toFixed(4)})`;
      const flying = stage.classList.contains('zoomed') && focusedId !== want.body;
      stage.classList.add('zoomed');
      stage.classList.toggle('travelling', flying && !cut);
      stage.querySelector(`.body[data-id="${want.body}"]`).classList.add('focused');
      fence(true);
      const write = () => {
        focus.innerHTML = layout === 'A' ? focusA(want.body, want.test, f) : focusB(want.body, f);
        wireFocus();
      };
      /* the pane fades in 540 ms after `travelling` lifts (orbit.css), so lifting it at 160 ms lands the pane with the camera at 700 */
      if (flying && !cut) {
        setTimeout(() => {
          if (mine !== seq) return;
          write();
          stage.classList.remove('travelling');
        }, 160);
      } else write();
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

    /**
     * Wire what was just written into the focus layer.
     * The back link; in A, an opened row is the only one open, rings its
     * moon, and becomes the hash so the open test can be linked to (the
     * row opened by default does not: `#sampling` stays `#sampling`).
     */
    function wireFocus() {
      focus.querySelector('.back').addEventListener('click', (e) => { e.preventDefault(); back(); });
      const moon = (id) => stage.querySelector(`.body.focused .moon[data-test="${id}"]`);
      all('.moon.open').forEach((m) => m.classList.remove('open'));
      focus.querySelectorAll('details[data-test]').forEach((row) => {
        const id = row.dataset.test;
        if (row.open) moon(id)?.classList.add('open');
        row.addEventListener('toggle', () => {
          /* toggle is delivered late: a row written before the last route is no longer on the page */
          if (!row.isConnected) return;
          moon(id)?.classList.toggle('open', row.open);
          /* closing the other rows below fires this handler once for each: it un-rings that row's moon above and stops here, so nothing loops */
          if (!row.open) return;
          focus.querySelectorAll('details[data-test][open]').forEach((other) => { if (other !== row) other.open = false; });
          const byDefault = 'default' in row.dataset;
          delete row.dataset.default;
          if (byDefault) return;
          history.replaceState(null, '', `#${id}`);
          routed = location.hash;
        });
      });
    }

    /* a click on the sky while zoomed: a moon of the focused planet opens its row, the planet itself does nothing, and empty sky steps back out.
       The other bodies take no pointer while zoomed (`.stage.zoomed .body:not(.focused)` in orbit.css) and are out of the tab order (`fence`),
       so a click where one is drawn lands on the sky. One reached anyway is left to be the link it is: its hash flies the camera there in one step. */
    stage.querySelector('.sky').addEventListener('click', (e) => {
      if (!stage.classList.contains('zoomed')) return;
      const body = e.target.closest('.body');
      if (!body) { back(); return; }
      if (!body.classList.contains('focused')) return;
      e.preventDefault();
      const test = e.target.closest('.moon')?.dataset.test;
      if (!test) return;
      const row = focus.querySelector(`details[data-test="${test}"]`);
      if (row) { row.open = true; row.scrollIntoView({ block: 'nearest' }); }
    });
    /* a moon and its row answer one another: whichever the pointer is on, both are hot */
    stage.addEventListener('mouseover', (e) => {
      const id = e.target.closest?.('.body.focused .moon')?.dataset.test || e.target.closest?.('details[data-test]')?.dataset.test || null;
      all('.moon.hot').forEach((m) => m.classList.remove('hot'));
      focus.querySelectorAll('details.hot').forEach((row) => row.classList.remove('hot'));
      if (!id) return;
      stage.querySelector(`.body.focused .moon[data-test="${id}"]`)?.classList.add('hot');
      focus.querySelector(`details[data-test="${id}"]`)?.classList.add('hot');
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && stage.classList.contains('zoomed')) back(); });
    root.addEventListener('hashchange', () => route());
    root.addEventListener('popstate', () => route());
    route(true);
  }

  root.OrbitStudy = { mount };
})(typeof self !== 'undefined' ? self : this);
