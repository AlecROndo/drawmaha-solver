/**
 * The training set: the shipped table's answer to the first decision, for every hand on every board card.
 * 15 board cards × 364 three-card hands = 5,460 examples, each "how often does this hand open with a bet".
 * Read through core from the strategy bytes; nothing here is typed in or made up.
 */
import { analyse, deck, handRows, loadStrategy, startHand } from '../core'
import type { Examples } from './net'

/** The examples plus what the page needs to print a hand in poker words. */
export interface TrainingSet extends Examples {
  /** for each board card id (0 to 14): the index of its first example; its 364 hands follow in a row */
  boardStart: Int32Array
  /** how many hands each board has (364) */
  perBoard: number
}

/**
 * Out: the training set.
 * Asks the tabular strategy what Player 1 does first to bet, once per board card (15 small lookups on
 * three small files). The network on the home page learns exactly these numbers and no others.
 */
export async function loadExamples(): Promise<TrainingSet> {
  const table = await loadStrategy('tabular')
  const cards = deck()
  const perBoard = 364
  const n = cards.length * perBoard
  const on = new Uint8Array(n * 4)
  const bet = new Float32Array(n)
  const boardStart = new Int32Array(cards.length)
  let k = 0
  for (const board of cards) {
    const a = await analyse(table, startHand(board.label))
    if (!a || !a.range) throw new Error(`The table has no first decision for board ${board.label}.`)
    const push = a.actions.findIndex((x) => x.tone === 'push')
    const rows = handRows(a, () => true)
    if (rows.length !== perBoard) throw new Error(`Expected ${perBoard} hands on ${board.label}, found ${rows.length}.`)
    boardStart[board.id] = k
    // Sort by card ids so example order is stable whatever order core lists hands in.
    rows.sort((x, y) => x.label < y.label ? -1 : 1)
    for (const hand of rows) {
      const ids = hand.cards.map((c) => c.id).sort((x, y) => x - y)
      on[k * 4] = ids[0]; on[k * 4 + 1] = ids[1]; on[k * 4 + 2] = ids[2]; on[k * 4 + 3] = 15 + board.id
      bet[k] = hand.mix ? hand.mix[push] : 0
      k++
    }
  }
  return { n, on, bet, boardStart, perBoard }
}

/**
 * In: the set, three held card ids and a board card id. Out: that hand's example index, or -1.
 * Lets the figure show the table's answer beside the network's for whichever hand is on screen.
 */
export function findExample(set: TrainingSet, hold: readonly number[], board: number): number {
  const [a, b, c] = [...hold].sort((x, y) => x - y)
  const from = set.boardStart[board]
  for (let k = from; k < from + set.perBoard; k++) {
    if (set.on[k * 4] === a && set.on[k * 4 + 1] === b && set.on[k * 4 + 2] === c) return k
  }
  return -1
}
