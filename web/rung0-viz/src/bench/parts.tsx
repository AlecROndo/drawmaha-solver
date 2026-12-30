/** The small pieces the three benchmark pages share: the eyebrow, the switch, the slider, the big numbers. */

/** The way back to the page that grades all the games, then this game's name. */
export function Eyebrow({ game }: { game: string }) {
  return (
    <p className="eyebrow">
      <a href="https://drawmaha.app/benchmarks">Benchmarks</a> · {game}
    </p>
  )
}

/** One choice from a short row: a boxed control, the chosen part filled in ink. */
export function Switch<T extends string | number>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: readonly { id: T; label: string }[]
  value: T
  onChange: (id: T) => void
}) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.id} type="button" aria-pressed={o.id === value} onClick={() => onChange(o.id)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

/** A range input drawn as a hairline, ink as far as its value, with a pin for a thumb. */
export function Slider({
  label,
  value,
  min,
  max,
  step,
  onChange,
}: {
  label: string
  value: number
  min: number
  max: number
  step?: number
  onChange: (v: number) => void
}) {
  const at = max > min ? ((value - min) / (max - min)) * 100 : 0
  return (
    <input
      type="range"
      className="slider"
      aria-label={label}
      min={min}
      max={max}
      step={step}
      value={value}
      style={{ '--at': `${at}%` } as React.CSSProperties}
      onChange={(e) => onChange(Number(e.target.value))}
    />
  )
}

/** A number at 44 px under its name, with an optional line saying what it is against. */
export function Big({ name, children, note }: { name: React.ReactNode; children: React.ReactNode; note?: React.ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{children}</dd>
      {note && <dd className="big-note">{note}</dd>}
    </div>
  )
}
