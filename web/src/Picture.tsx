import { useEffect, useState } from 'react'
import type { Road } from './api'

export function Outlined({ src, alt, road }: { src: string; alt: string; road: Road }) {
  const [show, setShow] = useState(true)
  return (
    <div className="picture">
      <img src={src} alt={alt} />
      {show && <svg viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">{road.map((r, i) => <polygon key={i} points={r.map(p => p.join()).join(' ')} />)}</svg>}
      <button onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'} road outline</button>
    </div>
  )
}

/** The newest picture, from the monitor's memory. `seen` changes when there is a new one. */
export function Live({ id, name, road, seen }: { id: string; name: string; road: Road; seen: string | null }) {
  const [src, set] = useState<string>()
  useEffect(() => {
    let on = true, url = ''
    fetch(`/live/${id}.jpg`, { cache: 'no-store' }).then(async r => {
      if (!r.ok) throw new Error()
      const b = await r.blob()
      if (on) { url = URL.createObjectURL(b); set(url) }
    }).catch(() => on && set(undefined))
    return () => { on = false; if (url) URL.revokeObjectURL(url) }
  }, [id, seen])
  return src ? <Outlined src={src} alt={`Newest picture from ${name}`} road={road} />
    : <p className="picture none">No picture right now. Pictures are held only while scripts/monitor.py is running.</p>
}
