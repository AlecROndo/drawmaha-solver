import type { Vec3 } from '../sim/game'

/**
 * Where things sit in the strategy triangle's figure, with no canvas in sight so it can be tested.
 * A strategy is three shares (rock, paper, scissors) that sum to one; the figure is drawn at a
 * design size of 640 × 590 CSS px and scaled to its container's width.
 */

/** The figure's design size in CSS px. */
export const SX_W = 640
export const SX_H = 590
/** How many times over the large triangle shows the centre of the small one, in self-play. */
export const ZOOM = 6

export type Point = [number, number]
/** A triangle's corners on the page: pure rock, pure paper, pure scissors. */
export type Corners = [Point, Point, Point]

/** The large triangle and the small locator at the design size: rock bottom-left, paper bottom-right, scissors on top. */
export const BIG: Corners = [[90, 550], [610, 550], [350, 100]]
export const SMALL: Corners = [[0, 150], [150, 150], [75, 20]]
/** With no centre to magnify (a fixed opponent, or you) the whole triangle is drawn large and there is no locator. */
export const WHOLE: Corners = [[60, 550], [580, 550], [320, 100]]

/**
 * In: a strategy (three shares) and a triangle's corners. Out: its point on the page.
 * A mix is the corners averaged by its shares, so the uniform mix is the triangle's centre.
 */
export function project(sigma: Vec3, corners: Corners): Point {
  return [
    sigma[0] * corners[0][0] + sigma[1] * corners[1][0] + sigma[2] * corners[2][0],
    sigma[0] * corners[0][1] + sigma[1] * corners[1][1] + sigma[2] * corners[2][1],
  ]
}

/**
 * In: a strategy and a magnification. Out: the strategy pushed away from (⅓, ⅓, ⅓) by that factor.
 * Projected into the large triangle this is the view "the centre, `z` times over": the uniform mix
 * stays put and a mix `1/z` of the way to a corner lands on that corner.
 */
export function magnify(sigma: Vec3, z: number): Vec3 {
  return [1 / 3 + z * (sigma[0] - 1 / 3), 1 / 3 + z * (sigma[1] - 1 / 3), 1 / 3 + z * (sigma[2] - 1 / 3)]
}

/**
 * In: a magnification. Out: the share of its own action that a corner of the magnified view stands
 * for, e.g. 0.444 at six times: the number written at each corner of the large triangle.
 */
export function cornerShare(z: number): number {
  return 1 / 3 + (1 - 1 / 3) / z
}

/**
 * In: a grain's index in the run. Out: `[dx, dy, r]`: a fixed offset within ±0.8 px and a radius
 * of 0.6 to 1.34 px, the same on every redraw so a grain never shimmers while the run adds others.
 */
export function grainOf(i: number): [number, number, number] {
  const f = (x: number) => x - Math.floor(x)
  const a = f((i + 1) * 0.6180339887), b = f((i + 1) * 0.7548776662)
  return [(a - 0.5) * 1.6, (b - 0.5) * 1.6, 0.6 + a * 0.74]
}

/**
 * In: a grain's index and how many grains the run has. Out: its opacity: the newest is full ink and
 * the oldest thin towards 30%, so the eye finds where the average is now.
 */
export function grainInk(i: number, n: number): number {
  return n <= 1 ? 1 : 0.3 + 0.7 * (i / (n - 1))
}
