import { short } from '../bench/chart'

/** The rounds axis both charts share: log, from the first round to this one, never under two decades. */
export function roundAxis(iteration: number) {
  return {
    min: 1,
    max: Math.max(iteration, 100),
    log: true,
    ticks: [1, 100, 10_000, 1_000_000].map((d) => [d, short(d)] as const).filter(([d]) => d < iteration || d === 1),
  }
}
