import { createRequire } from 'node:module'
import { describe, expect, it } from 'vitest'
import { areas, axisLabel, experiments, experimentsIn } from './research'
import { REPO } from './disk'

const original = createRequire(import.meta.url)(`${REPO}web/research-studies/content-map.js`)

describe('the research content', () => {
  it('is the original file, every field of it', () => {
    expect({ angles: areas, tests: experiments }).toEqual({ angles: original.angles, tests: original.tests })
  })
  it('has all 5 areas and all 14 experiments, each reachable from its area', () => {
    expect(areas.map((a) => a.id)).toEqual(['deepcfr', 'capacity', 'regret', 'sampling', 'variance'])
    expect(experiments.map((e) => e.id)).toEqual(['convergence', 'averages', 'size-sweep', 'distill', 'rules-tabular', 'rules-deep', 'pot-targets', 'rtcfr', 'targeted', 'pcs', 'baselines', 'vr-mccfr', 'vr-targets', 'vr-deep'])
    expect(areas.flatMap((a) => experimentsIn(a.id))).toHaveLength(14)
    for (const e of experiments) {
      expect(e.method && e.what && e.result && e.date && e.headline).toBeTruthy()
      expect(e.figures.length).toBeGreaterThan(0)
      expect(e.cites.length).toBeGreaterThan(0)
    }
  })
  it('says which way is better on every axis that has a better way, exactly once', () => {
    for (const e of experiments) for (const f of e.figures) {
      const label = axisLabel(f.y)
      if (f.y.better) expect(label.match(/is better/g), label).toHaveLength(1)
      else expect(label).toBe(f.y.label)
    }
  })
})
