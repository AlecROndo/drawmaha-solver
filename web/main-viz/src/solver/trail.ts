/** Keeps the page's address and the browser's Back button in step with the hand. */
import { lineOf, parseHand, readUrl, writeUrl, type Session } from '../core'

/** In: the session. Out: a short name for where the hand stands, ignoring selection and strategy: two states with the same name are one stop on the Back button's way. */
const placeOf = (session: Session): string => {
  const { board1, moves, cursor } = session.get().hand
  return `${board1.label}:${moves.slice(0, cursor).join('')}`
}

/**
 * In: the session. Out: `sync`, to call after every change. A move adds a history entry; opening a
 * bucket, pinning a hand or switching strategy rewrites the present one. The page's own Back goes
 * back through the browser's history when that is where the last spot is, so both buttons agree.
 */
export function createTrail(session: Session): { sync(): void } {
  let place = placeOf(session)
  let going = false
  /** Out: the page's state as an address fragment. */
  const url = (): string => `#${session.toUrl()}`
  history.replaceState({ ...history.state, place }, '', url())

  /** Out: nothing. Compares where the hand stands with where the address says it is, and rewrites, adds or steps back one history entry to match. */
  const sync = (): void => {
    if (going) return
    const now = placeOf(session)
    if (now === place) return history.replaceState({ ...history.state, place }, '', url())
    if (history.state?.prev === now) {
      going = true
      place = now
      return history.back()
    }
    history.pushState({ place: now, prev: place }, '', url())
    place = now
  }
  addEventListener('popstate', (e) => {
    if (going) { // our own step back has landed: bring that entry's address up to date
      going = false
      place = e.state?.place ?? ''
      return sync()
    }
    const { state } = readUrl(location.hash)
    if (e.state?.place) {
      // a stop on this visit's way: only the hand moves; what is pinned, open and chosen stays, as with the page's own Back
      const s = session.get()
      const cards = lineOf(state.hand)
      const pinned = parseHand(s.findText)
      const clash = pinned.ok && pinned.cards.some((c) => c.id === cards.board1 || c.id === cards.board2)
      const sameBoard = (cards.board2 === null) === (s.spot.board.length === 1)
      session.open(writeUrl({ hand: state.hand, strategyId: s.strategyId, bucket: sameBoard || s.bucket?.col === undefined ? s.bucket : null, find: clash ? '' : s.findText }))
    } else session.open(location.hash)
    place = placeOf(session)
    history.replaceState({ ...e.state, place }, '', url())
  })
  return { sync }
}
