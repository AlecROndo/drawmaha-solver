/**
 * Play: one hand against the shipped strategy, in the solver page's frame.
 * At left the turn, the table as three rows of fixed height (the solver, the
 * board with the pot, you) and the action blocks; at right the coach, where
 * every decision of the hand is a row and each of yours carries the
 * strategy's mix with a tick where your roll fell. Below, the sitting's
 * numbers and the ledger of settled hands.
 *
 * Every place on the table is there from the first card to the last, empty
 * until something fills it, so a hand moves on without anything shifting.
 *
 * Which strategy, and how it grades, is read off the pack's manifest, the
 * same two blocks `/explorer`'s manifests carry, named through the same
 * `describeStrategy`, never typed here.
 *
 * The session lives in App, so a look at another view does not end a hand.
 * The transitions are pure functions in `play.ts`, applied in updater form, so
 * a double click cannot act on a stale hand.
 */

import { useEffect, useRef, type Dispatch, type ReactNode, type SetStateAction } from 'react'

import { describeStrategy } from '../../../solver-viz/src/mini/strategies'
import { loadedDeals, type PackState } from '../deals'
import { SUIT_GLYPH, betWord, costOf, isThrow, rankOf, replay, suitOf, sym, type Act, type Bet, type CardIndex, type Throw } from '../minidraw'
import { AGGRESSION, board1, board2, fmt, handNumber, holeOf, linesOf, nextHand, phaseOf, playAct, segments, spotOf, thrownCard, type Hand, type Manifest, type PlayRow, type Session } from '../play'
import { mixPct } from '../spot'
import { didOf, drewOf, endWords, glyphs, rollWords, seatCards, turnOf, verdictLines } from '../table'

type Mine = Extract<PlayRow, { kind: 'action' }>

/** In: a decision of yours. Out: each action the strategy ever takes there, and yours, with its share: whole percents that add up to 100. */
function mixOf(row: Mine): { act: Act; word: string; share: string }[] {
  const acts = AGGRESSION.filter((a) => a in row.mix)
  const shares = mixPct(acts.map((a) => row.mix[a] ?? 0))
  return acts.map((act, k) => ({ act, word: glyphs(row.words[act] ?? ''), share: shares[k] })).filter(({ act }) => act === row.act || (row.mix[act] ?? 0) > 0)
}

/** In: which seat, and seat 0's value when the strategy plays itself. Out: that seat's own value, what matching the bot averages there. */
const seatValue = (valueP0: number, seat: 0 | 1): number => (seat === 0 ? valueP0 : -valueP0)

const signed = (n: number, digits = 0): string => `${n >= 0 ? '+' : '−'}${Math.abs(n).toFixed(digits)}`

/** In: rows of a hand. Out: how far your choices sat from the roll, summed in points. */
const pointsOff = (rows: PlayRow[]): number => rows.reduce((sum, r) => sum + (r.kind === 'action' && r.human ? Math.round(r.mistake ?? 0) : 0), 0)

/**
 * One sentence naming the bot the pack was dealt against: its release, what
 * kind of strategy it is, and its grade, all read off the manifest. The words
 * come from `/explorer`'s `describeStrategy`, less the internal "rung-N" prefix.
 */
export function packWords(manifest: Manifest | null | undefined): string {
  if (!manifest) return 'The deal pack is loading.'
  const words = describeStrategy(manifest)
  const name = words.name.replace(/^rung-\d+\s+/, '')
  const grade = words.grade ? `, exploitable for ${words.grade} chips a hand` : ', not yet graded'
  return `The solver is release ${manifest.strategy.release}: ${name}, ${words.detail}${grade}.`
}

/**
 * Which action colour a choice wears: a bet or raise red, a call or check
 * green, a fold slate, standing pat brown, and the three throws the draw's
 * blue at three depths, low to top. `c` is a check or a call by context, so
 * its word decides.
 */
function bandOf(act: Act, word: string | undefined): string {
  switch (act) {
    case 'p':
      return 'bet'
    case 'c':
      return word === 'call' ? 'call' : 'check'
    case 'f':
      return 'fold'
    case 'n':
      return 'pat'
    case 'l':
      return 'draw d3'
    case 'm':
      return 'draw d2'
    case 't':
      return 'draw'
  }
}

/** In: a decision of yours. Out: its label with the chips it cost, the card it drew, the mix, and the roll's verdict. */
function YourRow({ row }: { row: Mine }) {
  const bands = segments(row.mix)
  return (
    <div>
      <h3>{glyphs(row.label)}{row.cost > 0 && <small> {row.cost}</small>}{row.note && <small> {glyphs(row.note)}</small>}</h3>
      {/* `segments` at their exact widths, no gaps and no minimum: the same partition the roll was graded against, so the tick stands in the band of the action it prescribed */}
      <span className="rollbar" aria-hidden="true">
        {bands.map(({ act, start, end }) => <i key={act} data-a={bandOf(act, row.words[act])} style={{ width: `${end - start}%` }} />)}
        {row.roll !== null && <em style={{ left: `${row.roll}%` }} />}
      </span>
      <p className="mixtext">{mixOf(row).map(({ act, word, share }) => <span key={act} data-chosen={act === row.act || undefined}>{word} {share}</span>)}</p>
      {row.roll !== null && (
        <p className="verdict"><i>roll {row.roll}</i>{row.mistake === 0 ? 'Matches the solver at this roll' : `${Math.round(row.mistake ?? 0)} points off; at this roll the solver would ${glyphs(row.words[row.correct as Act] ?? '')}`}</p>
      )}
    </div>
  )
}

/** In: the hand's rows and whether it waits on you. Out: the coach. Its size never changes: the rows scroll inside it, the newest in view, over the hand's total. */
function Coach({ rows, waiting }: { rows: PlayRow[]; waiting: boolean }) {
  const list = useRef<HTMLOListElement>(null)
  useEffect(() => { if (list.current) list.current.scrollTop = list.current.scrollHeight }, [rows])
  return (
    <aside className="coach panel" aria-label="The coach: the hand, decision by decision">
      <p className="label">Coach · the solver's mix at your spots</p>
      <ol ref={list} className="scroll" tabIndex={0} aria-label="The hand so far">
        {rows.map((row, i) => {
          if (row.kind === 'board') return <li key={i}><span className="label">Board</span><CardGlyph card={row.card} small /></li>
          if (row.kind === 'result') {
            const { verdict, lines } = verdictLines(row.text)
            return <li key={i}><span className="label">Result</span><div><h3>{verdict}</h3>{lines.map((l) => <p key={l} className="verdict">{glyphs(l)}</p>)}</div></li>
          }
          return <li key={i}><span className="label">{row.human ? 'You' : 'Solver'}</span>{row.human ? <YourRow row={row} /> : <h3>{row.label}{row.cost > 0 && <small> {row.cost}</small>}</h3>}</li>
        })}
        {waiting && <li data-wait><span className="label">You</span><div><h3>Your move</h3><p className="verdict">The solver's mix here shows once you act.</p></div></li>}
      </ol>
      <p className="total"><span>Points off, lower is better ↓</span> <b>{pointsOff(rows)}</b></p>
    </aside>
  )
}

/** The suit's letter, the class the theme's `.cardface` and `.ctext` colour by: clubs, diamonds, hearts. */
const suitKey = (card: CardIndex): string => 'cdh'[suitOf(card)]

/**
 * A card face: the theme's `.cardface`, the rank over its suit in the suit's
 * ink. A card not yet dealt is a dashed outline; face down is a fine hatch.
 * Each span is one image to a screen reader
 * (`role="img"`, so its label is announced; a bare span's label is not): the
 * face reads as its name, `4h`, and the glyph is hidden so the name is not
 * read twice.
 */
export function CardGlyph({ card, hidden, small }: { card?: CardIndex; hidden?: boolean; small?: boolean }) {
  const size = small ? 'pcard small' : 'pcard'
  if (hidden) return <span className={`${size} cardface back`} role="img" aria-label="a card, face down" />
  if (card === undefined) return <span className={`${size} cardface empty`} role="img" aria-label="no card yet" />
  return (
    <span className={`${size} cardface su-${suitKey(card)}`} role="img" aria-label={sym(card)}>
      <b>{'23456'[rankOf(card)]}</b>
      <i aria-hidden="true">{SUIT_GLYPH[suitOf(card)]}</i>
    </span>
  )
}

/** A card as text inside a line of type, its suit in the suit's colour. */
const CardText = ({ card }: { card: CardIndex }) => (
  <span className={`ctext su-${suitKey(card)}`}>
    {'23456'[rankOf(card)]}
    {SUIT_GLYPH[suitOf(card)]}
  </span>
)

/** In: the hand and a legal act. Out: what its block says: the word, and the chips or the card it costs. */
function blockOf(h: Hand, act: Act): { word: string; cost: string } {
  if (isThrow(act)) {
    const card = thrownCard(h, act)
    return card === null ? { word: 'stand pat', cost: '' } : { word: 'throw', cost: glyphs(sym(card)) }
  }
  const lines = linesOf(h)
  const cost = costOf(lines, act as Bet)
  return { word: betWord(act as Bet, lines[lines.length - 1]), cost: cost > 0 ? String(cost) : '' }
}

/** In: anything. Out: the page's frame around it. `PackBoundary` puts its message in the same frame, so the table never changes place. */
export function PlayWindow({ children }: { children: ReactNode }) {
  return (
    <div className="tool play">
      <h1 className="intro"><b>Play the solver at mini-drawmaha.</b> Three cards each, one draw. Half the pot goes to the best three in hand, half to the best two plus the board. After each choice the coach shows the solver's mix.</h1>
      {children}
    </div>
  )
}

/** In: a row's name, the line under it, its cards and what stands beside them. Out: one row of the table, the same height whatever it holds. */
function Seat({ name, sub, cards, did, right }: { name: string; sub?: string; cards: ReactNode; did?: string; right?: ReactNode }) {
  return (
    <div className="seat">
      <p className="label">{name}<b>{sub}</b></p>
      <span className="cards">{cards}</span>
      <span className="did">{did}</span>
      <span className="right">{right}</span>
    </div>
  )
}

/** In: the settled hands, newest first, and how many there have been. Out: the ledger as a hairline table. */
function Ledger({ settled, hands }: { settled: Hand[]; hands: number }) {
  if (settled.length === 0) return <p className="fine ledger">No hand is settled yet. Each one lands here with your choices and the solver's mix at each.</p>
  return (
    <div className="ledger">
      <table aria-label="Settled hands">
        <thead>
          <tr><th>Hand</th><th>Seat</th><th>Your cards · board</th><th>Your choices · the solver's mix</th><th className="r">Points off</th><th className="r">Result</th></tr>
        </thead>
        <tbody>
          {settled.map((h, i) => {
            const board = [board1(h.deal), ...(h.l2 !== null ? [board2(h.deal, h.throws as [Throw, Throw])] : [])]
            const mine = h.rows.filter((r): r is Mine => r.kind === 'action' && r.human)
            const result = h.result ?? 0
            return (
              <tr key={hands - i}>
                <td><b>{hands - i}</b></td>
                <td>P{h.humanSeat}</td>
                <td className="held">{holeOf(h.deal, h.humanSeat, h.throws).map((c) => <CardText key={c} card={c} />)}<i>·</i>{board.map((c) => <CardText key={c} card={c} />)}</td>
                <td>
                  {mine.map((r, k) => (
                    <span key={k}>{k > 0 && ' → '}<b>{glyphs(r.label)}</b> ({mixOf(r).map(({ word, share }) => `${word} ${share}`).join(' · ')})</span>
                  ))}
                </td>
                <td className="r">{pointsOff(h.rows)}</td>
                <td className="r"><b>{result === 0 ? '0' : signed(result, Number.isInteger(result) ? 0 : 2)}</b></td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

/** In: the sitting and the pack's grade. Out: its running numbers on one line, each seat beside what that seat is worth. */
function Sitting({ session: { chips, hands, seatChips, seatHands }, manifest }: { session: Session; manifest: Manifest | null }) {
  const grade = manifest?.grade ?? null
  return (
    <section className="sitting" aria-label="This sitting">
      <p className="statline">
        <span>Hands settled <b>{hands}</b></span>
        <span>Your chips <b>{chips >= 0 ? `+${fmt(chips)}` : `−${fmt(-chips)}`}</b></span>
        <span>Per hand <b>{hands > 0 ? signed(chips / hands, 3) : '—'}</b></span>
        {([0, 1] as const).map((seat) => (
          <span key={seat}>As P{seat} <b>{seatHands[seat] === 0 ? '—' : signed(seatChips[seat] / seatHands[seat], 3)}</b> {seatHands[seat] === 0 ? 'no hands' : `over ${seatHands[seat]}`} · {grade ? `seat worth ${signed(seatValue(grade.valueP0, seat), 3)}` : 'seat value ungraded'}</span>
        ))}
      </p>
      <p className="fine">Matching the solver in both seats averages zero{grade ? `; a perfect adversary makes at most ${grade.exploitability.toFixed(3)} a hand` : ''}. A hand swings by several chips, so short sessions are mostly noise.</p>
    </section>
  )
}

/** In: the sitting, what changes it, and the pack's state. Out: the page under the top bar. With no hand yet it is the same table, its places empty. */
export function PlayPanel({ session, setSession, pack }: { session: Session; setSession: Dispatch<SetStateAction<Session>>; pack: PackState }) {
  const { hand, hands } = session
  const { manifest } = pack
  const phase = hand ? phaseOf(hand) : null
  const over = phase === 'over'
  const you = hand?.humanSeat ?? 0
  const bot = (1 - you) as 0 | 1
  const chips = hand && replay(linesOf(hand))
  const turn = hand ? turnOf(hand) : { who: pack.error ? 'The deal pack did not load' : 'Shuffling the deal pack', say: pack.error ?? 'one moment' }
  const legal = hand && !over ? spotOf(hand).legal : []
  const words = manifest && describeStrategy(manifest)
  const deals = manifest?.deals ?? 600
  const n = handNumber(session) || 1
  const board = hand ? [board1(hand.deal), hand.l2 !== null ? board2(hand.deal, hand.throws as [Throw, Throw]) : undefined] : [undefined, undefined]

  /** In: a seat. Out: its cards in their places: empty before the deal, the solver's face down until the hand is over. */
  const cardsOf = (seat: 0 | 1) => {
    if (!hand) return [0, 1, 2].map((k) => <CardGlyph key={k} />)
    const cards = seatCards(hand.deal, seat, hand.throws)
    return seat === you || over ? cards.map((c, k) => <CardGlyph key={`${n}:${k}:${c}`} card={c} />) : cards.map((_, k) => <CardGlyph key={k} hidden />)
  }
  /** In: a seat. Out: the chips it has in this betting round, or nothing. */
  const inRound = (seat: 0 | 1) => (chips && !over && chips.inRound[seat] > 0 ? `${chips.inRound[seat]} in this round` : null)
  /** In: a seat. Out: its name in the hand, with what it did at the draw once it has. */
  const seatLine = (seat: 0 | 1) => { const d = hand ? drewOf(hand.rows, seat) : ''; return d ? `P${seat} · ${d}` : `P${seat}` }

  // The blocks change under the finger; a keyboard keeps its place among them.
  const acts = useRef<HTMLDivElement>(null)
  const pressed = useRef(false)
  useEffect(() => {
    if (pressed.current && !acts.current?.contains(document.activeElement)) acts.current?.querySelector<HTMLElement>('button')?.focus({ preventScroll: true })
    pressed.current = false
  }, [hand])
  /** In: a transition of the sitting. Out: nothing; makes it. */
  const play = (step: (s: Session) => Session) => { pressed.current = true; setSession((s) => step(s)) }

  return (
    <PlayWindow>
      <div className="play-body">
        <section aria-label="The table">
          <div className="chips">
            <span className="chip">Hand {n}</span>
            <span className="chip">You are P{you}</span>
            <span className="chip" data-now>{over ? 'Settled' : phase === 'draw' ? 'The draw' : phase === 'round2' ? 'Round 2' : 'Round 1'}</span>
            <span className="chip solver">{words ? <><span className="who">Solver</span> {words.name.replace(/^rung-\d+\s+/, '')} · {words.grade ? `${words.grade} chips/hand` : 'not yet graded'}</> : '\u00a0'}</span>
          </div>
          <h2 className="turn" aria-live="polite" role={pack.error && !hand ? 'alert' : undefined}>{turn.who} <span>· {turn.say}</span></h2>
          <Seat name="The solver" sub={seatLine(bot)} cards={cardsOf(bot)} did={hand ? didOf(hand, bot) : ''} right={inRound(bot)} />
          <Seat name="Board" cards={board.map((c, k) => <CardGlyph key={`${n}:${k}:${c}`} card={c} />)} right={<><span className="label">Pot</span><b className="pot">{chips ? chips.pot : 0}</b></>} />
          <Seat name="You" sub={seatLine(you)} cards={cardsOf(you)} did={hand ? didOf(hand, you) : ''} right={inRound(you)} />

          <div className="acts" ref={acts} role="group" aria-label="Your actions" data-n={over ? 1 : legal.length || 3}>
            {over && <button key={0} type="button" className="act next" onClick={() => play(nextHand)}><span>Deal the next hand</span></button>}
            {hand && legal.map((a, k) => {
              const { word, cost } = blockOf(hand, a)
              return <button key={k} type="button" className="act" data-a={isThrow(a) && a !== 'n' ? 'draw' : bandOf(a, word)} aria-label={`${word} ${cost}`.trim()} onClick={() => play((s) => playAct(s, a))}><span>{word}</span><b>{cost}</b></button>
            })}
          </div>
          <p className="fine cue">
            {hand && over ? `${endWords(hand)} Seats swap next hand.` : hand && hand.pendingRoll !== null ? <><b>Roll {hand.pendingRoll}.</b> The solver mixes its play, so a roll from 0 to 99 picks its action here: {rollWords(hand)}. The coach compares yours once you act.</> : '\u00a0'}
          </p>
        </section>
        <Coach rows={hand?.rows ?? []} waiting={hand !== null && !over} />
        <div className="below">
          <Sitting session={session} manifest={manifest} />
          <Ledger settled={session.settled} hands={hands} />
          {manifest && (
            <p className="fine packline">
              {manifest.deals} deals · seed {manifest.seed} · {loadedDeals(manifest, pack.loaded)} loaded · digest {manifest.strategy.sha256.slice(0, 12)}
              {pack.error && hand ? ` · a later chunk was refused (${pack.error}); play goes on with the hands already in` : ''}
            </p>
          )}
          <details className="how">
            <summary>How this page works</summary>
            <p>{packWords(manifest)}</p>
            <p>The pack is {deals} pre-dealt hands, the same {deals} for every visitor, reshuffled each sitting, not fresh draws; the seats alternate and the coach's roll is drawn live, so a deal plays differently each time it comes round. The solver never adapts to you.</p>
            <p>Points off is how far your roll lay from the part of the mix your action owns. Zero means the solver would have done the same at that roll. It measures distance from the mix, not chips lost.</p>
            <p>
              The bot never looks a strategy up in the browser. Python dealt {deals} hands as fixed deck orders and recorded the frozen strategy’s mix at every decision either player can reach in each, about 480 nodes a deal, plus the showdown of every post-draw world (uv run minidraw-deals). The page follows the path it is on and reads the vector. The pot-limit betting grammar is the one thing transcribed to TypeScript, and minidraw.test.ts pins it against the same thirteen round-1 lines the Python suite pins. Your rolls grade you against that mix; the solver’s cards and mix stay face down until the hand ends.
            </p>
          </details>
        </div>
      </div>
    </PlayWindow>
  )
}
