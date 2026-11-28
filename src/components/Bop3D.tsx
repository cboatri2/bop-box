import { useEffect, useState, type CSSProperties } from 'react'
import manifest from '../assets/bop3d/manifest.json'
import type { Hat } from '../lib/season'
import type { Accessory, ThemeName } from '../lib/store'

// The 3D Bop: sprite strips rendered by art/bop3d (Blender), stacked in layers that play in lockstep:
// body (theme color) → face (mood) → accessory → holiday hat. See art/bop3d/README.md.

type Sheet = { file: string; x: number; y: number; w: number; h: number }
type Manifest = {
  px: number
  box: number[]
  clips: Record<string, { frames: number; fps: number }>
  hidesHeadphones: string[]
  sheets: Record<string, Sheet>
}
const M = manifest as Manifest
const URLS = import.meta.glob('../assets/bop3d/*.webp', { eager: true, query: '?url', import: 'default' }) as Record<string, string>

export type Mood = 'happy' | 'singing' | 'sleepy' | 'wow'

/** Hats pulled down over Bop's ears, so the headphones come off. */
export const hidesHeadphones = (hat?: Hat) => !!hat && M.hidesHeadphones.includes(hat)

type Layer = { url: string; sheet: Sheet; frames: number; fps: number }

/** The layers for this look, or null when one isn't rendered (then the drawn Bop stands in). */
export function bopLayers(o: { theme: ThemeName; mood: Mood; accessory: Accessory | 'none'; hat?: Hat; bop?: boolean }): Layer[] | null {
  const clip = o.mood === 'sleepy' ? 'sleep' : o.bop ? 'bop' : 'idle'
  const keys = [`body/${o.theme}/${clip}`, `face/${o.mood}/${clip}`]
  let acc = o.accessory
  if (o.hat && (acc !== 'headphones' || hidesHeadphones(o.hat))) acc = 'none'
  if (acc === 'ears') keys.push(`acc/ears-${o.theme}/${clip}`)
  else if (acc !== 'none') keys.push(`acc/${acc}/${clip}`)
  if (o.hat) keys.push(`hat/${o.hat}/${clip}`)
  const c = M.clips[clip]
  const out: Layer[] = []
  for (const k of keys) {
    const sheet = M.sheets[k]
    const url = sheet && URLS[`../assets/bop3d/${sheet.file}`]
    if (!sheet || !url || !c) return null
    out.push({ url, sheet, frames: c.frames, fps: c.fps })
  }
  return out
}

const ready = new Set<string>()
const loading = new Map<string, Promise<void>>()
function load(url: string) {
  let p = loading.get(url)
  if (!p) {
    p = new Promise<void>((resolve, reject) => {
      const img = new Image()
      img.onload = () => {
        ready.add(url)
        resolve()
      }
      img.onerror = () => reject(new Error(`Bop sheet failed: ${url}`))
      img.src = url
    })
    p.catch(() => loading.delete(url)) // let a later mount try again
    loading.set(url, p)
  }
  return p
}

/** True once every sheet is downloaded, so the layers start together and stay in step. */
export function useSheetsReady(layers: Layer[] | null) {
  const key = layers?.map((l) => l.url).join('|') ?? ''
  const all = () => !!layers && layers.every((l) => ready.has(l.url))
  const [ok, setOk] = useState(all)
  useEffect(() => {
    if (!layers) return setOk(false)
    if (all()) return setOk(true)
    setOk(false)
    let live = true
    Promise.all(layers.map((l) => load(l.url)))
      .then(() => live && setOk(true))
      .catch(() => {})
    return () => {
      live = false
    }
  }, [key])
  return ok
}

/** The stacked layers, sized so Bop's body fills `size` like the drawn one (120 SVG units). */
export function BopLayers({ layers, size }: { layers: Layer[]; size: number }) {
  const unit = size / 120
  const [bx, by] = M.box
  return (
    <span className="bop3d" key={layers.map((l) => l.url).join('|')}>
      {layers.map(({ url, sheet, frames, fps }) => {
        const style: CSSProperties = {
          left: (bx + sheet.x / M.px) * unit,
          top: (by + sheet.y / M.px) * unit,
          width: (sheet.w / M.px) * unit,
          height: (sheet.h / M.px) * unit,
          backgroundImage: `url(${url})`,
          backgroundSize: `${frames * 100}% 100%`,
          animation: `bop3d-play ${frames / fps}s steps(${frames}, jump-none) infinite`,
        }
        return <i key={url} className="bop3d-layer" style={style} />
      })}
    </span>
  )
}
