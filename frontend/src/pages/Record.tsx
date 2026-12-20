import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { AlertCircle, Camera, FileUp, Loader2, Mic, Pause, Play, RotateCcw, Square, Wand2 } from 'lucide-react'
import { formatSeconds, startDemoSession, startProcessing, uploadRecordingWithProgress } from '../lib/api'

type Mode = 'record' | 'upload'
type RecState = 'idle' | 'recording' | 'paused' | 'stopped'

const MAX_MB = 250  // keep equal to MAX_UPLOAD_SIZE_MB in backend/.env
const ACCEPT = 'video/mp4,video/webm,video/quicktime,video/x-matroska,audio/mpeg,audio/wav,audio/x-wav,audio/mp4,audio/x-m4a,audio/webm,audio/ogg,.mp4,.mov,.webm,.mkv,.mp3,.wav,.m4a,.ogg'

function pickMime(withVideo: boolean): string {
  const options = withVideo
    ? ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4']
    : ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']
  return options.find((m) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(m)) || ''
}

export default function Record() {
  const navigate = useNavigate()
  const [mode, setMode] = useState<Mode>('record')
  const [withVideo, setWithVideo] = useState(true)
  const [recState, setRecState] = useState<RecState>('idle')
  const [seconds, setSeconds] = useState(0)
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [title, setTitle] = useState('')
  const [cook, setCook] = useState('Dadi')
  const [language, setLanguage] = useState('hinglish')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<'' | 'uploading' | 'starting' | 'demo'>('')
  const [uploadPct, setUploadPct] = useState(0)

  const liveRef = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)

  const stopTimer = () => {
    if (timerRef.current) window.clearInterval(timerRef.current)
    timerRef.current = null
  }
  const startTimer = () => {
    stopTimer()
    timerRef.current = window.setInterval(() => setSeconds((s) => s + 1), 1000)
  }
  const stopStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
  }, [])

  useEffect(() => () => { stopTimer(); stopStream() }, [stopStream])
  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl) }, [previewUrl])

  const setPicked = (f: File | null) => {
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    setFile(f)
    setPreviewUrl(f ? URL.createObjectURL(f) : '')
  }

  const validate = (f: File): string => {
    const okType = f.type.startsWith('video/') || f.type.startsWith('audio/') || /\.(mp4|mov|webm|mkv|mp3|wav|m4a|ogg)$/i.test(f.name)
    if (!okType) return 'Please choose a video or audio recording (mp4, mov, webm, mkv, mp3, wav, m4a, ogg).'
    if (f.size === 0) return 'That file looks empty.'
    if (f.size > MAX_MB * 1024 * 1024) return `That file is larger than ${MAX_MB} MB. Try trimming or compressing it.`
    return ''
  }

  const onPick = (f: File | null) => {
    setError('')
    if (!f) return
    const problem = validate(f)
    if (problem) { setError(problem); return }
    setPicked(f)
  }

  const startRecording = async () => {
    setError('')
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('Recording is not supported in this browser. Please upload a file instead.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: withVideo ? { facingMode: 'environment' } : false })
      streamRef.current = stream
      if (liveRef.current) { liveRef.current.srcObject = stream; liveRef.current.play().catch(() => {}) }
      const mime = pickMime(withVideo)
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
      chunksRef.current = []
      rec.ondataavailable = (e) => { if (e.data.size) chunksRef.current.push(e.data) }
      rec.onstop = () => {
        const type = rec.mimeType || (withVideo ? 'video/webm' : 'audio/webm')
        const ext = type.includes('mp4') ? 'mp4' : type.includes('ogg') ? 'ogg' : 'webm'
        const blob = new Blob(chunksRef.current, { type })
        setPicked(new File([blob], `andaaz-recording-${Date.now()}.${ext}`, { type }))
        stopStream()
        stopTimer()
        setRecState('stopped')
      }
      recorderRef.current = rec
      setSeconds(0)
      rec.start(1000)
      startTimer()
      setRecState('recording')
    } catch (e) {
      stopStream()
      const denied = e instanceof DOMException && (e.name === 'NotAllowedError' || e.name === 'SecurityError')
      setError(denied ? 'Camera or microphone permission was blocked. Allow access in your browser, or upload a file instead.' : 'Could not start recording. Check that a camera/microphone is connected.')
    }
  }

  const pauseResume = () => {
    const rec = recorderRef.current
    if (!rec) return
    if (rec.state === 'recording') { rec.pause(); stopTimer(); setRecState('paused') }
    else if (rec.state === 'paused') { rec.resume(); startTimer(); setRecState('recording') }
  }
  const stopRecording = () => recorderRef.current && recorderRef.current.state !== 'inactive' && recorderRef.current.stop()
  const discard = () => { setPicked(null); setSeconds(0); setRecState('idle'); setError('') }

  const submit = async () => {
    if (!file) return
    setError('')
    try {
      setBusy('uploading'); setUploadPct(0)
      const rec = await uploadRecordingWithProgress(
        file,
        { title_hint: title.trim() || undefined, cook_name: cook.trim() || 'Dadi', language_hint: language },
        setUploadPct,
      )
      setBusy('starting')
      await startProcessing({ recording_id: rec.id, title_hint: title.trim() || undefined, cook_name: cook.trim() || 'Dadi', language_hint: language })
      navigate(`/processing/${rec.id}`)
    } catch (e) {
      setBusy('')
      setError(e instanceof Error ? e.message : 'Something went wrong while uploading.')
    }
  }

  const tryDemo = async () => {
    setError('')
    try {
      setBusy('demo')
      const rec = await startDemoSession(cook.trim() || 'Dadi')
      navigate(`/processing/${rec.id}`)
    } catch (e) {
      setBusy('')
      setError(e instanceof Error ? e.message : 'Could not start the demo session.')
    }
  }

  const isRecordingNow = recState === 'recording' || recState === 'paused'
  const hasFile = !!file && !isRecordingNow
  const isVideo = !!file && file.type.startsWith('video/')

  return (
    <div className="mx-auto max-w-3xl px-5 py-12">
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-center text-5xl font-semibold">Capture a recipe</h1>
        <p className="mt-2 text-center font-display text-2xl italic text-terracotta">Let's capture a recipe that deserves to be remembered.</p>
      </motion.div>

      <div className="mt-8 flex justify-center gap-2">
        {(['record', 'upload'] as Mode[]).map((m) => (
          <button key={m} disabled={isRecordingNow || !!busy} onClick={() => { setMode(m); setError('') }}
            className={`rounded-full px-5 py-2 text-sm font-medium transition-colors ${mode === m ? 'bg-terracotta text-white' : 'border border-sand bg-parchment text-cocoa hover:border-terracotta/50'}`}>
            {m === 'record' ? 'Record now' : 'Upload a file'}
          </button>
        ))}
      </div>

      <div className="warm-shadow mt-6 rounded-[2rem] border border-sand/70 bg-parchment p-6">
        {mode === 'record' && !hasFile && (
          <div>
            <div className="relative aspect-video overflow-hidden rounded-2xl bg-espresso">
              <video ref={liveRef} muted playsInline className={`h-full w-full object-cover ${withVideo && isRecordingNow ? '' : 'hidden'}`} />
              {!(withVideo && isRecordingNow) && (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-sand">
                  {withVideo ? <Camera size={40} /> : <Mic size={40} />}
                  <p className="text-sm">{isRecordingNow ? 'Listening…' : withVideo ? 'Your camera preview appears here' : 'Audio only recording'}</p>
                </div>
              )}
              {isRecordingNow && (
                <div className="absolute left-3 top-3 flex items-center gap-2 rounded-full bg-black/55 px-3 py-1 text-sm text-white">
                  <span className={`h-2.5 w-2.5 rounded-full bg-red-500 ${recState === 'recording' ? 'animate-pulse' : 'opacity-40'}`} />
                  {recState === 'paused' ? 'Paused' : 'Recording'} · {formatSeconds(seconds)}
                </div>
              )}
            </div>

            {recState === 'idle' && (
              <label className="mt-4 flex items-center justify-center gap-2 text-sm text-cocoa">
                <input type="checkbox" checked={withVideo} onChange={(e) => setWithVideo(e.target.checked)} className="accent-terracotta" />
                Record video too (recommended so we can read visual cues)
              </label>
            )}

            <div className="mt-5 flex justify-center gap-3">
              {recState === 'idle' && (
                <button onClick={startRecording} className="flex items-center gap-2 rounded-full bg-terracotta px-7 py-3 font-medium text-white hover:bg-terracotta-dark">
                  <span className="h-3 w-3 rounded-full bg-white" /> Start recording
                </button>
              )}
              {isRecordingNow && (
                <>
                  <button onClick={pauseResume} className="flex items-center gap-2 rounded-full border border-sand bg-cream px-6 py-3 font-medium text-cocoa hover:border-terracotta/50">
                    {recState === 'paused' ? <><Play size={16} /> Resume</> : <><Pause size={16} /> Pause</>}
                  </button>
                  <button onClick={stopRecording} className="flex items-center gap-2 rounded-full bg-espresso px-6 py-3 font-medium text-white hover:bg-black">
                    <Square size={14} /> Stop
                  </button>
                </>
              )}
            </div>
          </div>
        )}

        {mode === 'upload' && !hasFile && (
          <label
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => { e.preventDefault(); onPick(e.dataTransfer.files?.[0] ?? null) }}
            className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-sand bg-cream/60 px-6 py-16 text-center transition-colors hover:border-terracotta/60">
            <FileUp className="text-terracotta" size={36} />
            <p className="mt-3 font-display text-2xl font-semibold">Drop a cooking video or audio here</p>
            <p className="mt-1 text-sm text-taupe">mp4, mov, webm, mkv, mp3, wav, m4a · up to {MAX_MB} MB</p>
            <input type="file" accept={ACCEPT} className="hidden" onChange={(e) => onPick(e.target.files?.[0] ?? null)} />
          </label>
        )}

        {hasFile && file && (
          <div>
            <div className="overflow-hidden rounded-2xl bg-espresso">
              {isVideo
                ? <video src={previewUrl} controls className="aspect-video w-full" />
                : <div className="p-8"><audio src={previewUrl} controls className="w-full" /></div>}
            </div>
            <p className="mt-3 text-center text-sm text-taupe">{file.name} · {(file.size / 1024 / 1024).toFixed(1)} MB</p>

            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <Field label="Recipe name (optional)">
                <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Gajar Ka Halwa" className="input" />
              </Field>
              <Field label="Who is cooking?">
                <input value={cook} onChange={(e) => setCook(e.target.value)} placeholder="Dadi" className="input" />
              </Field>
              <Field label="Spoken language">
                <select value={language} onChange={(e) => setLanguage(e.target.value)} className="input">
                  <option value="hinglish">Hinglish</option>
                  <option value="hindi">Hindi</option>
                  <option value="english">English</option>
                </select>
              </Field>
            </div>

            {busy === 'uploading' && (
              <div className="mt-5">
                <div className="h-2 overflow-hidden rounded-full bg-sand"><div className="h-full rounded-full bg-terracotta transition-all" style={{ width: `${uploadPct}%` }} /></div>
                <p className="mt-1 text-center text-xs text-taupe">Uploading… {uploadPct}%</p>
              </div>
            )}

            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <button disabled={!!busy} onClick={discard} className="flex items-center gap-2 rounded-full border border-sand px-5 py-3 text-cocoa hover:border-terracotta/50 disabled:opacity-50">
                <RotateCcw size={16} /> Choose another
              </button>
              <button disabled={!!busy} onClick={submit} className="flex items-center gap-2 rounded-full bg-terracotta px-7 py-3 font-medium text-white hover:bg-terracotta-dark disabled:opacity-60">
                {busy ? <Loader2 className="animate-spin" size={16} /> : <Wand2 size={16} />}
                {busy === 'uploading' ? 'Uploading…' : busy === 'starting' ? 'Starting…' : 'Create my recipe'}
              </button>
            </div>
          </div>
        )}

        {error && (
          <div role="alert" className="mt-5 flex items-start gap-2 rounded-2xl border border-[#d9806a]/50 bg-[#fbe9e4] p-3 text-sm text-[#a23a22]">
            <AlertCircle size={18} className="mt-0.5 shrink-0" /> <span>{error}</span>
          </div>
        )}
      </div>

      <div className="mt-8 text-center">
        <p className="text-sm text-taupe">No recording handy?</p>
        <button disabled={!!busy} onClick={tryDemo} className="mt-2 inline-flex items-center gap-2 rounded-full border border-sand bg-parchment px-5 py-2.5 text-sm font-medium text-terracotta-dark hover:border-terracotta/50 disabled:opacity-50">
          {busy === 'demo' ? <Loader2 className="animate-spin" size={14} /> : <Wand2 size={14} />} Try a sample session (Dadi's Gajar Ka Halwa)
        </button>
      </div>
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block text-sm font-medium text-cocoa">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  )
}
