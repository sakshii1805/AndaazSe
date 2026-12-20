import { useEffect, useState } from 'react'
import { AlertCircle, Loader2, MapPin, Sparkles, Store } from 'lucide-react'
import { getSubstitutes } from '../lib/api'
import type { IngredientItem, SubstituteResponse } from '../types'

const REGIONS: [string, string][] = [
  ['', 'Anywhere'], ['IN', 'India'], ['US', 'United States'], ['UK', 'United Kingdom'], ['CA', 'Canada'],
  ['AU', 'Australia / NZ'], ['AE', 'UAE / Gulf'], ['EU', 'Europe'], ['OTHER', 'Somewhere else'],
]
const DIETS: [string, string][] = [['vegan', 'Vegan'], ['dairy_free', 'Dairy-free'], ['gluten_free', 'Gluten-free'], ['nut_free', 'Nut-free']]
const MATCH_LABEL = { close: 'Closest match', workable: 'Works well enough', last_resort: 'Last resort' } as const
const MATCH_STYLE = {
  close: 'bg-sage-soft text-sage border-sage/30',
  workable: 'bg-saffron-soft text-[#9a5f1d] border-saffron/40',
  last_resort: 'bg-linen text-cocoa border-sand',
} as const
const STORE_KEY = 'andaaz.region'

function loadRegion(): string {
  try { return window.localStorage.getItem(STORE_KEY) ?? '' } catch { return '' }
}

export default function SubstitutePanel({ recipeId, ingredient }: { recipeId: string; ingredient: IngredientItem }) {
  const [region, setRegion] = useState(loadRegion)
  const [diet, setDiet] = useState<string[]>([])
  const [data, setData] = useState<SubstituteResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true); setError('')
    getSubstitutes(recipeId, ingredient.id, region, diet)
      .then((r) => { if (!cancelled) setData(r) })
      .catch((e) => { if (!cancelled) setError(e instanceof Error ? e.message : 'Could not load substitutes.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [recipeId, ingredient.id, region, diet])

  const changeRegion = (value: string) => {
    setRegion(value)
    try { window.localStorage.setItem(STORE_KEY, value) } catch { /* storage may be blocked */ }
  }
  const toggleDiet = (key: string) => setDiet((d) => (d.includes(key) ? d.filter((x) => x !== key) : [...d, key]))
  const regionLabel = REGIONS.find(([k]) => k === region)?.[1] ?? 'your region'

  return (
    <div className="no-print mt-3 rounded-2xl border border-terracotta/25 bg-cream p-4">
      <p className="font-display text-xl font-semibold">Don't have {ingredient.name}?</p>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <label className="inline-flex items-center gap-1.5 text-sm text-cocoa">
          <MapPin size={14} className="text-terracotta" /> I'm cooking in
          <select value={region} onChange={(e) => changeRegion(e.target.value)} aria-label="Where are you cooking" className="input w-auto py-1 text-sm">
            {REGIONS.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
        </label>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Dietary needs">
          {DIETS.map(([k, label]) => (
            <button key={k} type="button" onClick={() => toggleDiet(k)} aria-pressed={diet.includes(k)}
              className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${diet.includes(k) ? 'border-terracotta bg-terracotta text-white' : 'border-sand bg-parchment text-cocoa hover:border-terracotta/50'}`}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {loading && !data && <div className="flex justify-center py-6"><Loader2 className="animate-spin text-terracotta" size={22} /></div>}
      {error && (
        <p role="alert" className="mt-3 flex items-start gap-2 rounded-xl bg-[#fbe9e4] p-3 text-sm text-[#a23a22]"><AlertCircle size={16} className="mt-0.5 shrink-0" /> {error}</p>
      )}

      {data && !error && (
        <div className={loading ? 'opacity-60 transition-opacity' : ''}>
          <p className="mt-3 text-sm text-cocoa">{data.quantity_note}</p>
          {data.heads_up && <p className="mt-2 flex gap-2 rounded-xl bg-saffron-soft p-2.5 text-xs text-[#9a5f1d]"><Sparkles size={14} className="mt-0.5 shrink-0" /> {data.heads_up}</p>}

          {data.substitutes.length === 0 ? (
            <p className="mt-4 rounded-xl bg-parchment p-3 text-sm text-cocoa">
              {data.source === 'none' && diet.length === 0
                ? "We don't have a trusted substitute for this one yet. Ask the cook what she'd use, and add it as a note by editing the recipe."
                : 'Nothing on our list fits those dietary needs. Try removing a filter.'}
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {data.substitutes.map((s) => (
                <li key={s.name} className="rounded-2xl border border-sand/70 bg-parchment p-3.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-base font-semibold">{s.name}</p>
                    <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${MATCH_STYLE[s.match]}`}>{MATCH_LABEL[s.match]}</span>
                    {s.source === 'ai' && <span className="rounded-full border border-sand bg-linen px-2 py-0.5 text-xs text-cocoa">AI suggestion</span>}
                  </div>
                  <p className="mt-1.5 text-sm"><span className="font-medium text-terracotta-dark">How much:</span> {s.ratio}</p>
                  {s.flavor_impact && <p className="text-sm text-cocoa"><span className="font-medium">Taste:</span> {s.flavor_impact}</p>}
                  <p className="mt-1 flex flex-wrap items-center gap-x-2 text-xs text-taupe">
                    <span className="inline-flex items-center gap-1"><Store size={12} /> {s.where_to_find}</span>
                    {s.easy_to_find === true && <span className="text-sage">Easy to find in {regionLabel}</span>}
                    {s.easy_to_find === false && <span className="text-[#9a5f1d]">May need a specialty shop in {regionLabel}</span>}
                  </p>
                  {s.notes && <p className="mt-1 text-xs italic text-cocoa">{s.notes}</p>}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
