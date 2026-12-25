import { useEffect, useState } from 'react'

export type Road = [number, number][][]
export type Camera = {
  id: string; name: string; lat: number; lon: number; road: Road; state: string; note: string; seen: string | null
  updated: string; score: number | null; cut: number | null; crossing: string | null; rain_mm: number | null
  hours: number; pictures: number; not_sure: number
}
export type Reading = { time: string; score: number | null; cut: number; state: string; note: string }
export type Alert = {
  id: number; camera_id: string; name: string; started: string; ended: string | null; peak: number; night: boolean
  rain_mm: number | null; crossing: string | null; verdict: 'water' | 'false alarm' | null
}
export type Closure = { crossing_id: number; name: string; lat: number; lon: number; status: string; first_seen: boolean; time: string }
export type Summary = {
  cameras: number; hours: number; pictures: number; not_sure: number; alerts: number; confirmed: number
  false_alarms: number; unreviewed: number; false_alarms_per_camera_week: number | null
}
export type Step = Reading & { picture: string; published: string }
export type Replay = { title: string; credit: string; road: Road; steps: Step[]; alerts: { started: string; ended: string | null }[] }

/** Loads JSON, again every `every` ms if given. Keeps the last good answer while an error is shown. */
export function useJson<T>(url: string | null, every?: number) {
  const [state, set] = useState<{ url: string | null; data?: T; error?: string }>({ url })
  const [again, setAgain] = useState(0)
  useEffect(() => {
    if (!url) return
    const stop = new AbortController()
    let timer: number | undefined
    const load = async () => {
      try {
        const r = await fetch(url, { signal: stop.signal })
        const body = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(body.detail ?? `The server answered ${r.status}`)
        set({ url, data: body })
      } catch (e) {
        if (stop.signal.aborted) return
        const error = e instanceof TypeError ? 'The server cannot be reached' : (e as Error).message
        set(s => ({ url, data: s.url === url ? s.data : undefined, error }))
      }
      if (every && !stop.signal.aborted) timer = window.setTimeout(load, every)
    }
    load()
    return () => { stop.abort(); clearTimeout(timer) }
  }, [url, every, again])
  return { ...(state.url === url ? state : { url }) as typeof state, reload: () => setAgain(n => n + 1) }
}

const fmt = (tz: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-US', { timeZone: tz, ...o })
export const clock = (iso: string, tz = 'America/Chicago') => fmt(tz, { hour: 'numeric', minute: '2-digit' }).format(new Date(iso))
export const dayClock = (iso: string, tz = 'America/Chicago') =>
  fmt(tz, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).format(new Date(iso))
export const length = (a: string, b: string | null) => {
  const m = Math.max(1, Math.round((+new Date(b ?? Date.now()) - +new Date(a)) / 60e3))
  return m < 90 ? `${m} min` : `${(m / 60).toFixed(1)} h`
}
