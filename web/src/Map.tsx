import L from 'leaflet'
import { useEffect, useRef } from 'react'
import type { Camera, Closure } from './api'
import { kind } from './Watch'

const SHAPE: Record<string, string> = {
  water: '<path d="M16 2 30 16 16 30 2 16z"/><path class="w" d="M8 14.500q2-3 4 0t4 0 4 0 4 0M10 20q1.500-3 3 0t3 0 3 0 3 0"/>',
  some: '<circle cx="16" cy="16" r="10"/><path class="w" d="M9 16.500q1.750-3 3.500 0t3.500 0 3.500 0 3.500 0"/>',
  clear: '<circle cx="16" cy="16" r="9"/>',
  unsure: '<circle cx="16" cy="16" r="9"/><path class="w" d="M13.500 14q0-2.500 2.500-2.500t2.500 2.200q0 1.600-2.500 2.600v1m0 2v1"/>',
  off: '<circle cx="16" cy="16" r="8"/><path class="w" d="m12 12 8 8"/>',
}

export function Map({ cameras, closures, chosen, choose }: { cameras: Camera[]; closures: Closure[]; chosen?: string; choose: (id: string) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map>(undefined)
  const marks = useRef<L.LayerGroup>(undefined)
  const pick = useRef(choose)
  pick.current = choose
  useEffect(() => {
    const m = L.map(box.current!, { zoomControl: false }).setView([30.33, -97.77], 11)
    L.control.zoom({ position: 'topright' }).addTo(m)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(m)
    marks.current = L.layerGroup().addTo(m)
    const seen = new ResizeObserver(() => m.invalidateSize({ pan: false }))
    seen.observe(box.current!)
    map.current = m
    return () => { seen.disconnect(); m.remove() }
  }, [])
  useEffect(() => {
    const g = marks.current!
    g.clearLayers()
    const now = new globalThis.Map<number, Closure>()
    for (const c of [...closures].reverse()) now.set(c.crossing_id, c)
    for (const c of now.values())
      if (c.status === 'closed')
        L.marker([c.lat, c.lon], { title: `Listed as closed: ${c.name}`, keyboard: false,
          icon: L.divIcon({ className: 'closed', iconSize: [18, 18], html: '<svg viewBox="0 0 18 18"><circle cx="9" cy="9" r="8"/><path d="M4.500 9h9"/></svg>' }) }).addTo(g)
    for (const c of cameras) {
      const k = kind(c)
      L.marker([c.lat, c.lon], { title: c.name, alt: c.name, zIndexOffset: k === 'water' ? 1000 : 0,
        icon: L.divIcon({ className: `pin ${k} ${c.id === chosen ? 'chosen' : ''}`, iconSize: [32, 32], html: `<svg viewBox="0 0 32 32">${SHAPE[k]}</svg>` }),
      }).on('click', () => pick.current(c.id)).addTo(g)
    }
  }, [cameras, closures, chosen])
  useEffect(() => {
    const c = cameras.find(c => c.id === chosen)
    if (c) map.current!.flyTo([c.lat, c.lon], 14, { animate: !matchMedia('(prefers-reduced-motion: reduce)').matches, duration: 0.6 })
  }, [chosen])
  return <div ref={box} className="map" role="region" aria-label="Map of Austin cameras" />
}
