/**
 * One recorded training run, as the page sees it: start the worker, keep what it sends, and give back
 * the network at any moment of training (between two recorded steps the parameters are blended).
 * The figure reads from this; it never trains anything itself.
 */
import { PARAMS } from './net'
import type { TrainingSet } from './examples'
import type { FromWorker, TrainRequest } from './train.worker'

/** The network at one moment: what the figure draws. */
export interface Moment {
  /** training step (fractional when blended between two records) */
  step: number
  /** 2,522 parameters */
  params: Float32Array
  /** the mean gap to the table in percentage points */
  off: number
}

export interface Run {
  /** records received so far, and whether the recording is complete */
  readonly count: number
  readonly done: boolean
  /** the run's length in steps */
  readonly total: number
  /** In: a record position (0 to count − 1, fractional). Out: `into`, filled with that moment. */
  at(position: number, into: Moment): Moment
  /** In: a record index. Out: the mean gap to the table at that record, without copying its parameters. */
  offAt(index: number): number
  /** Ends the worker. What was recorded can still be read. */
  stop(): void
}

/** Out: an empty Moment to fill, so reading the run allocates nothing per frame. */
export function newMoment(): Moment {
  return { step: 0, params: new Float32Array(PARAMS), off: 0 }
}

/**
 * In: the training set, a seed, the run length, and a callback. Out: the Run.
 * `onRecord` fires as records arrive (the first, the untrained network, within a few milliseconds).
 * `onError` fires once, with the reason in words, if the worker's script fails to load, throws while training
 * or sends something unreadable; the worker is ended first, so nothing arrives after it.
 * Each call starts its own worker, and throws where the browser has none to give.
 */
export function startRun(set: TrainingSet, options: { seed: number; total: number; onRecord?: (count: number, done: boolean) => void; onError?: (message: string) => void }): Run {
  const worker = new Worker(new URL('./train.worker.ts', import.meta.url), { type: 'module' })
  const steps: number[] = []
  const params: Float32Array[] = []
  const off: number[] = []
  let done = false

  worker.onmessage = (e: MessageEvent<FromWorker>) => {
    const m = e.data
    if (m.type === 'chunk') {
      for (let r = 0; r < m.steps.length; r++) {
        steps.push(m.steps[r])
        params.push(m.params.subarray(r * PARAMS, (r + 1) * PARAMS))
        off.push(m.off[r])
      }
    } else done = true
    options.onRecord?.(steps.length, done)
  }
  const crashed = (why: string): void => { worker.terminate(); options.onError?.(why) }
  worker.onerror = (e) => { e.preventDefault(); crashed(e.message || 'the training worker stopped') }
  worker.onmessageerror = () => crashed('the training worker sent something unreadable')
  // Copies are sent so the page keeps its own arrays for the table's answers.
  const request: TrainRequest = { on: set.on.slice(), bet: set.bet.slice(), n: set.n, seed: options.seed, total: options.total }
  worker.postMessage(request, [request.on.buffer, request.bet.buffer])

  return {
    get count() { return steps.length },
    get done() { return done },
    total: options.total,
    at(position, into) {
      const last = steps.length - 1
      if (last < 0) return into
      const x = Math.max(0, Math.min(last, position))
      const i = Math.floor(x), j = Math.min(last, i + 1), f = x - i
      const a = params[i], b = params[j]
      for (let k = 0; k < PARAMS; k++) into.params[k] = a[k] + (b[k] - a[k]) * f
      into.step = steps[i] + (steps[j] - steps[i]) * f
      into.off = off[i] + (off[j] - off[i]) * f
      return into
    },
    stop: () => worker.terminate(),
    offAt: (index) => off[Math.max(0, Math.min(off.length - 1, index))] ?? 0,
  }
}
