/** The home page: the figure, the words that scroll past it, and the three strategies' grades read from their files. */
import { strategyMenu } from './core'
import { createGradientFigure } from './motion/figure'
import { pageLinks } from './motion/micro'
import { REST, captionAt } from './motion/story'

const host = document.querySelector<HTMLElement>('#host')!
const track = document.querySelector<HTMLElement>('#track')!
const caps = [...document.querySelectorAll<HTMLElement>('.cap')]
/** the closing line under the last caption */
const foot = document.querySelector<HTMLElement>('.foot')!
/** px a caption drifts as it leaves or arrives: enough to read as movement, little enough that the eye stays on the words */
const DRIFT = 44
/** On a narrow screen the texts sit above the figure, not beside it, so they change almost in place. */
const narrow = matchMedia('(max-width: 900px)')

/**
 * In: the smoothed scroll position, 0 to 1. Out: nothing; each caption is placed and faded for it.
 * One caption belongs to each step and only one is ever on screen (`captionAt`): it rests whole in the middle of
 * its step, drifts up and fades as the figure begins to change, and the next rises into the same place.
 * The last one stays, and the closing line fades in under it.
 */
function placeCaptions(p: number): void {
  caps.forEach((cap, k) => {
    const { seen, shift } = captionAt(p, k, caps.length)
    cap.style.opacity = seen.toFixed(3)
    cap.style.transform = `translate3d(0, ${(shift * (narrow.matches ? 14 : DRIFT)).toFixed(2)}px, 0)`
    // a faded caption stays in the page for the keyboard and for screen readers; it only stops taking the pointer
    cap.style.pointerEvents = seen < 0.5 ? 'none' : 'auto'
  })
  foot.style.opacity = captionAt(p, caps.length - 1, caps.length).seen.toFixed(3)
}

/**
 * In: a caption's step. Out: nothing; the page is scrolled to the middle of that step unless it is already resting there.
 * Focus reaching a link in a caption that is not on screen (Tab to "Open the research" from the top) calls this,
 * so what has the focus can always be seen.
 */
function bringStep(step: number): void {
  const span = track.offsetHeight - innerHeight, last = caps.length - 1
  if (span <= 0 || Math.abs((scrollY - track.offsetTop) / span * last - step) <= REST) return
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
  onError: withoutFigure,
})
figure.bindScroll(track)
placeCaptions(0)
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
