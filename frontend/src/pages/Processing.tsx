import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { AlertTriangle, CheckCircle2, Circle, Loader2, RefreshCw, XCircle } from 'lucide-react'
import { getRecordingStatus, startProcessing } from '../lib/api'
import type { AgentStageStatus, RecordingRecord } from '../types'

const FRIENDLY: Record<string, string> = {
  transcription: "Transcribing your Dadi's words",
  action_recognition: 'Understanding cooking actions',
  timeline_alignment: 'Matching words with visuals',
  recipe_extraction: 'Extracting ingredients',
  recipe_generation: 'Preparing your recipe',
}

function StageIcon({ status }: { status: AgentStageStatus['status'] }) {
  if (status === 'completed') return <CheckCircle2 className="text-sage" size={22} />
  if (status === 'running') return <Loader2 className="animate-spin text-terracotta" size={22} />
  if (status === 'warning') return <AlertTriangle className="text-saffron" size={22} />
  if (status === 'failed') return <XCircle className="text-[#a23a22]" size={22} />
  return <Circle className="text-sand" size={22} />
}

export default function Processing() {
  const { recordingId = '' } = useParams()
  const navigate = useNavigate()
  const [rec, setRec] = useState<RecordingRecord | null>(null)
  const [error, setError] = useState('')
  const [misses, setMisses] = useState(0)
  const timer = useRef<number | null>(null)

  useEffect(() => {
    let cancelled = false
    const tick = async () => {
      try {
        const data = await getRecordingStatus(recordingId)
        if (cancelled) return
        setRec(data); setMisses(0); setError('')
        if (data.status === 'completed' && data.recipe_id) {
          timer.current = window.setTimeout(() => navigate(`/recipes/${data.recipe_id}`, { replace: true }), 900)
          return
        }
        if (data.status === 'failed') return
      } catch (e) {
        if (cancelled) return
        setMisses((m) => m + 1)
        setError(e instanceof Error ? e.message : 'Lost connection to the server.')
      }
      timer.current = window.setTimeout(tick, 1500)
    }
    tick()
    return () => { cancelled = true; if (timer.current) window.clearTimeout(timer.current) }
  }, [recordingId, navigate])

  const retry = async () => {
    try {
      setError('')
      const data = await startProcessing({ recording_id: recordingId })
      setRec(data)
      window.location.reload()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not restart processing.')
    }
  }

  const failed = rec?.status === 'failed'
  const pct = Math.min(100, Math.round(rec?.progress_percent ?? 0))

  return (
    <div className="mx-auto max-w-2xl px-5 py-14">
      <div className="text-center">
        <h1 className="text-5xl font-semibold">{failed ? 'That didn\'t go as planned' : rec?.status === 'completed' ? 'Your recipe is ready' : 'Preparing your recipe'}</h1>
        <p className="mt-2 text-cocoa">
          {failed ? 'Your recording is safe. You can try again.' : 'Good things take time, just like Dadi\'s halwa.'}
        </p>
      </div>

      <div className="warm-shadow mt-8 rounded-[2rem] border border-sand/70 bg-parchment p-6">
        <div className="flex items-center justify-between text-sm text-cocoa">
          <span>{rec?.is_demo ? 'Sample session' : rec?.filename ?? 'Loading…'}</span>
          <span className="font-medium">{pct}%</span>
        </div>
        <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-sand/70">
          <motion.div className={`h-full rounded-full ${failed ? 'bg-[#a23a22]' : 'bg-terracotta'}`} animate={{ width: `${pct}%` }} transition={{ duration: 0.6 }} />
        </div>

        <ul className="mt-6 space-y-3">
          {(rec?.stages ?? []).map((s) => (
            <li key={s.key} className={`rounded-2xl border p-4 transition-colors ${s.status === 'running' ? 'border-terracotta/40 bg-terracotta-soft/50' : 'border-sand/60 bg-cream/50'}`}>
              <div className="flex items-start gap-3">
                <StageIcon status={s.status} />
                <div className="min-w-0 flex-1">
                  <p className="font-display text-xl font-semibold leading-tight">{s.title || FRIENDLY[s.key]}</p>
                  <p className="text-xs uppercase tracking-wider text-taupe">{s.agent_name}</p>
                  {(s.summary || (s.status === 'running' && s.description)) && (
                    <p className="mt-1 text-sm text-cocoa">{s.summary || s.description}</p>
                  )}
                  {s.status === 'warning' && s.logs.length > 0 && <p className="mt-1 text-xs text-[#9a5f1d]">{s.logs[s.logs.length - 1]}</p>}
                </div>
              </div>
            </li>
          ))}
          {!rec && <li className="text-center text-sm text-taupe">Connecting…</li>}
        </ul>

        {rec?.processing_mode && !failed && (
          <p className="mt-5 text-center text-xs text-taupe">Processing mode: {rec.processing_mode}</p>
        )}

        {(failed || misses >= 3) && (
          <div role="alert" className="mt-6 rounded-2xl border border-[#d9806a]/50 bg-[#fbe9e4] p-4 text-sm text-[#a23a22]">
            <p>{rec?.error_message || error || 'The server stopped responding.'}</p>
            <div className="mt-3 flex gap-3">
              {failed && (
                <button onClick={retry} className="inline-flex items-center gap-2 rounded-full bg-terracotta px-4 py-2 text-white hover:bg-terracotta-dark">
                  <RefreshCw size={14} /> Try again
                </button>
              )}
              <Link to="/record" className="rounded-full border border-sand bg-parchment px-4 py-2 text-cocoa">Start over</Link>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
