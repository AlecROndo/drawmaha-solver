/** The home page: the figure, the words that scroll past it, and the three strategies' grades read from their files. */
import { strategyMenu } from './core'
import { createGradientFigure } from './motion/figure'
import { pageLinks } from './motion/micro'
import { BACK, captionAt } from './motion/story'

const host = document.querySelector<HTMLElement>('#host')!
const track = document.querySelector<HTMLElement>('#track')!
const caps = [...document.querySelectorAll<HTMLElement>('.cap')]
/** the closing line under the last caption */
const foot = document.querySelector<HTMLElement>('.foot')!
/** the learning step's line about the hand on screen */
const live = document.querySelector<HTMLElement>('#live')!
/** px of clear paper between the caption that is leaving and the one that follows it up */
const APART = 56
/** On a narrow screen the texts sit above the figure, not beside it, so they pass sideways and never cross it. */
const narrow = matchMedia('(max-width: 900px)')
/** px from each caption to the one after it; the last has none after it */
let ways: number[] = []
/** the scroll position the captions were last placed for */
let shown = 0

/**
 * In: nothing. Out: nothing; `ways` holds how far apart each caption and the next must travel: the height of the
 * one above plus `APART`, or on a narrow screen one screen's width. Measured again on every resize and once the
 * fonts are in, because a caption that wraps to one more line would otherwise run into the next.
 */
function measure(): void {
  ways = caps.slice(0, -1).map((cap, k) => narrow.matches ? innerWidth : cap.offsetTop + cap.offsetHeight - caps[k + 1].offsetTop + APART)
}

/**
 * In: the smoothed scroll position, 0 to 1. Out: nothing; each caption is placed and faded for it.
 * One caption belongs to each step (`captionAt`): it rests whole in the middle of its step, then travels up and
 * fades while the next one follows it into the same place, so there is always one to read.
 * The last one stays, and the closing line fades in under it.
 */
function placeCaptions(p: number): void {
  shown = p
  caps.forEach((cap, k) => {
    const { seen, shift } = captionAt(p, k, caps.length)
    const far = shift * (ways[shift > 0 ? k - 1 : k] ?? 0)
    cap.style.opacity = seen.toFixed(3)
    cap.style.transform = narrow.matches ? `translate3d(${far.toFixed(2)}px, 0, 0)` : `translate3d(0, ${far.toFixed(2)}px, 0)`
    // a faded caption stays in the page for the keyboard and for screen readers; it only stops taking the pointer
    cap.style.pointerEvents = seen < 0.5 ? 'none' : 'auto'
  })
  foot.style.opacity = captionAt(p, caps.length - 1, caps.length).seen.toFixed(3)
}

/**
 * In: the network's bet frequency and the table's for the hand on screen, in whole percent. Out: nothing; the
 * learning step's last line says how far apart they are and whether the network leans the right way, so a
 * confident wrong answer is never left standing as if it were right.
 */
function sayAnswer(bet: number, table: number): void {
  const gap = Math.abs(bet - table), points = `${gap} point${gap === 1 ? '' : 's'}`
  const right = (bet >= 50) === (table >= 50)
  live.textContent = right ? `On this hand it leans the right way, ${points} from the table.` : `On this hand it is still wrong, ${points} from the table.`
}

/**
 * In: a caption's step. Out: nothing; the page is scrolled to the middle of that step unless it is already resting there.
 * Focus reaching a link in a caption that is not on screen (Tab to "Open the research" from the top) calls this,
 * so what has the focus can always be seen.
 */
function bringStep(step: number): void {
  const span = track.offsetHeight - innerHeight, last = caps.length - 1
  if (span <= 0 || Math.abs((scrollY - track.offsetTop) / span * last - step) < BACK) return
  scrollTo(0, track.offsetTop + span * step / last)
}

/**
 * In: why the figure could not run. Out: nothing. The page stops being a scroll story about a figure that is
 * not there: the track collapses to the opening words and the grades, and the sentences that describe the
 * running demonstration give way to ones that say it did not start (`.no-figure` in home.css).
 */
function withoutFigure(message: string): void {
  console.error(`the home figure could not run: ${message}`)
  document.documentElement.classList.add('no-figure')
  for (const el of [...caps, foot]) el.removeAttribute('style')
}

const figure = createGradientFigure(host, {
  frame: document.querySelector<HTMLElement>('#frame')!,
  onStage: (stage) => { host.dataset.stage = String(stage) },
  onScroll: placeCaptions,
  onTrained: () => host.classList.add('trained'),
  onAnswer: sayAnswer,
  onError: withoutFigure,
})
/** Measures the captions again and puts them back where the scroll has them: after a resize, or a font arriving. */
const replace = (): void => { if (document.documentElement.classList.contains('no-figure')) return; measure(); placeCaptions(shown) }
figure.bindScroll(track)
replace()
addEventListener('resize', replace)
void document.fonts.ready.then(replace)
caps.forEach((cap, k) => cap.addEventListener('focusin', () => { if (!document.documentElement.classList.contains('no-figure')) bringStep(k) }))
pageLinks()

/**
 * Fills the last beat with the three shipped strategies' grades, read from their manifests.
 * Nothing is typed in: if a file changes, the page changes with it, and if one cannot be read the list says so.
 */
async function grades(): Promise<void> {
  const list = document.querySelector<HTMLElement>('#grades')!
  let menu: Awaited<ReturnType<typeof strategyMenu>>
  try { menu = await strategyMenu() } catch (error) {
    console.error(`the grades could not be read: ${error instanceof Error ? error.message : String(error)}`)
    list.innerHTML = '<li class="g-off">The three grades could not be loaded.</li>'
    return
  }
  const top = Math.max(...menu.map((m) => m.exploitability))
  list.innerHTML = menu.map((m) => `
    <li><span class="g-name">${m.name}<small>${m.plain}</small></span><span class="g-num">${m.grade}</span>
    <span class="g-bar"><i style="--v:${(m.exploitability / top).toFixed(4)}"></i></span></li>`).join('')
}
void grades()

// scripts/site/home_landing_check.mjs reads where the grains land through this
Object.assign(window, { figure })
