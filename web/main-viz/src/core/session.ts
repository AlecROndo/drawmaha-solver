/**
 * The solver page's brain without a face: holds where the user is, loads what that needs, and
 * tells the page when something changed. Each page draws `get()` its own way and calls the verbs
 * from its buttons. It never shows an answer for a spot the user has already left.
 */
import { analyse, type Analysis } from './analyse'
import { back, goTo, play, setBoard1, setBoard2, spotOf, startHand, timeline, type Hand, type Spot, type Step } from './hand'
import { lookup, parseHand, type Lookup } from './lookup'
import { loadStrategy, type LoadOptions, type Strategy } from './strategy'
import type { StrategyId } from '../../../solver-viz/src/mini/strategies'
import { readUrl, writeUrl, type Bucket } from './url'

export interface SessionState {
  strategyId: StrategyId
  /** null until the chosen strategy has loaded */
  strategy: Strategy | null
  hand: Hand
  /** always current, even while data loads */
  spot: Spot
  timeline: Step[]
  /** the answer for exactly this spot, or null while it is worked out or when nobody decides here */
  analysis: Analysis | null
  /** the last answer shown; draw it dimmed while `busy`, or when the hand is over */
  previous: Analysis | null
  busy: boolean
  /** why the last load failed; `retry()` tries again */
  error: string | null
  bucket: Bucket | null
  findText: string
  /** the looked-up hand at this spot; null when nothing is typed or there is no answer yet */
  found: Lookup | null
  /** something the page did on its own that the user should be told, once */
  notice: string | null
}

export interface SessionOptions extends LoadOptions {
  /** text from the URL hash; '' starts at the first screen */
  from?: string
}

export interface Session {
  get(): SessionState
  /** calls `fn` after every change; returns the function that stops it */
  subscribe(fn: (s: SessionState) => void): () => void
  /** takes an option's key, or deals a card such as "2c" when the second one is due */
  play(key: string): void
  back(): void
  /** jumps to a timeline step's `before` or `after` */
  goTo(cursor: number): void
  /** back to the first decision on the same board card, forgetting the moves */
  startOver(): void
  setBoard1(card: string | number): void
  setBoard2(card: string | number): void
  setStrategy(id: StrategyId): void
  selectBucket(bucket: Bucket | null): void
  /** looks a hand up here and at every later spot; '' clears it */
  find(text: string): void
  retry(): void
  /** replaces everything with what a URL says, for the browser's Back button */
  open(from: string): void
  toUrl(): string
  /** settles when nothing is loading */
  settled(): Promise<void>
}

/**
 * In: where to start and where the data is. Out: a running session that has begun loading.
 * One per solver page; strategies already loaded stay in memory, so switching back is instant.
 */
export function createSession(options: SessionOptions = {}): Session {
  const { from = '', ...load } = options
  const listeners = new Set<(s: SessionState) => void>()
  const loaded = new Map<StrategyId, Promise<Strategy>>()
  let turn = 0
  let work: Promise<void> = Promise.resolve()

  const first = readUrl(from).state
  let state: SessionState = {
    strategyId: first.strategyId, strategy: null, hand: first.hand, spot: spotOf(first.hand), timeline: timeline(first.hand),
    analysis: null, previous: null, busy: false, error: null,
    bucket: first.bucket, findText: first.find, found: null, notice: null,
  }
  const set = (change: Partial<SessionState>): void => {
    state = { ...state, ...change }
    for (const fn of [...listeners]) fn(state)
  }
  const strategyFor = (id: StrategyId): Promise<Strategy> => {
    let s = loaded.get(id)
    if (!s) {
      s = loadStrategy(id, load)
      s.catch(() => loaded.delete(id))
      loaded.set(id, s)
    }
    return s
  }
  const foundIn = (analysis: Analysis | null, text: string): Lookup | null => (analysis && text !== '' ? lookup(analysis, text) : null)

  /** Works out the answer for the present state; an answer that arrives after the user has moved on is dropped. */
  const refresh = (change: Partial<SessionState>): void => {
    const mine = ++turn
    set({ previous: state.analysis ?? state.previous, analysis: null, found: null, busy: true, error: null, ...change })
    work = (async () => {
      try {
        const strategy = await strategyFor(state.strategyId)
        const analysis = mine === turn ? await analyse(strategy, state.hand) : null
        if (mine === turn) set({ strategy, analysis, found: foundIn(analysis, state.findText), busy: false })
      } catch (e) {
        if (mine === turn) set({ busy: false, error: e instanceof Error ? e.message : String(e) })
      }
    })()
  }

  /** Moves to another point of the hand, letting go of a selection or pinned hand that no longer makes sense there. */
  const move = (hand: Hand): void => {
    const spot = spotOf(hand)
    const change: Partial<SessionState> = { hand, spot, timeline: timeline(hand), notice: null }
    if (spot.board.length !== state.spot.board.length && state.bucket?.col !== undefined) change.bucket = null
    const pinned = parseHand(state.findText)
    const hit = pinned.ok ? pinned.cards.find((c) => spot.board.some((b) => b.id === c.id)) : undefined
    if (pinned.ok && hit) {
      change.findText = ''
      change.notice = `${hit.glyph} is on the board now, so ${pinned.cards.map((c) => c.glyph).join(' ')} was cleared.`
    }
    refresh(change)
  }

  refresh({})
  return {
    get: () => state,
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn) },
    play: (key) => move(play(state.hand, key)),
    back: () => move(back(state.hand)),
    goTo: (cursor) => move(goTo(state.hand, cursor)),
    startOver: () => move(startHand(state.hand.board1.id)),
    setBoard1: (c) => move(setBoard1(state.hand, c)),
    setBoard2: (c) => move(setBoard2(state.hand, c)),
    setStrategy: (strategyId) => refresh({ strategyId, strategy: null }),
    selectBucket: (bucket) => set({ bucket }),
    find: (findText) => set({ findText, found: foundIn(state.analysis, findText), notice: null }),
    retry: () => refresh({}),
    open(text) {
      const { state: s } = readUrl(text)
      const strategy = s.strategyId === state.strategyId ? state.strategy : null
      refresh({ strategyId: s.strategyId, strategy, hand: s.hand, spot: spotOf(s.hand), timeline: timeline(s.hand), bucket: s.bucket, findText: s.find, notice: null })
    },
    toUrl: () => writeUrl({ strategyId: state.strategyId, hand: state.hand, bucket: state.bucket, find: state.findText }),
    async settled() {
      let seen: Promise<void>
      do { seen = work; await seen } while (seen !== work)
    },
  }
}
