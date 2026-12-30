/**
 * The demonstration network's arithmetic: 30 inputs, two hidden layers of 36, two outputs (bet, check).
 * No page, no canvas, no worker in here, so the worker that trains it and the page that draws it share
 * one definition and cannot disagree. It is NOT the lab's network (136 inputs, 4 layers of 256, 7 outputs).
 * 36 a layer was chosen by trying sizes: 16 never says "bet" above 71%, 36 learns most hands.
 */

/** inputs: 15 "you hold this card" + 15 "this card is on the board" */
export const IN = 30
/** units in each of the two hidden layers; drawn as a 6 × 6 lattice on each plane */
export const H = 36
/** where each layer's weights and biases start inside one flat Float32Array of every parameter */
export const OFFSET = { w1: 0, b1: H * IN, w2: H * IN + H, b2: H * IN + H + H * H, w3: H * IN + 2 * H + H * H, b3: H * IN + 4 * H + H * H } as const
/** every parameter: 1,080 + 36 + 1,296 + 36 + 72 + 2 = 2,522 */
export const PARAMS = OFFSET.b3 + 2

/** One training example. In: three held card ids (0 to 14), the board card id + 15. Out of the table: how often this hand bets. */
export interface Examples {
  /** how many hands on how many boards (5,460 for the first decision) */
  n: number
  /** n × 4 input indices that are switched on: three held cards, then 15 + the board card */
  on: Uint8Array
  /** n: the table's bet frequency for that hand on that board, 0 to 1 */
  bet: Float32Array
}

/**
 * In: a seed. Out: a function giving the next number in [0, 1).
 * A small fixed generator (mulberry32) so a given seed always starts the same network, and every
 * visitor sees the same run.
 */
export function seeded(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/**
 * In: a random source. Out: 2,522 fresh parameters, weights uniform in ±sqrt(6 / fan-in) (last layer a tenth of that), biases 0.
 * This is the untrained network the page opens on: it knows nothing, so every hand bets about half
 * the time until training moves the weights.
 */
export function initParams(random: () => number): Float32Array {
  const p = new Float32Array(PARAMS)
  const fill = (from: number, count: number, fanIn: number, scale = 1) => {
    const bound = Math.sqrt(6 / fanIn) * scale
    for (let i = 0; i < count; i++) p[from + i] = (random() * 2 - 1) * bound
  }
  // The first layer only ever sees 4 switched-on inputs, so its fan-in is 4, not 30.
  fill(OFFSET.w1, H * IN, 4)
  fill(OFFSET.w2, H * H, H)
  // Start the outputs small so the untrained network answers "about half" for every hand.
  fill(OFFSET.w3, 2 * H, H, 0.1)
  return p
}

/** What one hand does to the network: every unit's output, kept so the page can draw them and backprop can reuse them. */
export interface Pass {
  /** 36 first-layer outputs (after ReLU) */
  h1: Float32Array
  /** 36 second-layer outputs (after ReLU) */
  h2: Float32Array
  /** the network's bet frequency for this hand, 0 to 1 (check is 1 minus it) */
  bet: number
}

/** Out: an empty Pass to reuse across calls, so a frame allocates nothing. */
export function newPass(): Pass {
  return { h1: new Float32Array(H), h2: new Float32Array(H), bet: 0.5 }
}

/**
 * In: parameters, the 4 switched-on inputs at on[at .. at+3], a Pass to fill. Out: the network's bet frequency.
 * The forward pass: cards in, bet or check out. Only four inputs are ever 1, so the first layer is
 * four column sums. Relied on by training, by the figure and by the "off by" number.
 */
export function forward(p: Float32Array, on: ArrayLike<number>, at: number, out: Pass): number {
  const { h1, h2 } = out
  const a = on[at], b = on[at + 1], c = on[at + 2], d = on[at + 3]
  for (let j = 0; j < H; j++) {
    const row = OFFSET.w1 + j * IN
    const z = p[row + a] + p[row + b] + p[row + c] + p[row + d] + p[OFFSET.b1 + j]
    h1[j] = z > 0 ? z : 0
  }
  for (let j = 0; j < H; j++) {
    const row = OFFSET.w2 + j * H
    let z = p[OFFSET.b2 + j]
    for (let i = 0; i < H; i++) z += p[row + i] * h1[i]
    h2[j] = z > 0 ? z : 0
  }
  let zBet = p[OFFSET.b3], zCheck = p[OFFSET.b3 + 1]
  for (let i = 0; i < H; i++) {
    zBet += p[OFFSET.w3 + i] * h2[i]
    zCheck += p[OFFSET.w3 + H + i] * h2[i]
  }
  out.bet = 1 / (1 + Math.exp(zCheck - zBet)) // softmax over two outputs
  return out.bet
}

/**
 * In: parameters, examples, which examples form the batch, a gradient array to fill (2,522). Out: nothing;
 * `grad` holds the batch's mean d(loss)/d(parameter).
 * Backpropagation by hand. The loss is cross-entropy against the table's mix, so the error at the
 * outputs is simply (network's bet − table's bet); it then runs back along every weight. The blue dots
 * on the page follow the same arithmetic for the one hand on screen.
 */
export function gradient(p: Float32Array, ex: Examples, batch: Int32Array, grad: Float32Array, scratch: Pass): void {
  grad.fill(0)
  const d2 = new Float32Array(H), d1 = new Float32Array(H)
  const { h1, h2 } = scratch
  for (let k = 0; k < batch.length; k++) {
    const at = batch[k] * 4
    const bet = forward(p, ex.on, at, scratch)
    const eBet = bet - ex.bet[batch[k]] // d loss / d (bet logit); the check logit gets the opposite
    for (let i = 0; i < H; i++) {
      grad[OFFSET.w3 + i] += eBet * h2[i]
      grad[OFFSET.w3 + H + i] -= eBet * h2[i]
      d2[i] = h2[i] > 0 ? eBet * (p[OFFSET.w3 + i] - p[OFFSET.w3 + H + i]) : 0
    }
    grad[OFFSET.b3] += eBet
    grad[OFFSET.b3 + 1] -= eBet
    d1.fill(0)
    for (let j = 0; j < H; j++) {
      const e = d2[j]
      if (e === 0) continue
      const row = OFFSET.w2 + j * H
      grad[OFFSET.b2 + j] += e
      for (let i = 0; i < H; i++) {
        grad[row + i] += e * h1[i]
        d1[i] += e * p[row + i]
      }
    }
    for (let j = 0; j < H; j++) {
      if (h1[j] <= 0 || d1[j] === 0) continue
      const row = OFFSET.w1 + j * IN
      grad[OFFSET.b1 + j] += d1[j]
      grad[row + ex.on[at]] += d1[j]
      grad[row + ex.on[at + 1]] += d1[j]
      grad[row + ex.on[at + 2]] += d1[j]
      grad[row + ex.on[at + 3]] += d1[j]
    }
  }
  const scale = 1 / batch.length
  for (let i = 0; i < PARAMS; i++) grad[i] *= scale
}

/** Adam's running averages for one network; made once per training run. */
export interface Optimiser { m: Float32Array; v: Float32Array; t: number }

/** Out: a fresh Adam state (both averages zero, no steps taken). */
export function newOptimiser(): Optimiser {
  return { m: new Float32Array(PARAMS), v: new Float32Array(PARAMS), t: 0 }
}

/**
 * In: parameters (changed in place), this step's gradient, the optimiser state, a learning rate.
 * One Adam step, the same rule the lab's runs use (theirs at 1e-3 and 5e-4). It is what actually
 * moves each weight between two moments of the figure.
 */
export function adamStep(p: Float32Array, grad: Float32Array, o: Optimiser, rate: number): void {
  o.t++
  const b1 = 0.9, b2 = 0.999
  const fix = Math.sqrt(1 - Math.pow(b2, o.t)) / (1 - Math.pow(b1, o.t))
  for (let i = 0; i < PARAMS; i++) {
    o.m[i] = b1 * o.m[i] + (1 - b1) * grad[i]
    o.v[i] = b2 * o.v[i] + (1 - b2) * grad[i] * grad[i]
    p[i] -= rate * fix * o.m[i] / (Math.sqrt(o.v[i]) + 1e-8)
  }
}

/**
 * In: parameters, every example, and a stride (1 scores every hand, 4 every fourth). Out: the mean gap in
 * percentage points between the network's bet frequency and the table's: 0 means the network gives the
 * table's answer for every hand scored. It is the plain-words number printed on the page.
 */
export function score(p: Float32Array, ex: Examples, scratch: Pass, stride = 1): number {
  let off = 0, count = 0
  for (let k = 0; k < ex.n; k += stride) { off += Math.abs(forward(p, ex.on, k * 4, scratch) - ex.bet[k]); count++ }
  return (100 * off) / count
}

/**
 * In: how many steps the run takes. Out: the steps at which the run is recorded, rising.
 * Every step early on, where the network changes fastest, then 3% apart. Scrolling the page looks up
 * one of these, so any moment of training can be shown exactly without retraining.
 */
export function recordedSteps(total: number): Int32Array {
  const steps: number[] = []
  for (let s = 0; s <= Math.min(60, total); s++) steps.push(s)
  let s = 60
  while (s < total) {
    s = Math.min(total, Math.max(s + 1, Math.round(s * 1.03)))
    steps.push(s)
  }
  return Int32Array.from(steps)
}

/**
 * In: the step and the run's length. Out: Adam's learning rate at that step.
 * A cosine from 0.008 down to 0.0003: big moves while the network knows nothing, small ones at the end.
 */
export function rateAt(step: number, total: number): number {
  const t = Math.min(1, step / total)
  return 0.0003 + (0.008 - 0.0003) * 0.5 * (1 + Math.cos(Math.PI * t))
}
