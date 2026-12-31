import { useEffect, useState } from 'react'

import '../writeup.css'
import { FINAL, lcfrAt, markOf } from '../deep'
import { FINAL_ITERATION, SIZES, WORKERS, perHundred, series } from '../research'
import { Chapters } from './Chapters'
import { CHAPTERS, currentSection } from './contents'
import { LeadChart } from './LeadChart'

/**
 * `/mini-drawmaha`, the write-up "Mini-drawmaha, solved": the contents rail,
 * the head (the title, the abstract and the whole result in one chart), the
 * three headline numbers and the chapters. The page's `main`, top bar and
 * footer are `App.tsx`'s. Every number here is computed from the committed
 * grade files, as in the chapters.
 */

const REPO = 'https://github.com/AlecROndo/drawmaha-solver'

/**
 * Which entry of the contents rail the reader is at (`currentSection` in
 * `contents.ts` makes the call): the last section whose top has crossed a
 * reading line 30% of the way down the viewport, or the last section once a
 * page that scrolls is at its end (the methods are short enough that their
 * top may never reach the line). Nothing is current above chapter 01.
 * Measured on scroll, on resize and whenever the body changes height (a
 * figure or a font sizing late), one layout read per section, coalesced to a
 * frame; the hash jump the rail's links make is a scroll like any other, so
 * the marker follows a click too.
 */
function useCurrentSection(ids: readonly string[]): string | null {
  const [current, setCurrent] = useState<string | null>(null)
  useEffect(() => {
    let frame = 0
    const measure = () => {
      frame = 0
      const line = Math.max(innerHeight * 0.3, 120)
      const atEnd = scrollY > 0 && scrollY + innerHeight >= document.documentElement.scrollHeight - 2
      const tops = ids.map((id) => document.getElementById(id)?.getBoundingClientRect().top ?? Infinity)
      const at = currentSection(tops, line, atEnd)
      setCurrent(at < 0 ? null : ids[at])
    }
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(measure)
    }
    measure()
    addEventListener('scroll', schedule, { passive: true })
    addEventListener('resize', schedule)
    const grew = new ResizeObserver(schedule)
    grew.observe(document.body)
    return () => {
      if (frame) cancelAnimationFrame(frame)
      removeEventListener('scroll', schedule)
      removeEventListener('resize', schedule)
      grew.disconnect()
    }
  }, [ids])
  return current
}

const SECTION_IDS = CHAPTERS.map((c) => c.id)
const NUMBERED = CHAPTERS.filter((c) => c.n)

/** The contents: the nine chapters under the title, the methods, and the two tools the strategy can be tried in. */
function Rail() {
  const current = useCurrentSection(SECTION_IDS)
  const here = (id: string | null) => (id === current ? 'true' : undefined)
  return (
    <nav className="rail" aria-label="Contents">
      <a className="rail-area" href="#top" aria-current={here(null)}>
        Mini-drawmaha, solved
      </a>
      <ol>
        {NUMBERED.map((c) => (
          <li key={c.id}>
            <a href={`#${c.id}`} aria-current={here(c.id)}>
              <i>{c.n}</i>
              {c.short}
            </a>
          </li>
        ))}
      </ol>
      <a className="rail-area" href="#methods" aria-current={here('methods')}>
        Methods and footnotes
      </a>
      <p className="rail-area">Try it</p>
      <ul>
        <li>
          <a href="#learn">Learn: every spot</a>
        </li>
        <li>
          <a href="#play">Play the solver</a>
        </li>
      </ul>
    </nav>
  )
}

/** The grades the head and the headline numbers quote, chips per hundred hands. */
const HANDS = FINAL_ITERATION * WORKERS
const LCFR = perHundred(series('lcfr').at(-1)!.exploitability)
const CFRPLUS = perHundred(series('cfrplus').at(-1)!.exploitability)
const net = (t: number) => perHundred(markOf(FINAL, t).exact.exploitability)

/** The three numbers the page is about, each with what it measures and the chapter that shows it. */
const RESULTS = [
  {
    value: LCFR.toFixed(1),
    says: `chips per hundred hands: tabular LCFR at ${HANDS / 1e6} million hands per seat, graded by the exact best response`,
    chapter: '03',
  },
  {
    value: `${Math.round(CFRPLUS / LCFR)}×`,
    says: `LCFR's margin over CFR+ (${CFRPLUS.toFixed(1)}) at the same mark, both raced on one seed`,
    chapter: '03',
  },
  {
    value: net(2000).toFixed(1),
    says: `chips per hundred hands: Deep CFR's exact average with ÷ pot targets at ${HANDS / 1e6} million hands per seat, flat since ${net(1000).toFixed(1)} at ten million`,
    chapter: '05',
  },
]

export function WriteUp() {
  return (
    <div className="writeup" id="top">
      <Rail />
      <header className="head">
        <div>
          <p className="eyebrow">Research · 2 November 2026</p>
          <h1>
            Mini-drawmaha, <span>solved.</span>
          </h1>
          <p className="abstract">
            A draw game of {(SIZES[2].infosets / 1e6).toFixed(1)} million information sets, with a pot that pays twice, is
            solved by sampled CFR and graded exactly by its exploitability: the chips per hundred hands a perfect
            opponent would win from it, so lower is better. The two regret rules that keep negative regret beat
            CFR+ and DCFR by three to four times. Deep CFR on the same game and the same hands is exploitable for{' '}
            {net(100).toFixed(1)} chips per hundred hands at one million hands per seat, where the table is at{' '}
            {perHundred(lcfrAt(1_000_000)).toFixed(1)}. Run to the table's twenty million hands it flattens at{' '}
            {net(2000).toFixed(1)}, and the table, still falling, ends at {LCFR.toFixed(1)}.
          </p>
          <p className="meta">
            <span>Alec Ondo</span>
            <span>9 chapters · 17 figures · one seed throughout</span>
            <a href={`${REPO}/tree/main/figures`}>Figure data</a>
            <a href={REPO}>Code</a>
            <a href={`${REPO}/blob/main/paper/drawmaha-ml-survey.pdf`}>ML survey (PDF)</a>
          </p>
        </div>
        <LeadChart />
      </header>
      <div className="doc">
        <section className="three" aria-label="Results">
          {RESULTS.map((r) => (
            <p key={r.value}>
              <b>{r.value}</b>
              {r.says} · <a href={`#ch-${r.chapter}`}>Chapter {r.chapter}</a>
            </p>
          ))}
        </section>
        <Chapters />
      </div>
    </div>
  )
}
