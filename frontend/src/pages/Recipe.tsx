import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  AlertTriangle, ArrowLeft, ArrowLeftRight, Check, Eye, Clock, Download, Flame, Loader2, Lightbulb, Pencil, Play, Quote, Save, Share2, Upload, Users, X, XCircle,
} from 'lucide-react'
import SubstitutePanel from '../components/SubstitutePanel'
import CertaintyBadge, { CERTAINTY_META } from '../components/CertaintyBadge'
import { OrnamentalDivider } from '../components/Motifs'
import { attachRecipeMedia, exportRecipePdf, formatSeconds, getRecipe, getSharedRecipe, resolveMediaUrl, shareRecipe, updateRecipe } from '../lib/api'
import type { IngredientItem, MeasurementCertainty, RecipeRecord, RecipeStep } from '../types'

export default function Recipe() {
  const { recipeId = '', token = '' } = useParams()
  const readOnly = !!token  // opened through a family share link
  const [recipe, setRecipe] = useState<RecipeRecord | null>(null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(false)
  const [draftIng, setDraftIng] = useState<IngredientItem[]>([])
  const [draftSteps, setDraftSteps] = useState<RecipeStep[]>([])
  const [saving, setSaving] = useState(false)
  const [toast, setToast] = useState('')
  const [lang, setLang] = useState<'original' | 'english'>('original')
  const [now, setNow] = useState(0)
  const [mediaDuration, setMediaDuration] = useState(0)
  const [openSub, setOpenSub] = useState<string | null>(null)
  const [attachPct, setAttachPct] = useState<number | null>(null)
  const [attachError, setAttachError] = useState('')
  const mediaRef = useRef<HTMLMediaElement | null>(null)
  const stopAt = useRef<number | null>(null)

  useEffect(() => {
    const load = token ? getSharedRecipe(token) : getRecipe(recipeId)
    load.then(setRecipe).catch((e) => setError(e instanceof Error ? e.message : 'Could not load recipe.'))
  }, [recipeId, token])

  const flash = (msg: string) => { setToast(msg); window.setTimeout(() => setToast(''), 2600) }

  const attachFile = async (file: File | undefined) => {
    if (!file || !recipe) return
    setAttachError('')
    setAttachPct(0)
    try {
      const updated = await attachRecipeMedia(recipe.id, file, setAttachPct)
      setRecipe(updated)
      flash('Recording attached. Now set when each step happens.')
    } catch (e) {
      setAttachError(e instanceof Error ? e.message : 'Could not attach the recording.')
    } finally {
      setAttachPct(null)
    }
  }

  const mediaUrl = resolveMediaUrl(recipe?.media_url)
  const isVideo = recipe?.media_type === 'video'

  const seek = useCallback((start: number, end?: number) => {
    const el = mediaRef.current
    if (!el) return
    stopAt.current = end ?? null
    el.currentTime = start
    el.play().catch(() => {})
    el.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
  }, [])

  const onTime = () => {
    const el = mediaRef.current
    if (!el) return
    setNow(el.currentTime)
    if (stopAt.current !== null && el.currentTime >= stopAt.current) { el.pause(); stopAt.current = null }
  }

  const counts = useMemo(() => {
    const c: Record<MeasurementCertainty, number> = { exact: 0, approximate: 0, traditional: 0, needs_confirmation: 0 }
    recipe?.ingredients.forEach((i) => { c[i.certainty] = (c[i.certainty] ?? 0) + 1 })
    return c
  }, [recipe])

  const startEdit = () => {
    if (!recipe) return
    setDraftIng(recipe.ingredients.map((i) => ({ ...i })))
    setDraftSteps(recipe.steps.map((s) => ({ ...s })))
    setEditing(true)
  }

  const save = async () => {
    if (!recipe) return
    setSaving(true)
    try {
      const updated = await updateRecipe(recipe.id, { ingredients: draftIng, steps: draftSteps })
      setRecipe(updated); setEditing(false); flash('Changes saved')
    } catch (e) {
      flash(e instanceof Error ? e.message : 'Could not save changes')
    } finally { setSaving(false) }
  }

  const confirmIngredient = async (id: string, value: string | null, forced?: MeasurementCertainty) => {
    if (!recipe) return
    const next = recipe.ingredients.map((i) => {
      if (i.id !== id) return i
      if (value === null) return { ...i, confirmed_by_user: true } // keep the cook's own wording
      const certainty: MeasurementCertainty = forced ?? (/\d/.test(value) ? 'exact' : 'traditional')
      return { ...i, quantity_display: value, certainty, confirmed_by_user: true }
    })
    try { setRecipe(await updateRecipe(recipe.id, { ingredients: next })); flash('Saved') }
    catch (e) { flash(e instanceof Error ? e.message : 'Could not save') }
  }

  const saveStep = async (stepId: string, change: Partial<RecipeStep>) => {
    if (!recipe) return
    const next = recipe.steps.map((s) => (s.id === stepId ? { ...s, ...change } : s))
    try { setRecipe(await updateRecipe(recipe.id, { steps: next })); flash('Saved') }
    catch (e) { flash(e instanceof Error ? e.message : 'Could not save') }
  }

  const onExport = async () => {
    if (!recipe) return
    try { await exportRecipePdf(recipe.id, recipe.title); flash('PDF downloaded') } catch (e) { flash(e instanceof Error ? e.message : 'Export failed') }
  }
  const onShare = async () => {
    if (!recipe) return
    try {
      const { share_path } = await shareRecipe(recipe.id)
      const url = `${window.location.origin}${share_path}`
      await navigator.clipboard.writeText(url).catch(() => {})
      flash('Share link copied')
    } catch (e) { flash(e instanceof Error ? e.message : 'Could not create link') }
  }

  if (error) {
    return (
      <div className="mx-auto max-w-lg px-5 py-24 text-center">
        <XCircle className="mx-auto text-[#a23a22]" size={36} />
        <p className="mt-3 text-lg">{error}</p>
        <Link to="/recipes" className="mt-5 inline-block rounded-full bg-terracotta px-6 py-3 text-white">Back to recipes</Link>
      </div>
    )
  }
  if (!recipe) return <div className="flex justify-center py-32"><Loader2 className="animate-spin text-terracotta" size={32} /></div>

  const ingredients = editing ? draftIng : recipe.ingredients
  const steps = editing ? draftSteps : recipe.steps
  const activeStep = steps.find((s) => now >= s.start_time && now < s.end_time)?.id

  return (
    <div className="mx-auto max-w-6xl px-5 py-8">
      {readOnly ? (
        <p className="no-print rounded-2xl border border-sand bg-linen px-4 py-2.5 text-sm text-cocoa">
          A family recipe shared with you. You can read it, replay the recording and download the PDF. <Link to="/" className="font-medium text-terracotta-dark underline">What is Andaaz Se?</Link>
        </p>
      ) : (
        <Link to="/recipes" className="no-print inline-flex items-center gap-1 text-sm text-cocoa hover:text-terracotta-dark"><ArrowLeft size={16} /> My Family Recipes</Link>
      )}

      {/* Header */}
      <motion.section initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="warm-shadow mt-4 grid overflow-hidden rounded-[2rem] border border-sand/70 bg-parchment md:grid-cols-5">
        {recipe.thumbnail_url && <img src={resolveMediaUrl(recipe.thumbnail_url)} alt={recipe.title} className="h-56 w-full object-cover md:col-span-2 md:h-full md:max-h-[28rem]" />}
        <div className={`p-7 ${recipe.thumbnail_url ? 'md:col-span-3' : 'md:col-span-5'}`}>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-terracotta">{recipe.category} · {recipe.region}</p>
          <h1 className="mt-1 text-5xl font-semibold leading-tight">{recipe.title}</h1>
          {recipe.subtitle && <p className="font-display text-2xl italic text-cocoa">{recipe.subtitle}</p>}
          <p className="mt-3 text-cocoa">{recipe.introduction}</p>
          <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm text-cocoa">
            <span className="inline-flex items-center gap-1.5"><Clock size={16} className="text-terracotta" /> Prep {recipe.prep_time_label}</span>
            <span className="inline-flex items-center gap-1.5"><Flame size={16} className="text-terracotta" /> Cook {recipe.cook_time_label}</span>
            <span className="inline-flex items-center gap-1.5"><Users size={16} className="text-terracotta" /> {recipe.servings_label}</span>
            <span>Difficulty: {recipe.difficulty}</span>
          </div>
          <p className="mt-3 text-sm text-taupe">Cooked by {recipe.cook_name}{recipe.family_relation ? ` (${recipe.family_relation})` : ''}{recipe.is_demo ? ' · sample recipe' : ''}</p>
          <div className="no-print mt-5 flex flex-wrap gap-2">
            {!editing ? (
              <>
                {!readOnly && <Btn onClick={startEdit} Icon={Pencil}>Edit</Btn>}
                <Btn onClick={onExport} Icon={Download}>Export PDF</Btn>
                {!readOnly && <Btn onClick={onShare} Icon={Share2}>Share</Btn>}
              </>
            ) : (
              <>
                <Btn onClick={save} Icon={saving ? Loader2 : Save} primary disabled={saving}>Save changes</Btn>
                <Btn onClick={() => setEditing(false)} Icon={X}>Cancel</Btn>
              </>
            )}
          </div>
        </div>
      </motion.section>

      {!editing && !readOnly && <ConfirmPanel ingredients={recipe.ingredients} onConfirm={confirmIngredient} cook={recipe.cook_name} />}

      <TimelineBar
        steps={recipe.steps}
        duration={Math.max(mediaDuration, ...recipe.steps.map((s) => s.end_time), ...recipe.transcript.map((t) => t.end_time), 1)}
        now={now}
        playable={!!mediaUrl}
        onSeek={seek}
      />

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-10">
          {/* Ingredients */}
          <section>
            <h2 className="text-4xl font-semibold">Ingredients</h2>
            <div className="mt-2 flex flex-wrap gap-2 text-xs">
              {(Object.keys(counts) as MeasurementCertainty[]).filter((k) => counts[k] > 0).map((k) => (
                <span key={k} className={`rounded-full border px-2.5 py-0.5 ${CERTAINTY_META[k].classes}`}>{counts[k]} {CERTAINTY_META[k].label.toLowerCase()}</span>
              ))}
            </div>
            <ul className="mt-4 divide-y divide-sand/70 rounded-3xl border border-sand/70 bg-parchment">
              {ingredients.map((ing, idx) => (
                <li key={ing.id} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <button type="button" disabled={editing} aria-expanded={openSub === ing.id}
                        onClick={() => setOpenSub(openSub === ing.id ? null : ing.id)}
                        className="group inline-flex flex-wrap items-center gap-x-2 gap-y-1 text-left text-lg font-medium">
                        <span className={editing ? '' : 'underline decoration-terracotta/40 decoration-dotted underline-offset-4 group-hover:decoration-terracotta'}>{ing.name}</span>
                        {ing.hindi_name && <span className="text-sm font-normal text-taupe">({ing.hindi_name})</span>}
                        {!editing && (
                          <span className="no-print inline-flex items-center gap-1 rounded-full bg-terracotta-soft px-2 py-0.5 text-xs font-medium text-terracotta-dark">
                            <ArrowLeftRight size={12} /> {openSub === ing.id ? 'Hide substitutes' : 'Substitutes'}
                          </span>
                        )}
                      </button>
                      {ing.preparation_note && <p className="text-sm text-taupe">{ing.preparation_note}</p>}
                    </div>
                    {!editing && (
                      <div className="text-right">
                        <p className="font-medium text-terracotta-dark">{ing.quantity_display}</p>
                        <CertaintyBadge certainty={ing.certainty} />
                      </div>
                    )}
                  </div>
                  {!editing && ing.original_expression && <p className="mt-1 text-sm italic text-cocoa">She said: "{ing.original_expression}"</p>}
                  {!editing && ing.ai_interpretation && <p className="mt-0.5 text-sm text-taupe">{ing.ai_interpretation}</p>}
                  {!editing && ing.visual_evidence && <p className="mt-0.5 flex gap-1.5 text-sm text-cocoa"><Eye size={14} className="mt-1 shrink-0 text-terracotta" /> {ing.visual_evidence}</p>}
                  {!editing && ing.confirmed_by_user && <p className="mt-1 text-xs text-sage">Confirmed by you</p>}
                  {!editing && openSub === ing.id && <SubstitutePanel recipeId={recipe.id} ingredient={ing} />}
                  {editing && (
                    <div className="mt-3 grid gap-2 sm:grid-cols-2">
                      <input className="input" value={ing.quantity_display} aria-label={`Quantity for ${ing.name}`}
                        onChange={(e) => setDraftIng((d) => d.map((x, i) => i === idx ? { ...x, quantity_display: e.target.value, confirmed_by_user: true } : x))} />
                      <select className="input" value={ing.certainty} aria-label={`Certainty for ${ing.name}`}
                        onChange={(e) => setDraftIng((d) => d.map((x, i) => i === idx ? { ...x, certainty: e.target.value as MeasurementCertainty, confirmed_by_user: true } : x))}>
                        {(Object.keys(CERTAINTY_META) as MeasurementCertainty[]).map((k) => <option key={k} value={k}>{CERTAINTY_META[k].label}</option>)}
                      </select>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </section>

          <OrnamentalDivider />

          {/* Steps / timeline */}
          <section>
            <h2 className="text-4xl font-semibold">Step by step</h2>
            <ol className="mt-5 space-y-5">
              {steps.map((st, idx) => {
                const verified = !!st.verified_by_user
                const shaky = !verified && (st.alignment_status !== 'matched' || !!st.uncertainty_warning)
                const pct = Math.round(st.alignment_confidence * 100)
                return (
                  <li key={st.id} id={`step-${st.step_number}`}
                    className={`warm-shadow overflow-hidden rounded-3xl border bg-parchment transition-colors ${activeStep === st.id ? 'border-terracotta' : 'border-sand/70'}`}>
                    <div className="grid md:grid-cols-[13rem_1fr]">
                      {st.frame_url
                        ? <img src={resolveMediaUrl(st.frame_url)} alt={`Frame at ${st.timestamp_label}`} className="h-44 w-full object-cover md:h-full" />
                        : <div className="hidden bg-linen md:block" />}
                      <div className="p-5">
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-terracotta text-sm font-semibold text-white">{st.step_number}</span>
                          <h3 className="text-2xl font-semibold">{st.title}</h3>
                          <button disabled={!mediaUrl} onClick={() => seek(st.start_time, st.end_time)} title={mediaUrl ? 'Play this moment' : 'Original recording not attached'}
                            className="no-print ml-auto inline-flex items-center gap-1 rounded-full border border-sand px-3 py-1 text-xs font-medium text-cocoa hover:border-terracotta/60 disabled:cursor-not-allowed disabled:opacity-50">
                            <Play size={12} /> {st.timestamp_label}
                          </button>
                        </div>
                        {editing
                          ? <textarea className="input mt-3 min-h-24" value={st.instruction} aria-label={`Instruction for step ${st.step_number}`}
                              onChange={(e) => setDraftSteps((d) => d.map((x, i) => i === idx ? { ...x, instruction: e.target.value } : x))} />
                          : <p className="mt-3 leading-relaxed">{st.instruction}</p>}
                        {st.original_quote && (
                          <blockquote className="mt-3 border-l-4 border-terracotta/50 pl-3">
                            <p className="font-display text-xl italic">"{st.original_quote}"</p>
                            <p className="text-xs text-taupe">{st.speaker}{st.english_quote ? ` · ${st.english_quote}` : ''}</p>
                          </blockquote>
                        )}
                        <div className="mt-3 rounded-2xl bg-saffron-soft p-3 text-sm">
                          <p className="font-semibold text-[#9a5f1d]">Visual cue</p>
                          <p className="text-cocoa">{st.visual_cue}</p>
                          {st.detected_visual_action && <p className="mt-1 text-xs text-taupe">Seen in video: {st.detected_visual_action}</p>}
                        </div>
                        {st.beginner_tip && <p className="mt-3 flex gap-2 text-sm text-cocoa"><Lightbulb size={16} className="mt-0.5 shrink-0 text-saffron" /> {st.beginner_tip}</p>}
                        <div className="mt-3 flex items-center gap-3 text-xs text-taupe">
                          <span>Alignment confidence</span>
                          <div className="h-1.5 w-28 overflow-hidden rounded-full bg-sand"><div className={`h-full ${pct >= 75 ? 'bg-sage' : pct >= 50 ? 'bg-saffron' : 'bg-[#c4553a]'}`} style={{ width: `${pct}%` }} /></div>
                          <span>{pct}% · {st.alignment_status}</span>
                        </div>
                        {verified && <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-sage"><Check size={14} /> Match verified by you</p>}
                        {shaky && (
                          <p className="mt-2 flex gap-2 rounded-xl border border-saffron/40 bg-saffron-soft p-2.5 text-xs text-[#9a5f1d]">
                            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                            {st.uncertainty_warning || 'What was said and what is visible may not match here. Please check the recording.'}
                          </p>
                        )}
                        {shaky && !readOnly && !editing && <StepVerifier step={st} playable={!!mediaUrl} currentTime={now} onSave={saveStep} />}
                      </div>
                    </div>
                  </li>
                )
              })}
            </ol>
          </section>

          {/* Wisdom */}
          {recipe.wisdom_quotes.length > 0 && (
            <section>
              <h2 className="text-4xl font-semibold">{recipe.cook_name}'s wisdom</h2>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {recipe.wisdom_quotes.map((q, i) => (
                  <figure key={i} className="rounded-3xl bg-terracotta-soft/70 p-5">
                    <Quote className="text-terracotta" size={20} />
                    <blockquote className="mt-1 font-display text-2xl italic leading-snug">{q.original}</blockquote>
                    <figcaption className="mt-2 text-sm text-cocoa">{q.english}<span className="block text-xs text-taupe">{q.speaker} · {q.timestamp}</span></figcaption>
                  </figure>
                ))}
              </div>
            </section>
          )}

          <div className="grid gap-6 sm:grid-cols-2">
            {recipe.tips_and_tricks.length > 0 && <ListCard title="Tips & tricks" items={recipe.tips_and_tricks} tone="sage" />}
            {recipe.common_mistakes.length > 0 && <ListCard title="Common mistakes to avoid" items={recipe.common_mistakes} tone="terracotta" />}
          </div>

          {/* Transcript */}
          <section>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-4xl font-semibold">Original transcript</h2>
              <div className="no-print inline-flex rounded-full border border-sand bg-parchment p-1 text-sm">
                {(['original', 'english'] as const).map((l) => (
                  <button key={l} onClick={() => setLang(l)} className={`rounded-full px-4 py-1 ${lang === l ? 'bg-terracotta text-white' : 'text-cocoa'}`}>
                    {l === 'original' ? 'Hindi / Hinglish' : 'English'}
                  </button>
                ))}
              </div>
            </div>
            <ul className="mt-4 space-y-1 rounded-3xl border border-sand/70 bg-parchment p-3">
              {recipe.transcript.map((seg) => (
                <li key={seg.id}>
                  <button disabled={!mediaUrl} onClick={() => seek(seg.start_time, seg.end_time)}
                    className={`flex w-full gap-3 rounded-xl px-3 py-2 text-left transition-colors enabled:hover:bg-linen ${now >= seg.start_time && now < seg.end_time ? 'bg-terracotta-soft/60' : ''}`}>
                    <span className="mt-0.5 w-12 shrink-0 text-xs font-medium text-terracotta-dark">{seg.timestamp_label}</span>
                    <span className="min-w-0">
                      <span className="text-xs text-taupe">{seg.speaker}{seg.is_cooking_instruction ? ' · instruction' : ''}</span>
                      <span className="block">{lang === 'original' ? seg.hinglish_text || seg.original_text : seg.english_text}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        </div>

        {/* Sticky player */}
        <aside className="no-print">
          <div className="sticky top-20 space-y-3">
            <div className="warm-shadow overflow-hidden rounded-3xl border border-sand/70 bg-parchment">
              {mediaUrl ? (
                isVideo
                  ? <video ref={mediaRef as React.RefObject<HTMLVideoElement>} src={mediaUrl} controls onTimeUpdate={onTime} onLoadedMetadata={(e) => setMediaDuration(e.currentTarget.duration || 0)} className="aspect-video w-full bg-black" />
                  : <div className="p-5"><audio ref={mediaRef as React.RefObject<HTMLAudioElement>} src={mediaUrl} controls onTimeUpdate={onTime} onLoadedMetadata={(e) => setMediaDuration(e.currentTarget.duration || 0)} className="w-full" /></div>
              ) : (
                <div className="p-5 text-sm text-cocoa">
                  <p className="font-display text-xl font-semibold">Original recording</p>
                  <p className="mt-1">No recording is attached to this recipe, so timestamps are shown for reference only.</p>
                  {!readOnly && (
                    <div className="mt-3">
                      <label className={`btn-press inline-flex cursor-pointer items-center gap-2 rounded-full bg-terracotta px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-terracotta-dark ${attachPct !== null ? 'pointer-events-none opacity-70' : ''}`}>
                        {attachPct !== null ? <Loader2 size={16} className="animate-spin" /> : <Upload size={16} />}
                        {attachPct !== null ? `Uploading ${attachPct}%` : 'Attach a video or audio recording'}
                        <input type="file" accept="video/*,audio/*" className="sr-only" disabled={attachPct !== null}
                          onChange={(e) => { void attachFile(e.target.files?.[0]); e.target.value = '' }} />
                      </label>
                      <p className="mt-2 text-xs text-taupe">After attaching, each step will ask you to set when it really happens in the recording. Nothing is matched automatically.</p>
                      {attachError && <p className="mt-2 text-xs text-[#a23a22]">{attachError}</p>}
                    </div>
                  )}
                </div>
              )}
              <div className="border-t border-sand/70 px-4 py-2 text-xs text-taupe">{mediaUrl ? `Now playing ${formatSeconds(now)}` : 'Timeline playback unavailable'}</div>
            </div>
            {mediaUrl && <p className="px-1 text-xs text-taupe">Tap any step or transcript line to jump to that moment.</p>}
          </div>
        </aside>
      </div>

      {toast && <div role="status" className="fixed bottom-6 left-1/2 -translate-x-1/2 rounded-full bg-espresso px-5 py-2.5 text-sm text-white shadow-lg">{toast}</div>}
    </div>
  )
}

function Btn({ children, Icon, onClick, primary, disabled }: { children: React.ReactNode; Icon: typeof Save; onClick: () => void; primary?: boolean; disabled?: boolean }) {
  return (
    <button onClick={onClick} disabled={disabled}
      className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition-colors disabled:opacity-60 ${primary ? 'bg-terracotta text-white hover:bg-terracotta-dark' : 'border border-sand bg-cream text-cocoa hover:border-terracotta/60'}`}>
      <Icon size={15} className={disabled && primary ? 'animate-spin' : ''} /> {children}
    </button>
  )
}

function ListCard({ title, items, tone }: { title: string; items: string[]; tone: 'sage' | 'terracotta' }) {
  return (
    <section className={`rounded-3xl p-5 ${tone === 'sage' ? 'bg-sage-soft' : 'bg-terracotta-soft/70'}`}>
      <h3 className="text-2xl font-semibold">{title}</h3>
      <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-cocoa">{items.map((t, i) => <li key={i}>{t}</li>)}</ul>
    </section>
  )
}

const STATUS_COLOR: Record<string, string> = { matched: 'bg-sage', partial: 'bg-saffron', uncertain: 'bg-[#c4553a]' }

function TimelineBar({ steps, duration, now, playable, onSeek }: {
  steps: RecipeStep[]; duration: number; now: number; playable: boolean; onSeek: (start: number, end?: number) => void
}) {
  return (
    <section className="no-print mt-6 rounded-3xl border border-sand/70 bg-parchment p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-2xl font-semibold">Recipe timeline</h2>
        <p className="text-xs text-taupe">
          {playable ? 'Tap a step to jump there. ' : 'Recording not attached. '}
          <span className="inline-flex items-center gap-1"><i className="inline-block h-2 w-2 rounded-full bg-sage" /> matches video</span>{' '}
          <span className="inline-flex items-center gap-1"><i className="inline-block h-2 w-2 rounded-full bg-saffron" /> partly</span>{' '}
          <span className="inline-flex items-center gap-1"><i className="inline-block h-2 w-2 rounded-full bg-[#c4553a]" /> check it</span>
        </p>
      </div>
      <div className="relative mt-4 h-12 rounded-full bg-sand/60">
        {steps.map((st) => {
          const left = (st.start_time / duration) * 100
          const width = Math.max(((st.end_time - st.start_time) / duration) * 100, 3)
          return (
            <button
              key={st.id}
              disabled={!playable}
              onClick={() => { onSeek(st.start_time, st.end_time); document.getElementById(`step-${st.step_number}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }) }}
              title={`${st.step_number}. ${st.title} (${st.timestamp_label}) · ${st.alignment_status}`}
              style={{ left: `${Math.min(left, 97)}%`, width: `${width}%` }}
              className={`absolute top-1.5 flex h-9 items-center justify-center rounded-full text-xs font-semibold text-white shadow-sm transition-transform enabled:hover:scale-105 disabled:cursor-default ${st.verified_by_user ? 'bg-sage' : STATUS_COLOR[st.alignment_status] ?? 'bg-taupe'}`}
            >
              {st.step_number}
            </button>
          )
        })}
        {playable && <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-espresso" style={{ left: `${Math.min((now / duration) * 100, 100)}%` }} />}
      </div>
      <div className="mt-1 flex justify-between text-xs text-taupe"><span>00:00</span><span>{formatSeconds(duration)}</span></div>
    </section>
  )
}

function ConfirmPanel({ ingredients, onConfirm, cook }: {
  ingredients: IngredientItem[]; onConfirm: (id: string, value: string | null, forced?: MeasurementCertainty) => void; cook: string
}) {
  const pending = ingredients.filter((i) => i.certainty === 'needs_confirmation' && !i.confirmed_by_user)
  const [values, setValues] = useState<Record<string, string>>({})
  if (pending.length === 0) return null
  return (
    <section className="no-print mt-6 rounded-3xl border border-saffron/50 bg-saffron-soft p-5">
      <h2 className="text-2xl font-semibold">{pending.length} {pending.length === 1 ? 'amount needs' : 'amounts need'} your confirmation</h2>
      <p className="mt-1 text-sm text-cocoa">
        {cook} didn't give an exact amount for these, and we won't guess. Add what you know (a katori size, spoons, grams), or keep her wording as it is.
      </p>
      <ul className="mt-4 space-y-3">
        {pending.map((ing) => (
          <li key={ing.id} className="rounded-2xl bg-parchment p-3">
            <p className="font-medium">{ing.name} <span className="text-sm font-normal text-taupe">· she said: "{ing.original_expression || ing.quantity_display}"</span></p>
            {ing.visual_evidence && (
              <p className="mt-1 flex gap-1.5 text-sm text-cocoa"><Eye size={14} className="mt-1 shrink-0 text-terracotta" /> {ing.visual_evidence}</p>
            )}
            {ing.visual_estimate && (
              <button onClick={() => onConfirm(ing.id, `${ing.visual_estimate} (estimated from video)`, 'approximate')}
                className="mt-2 rounded-full border border-terracotta/40 bg-terracotta-soft px-3 py-1.5 text-sm font-medium text-terracotta-dark hover:border-terracotta">
                Use the video's estimate: {ing.visual_estimate}
              </button>
            )}
            <div className="mt-2 flex flex-wrap gap-2">
              <input className="input min-w-48 flex-1" placeholder="e.g. 1 katori (about 150 ml)" aria-label={`Amount of ${ing.name}`}
                value={values[ing.id] ?? ''} onChange={(e) => setValues((v) => ({ ...v, [ing.id]: e.target.value }))} />
              <button disabled={!(values[ing.id] ?? '').trim()} onClick={() => onConfirm(ing.id, values[ing.id].trim())}
                className="rounded-full bg-terracotta px-4 py-2 text-sm font-medium text-white hover:bg-terracotta-dark disabled:opacity-50">Confirm</button>
              <button onClick={() => onConfirm(ing.id, null)} className="rounded-full border border-sand bg-cream px-4 py-2 text-sm text-cocoa hover:border-terracotta/60">Keep her wording</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

function parseClock(text: string): number | null {
  const m = text.trim().match(/^(\d+):([0-5]?\d)$/)
  return m ? Number(m[1]) * 60 + Number(m[2]) : null
}

function StepVerifier({ step, playable, currentTime, onSave }: {
  step: RecipeStep; playable: boolean; currentTime: number; onSave: (id: string, change: Partial<RecipeStep>) => void
}) {
  const [fixing, setFixing] = useState(false)
  const [start, setStart] = useState(formatSeconds(step.start_time))
  const [end, setEnd] = useState(formatSeconds(step.end_time))
  const s = parseClock(start)
  const e = parseClock(end)
  const valid = s !== null && e !== null && e > s

  return (
    <div className="no-print mt-2">
      <div className="flex flex-wrap gap-2">
        <button onClick={() => onSave(step.id, { verified_by_user: true, uncertainty_warning: null })}
          className="inline-flex items-center gap-1.5 rounded-full border border-sage/40 bg-sage-soft px-3 py-1.5 text-xs font-medium text-sage hover:border-sage">
          <Check size={13} /> This match is correct
        </button>
        <button onClick={() => setFixing((v) => !v)} aria-expanded={fixing}
          className="rounded-full border border-sand bg-cream px-3 py-1.5 text-xs font-medium text-cocoa hover:border-terracotta/60">
          Fix the timing
        </button>
      </div>
      {fixing && (
        <div className="mt-2 rounded-2xl border border-sand bg-cream p-3 text-sm">
          <p className="text-xs text-cocoa">Enter when this step really happens in the recording (mm:ss).{playable ? ' Pause the player at the right moment and use the buttons to copy that time.' : ''}</p>
          <div className="mt-2 flex flex-wrap items-end gap-3">
            <label className="text-xs font-medium text-cocoa">Starts
              <input className="input mt-1 w-24 py-1" value={start} onChange={(ev) => setStart(ev.target.value)} aria-label="Step start time" />
            </label>
            <label className="text-xs font-medium text-cocoa">Ends
              <input className="input mt-1 w-24 py-1" value={end} onChange={(ev) => setEnd(ev.target.value)} aria-label="Step end time" />
            </label>
            {playable && (
              <>
                <button type="button" onClick={() => setStart(formatSeconds(currentTime))} className="rounded-full border border-sand px-3 py-1.5 text-xs text-cocoa hover:border-terracotta/60">Use player time as start</button>
                <button type="button" onClick={() => setEnd(formatSeconds(currentTime))} className="rounded-full border border-sand px-3 py-1.5 text-xs text-cocoa hover:border-terracotta/60">as end</button>
              </>
            )}
            <button disabled={!valid} onClick={() => { if (valid) { onSave(step.id, { start_time: s!, end_time: e!, timestamp_label: formatSeconds(s!), verified_by_user: true, uncertainty_warning: null }); setFixing(false) } }}
              className="rounded-full bg-terracotta px-4 py-1.5 text-xs font-medium text-white hover:bg-terracotta-dark disabled:opacity-50">Save timing</button>
          </div>
          {!valid && <p className="mt-1 text-xs text-[#a23a22]">Use mm:ss, with the end after the start.</p>}
        </div>
      )}
    </div>
  )
}
