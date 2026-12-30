/**
 * The chrome every page of the site shares: the top bar (the wordmark, which
 * is the way home, and six places); the page head (eyebrow, title, lede, an
 * optional controls slot); the figure a chart sits in (number, finding title,
 * sub-title, the figure, a caption); and the footer.
 *
 * Deliberately duplicated in each visualizer rather than extracted to a
 * package: the apps deploy independently and a shared build step would buy
 * ~200 lines at the cost of a workspace. Keep the five copies identical; a
 * change here is a change in all five (`tests/test_shared_chrome.py`).
 */

/**
 * Where the site's own links start. A built app is served inside the site, at whatever address
 * that is (drawmaha.app, a preview, a local copy), so its links are root-relative and a page
 * change stays in the site, where the browser can animate it. Only an app run on its own dev
 * server, which serves no other page, points at the live site.
 */
const HOME = import.meta.env.DEV ? 'https://drawmaha.app' : ''
const REPO = 'https://github.com/AlecROndo/drawmaha-solver'

/** The surfaces the nav names, in order; `here` is the one the page is. */
export type Surface = 'research' | 'solver' | 'benchmarks' | 'play' | 'rules' | 'wiki' | 'home'

const NAV: { id: Surface; label: string; href: string }[] = [
  { id: 'solver', label: 'Solver', href: `${HOME}/solver` },
  { id: 'research', label: 'Research', href: `${HOME}/research` },
  { id: 'play', label: 'Play', href: `${HOME}/play` },
  { id: 'benchmarks', label: 'Benchmarks', href: `${HOME}/benchmarks` },
  { id: 'rules', label: 'Rules', href: `${HOME}/rules` },
  { id: 'wiki', label: 'Wiki', href: `${HOME}/wiki` },
]

/**
 * The top bar: the wordmark as the way home, and the six places, the current one underlined.
 * `.drift` is the empty element the bar's strand is drawn in (`web/cover/drift.js`, loaded by the
 * page) and `.navrule` the blue rule a page change moves from the old item to the new; `id="bar"`
 * is what the page's `<link rel="expect">` waits for, so the old page stays up until this is drawn.
 */
export function TopBar({ here }: { here: Surface }) {
  return (
    <header className="top" id="bar">
      <div className="wrap">
        <a className="word" href={HOME || '/'} aria-label="drawmaha, home">
          drawmaha
        </a>
        <span className="signed">
          <small>made by</small> Alec Ondo
        </span>
        <span className="drift" aria-hidden="true" />
        <nav className="nav" aria-label="Site">
          {NAV.map((item) => (
            <a key={item.id} className="navbtn" href={item.href} aria-current={item.id === here ? 'page' : undefined}>
              {item.label}
            </a>
          ))}
          <i className="navrule" aria-hidden="true" />
        </nav>
      </div>
    </header>
  )
}

/** The footer: the project in one paragraph, and three columns of links. */
export function Footer() {
  return (
    <footer>
      <div className="wrap">
        <div className="foot-cols">
          <div className="foot-about">
            <p>
              A research project by Alec Ondo. A heads-up pot-limit Drawmaha solver, built one solved game at a time,
              each graded against a known answer. Python, NumPy and torch; training on Modal; the site on Vercel. The code,
              the graders and the data behind every figure are public.
            </p>
          </div>
          <div>
            <h4>Product</h4>
            <ul>
              <li>
                <a href={`${HOME}/explorer`}>Range explorer</a>
              </li>
              <li>
                <a href={`${HOME}/play`}>Play the solver</a>
              </li>
              <li>
                <a href={`${HOME}/rules`}>Rules of Drawmaha</a>
              </li>
              <li>
                <a href={`${HOME}/releases`}>Releases</a>
              </li>
            </ul>
          </div>
          <div>
            <h4>Research</h4>
            <ul>
              <li>
                <a href={`${HOME}/mini-drawmaha`}>Mini-drawmaha, solved</a>
              </li>
              <li>
                <a href={`${HOME}/learn`}>Learn</a>
              </li>
              <li>
                <a href={`${HOME}/benchmarks`}>Benchmarks</a>
              </li>
              <li>
                <a href={`${REPO}/blob/main/paper/drawmaha-ml-survey.pdf`}>ML survey (PDF)</a>
              </li>
            </ul>
          </div>
          <div>
            <h4>Resources</h4>
            <ul>
              <li>
                <a href={`${HOME}/wiki`}>Wiki</a>
              </li>
              <li>
                <a href={REPO}>GitHub</a>
              </li>
              <li>
                <a href={`${REPO}/tree/main/figures`}>Figure data</a>
              </li>
              <li>
                <a href={`${REPO}/releases`}>Strategy packs</a>
              </li>
            </ul>
          </div>
        </div>
        <div className="foot-line">
          <span>© 2026 Alec Ondo · Built in public</span>
          <a href={REPO}>github.com/AlecROndo/drawmaha-solver</a>
        </div>
      </div>
    </footer>
  )
}

/**
 * The page head: an eyebrow naming the surface, a title that states
 * what the page is or finds, a lede of one or two declarative sentences, and
 * an optional controls slot (a segmented control, a select) on the right.
 */
export function PageHead({
  eyebrow,
  title,
  lede,
  controls,
  children,
}: {
  eyebrow?: React.ReactNode
  title: React.ReactNode
  lede?: React.ReactNode
  controls?: React.ReactNode
  children?: React.ReactNode
}) {
  return (
    <header className="page-head">
      <div className="page-head-copy">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {lede && <p className="lede">{lede}</p>}
        {children}
      </div>
      {controls && <div className="controls">{controls}</div>}
    </header>
  )
}

/**
 * A figure: its number, a bold title that states the finding, a sub-title
 * naming the measure and the run, the figure itself, and a caption of at most
 * two sentences. No frame: a top hairline on the page's own ground.
 */
export function Figure({
  n,
  id,
  title,
  sub,
  caption,
  wide,
  className,
  label,
  children,
}: {
  n?: string
  /** anchor target, for a figure the contents rail links straight to */
  id?: string
  title?: React.ReactNode
  sub?: React.ReactNode
  caption?: React.ReactNode
  wide?: boolean
  className?: string
  label?: string
  children: React.ReactNode
}) {
  return (
    <figure id={id} className={['fig', wide ? 'wide' : '', className ?? ''].filter(Boolean).join(' ')} aria-label={label}>
      {(n || title || sub) && (
        <div className="fig-head">
          {n && <span className="fig-n">{n}</span>}
          {title && <div className="fig-title">{title}</div>}
          {sub && <div className="fig-sub">{sub}</div>}
        </div>
      )}
      <div className="fig-body">{children}</div>
      {caption && <figcaption className="fig-cap">{caption}</figcaption>}
    </figure>
  )
}
