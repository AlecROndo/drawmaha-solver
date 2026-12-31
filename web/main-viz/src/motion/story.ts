/**
 * The homepage's scroll story, as numbers: six steps, each with a rest in its middle where nothing changes
 * but the flow, and a passage to the next in which the figure changes and one caption hands over to the next.
 * `figure.ts` draws from `storyAt`, `home.ts` places the captions from `captionAt`; both read the same rests,
 * so the words and the picture change together. Nothing here touches the page.
 */

/**
 * What the figure shows at one step. `learned`: how far through the recorded run the network is, 0 (step 0) to
 * 1 (trained). `back`: how much of the backward pass is drawn, 0 (the fall only) to 1 (every correction the miss
 * sends). `hush`: how far the fall is dimmed so the corrections read against it. `firm`: how far the thin
 * strands are quietened so the few that carry the answer stand alone. `aside`: how far the
 * whole drawing steps back, once the page speaks of the real strategies and not of it. The last four are drawing choices: they
 * decide what is shown of the network's state, never what that state is.
 */
export interface Scene { learned: number; back: number; hush: number; firm: number; aside: number }
/** the numbers of a scene, by name */
export const SCENE_KEYS = ['learned', 'back', 'hush', 'firm', 'aside'] as const satisfies readonly (keyof Scene)[]

/** The six steps in scroll order: the arrival (trained), step 0, the gradient, learning, trained, the real strategies' grades. */
export const STEPS: readonly Scene[] = [
  { learned: 1, back: 0, hush: 0, firm: 0, aside: 0 },
  { learned: 0, back: 0, hush: 0, firm: 0, aside: 0 },
  { learned: 0.08, back: 1, hush: 1, firm: 0, aside: 0 },
  { learned: 0.64, back: 1, hush: 0, firm: 0, aside: 0 },
  { learned: 1, back: 1, hush: 0, firm: 1, aside: 0 },
  { learned: 1, back: 1, hush: 0, firm: 1, aside: 1 },
]
/** how far either side of a step's middle the figure and its caption rest, as a share of the way to the next step */
export const REST = 0.12
/**
 * Where the page's scroll turns the story over, in steps past a step's own place: `ON` going down, and `BACK`
 * (a little less) for the same line going up, so a hand resting on the line cannot flicker between two steps.
 */
export const ON = 0.35, BACK = 0.25
/** when, in a passage (0 to 1), the old caption begins to fade and the new one does, and how long either fade takes: they overlap, so one can always be read */
export const LEAVES = 0.2, ARRIVES = 0.05, FADE = 0.5

/** In: three numbers. Out: the middle one. */
const clamp = (x: number, lo = 0, hi = 1): number => Math.min(hi, Math.max(lo, x))
/** In: 0 to 1. Out: 0 to 1, flat at both ends, so a passage leaves a rest and reaches the next without a kink. */
const smooth = (t: number): number => t * t * (3 - 2 * t)

/**
 * In: the scroll position, 0 to 1. Out: the scene to draw there.
 * Within `REST` of a step it is exactly that step's scene; between two rests each number eases from one
 * step's to the next's, so a turn of the wheel inside a passage always moves the picture.
 */
export function storyAt(p: number): Scene {
  const u = clamp(p) * (STEPS.length - 1), k = Math.min(STEPS.length - 2, Math.floor(u))
  const t = smooth(clamp((u - k - REST) / (1 - 2 * REST))), a = STEPS[k], b = STEPS[k + 1]
  const mix = (key: keyof Scene): number => a[key] + (b[key] - a[key]) * t
  return { learned: mix('learned'), back: mix('back'), hush: mix('hush'), firm: mix('firm'), aside: mix('aside') }
}

/**
 * In: the page's scroll (0 to 1) and the step the story is on. Out: the step it should be on now.
 * The scroll chooses the step and the story then plays its way there in its own time, so the page can never be
 * left halfway between two captions, and an uneven scroll never makes the picture uneven.
 */
export function stepFor(p: number, now: number): number {
  const last = STEPS.length - 1, u = clamp(p) * last
  let step = now
  while (step < last && u > step + ON) step++
  while (step > 0 && u < step - 1 + BACK) step--
  return step
}

/** In: the scroll position, 0 to 1. Out: the step it is nearest, 0 to 5. */
export const stepAt = (p: number): number => Math.round(clamp(p) * (STEPS.length - 1))

/**
 * In: the scroll position (0 to 1), a caption's step and how many captions there are.
 * Out: `seen`, how visible that caption is (0 to 1), and `shift`, how far it is from its place as a share of
 * the way between two captions (-1 one whole way above, having left; 1 one whole way below, not yet arrived).
 * A caption is whole and still for its step's rest. In a passage the old and the new travel up together, always
 * one whole way apart, so they never touch, and their fades overlap, so the column is never empty. The last never leaves.
 */
export function captionAt(p: number, step: number, count: number): { seen: number; shift: number } {
  const raw = clamp(p) * (count - 1) - step, d = step === count - 1 ? Math.min(0, raw) : raw
  const gone = clamp((Math.abs(d) - REST) / (1 - 2 * REST))
  if (d > 0) return { seen: 1 - smooth(clamp((gone - LEAVES) / FADE)), shift: -smooth(gone) }
  return { seen: smooth(clamp((1 - gone - ARRIVES) / FADE)), shift: smooth(gone) }
}
