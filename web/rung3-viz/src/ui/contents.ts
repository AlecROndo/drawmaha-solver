/**
 * Which entry of a contents rail the reader is at. `tops` are the sections'
 * tops in viewport pixels, in page order; `line` is the reading line, so a
 * section has been reached once its top is at or above it; `atEnd` says the
 * page is scrolled to its end, where the last section counts as reached even
 * if it is too short for its top to climb to the line. Returns the index of
 * the last section reached, or -1 above the first.
 */
export function currentSection(tops: readonly number[], line: number, atEnd: boolean): number {
  if (atEnd && tops.length > 0) return tops.length - 1
  let at = -1
  tops.forEach((top, i) => {
    if (top <= line) at = i
  })
  return at
}

/** The nine chapters and the methods, in page order: the anchor, the number and the few words the rail gives each. */
export const CHAPTERS = [
  { id: 'ch-01', n: '01', short: 'Rules and exact grading' },
  { id: 'ch-02', n: '02', short: 'MCCFR: sampling the tree' },
  { id: 'ch-03', n: '03', short: 'Racing four regret rules' },
  { id: 'ch-04', n: '04', short: 'The answer and its play' },
  { id: 'ch-05', n: '05', short: 'Deep CFR: net, not table' },
  { id: 'ch-06', n: '06', short: 'Net size, refits and √pot' },
  { id: 'ch-07', n: '07', short: 'Exact average vs. the net' },
  { id: 'ch-08', n: '08', short: 'DCFR, CFR+ in Deep CFR' },
  { id: 'ch-09', n: '09', short: 'Settled and open questions' },
  { id: 'methods', n: '', short: 'Methods and footnotes' },
] as const
