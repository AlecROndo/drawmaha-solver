import { word } from '../leduc'
import { actsOf, type Row } from './mix'

/** One mixed strategy as a bar in the action colours. */
export function MixBar({
  row,
  line,
  className = '',
  roll = null,
  label,
}: {
  row: Row
  /** what the actor faced, which names each action */
  line: string
  className?: string
  /** where the hand's roll fell, 0 to 99: a tick across the bar */
  roll?: number | null
  label?: string
}) {
  return (
    <div className={`mix ${className}`} role={label ? 'img' : undefined} aria-label={label}>
      {actsOf(row).map(
        (a) => row[a]! > 0.0005 && <i key={a} className={word(a, line)} style={{ width: `${(row[a]! * 100).toFixed(2)}%` }} />,
      )}
      {roll !== null && <u style={{ left: `${roll}%` }} />}
    </div>
  )
}
