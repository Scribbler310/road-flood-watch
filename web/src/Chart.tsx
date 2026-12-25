import { useState } from 'react'
import { clock, dayClock, type Reading } from './api'

/** Score over time against the camera's own alarm line. Bands show when the alert was on; gaps when it could not see. */
export function Chart({ steps, at, zone, onPick }: { steps: (Reading & { published?: string })[]; at?: number; zone?: string; onPick?: (i: number) => void }) {
  const [over, setOver] = useState<number>()
  if (steps.length < 2) return <p className="quiet">The chart starts once a few pictures have been checked.</p>
  const t0 = +new Date(steps[0].time), span = +new Date(steps[steps.length - 1].time) - t0 || 1
  const x = (s: Reading) => (100 * (+new Date(s.time) - t0)) / span
  const top = Math.max(0.2, ...steps.map(s => Math.max(s.score ?? 0, s.cut))) * 1.05
  const y = (v: number) => 100 - (100 * v) / top
  const line = (v: (s: Reading) => number | null) => {
    let d = '', on = false, last = 0
    for (const s of steps) {
      const val = v(s), t = +new Date(s.time)
      if (val === null || t - last > 45 * 60e3) on = false
      if (val !== null) { d += `${on ? 'L' : 'M'}${x(s).toFixed(2)} ${y(val).toFixed(2)}`; on = true }
      last = t
    }
    return d
  }
  const bands = (test: (s: Reading & { published?: string }) => boolean) => {
    const out: [number, number][] = []
    steps.forEach((s, i) => {
      if (!test(s)) return
      const end = x(steps[Math.min(i + 1, steps.length - 1)])
      const prev = out[out.length - 1]
      if (prev && Math.abs(prev[1] - x(s)) < 1e-6) prev[1] = end
      else out.push([x(s), end])
    })
    return out
  }
  const nearest = (e: React.PointerEvent<HTMLElement> | React.MouseEvent<HTMLElement>) => {
    const b = e.currentTarget.getBoundingClientRect(), p = (100 * (e.clientX - b.x)) / b.width
    let best = 0
    steps.forEach((s, i) => { if (Math.abs(x(s) - p) < Math.abs(x(steps[best]) - p)) best = i })
    return best
  }
  const shown = steps[over ?? at ?? steps.length - 1], pos = over ?? at
  const zoneOf = (iso: string) => (span > 24 * 3600e3 ? dayClock : clock)(iso, zone)
  const known = steps.some(s => s.published)
  return (
    <figure>
      <div className="plot" onPointerMove={e => setOver(nearest(e))} onPointerLeave={() => setOver(undefined)} onClick={e => onPick?.(nearest(e))}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="Water score over time against the alarm line">
          {bands(s => s.state === 'water').map(([a, b]) => <rect key={a} className="on" x={a} width={Math.max(0.2, b - a)} y="0" height="100" />)}
          {known && bands(s => s.published === 'flooded').map(([a, b]) => <rect key={a} className="truth" x={a} width={Math.max(0.2, b - a)} y="95" height="5" />)}
          <path className="cut" d={line(s => s.cut)} /><path className="score" d={line(s => s.score)} />
          {pos !== undefined && steps[pos] && <line x1={x(steps[pos])} x2={x(steps[pos])} y1="0" y2="100" />}
        </svg>
      </div>
      <div className="axis"><span>{zoneOf(steps[0].time)}</span><span>{zoneOf(steps[steps.length - 1].time)}</span></div>
      <figcaption>
        {zoneOf(shown.time)}: {shown.score === null ? shown.note || 'not sure' : `water score ${shown.score.toFixed(2)}, alarm line ${shown.cut.toFixed(2)}`}
        <ul className="key"><li><i className="score" />Water score</li><li><i className="cut" />Alarm line</li><li><i className="on" />Alert on</li>{known && <li><i className="truth" />Labelled flooded in the dataset</li>}</ul>
      </figcaption>
    </figure>
  )
}
