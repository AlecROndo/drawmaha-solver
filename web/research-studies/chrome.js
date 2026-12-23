/*
 * chrome.js — the site's top bar and footer, for the three pages here: the
 * research map (`a.html`, the site's Research page at `/research`), study B
 * and the page that sets the two side by side.
 *
 * The other static pages get this markup written into them by
 * `scripts/site/make_static_pages.py`; these are hand-written HTML, so the
 * three would each carry a copy that goes stale when the nav changes.
 * Instead each page leaves an empty `<header class="top">` and `<footer>`
 * and this file fills them, once, from the one copy below, then starts the
 * two chips the way every page does. Research is the current item on all
 * three. If the nav or the footer changes in `site.tsx`, change it here:
 * `test_the_map_pages_chrome_is_the_sites` holds every link of this copy,
 * label and destination, to that file.
 */
(function () {
  'use strict';

  const TOP = `
  <div class="wrap">
    <a class="chip-home" href="/" aria-label="Drawmaha home"><canvas aria-hidden="true"></canvas><span class="word">Drawmaha <small>Solver</small></span></a>
    <nav class="nav" aria-label="Site">
      <a class="navbtn" href="/research" aria-current="page">Research</a>
      <a class="navbtn" href="/solver">Solver</a>
      <a class="navbtn" href="/benchmarks">Benchmarks</a>
      <a class="navbtn" href="/play">Play</a>
      <a class="navbtn" href="/rules">Rules</a>
      <a class="navbtn" href="/wiki">Wiki</a>
    </nav>
    <a class="btn primary" href="/solver">Open the solver</a>
  </div>`;

  const FOOT = `
  <div class="wrap">
    <div class="foot-cols">
      <div class="foot-about">
        <a class="chip-end" href="/" aria-label="Drawmaha home"><canvas aria-hidden="true"></canvas></a>
        <p>A research project by Alec Ondo. A heads-up pot-limit Drawmaha solver, built one solved game at a time, each graded against a known answer. Python, NumPy and torch; training on Modal; the site on Vercel. The code, the graders and the data behind every figure are public.</p>
      </div>
      <div>
        <h4>Product</h4>
        <ul>
          <li><a href="/solver">Range explorer</a></li>
          <li><a href="/play">Play the solver</a></li>
          <li><a href="/rules">Rules of Drawmaha</a></li>
          <li><a href="/releases">Releases</a></li>
        </ul>
      </div>
      <div>
        <h4>Research</h4>
        <ul>
          <li><a href="/mini-drawmaha">Mini-drawmaha, solved</a></li>
          <li><a href="/learn">Learn</a></li>
          <li><a href="/benchmarks">Benchmarks</a></li>
          <li><a href="https://github.com/AlecROndo/drawmaha-solver/blob/main/paper/drawmaha-ml-survey.pdf">ML survey (PDF)</a></li>
        </ul>
      </div>
      <div>
        <h4>Resources</h4>
        <ul>
          <li><a href="/wiki">Wiki</a></li>
          <li><a href="https://github.com/AlecROndo/drawmaha-solver">GitHub</a></li>
          <li><a href="https://github.com/AlecROndo/drawmaha-solver/tree/main/figures">Figure data</a></li>
          <li><a href="https://github.com/AlecROndo/drawmaha-solver/releases">Strategy packs</a></li>
        </ul>
      </div>
    </div>
    <div class="foot-line">
      <span>© 2026 Alec Ondo · Built in public</span>
      <a href="https://github.com/AlecROndo/drawmaha-solver">github.com/AlecROndo/drawmaha-solver</a>
    </div>
  </div>`;

  /**
   * Fill the page's empty top bar and footer and start the chips.
   * In: nothing; reads `header.top` and `footer` from the document and
   * `mountChip` from /chip.js. Out: nothing. Called at the end of each
   * of the three pages; without it the page has no way home.
   */
  function write() {
    document.querySelector('header.top').innerHTML = TOP;
    document.querySelector('footer').innerHTML = FOOT;
    if (typeof mountChip !== 'function') return;
    const colours = { mark: '#c8102e', ink: '#141414' };
    mountChip(document.querySelector('.chip-home canvas'), { font: 1.5, mark: colours.mark, ink: colours.ink });
    mountChip(document.querySelector('.chip-end canvas'), { font: 1.5, speed: 0.32, mark: colours.mark, ink: colours.ink });
  }

  self.OrbitChrome = { write };
})();
