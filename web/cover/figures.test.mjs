/**
 * Holds the two static figures' arithmetic to what the pages say they show. Run with
 * `node --test web/cover/figures.test.mjs`; no browser is needed, only the pure functions.
 */
import test from 'node:test'
import assert from 'node:assert/strict'
import { makeGrains, planeAt, strand, vivid } from './strands.js'
import { routes } from './rules-figure.js'
import { layout, squares, travelled } from './benchmarks-figure.js'
import { EVERY, RADIUS, SPEED, actionOf, along, barPath, easeInOut, makeGrains as driftGrains, pathOf } from './drift.js'

test('a strand is measured by distance: equal steps along it are equal steps on the page', () => {
  const s = strand([0, 0], ['C', 0, 200, 300, 0, 300, 200], ['S', 100, 400, 0, 400])
  const at = new Float32Array(4), steps = []
  let px = 0, py = 0
  for (let i = 1; i <= 40; i++) { s.at((i / 40) * s.length, at); steps.push(Math.hypot(at[0] - px, at[1] - py)); px = at[0]; py = at[1] }
  const mean = steps.reduce((a, b) => a + b) / steps.length
  for (const d of steps) assert.ok(Math.abs(d - mean) / mean < 0.06, `step ${d} against mean ${mean}`)
  assert.ok(Math.abs(Math.hypot(at[2], at[3]) - 1) < 1e-4, 'the normal is a unit vector')
})

test('grains are the same on every load and stay near their strand', () => {
  const a = makeGrains(200, 3, { spread: 5 }), b = makeGrains(200, 3, { spread: 5 })
  assert.deepEqual([...a.rest], [...b.rest])
  for (let i = 0; i < a.n; i++) { assert.ok(a.rest[i] >= 0 && a.rest[i] < 1); assert.ok(Math.abs(a.off[i]) <= 15); assert.ok(a.r[i] >= 0.55 && a.r[i] <= 1.1) }
})

test('the plane leans one way: right along its first edge, up and right along its second', () => {
  const at = planeAt(10, 100, 50, 50)
  assert.deepEqual(at(0, 0), [10, 100])
  assert.ok(at(1, 0)[0] > 10 && at(1, 0)[1] > 100)
  assert.ok(at(0, 1)[0] > 10 && at(0, 1)[1] < 100)
})

test('rules: two held and three board cards go to the Omaha half, five held cards to the draw half, with equal grains', () => {
  const held = [['draw'], ['omaha', 'draw'], ['omaha', 'draw'], ['draw'], ['draw']]
  const board = [['omaha'], ['omaha'], [], [], ['omaha']]
  const { strands, board: spots } = routes(held, board, 0)
  const of = (half, from) => strands.filter((s) => s.half === half && s.from === from)
  assert.equal(of('draw', 'held').length, 5)
  assert.deepEqual(of('omaha', 'held').map((s) => s.slot), [1, 2])
  assert.deepEqual(of('omaha', 'board').map((s) => s.slot), [0, 1, 4])
  assert.equal(of('stop', 'held').length, 1)
  const grains = (half) => strands.filter((s) => s.half === half).reduce((n, s) => n + s.grains, 0)
  assert.equal(grains('omaha'), grains('draw'), 'each half of the pot carries the same grains')
  assert.equal(spots.length, 5)
  assert.equal(routes(held, board, -1).strands.length, 10, 'no stopped strand without a stop note')
})

test('rules: the geometry scales with the host', () => {
  const held = [['draw'], ['omaha', 'draw'], ['omaha', 'draw'], ['draw'], ['draw']], board = [['omaha'], ['omaha'], [], [], ['omaha']]
  const full = routes(held, board, 0, 1), half = routes(held, board, 0, 0.5)
  full.strands.forEach((s, i) => assert.ok(Math.abs(s.path.length / 2 - half.strands[i].path.length) < 0.5))
})

test('benchmarks: one grid square per power of ten', () => {
  assert.equal(squares(1), 1)
  assert.ok(Math.abs(squares(1000) - 4) < 1e-9)
  assert.ok(squares(6220050) > 7.79 && squares(6220050) < 7.8)
})

test('benchmarks: at full width the planes are at design size, clear of their words and of each other', () => {
  const counts = [1, 12, 288, 6220050], words = [125, 140, 150, 190]
  const { k, planes, height } = layout(counts, 652, words)
  assert.equal(k, 1)
  planes.forEach((p, i) => { assert.ok(p.x - 22 >= words[i], 'words fit left of the plane'); assert.ok(p.x + 1.52 * p.side <= 652) })
  for (let i = 1; i < planes.length; i++) {
    assert.ok(planes[i].y - planes[i - 1].y >= 72, 'three lines of words fit between two games')
    assert.ok(planes[i].y - 0.36 * planes[i].side > planes[i - 1].y + 0.2 * planes[i - 1].side, 'a plane starts under the one above')
  }
  assert.ok(height > 400 && height < 480, `height ${height}`)
})

test('benchmarks: a narrow host keeps the words whole and the planes inside', () => {
  const counts = [1, 12, 288, 6220050], words = [125, 140, 150, 190]
  for (const width of [350, 490]) {
    const { k, planes } = layout(counts, width, words)
    assert.ok(k < 1 && k > 0.3)
    planes.forEach((p, i) => { assert.ok(p.x - 22 * Math.max(k, 0.6) >= words[i] - 0.5); assert.ok(p.x + 1.52 * p.side <= width) })
    for (let i = 1; i < planes.length; i++) assert.ok(planes[i].y - planes[i - 1].y >= 72)
  }
})

test('benchmarks: a grain leaves, travels at an even speed, and comes to rest at its place without passing it', () => {
  const length = 300, rest = 0.7, speed = 56
  assert.equal(travelled(length, rest, 0, speed), -1)
  let before = 0
  for (let t = 1; t < 20; t += 0.05) {
    const s = travelled(length, rest, t, speed)
    if (s < 0) continue
    assert.ok(s >= before - 1e-9 && s <= rest * length + 1e-9)
    assert.ok(s - before <= speed * 0.05 + 1e-6, 'never faster than the speed')
    before = s
  }
  assert.ok(Math.abs(before - rest * length) < 0.01)
})

test('drift: the bar\'s strand leaves the wordmark, comes down level into the nav\'s line and runs along it', () => {
  const p = barPath(140, 31, 40.5, 920, 1392), at = [0, 0]
  p.at(0, at); assert.deepEqual([Math.round(at[0]), Math.round(at[1])], [140, 31])
  p.at(p.length, at); assert.deepEqual([Math.round(at[0]), at[1]], [1392, 40.5])
  // on the line from the first item on: a page change only changes how far along this one path the strand reaches
  for (const x of [930, 1100, 1300]) { p.at(p.length - (1392 - x), at); assert.ok(Math.abs(at[0] - x) < 0.5 && Math.abs(at[1] - 40.5) < 0.01) }
  // a soft curve, never a step: no stretch of it is steeper than one in three
  let px = 140, py = 31
  for (let i = 1; i <= 200; i++) { p.at((i / 200) * p.length, at); assert.ok(Math.abs(at[1] - py) <= (at[0] - px) / 3 + 1e-3); px = at[0]; py = at[1] }
})

test('drift: a grain covers the same px every second, and two pages given the same seconds agree', () => {
  const p = pathOf([[0, 0], [300, 40], [300, 400], [900, 400]]), g = driftGrains(Math.round(p.length / EVERY), 0), a = [0, 0], b = [0, 0]
  for (let i = 0; i < g.n; i += 7) {
    const d0 = along(g.rest[i], 10, p.length), d1 = along(g.rest[i], 11, p.length)
    assert.ok(Math.abs(((d1 - d0 + p.length) % p.length) - SPEED) < 1e-6)
    p.at(d0, a); p.at(along(g.rest[i], 10, p.length), b); assert.deepEqual(a, b)
    assert.ok(g.r[i] >= RADIUS[0] && g.r[i] <= RADIUS[1], 'the size of every other figure\'s grains')
  }
  // by distance, not by the path's own corners: equal steps along it are equal steps on the page
  let last = null
  for (let i = 0; i <= 50; i++) { p.at(80 + i * 4, a); if (last) assert.ok(Math.abs(Math.hypot(a[0] - last[0], a[1] - last[1]) - 4) < 0.5); last = [...a] }
})

test('drift: the grains that fall to an action are shared out as the mix the page prints', () => {
  const g = driftGrains(400, 1), count = [0, 0, 0]
  for (let i = 0; i < g.n; i++) count[actionOf([0.145, 0.287, 0.568], g.q[i])]++
  for (const [k, share] of [0.145, 0.287, 0.568].entries()) assert.ok(Math.abs(count[k] / g.n - share) < 0.01, `action ${k}: ${count[k]} of ${g.n}`)
  // a new mix moves only the grains at a share's edge: a grain keeps its place in the order
  for (let i = 0; i < g.n; i++) assert.ok(actionOf([0.27, 0.73], g.q[i]) <= actionOf([0.2, 0.8], g.q[i]))
  assert.equal(actionOf([1, 0], 0.999), 0)
})

test('drift: the strand\'s glide is the theme\'s ease-in-out, level at both ends', () => {
  assert.ok(easeInOut(0) < 1e-4 && easeInOut(1) > 1 - 1e-4)
  assert.ok(easeInOut(0.1) < 0.02 && easeInOut(0.9) > 0.98, 'it starts and ends slowly')
  for (let i = 1; i <= 20; i++) assert.ok(easeInOut(i / 20) >= easeInOut((i - 1) / 20), 'it never goes back')
})

test('grains: sizes stay fine, and a grain wears its action\'s hue with a little more chroma', () => {
  const g = makeGrains(300, 2)
  for (let i = 0; i < g.n; i++) assert.ok(g.r[i] >= RADIUS[0] && g.r[i] <= RADIUS[1])
  assert.deepEqual(RADIUS, [0.55, 1.1])
  // the site's bet red, check green and accent blue come out as the homepage figure's grain colours
  assert.deepEqual(vivid([203, 69, 39]), [218, 64, 29])
  assert.deepEqual(vivid([15, 127, 114]), [3, 132, 117])
  assert.deepEqual(vivid([36, 86, 214]), [29, 86, 233])
  assert.deepEqual(vivid([128, 128, 128]), [128, 128, 128])
  assert.deepEqual(vivid([255, 0, 0]), [255, 0, 0])
})
