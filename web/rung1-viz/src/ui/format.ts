/** A chip count with a true minus sign. */
export const num = (v: number, digits: number): string =>
  v < 0 ? `−${Math.abs(v).toFixed(digits)}` : v.toFixed(digits)

/** An exploitability: three places, or five once it is under a hundredth of a chip. */
export const grade = (v: number): string => (v >= 0.01 ? v.toFixed(3) : v.toFixed(5))
