import { type Ink, CHAR, labelPad } from './chart'
import { Draw, Ends, Line, Plot, Readout, Columns, usePick } from './Plot'
import { linScale, logScale } from './scales'
import { REACH, REACH_NAME, REACH_SHORT, binLabel, edgeWord, perVisit, type ReachProfile } from '../reach'

/**
 * Where the exploitability lives, read along one axis: how often a spot comes
 * up when the strategy plays itself, commonest band at the left, rarest at
 * the right. Two panels share that axis. Top, each strategy's share of its
 * own exploitability per band, with the band's share of the infosets as the
 * hollow bar beside it, so the eye sees at once where the total sits and how
 * many rows it sits in. Bottom, on a log axis, what a spot in the band leaks
 * each time it is reached, as a line, so "a row rots as the sampler sees it
 * less" is a curve rising to the right. The band being read is the stretch of
 * axis drawn in ink; its numbers are in the margin.
 */

type Key = keyof typeof REACH
const INK: Record<Key, Ink> = { tabular: 'subject', 'deep-exact': 'second', 'deep-pi': 'third' }

const TOP = { t: 8, b: 150 }
const BOTTOM = { t: 206, b: 340 }

const leakWord = (v: number) => (v >= 10 ? v.toFixed(0) : v >= 0.1 ? v.toFixed(1) : v.toPrecision(1))
const share = (p: ReachProfile, i: number) => (100 * p.bins[i].exploitability) / p.exploitability
const countShare = (p: ReachProfile, i: number) => (100 * p.bins[i].infosets) / p.infosets
const leak = (p: ReachProfile, i: number) => 100 * perVisit(p.bins[i])

export function ReachChart({ profiles }: { profiles: Key[] }) {
  const base = REACH[profiles[0]]
  const one = profiles.length === 1
  // the bands any shown profile populates, commonest first; every profile bins by the same decade ladder, so the band
  // index into each profile's bins is the same (reach.test.ts pins the ladder), and the shown bands are contiguous, so
  // each column's left edge is its bin's ceiling and the last column's right edge its floor
  const bands = base.bins.map((bin, i) => ({ bin, i })).filter(({ i }) => profiles.some((p) => REACH[p].bins[i].infosets > 0 && REACH[p].bins[i].frequency > 0))
  for (let k = 1; k < bands.length; k++) {
    if (bands[k].i !== bands[k - 1].i + 1) throw new Error(`reach chart: the shown bands skip bin ${bands[k - 1].i + 1}, so the edge labels would lie`)
  }
  const n = bands.length
  const pick = usePick(n)
  const picked = bands[pick.at]
  const yMax = Math.max(...bands.flatMap(({ i }) => [countShare(base, i), ...profiles.map((p) => share(REACH[p], i))])) * 1.12
  const leaks = bands.flatMap(({ i }) => profiles.map((p) => leak(REACH[p], i))).filter((v) => v > 0)
  const ends = profiles.map((p) => ({ name: one ? '' : REACH_SHORT[p], v: leak(REACH[p], bands[n - 1].i), ink: INK[p] }))

  return (
    <>
      <Plot
        measure={one ? 'share of the exploitability, %' : 'share of its own exploitability, %'}
        more="hollow: share of the infosets"
        label="Share of exploitability and of the infosets per reach band, and the leak per visit"
        h={390}
        pick={pick}
      >
        {(w) => {
          const l = 44
          const r = w - labelPad(ends.map((e) => `${e.name} ${leakWord(e.v)}`))
          const bw = (r - l) / n
          const cx = (k: number) => l + (k + 0.5) * bw
          const y = linScale(0, yMax, TOP.b, TOP.t)
          const ly = logScale(Math.min(...leaks) * 0.7, Math.max(...leaks) * 1.3, BOTTOM.b, BOTTOM.t)
          const ticks = [0.1, 1, 10, 100].filter((v) => v > Math.min(...leaks) * 0.7 && v < Math.max(...leaks) * 1.3)
          // bars stand far enough apart for their values where one strategy is shown, side by side where three are
          const bars = profiles.length + 1
          const written = one && bw > 80
          const thick = Math.min(8, bw / bars - 2)
          const pitch = written ? 36 : Math.min(thick + 3, bw / (bars + 0.7))
          const bx = (k: number, s: number) => cx(k) + (s - (bars - 1) / 2) * pitch - thick / 2
          const every = Math.ceil((9 * CHAR + 8) / bw)
          const edges = [...bands.map(({ bin }) => (bin.ceiling === null ? '' : edgeWord(bin.ceiling))), edgeWord(bands[n - 1].bin.floor)]
          const bar = (k: number, s: number, v: number, cls: string) => (
            <rect key={`${k}-${s}`} className={cls} x={bx(k, s)} y={y(v)} width={thick} height={Math.max(0, TOP.b - y(v))} />
          )
          const value = (k: number, s: number, v: number) =>
            written &&
            v >= 1 && (
              <text key={`${k}-${s}`} className={s ? 'c-tick' : 'c-value'} x={bx(k, s) + thick / 2} y={y(v) - 7} textAnchor="middle">
                {v.toFixed(1)}
              </text>
            )
          return (
            <>
              {[25, 50].map((v) => (
                <g key={v}>
                  <path className="c-grid" d={`M${l} ${y(v)}H${r}`} />
                  <text className="c-tick" x={l - 10} y={y(v) + 4} textAnchor="end">
                    {v}
                  </text>
                </g>
              ))}
              <path className="c-axis" d={`M${l} ${TOP.t}V${TOP.b}H${r}`} />
              <Draw>
                {bands.map(({ i }, k) => (
                  <g key={i}>
                    {profiles.map((p, s) => (
                      <g key={p} className={`r-${INK[p]}`}>
                        {bar(k, s, share(REACH[p], i), 'c-bar')}
                      </g>
                    ))}
                    <g className="r-control">{bar(k, profiles.length, countShare(base, i), 'c-hollow')}</g>
                  </g>
                ))}
              </Draw>
              {bands.map(({ i }, k) => (
                <g key={i}>
                  {value(k, 0, share(base, i))}
                  {value(k, 1, countShare(base, i))}
                </g>
              ))}

              <text className="c-tick" x={0} y={BOTTOM.t - 18}>
                <tspan className="c-strong">{w < 560 ? 'leak per 100 visits' : 'leak per 100 visits, chips'}</tspan> · lower is better ↓ · log
              </text>
              {ticks.map((v) => (
                <g key={v}>
                  <path className="c-grid" d={`M${l} ${ly(v)}H${r}`} />
                  <text className="c-tick" x={l - 10} y={ly(v) + 4} textAnchor="end">
                    {v}
                  </text>
                </g>
              ))}
              <path className="c-axis" d={`M${l} ${BOTTOM.t}V${BOTTOM.b}H${r}`} />
              <Draw>
                {profiles.map((p) => (
                  <Line key={p} ink={INK[p]} pts={bands.map(({ i }, k) => [cx(k), ly(leak(REACH[p], i))] as const)} at={pick.at} />
                ))}
              </Draw>
              <Ends x={cx(n - 1)} ends={ends.map((e) => ({ name: e.name, value: leakWord(e.v), y: ly(e.v), ink: e.ink }))} floor={BOTTOM.b} />

              {[TOP.b, BOTTOM.b].map((at) => (
                <path key={at} className="c-here" d={`M${l + pick.at * bw} ${at}h${bw}`} />
              ))}
              {edges.map((text, k) => (
                <g key={k}>
                  <path className="c-axis" d={`M${l + k * bw} ${BOTTOM.b}v5`} />
                  {(edges.length - 1 - k) % every === 0 && (
                    <text className="c-tick" x={l + k * bw} y={BOTTOM.b + 20} textAnchor="middle">
                      {text}
                    </text>
                  )}
                </g>
              ))}
              <text className="c-tick" x={l} y={BOTTOM.b + 42}>
                {w < 560 ? 'how often play gets there, in hands' : 'how often play reaches the spot, in hands: common at the left, rare at the right'}
              </text>
              <Columns xs={bands.map((_, k) => cx(k))} box={{ l, r, t: TOP.t, b: BOTTOM.b }} pick={pick} />
            </>
          )
        }}
      </Plot>
      <Readout
        title={`Reached ${binLabel(picked.bin)}`}
        rows={[
          { name: 'infosets', value: base.bins[picked.i].infosets.toLocaleString(), note: `${countShare(base, picked.i).toFixed(1)}% of the rows` },
          ...profiles.map((p) => ({
            name: REACH_NAME[p],
            value: `${share(REACH[p], picked.i).toFixed(1)}%`,
            note: `${leak(REACH[p], picked.i).toFixed(2)} chips per 100 visits`,
          })),
        ]}
      />
    </>
  )
}
