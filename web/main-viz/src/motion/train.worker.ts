/**
 * Trains the demonstration network off the page's thread and records the run.
 * In (message): { on, bet, n, seed, total }. Out (messages): 'chunk' with the recorded
 * steps' parameters and "off by"; then 'done'. The page replays the recording from the scroll position.
 */
import { PARAMS, adamStep, gradient, initParams, newOptimiser, newPass, rateAt, recordedSteps, score, seeded, type Examples } from './net'

/** hands per training step */
const BATCH = 64
/** the recorded "off by" scores every fourth hand (1,365 of 5,460), which keeps the whole run near two seconds */
const STRIDE = 4

export interface TrainRequest { on: Uint8Array; bet: Float32Array; n: number; seed: number; total: number }
export interface Chunk {
  type: 'chunk'
  /** the training step of each record */
  steps: Int32Array
  /** records × 2,522 parameters */
  params: Float32Array
  /** per record: the mean gap to the table in percentage points, over every fourth hand */
  off: Float32Array
}
export type FromWorker = Chunk | { type: 'done' }

/**
 * In: a training request. Out: nothing; posts the recording in chunks, then 'done'.
 * The first chunk (the untrained network) leaves within a few milliseconds; the rest follow 16 records at a time.
 */
function train(req: TrainRequest): void {
  const ex: Examples = { n: req.n, on: req.on, bet: req.bet }
  const random = seeded(req.seed)
  const p = initParams(random)
  const opt = newOptimiser()
  const grad = new Float32Array(PARAMS)
  const pass = newPass()
  const batch = new Int32Array(BATCH)
  const record = recordedSteps(req.total)

  let step = 0
  for (let from = 0; from < record.length; from += from === 0 ? 1 : 16) {
    const steps = record.slice(from, from + (from === 0 ? 1 : 16))
    const out: Chunk = { type: 'chunk', steps, params: new Float32Array(steps.length * PARAMS), off: new Float32Array(steps.length) }
    for (let r = 0; r < steps.length; r++) {
      while (step < steps[r]) {
        for (let i = 0; i < BATCH; i++) batch[i] = Math.floor(random() * ex.n)
        gradient(p, ex, batch, grad, pass)
        adamStep(p, grad, opt, rateAt(step, req.total))
        step++
      }
      out.params.set(p, r * PARAMS)
      out.off[r] = score(p, ex, pass, STRIDE)
    }
    postMessage(out, { transfer: [out.steps.buffer, out.params.buffer, out.off.buffer] })
  }
  postMessage({ type: 'done' } satisfies FromWorker)
}

onmessage = (e: MessageEvent<TrainRequest>) => train(e.data)
