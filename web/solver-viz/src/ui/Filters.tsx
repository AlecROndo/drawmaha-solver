/**
 * The rule the grid's headers filter by, on /explorer and on Learn: a press
 * on a row or column header keeps that region. More than one can be kept,
 * and keeping every region is the same as keeping none, so the filter goes
 * back to null rather than holding a set that excludes nothing.
 */

type Keep = ReadonlySet<number> | null

/** `set` with `i` toggled; null when it would keep nothing or everything. */
export function toggled(set: Keep, i: number, size: number): Keep {
  const next = new Set(set ?? [])
  if (next.has(i)) next.delete(i)
  else next.add(i)
  return next.size === 0 || next.size === size ? null : next
}
