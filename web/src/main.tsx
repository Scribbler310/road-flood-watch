import '@fontsource/overpass/400.css'
import '@fontsource/overpass/700.css'
import 'leaflet/dist/leaflet.css'
import './style.css'
import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { type Alert, type Camera, type Closure, useJson } from './api'
import { Map } from './Map'
import { Replay } from './Replay'
import { Watch } from './Watch'

function Live() {
  const [chosen, choose] = useState<string>()
  const cams = useJson<Camera[]>('/api/cameras', 15000)
  const alerts = useJson<Alert[]>('/api/alerts', 15000)
  const closures = useJson<Closure[]>('/api/closures', 60000)
  return <>
    <main><Map cameras={cams.data ?? NONE} closures={closures.data ?? NO_CLOSURES} chosen={chosen} choose={choose} /></main>
    <aside><Watch cameras={cams.data} error={cams.error} alerts={alerts.data ?? []} reload={alerts.reload} chosen={chosen} choose={choose} /></aside>
  </>
}
const NONE: Camera[] = [], NO_CLOSURES: Closure[] = []

function App() {
  const [mode, setMode] = useState<'live' | 'replay'>(location.hash === '#replay' ? 'replay' : 'live')
  useEffect(() => { history.replaceState(null, '', `#${mode}`) }, [mode])
  return (
    <div className={`app ${mode}`}>
      <header>
        <h1>Road flood watch</h1>
        <nav>{(['live', 'replay'] as const).map(m => <button key={m} aria-pressed={mode === m} onClick={() => setMode(m)}>{m === 'live' ? 'Austin, live' : 'Recorded floods'}</button>)}</nav>
        <p>Helps staff decide which camera to check. Not a public warning.</p>
      </header>
      {mode === 'live' ? <Live /> : <Replay />}
    </div>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
