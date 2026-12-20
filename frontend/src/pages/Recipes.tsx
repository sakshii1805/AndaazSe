import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Clock, Download, Loader2, Plus, Search, Trash2 } from 'lucide-react'
import { deleteRecipe, exportRecipePdf, listRecipes, resolveMediaUrl } from '../lib/api'
import type { RecipeRecord } from '../types'

export default function Recipes() {
  const [all, setAll] = useState<RecipeRecord[] | null>(null)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('All')
  const [cook, setCook] = useState('All')
  const [sort, setSort] = useState<'newest' | 'name' | 'category'>('newest')
  const [confirmId, setConfirmId] = useState<string | null>(null)

  const load = () => listRecipes().then(setAll).catch((e) => setError(e instanceof Error ? e.message : 'Could not load recipes.'))
  useEffect(() => { load() }, [])

  const categories = useMemo(() => ['All', ...Array.from(new Set((all ?? []).map((r) => r.category).filter(Boolean)))], [all])
  const cooks = useMemo(() => ['All', ...Array.from(new Set((all ?? []).map((r) => r.cook_name).filter(Boolean)))], [all])

  const shown = (all ?? []).filter((r) => {
    const q = search.trim().toLowerCase()
    const hay = `${r.title} ${r.subtitle ?? ''} ${r.cook_name} ${r.region} ${r.tags.join(' ')} ${r.ingredients.map((i) => i.name).join(' ')}`.toLowerCase()
    return (!q || hay.includes(q)) && (category === 'All' || r.category === category) && (cook === 'All' || r.cook_name === cook)
  }).sort((a, b) =>
    sort === 'name' ? a.title.localeCompare(b.title)
    : sort === 'category' ? a.category.localeCompare(b.category) || a.title.localeCompare(b.title)
    : b.created_at.localeCompare(a.created_at))

  const remove = async (id: string) => {
    try { await deleteRecipe(id); setAll((a) => (a ?? []).filter((r) => r.id !== id)) } catch (e) { setError(e instanceof Error ? e.message : 'Delete failed') }
    setConfirmId(null)
  }

  return (
    <div className="mx-auto max-w-6xl px-5 py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-5xl font-semibold">My Family Recipes</h1>
          <p className="mt-1 text-cocoa">Every andaaz, saved and ready to cook.</p>
        </div>
        <Link to="/record" className="inline-flex items-center gap-2 rounded-full bg-terracotta px-5 py-3 font-medium text-white hover:bg-terracotta-dark"><Plus size={16} /> Capture a Recipe</Link>
      </div>

      <div className="mt-6 flex flex-wrap gap-3">
        <div className="relative min-w-60 flex-1">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-taupe" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by dish, ingredient or cook" aria-label="Search recipes" className="input pl-10" />
        </div>
        <select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category" className="input w-auto">{categories.map((c) => <option key={c}>{c}</option>)}</select>
        <select value={cook} onChange={(e) => setCook(e.target.value)} aria-label="Cook" className="input w-auto">{cooks.map((c) => <option key={c}>{c}</option>)}</select>
        <select value={sort} onChange={(e) => setSort(e.target.value as 'newest' | 'name' | 'category')} aria-label="Sort recipes" className="input w-auto">
          <option value="newest">Newest first</option>
          <option value="name">Dish name (A to Z)</option>
          <option value="category">By category</option>
        </select>
      </div>

      {error && <p role="alert" className="mt-6 rounded-2xl border border-[#d9806a]/50 bg-[#fbe9e4] p-3 text-sm text-[#a23a22]">{error}</p>}
      {!all && !error && <div className="flex justify-center py-24"><Loader2 className="animate-spin text-terracotta" size={30} /></div>}

      {all && shown.length === 0 && (
        <div className="py-24 text-center">
          <p className="font-display text-3xl">{all.length === 0 ? 'No recipes saved yet' : 'Nothing matches that search'}</p>
          <p className="mt-1 text-cocoa">{all.length === 0 ? 'Record your first family recipe to see it here.' : 'Try a different word or filter.'}</p>
        </div>
      )}

      <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((r, i) => (
          <motion.article key={r.id} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i, 8) * 0.05 }}
            className="warm-shadow group overflow-hidden rounded-3xl border border-sand/70 bg-parchment">
            <Link to={`/recipes/${r.id}`} className="block">
              <div className="aspect-[4/3] overflow-hidden bg-linen">
                {r.thumbnail_url && <img src={resolveMediaUrl(r.thumbnail_url)} alt={r.title} className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" />}
              </div>
              <div className="p-5">
                <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">{r.category}</p>
                <h2 className="text-3xl font-semibold leading-tight">{r.title}</h2>
                <p className="mt-1 text-sm text-taupe">by {r.cook_name}{r.is_demo ? ' · sample' : ''}</p>
                <p className="mt-2 inline-flex items-center gap-1.5 text-sm text-cocoa"><Clock size={14} /> {r.prep_time_label} prep · {r.cook_time_label} cook</p>
              </div>
            </Link>
            <div className="flex items-center justify-end gap-1 border-t border-sand/70 px-3 py-2">
              {confirmId === r.id ? (
                <>
                  <span className="mr-auto pl-2 text-xs text-cocoa">Delete this recipe?</span>
                  <button onClick={() => remove(r.id)} className="rounded-full bg-[#a23a22] px-3 py-1 text-xs text-white">Delete</button>
                  <button onClick={() => setConfirmId(null)} className="rounded-full px-3 py-1 text-xs text-cocoa">Keep</button>
                </>
              ) : (
                <>
                  <button onClick={() => exportRecipePdf(r.id, r.title).catch((e) => setError(e.message))} aria-label={`Export ${r.title} as PDF`} className="rounded-full p-2 text-cocoa hover:bg-linen"><Download size={16} /></button>
                  <button onClick={() => setConfirmId(r.id)} aria-label={`Delete ${r.title}`} className="rounded-full p-2 text-cocoa hover:bg-[#fbe9e4] hover:text-[#a23a22]"><Trash2 size={16} /></button>
                </>
              )}
            </div>
          </motion.article>
        ))}
      </div>
    </div>
  )
}
