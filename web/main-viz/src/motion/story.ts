/**
 * The homepage's scroll story, as numbers: five steps, each with a rest in its middle where nothing changes
 * but the flow, and a passage to the next in which the figure changes and one caption gives way to the next.
 * `figure.ts` draws from `storyAt`, `home.ts` places the captions from `captionAt`; both read the same rests,
 * so the words and the picture change together. Nothing here touches the page.
 */

/**
 * What the figure shows at one step. `learned`: how far through the recorded run the network is, 0 (step 0) to
 * 1 (trained). `back`: how much of the backward pass is drawn, 0 (the fall only) to 1 (every correction the miss
 * sends). `hush`: how far the fall is dimmed so the corrections read against it. `firm`: how far the thin
 * strands are quietened so the few that carry the answer stand alone. The last three are drawing choices: they
 * decide what is shown of the network's state, never what that state is.
 */
export interface Scene { learned: number; back: number; hush: number; firm: number }

/** The five steps in scroll order: the arrival (trained), step 0, the gradient, learning, trained. */
export const STEPS: readonly Scene[] = [
  { learned: 1, back: 0, hush: 0, firm: 0 },
  { learned: 0, back: 0, hush: 0, firm: 0 },
  { learned: 0.08, back: 1, hush: 1, firm: 0 },
  { learned: 0.64, back: 1, hush: 0, firm: 0 },
  { learned: 1, back: 1, hush: 0, firm: 1 },
]
/** how far either side of a step's middle the figure and its caption rest, as a share of the way to the next step */
export const REST = 0.22
/** how far from its step's middle a caption is gone: under one half, so the old one has left before the next arrives */
export const GONE = 0.46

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
  return { learned: mix('learned'), back: mix('back'), hush: mix('hush'), firm: mix('firm') }
}

/** In: the scroll position, 0 to 1. Out: the step it is nearest, 0 to 4. */
export const stepAt = (p: number): number => Math.round(clamp(p) * (STEPS.length - 1))

/**
 * In: the scroll position (0 to 1), a caption's step and how many captions there are.
 * Out: `seen`, how visible that caption is (0 to 1), and `shift`, how far it has drifted from its place
 * (-1 a full drift above, on its way out; 1 a full drift below, on its way in).
 * A caption is whole and still for its step's rest, then drifts up and fades, and is gone before the next one
 * begins to arrive from below. The last caption never leaves.
 */
export function captionAt(p: number, step: number, count: number): { seen: number; shift: number } {
  const raw = clamp(p) * (count - 1) - step, d = step === count - 1 ? Math.min(0, raw) : raw
  const away = smooth(clamp((Math.abs(d) - REST) / (GONE - REST)))
  return { seen: 1 - away, shift: d > 0 ? -away : away }
}
