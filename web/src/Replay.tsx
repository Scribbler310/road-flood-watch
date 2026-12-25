import { useEffect, useState } from 'react'
import { dayClock, type Replay as Data, useJson } from './api'
import { Chart } from './Chart'
import { Outlined } from './Picture'

const ZONE = 'America/New_York' // the recorded floods are in North Carolina

export function Replay() {
  const list = useJson<{ id: string; title: string; steps: number }[]>('/api/replays')
  const [id, setId] = useState<string>()
  const name = id ?? list.data?.[0]?.id
  const { data, error } = useJson<Data>(name ? `/api/replays/${encodeURIComponent(name)}` : null)
  const [at, setAt] = useState(0)
  const [play, setPlay] = useState(false)
  useEffect(() => { // open a little before the first alert
    const first = data?.alerts[0]
    setAt(first ? Math.max(0, data!.steps.findIndex(s => s.time >= first.started) - 12) : 0)
  }, [data])
  useEffect(() => {
    if (!play || !data) return
    const t = window.setInterval(() => setAt(i => { if (i + 1 >= data.steps.length) { setPlay(false); return i } return i + 1 }), 250)
    return () => clearInterval(t)
  }, [play, data])
  useEffect(() => { for (let k = 1; k < 5; k++) { const s = data?.steps[at + k]; if (s) new Image().src = s.picture } }, [at, data])
  if (list.data?.length === 0) return <main className="replay"><p className="quiet">No recordings yet. Run scripts/build_replay.py.</p></main>
  if (error || list.error) return <main className="replay"><p className="problem">{error ?? list.error}.</p></main>
  if (!data) return <main className="replay"><p className="quiet">Loading the recording</p></main>
  const s = data.steps[Math.min(at, data.steps.length - 1)]
  const next = data.alerts.find(a => a.started > s.time)
  return (
    <main className="replay">
      <p className="banner"><b>Replay</b>, not live. Recorded {dayClock(s.time, ZONE)}, {new Date(s.time).getFullYear()}</p>
      <Outlined src={s.picture} alt={`Recorded picture, ${dayClock(s.time, ZONE)}`} road={data.road} />
      <div className="under">
        <p className={`state ${s.state === 'water' ? 'water' : s.state === 'not sure' ? 'unsure' : 'clear'}`}>{s.state === 'water' ? 'Water on the road' : s.state === 'some water' ? 'Some water, below the alert line' : s.state === 'clear' ? 'Road clear' : `Not sure: ${s.note}`}</p>
        <div className="verdict">
          <button className="go" onClick={() => setPlay(!play)}>{play ? 'Pause' : 'Play'}</button>
          <button disabled={!next} onClick={() => next && setAt(data.steps.findIndex(x => x.time >= next.started))}>Next alert</button>
          {(list.data?.length ?? 0) > 1 && <label>Recording <select value={name} onChange={e => setId(e.target.value)}>{list.data!.map(r => <option key={r.id} value={r.id}>{r.title}</option>)}</select></label>}
        </div>
        <Chart steps={data.steps} at={at} zone={ZONE} onPick={setAt} />
        <input type="range" min="0" max={data.steps.length - 1} value={at} onChange={e => setAt(+e.target.value)} aria-label="Position in the recording" />
        <p className="quiet">{data.title}. {data.credit}</p>
      </div>
    </main>
  )
}
