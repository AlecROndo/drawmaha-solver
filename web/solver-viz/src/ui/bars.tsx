/**
 * The small marks every view of the range shares: a card face, the
 * fold/call/pot mix bar and its key, and the number formats.
 *
 * A "mix" is the solver's action distribution over a region of the range —
 * fold, check/call, pot — and it is drawn the same way everywhere on the
 * page, in the theme's action colours: fold slate, call and check green, pot
 * red. The band classes are `f`, `c` and `p`; their fills are `--rx-f`,
 * `--rx-c` and `--rx-p`, set on the tool's root in index.css, where the `c`
 * band is a check
 * at a node that opens the betting and a call at one that faces a bet. Left
 * to right, with a 2 px gap of the page between
 * bands so adjacent fills never need a border.
 */

import type { Mix } from '../engine/aggregate'
import type { GameUI } from './game'

export const pct = (x: number): string => `${(x * 100).toFixed(x * 100 >= 10 || x === 0 ? 0 : 1)}%`
export const pct0 = (x: number): string => `${Math.round(x * 100)}%`
export const count = (n: number): string => n.toLocaleString('en-US')

/** Cards sorted high to low so a hand reads the way a player fans it. */
export const byRankDesc = (cards: readonly number[]): number[] => [...cards].sort((a, b) => b - a)

/** The suit's letter from its glyph, the class the theme's `.cardface` colours by. */
export const suitKey = (glyph: string): string => ({ '♠': 's', '♥': 'h', '♦': 'd', '♣': 'c' })[glyph] ?? 's'

/**
 * One card face, spelled by the game: the theme's `.cardface`, the rank over
 * its suit in the suit's ink. `size` is `sm` for a
 * hand in a row of text, `lg` for the holding strip. A ghost is an empty
 * slot. The span is one labelled image to a screen reader; the glyph is
 * hidden so the name is not read twice.
 */
export function CardFace({ game, card, size = 'sm', ghost }: { game: GameUI; card?: number; size?: 'sm' | 'lg'; ghost?: boolean }) {
  if (card === undefined || ghost) return <span className={`cf ${size} cardface empty`} aria-hidden />
  const label = game.label(card)
  const glyph = label.slice(-1)
  return (
    <span className={`cf ${size} cardface su-${suitKey(glyph)}`} role="img" aria-label={label}>
      <b>{label.slice(0, -1)}</b>
      <i aria-hidden="true">{glyph}</i>
    </span>
  )
}

/** A fanned hand, high card first. */
export function Hand({ game, cards, size = 'sm' }: { game: GameUI; cards: readonly number[]; size?: 'sm' | 'lg' }) {
  return (
    <span className="hand">
      {byRankDesc(cards).map((c) => (
        <CardFace key={c} game={game} card={c} size={size} />
      ))}
    </span>
  )
}

/** The stacked mix bar. `h` is its height in px; the bands are proportional, and an empty band is not drawn so it leaves no gap. */
export function MixBar({ mix, h = 8, className }: { mix: Mix; h?: number; className?: string }) {
  return (
    <span className={['mixbar', className ?? ''].filter(Boolean).join(' ')} style={{ height: h }} aria-hidden>
      {mix.f > 0 && <i className="f" style={{ width: `${mix.f * 100}%` }} />}
      {mix.c > 0 && <i className="c" style={{ width: `${mix.c * 100}%` }} />}
      {mix.p > 0 && <i className="p" style={{ width: `${mix.p * 100}%` }} />}
    </span>
  )
}

/** The three numbers under a mix bar. `node` decides whether the calm band is a check or a call. */
export function MixKey({ mix, node }: { mix: Mix; node: 'facing' | 'open' }) {
  return (
    <span className="mixkey">
      {node === 'facing' && (
        <span className="f">
          <i />
          fold <b>{pct0(mix.f)}</b>
        </span>
      )}
      <span className="c">
        <i />
        {node === 'facing' ? 'call' : 'check'} <b>{pct0(mix.c)}</b>
      </span>
      <span className="p">
        <i />
        {actionWord('p', node)} <b>{pct0(mix.p)}</b>
      </span>
    </span>
  )
}

/**
 * The action a mix band stands for, in the node's own words. The `p` band is
 * the pot-sized bet: a bet where the betting opens, a raise where it faces
 * one, the words the hand so far prints for the same button.
 */
export const actionWord = (key: 'f' | 'c' | 'p', node: 'facing' | 'open'): string =>
  key === 'f' ? 'fold' : key === 'c' ? (node === 'facing' ? 'call' : 'check') : node === 'facing' ? 'raise' : 'bet'
