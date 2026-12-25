import { type Alert, type Camera, clock, dayClock, length, type Reading, type Summary, useJson } from './api'
import { Chart } from './Chart'
import { Live } from './Picture'

export const silent = (c: Camera) => Date.now() - +new Date(c.updated) > 12 * 60e3
export const kind = (c: Camera) =>
  silent(c) || ['stopped', 'no picture', 'starting'].includes(c.state) ? 'off' : c.state === 'water' ? 'water' : c.state === 'some water' ? 'some' : c.state === 'clear' ? 'clear' : 'unsure'
const WORDS = { water: 'Water on the road', some: 'Some water, below the alert line', clear: 'Road clear', unsure: 'Not sure', off: 'Not watching' }
const status = (c: Camera) => {
  const k = kind(c)
  return WORDS[k] + (k === 'unsure' && c.note ? `: ${c.note}` : k === 'off' && c.state === 'no picture' && !silent(c) ? ': no new picture' : '')
}
const rain = (mm: number | null) => (mm === null ? 'no gauge data' : mm < 0.1 ? 'none' : `${mm.toFixed(1)} mm`)

function Verdict({ a, done }: { a: Alert; done: () => void }) {
  const say = async (verdict: Alert['verdict']) => {
    const r = await fetch(`/api/alerts/${a.id}/verdict`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ verdict }) }).catch(() => undefined)
    if (!r?.ok) alert('Not saved. The server cannot be reached.')
    done()
  }
  if (a.verdict) return <p className="said">Marked as {a.verdict}. <button className="plain" onClick={() => say(null)}>Undo</button></p>
  return <div className="verdict"><button onClick={() => say('water')}>There is water</button><button onClick={() => say('false alarm')}>False alarm</button></div>
}

function AlertRow({ a, choose, done }: { a: Alert; choose: (id: string) => void; done: () => void }) {
  return (
    <li className={a.ended ? '' : 'open'}>
      <button className="plain name" onClick={() => choose(a.camera_id)}>{a.name}</button>
      <p>{a.ended ? `${dayClock(a.started)}, lasted ${length(a.started, a.ended)}` : `Since ${dayClock(a.started)}, ${length(a.started, null)} so far`}</p>
      <p>Rain in the 6 hours before: {rain(a.rain_mm)}{a.crossing ? `. City lists the crossing as ${a.crossing}` : ''}</p>
      <Verdict a={a} done={done} />
    </li>
  )
}

export function Watch({ cameras, error, alerts, reload, chosen, choose }: {
  cameras?: Camera[]; error?: string; alerts: Alert[]; reload: () => void; chosen?: string; choose: (id?: string) => void
}) {
  const c = cameras?.find(x => x.id === chosen)
  const readings = useJson<Reading[]>(c ? `/api/cameras/${encodeURIComponent(c.id)}/readings?hours=12` : null, 60000)
  const total = useJson<Summary>('/api/summary', 60000).data
  if (c) {
    const mine = alerts.filter(a => a.camera_id === c.id)
    return (
      <section>
        <button className="plain" onClick={() => choose()}>All cameras</button>
        <h2>{c.name}</h2>
        <p className={`state ${kind(c)}`}>{status(c)}</p>
        <Live id={c.id} name={c.name} road={c.road} seen={c.seen} />
        <p className="quiet">{c.seen ? `Picture from ${clock(c.seen)}, Austin time.` : 'No picture yet.'} Picture: City of Austin, shown live and not stored.</p>
        <h3>Last 12 hours</h3>
        {readings.data ? <Chart steps={readings.data} /> : <p className="quiet">{readings.error ?? 'Loading'}</p>}
        <dl>
          <div><dt>Rain, last 6 h</dt><dd>{rain(c.rain_mm)}</dd></div>
          <div><dt>City lists it as</dt><dd>{c.crossing ?? 'not listed'}</dd></div>
          <div><dt>Watched this week</dt><dd>{c.hours.toFixed(1)} h</dd></div>
        </dl>
        {mine.length > 0 && <><h3>Alerts here</h3><ul className="alerts">{mine.map(a => <AlertRow key={a.id} a={a} choose={choose} done={reload} />)}</ul></>}
      </section>
    )
  }
  const need = alerts.filter(a => !a.ended || !a.verdict)
  const order = { water: 0, some: 1, unsure: 2, clear: 3, off: 4 }
  return (
    <section>
      <h2>Needs a look</h2>
      {error && <p className="problem">{error}. Trying again.</p>}
      {need.length ? <ul className="alerts">{need.map(a => <AlertRow key={a.id} a={a} choose={choose} done={reload} />)}</ul>
        : <p className="quiet">Nothing right now.</p>}
      <h2>Cameras</h2>
      {cameras?.length === 0 && <p className="quiet">No cameras yet. Draw the roads with scripts/outline.py, then start scripts/monitor.py.</p>}
      <ul className="list">
        {[...(cameras ?? [])].sort((a, b) => order[kind(a)] - order[kind(b)] || a.name.localeCompare(b.name)).map(x => (
          <li key={x.id}><button onClick={() => choose(x.id)}><i className={kind(x)} /><span><b>{x.name}</b><small>{status(x)}</small></span></button></li>))}
      </ul>
      {total && total.pictures > 0 && <>
        <h2>So far</h2>
        <dl>
          <div><dt>Camera hours watched</dt><dd>{total.hours.toFixed(1)}</dd></div>
          <div><dt>Alerts</dt><dd>{total.alerts}</dd></div>
          <div><dt>False alarms</dt><dd>{total.false_alarms}</dd></div>
        </dl>
        <p className="quiet">{total.false_alarms_per_camera_week === null ? 'A weekly rate needs at least 168 camera hours.' : `${total.false_alarms_per_camera_week.toFixed(1)} false alarms per camera per week.`}{total.unreviewed > 0 ? ` ${total.unreviewed} alerts not reviewed.` : ''}</p>
      </>}
    </section>
  )
}
