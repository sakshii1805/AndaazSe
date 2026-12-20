import type {
  HealthResponse,
  IngredientItem,
  RecipeRecord,
  RecipeStep,
  RecordingRecord,
  SubstituteResponse,
} from '../types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export function resolveMediaUrl(url?: string | null): string {
  if (!url) return ''
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('/images/')) {
    return url
  }
  return `${API_BASE}${url}`
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (data?.detail) detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`)
  return handleJson<HealthResponse>(res)
}

export async function listRecipes(params?: {
  search?: string
  category?: string
  cook_name?: string
  language?: string
}): Promise<RecipeRecord[]> {
  const query = new URLSearchParams()
  if (params?.search) query.set('search', params.search)
  if (params?.category && params.category !== 'All') query.set('category', params.category)
  if (params?.cook_name && params.cook_name !== 'All') query.set('cook_name', params.cook_name)
  if (params?.language && params.language !== 'All') query.set('language', params.language)
  const qs = query.toString()
  const res = await fetch(`${API_BASE}/api/recipes${qs ? `?${qs}` : ''}`)
  return handleJson<RecipeRecord[]>(res)
}

export async function getRecipe(id: string): Promise<RecipeRecord> {
  const res = await fetch(`${API_BASE}/api/recipes/${encodeURIComponent(id)}`)
  return handleJson<RecipeRecord>(res)
}

export async function updateRecipe(
  id: string,
  payload: Partial<{
    title: string
    subtitle: string
    introduction: string
    cook_name: string
    region: string
    category: string
    prep_time_label: string
    cook_time_label: string
    servings_label: string
    ingredients: IngredientItem[]
    steps: RecipeStep[]
    tips_and_tricks: string[]
    common_mistakes: string[]
    tags: string[]
  }>,
): Promise<RecipeRecord> {
  const res = await fetch(`${API_BASE}/api/recipes/${encodeURIComponent(id)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return handleJson<RecipeRecord>(res)
}

export async function deleteRecipe(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/recipes/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  })
  await handleJson<{ deleted: boolean }>(res)
}

export async function exportRecipePdf(id: string, fallbackTitle: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/recipes/${encodeURIComponent(id)}/export`, {
    method: 'POST',
  })
  if (!res.ok) {
    throw new Error('Could not export recipe PDF.')
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  const slug = fallbackTitle.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '') || 'recipe'
  a.download = `${slug}.pdf`
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

export async function shareRecipe(id: string): Promise<{ share_path: string; share_token: string }> {
  const res = await fetch(`${API_BASE}/api/recipes/${encodeURIComponent(id)}/share`, {
    method: 'POST',
  })
  return handleJson<{ share_path: string; share_token: string }>(res)
}

export function uploadRecordingWithProgress(
  file: File,
  meta: { title_hint?: string; cook_name: string; language_hint: string },
  onProgress: (percent: number) => void,
): Promise<RecordingRecord> {
  return new Promise((resolve, reject) => {
    const formData = new FormData()
    formData.append('file', file)
    if (meta.title_hint) formData.append('title_hint', meta.title_hint)
    formData.append('cook_name', meta.cook_name)
    formData.append('language_hint', meta.language_hint)

    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}/api/recordings/upload`)

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable) {
        onProgress(Math.round((evt.loaded / evt.total) * 100))
      }
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as RecordingRecord)
        } catch {
          reject(new Error('Invalid server response after upload.'))
        }
      } else {
        try {
          const body = JSON.parse(xhr.responseText)
          reject(new Error(body?.detail || `Upload failed (${xhr.status})`))
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`))
        }
      }
    }
    xhr.onerror = () => reject(new Error('Network error while uploading recording.'))
    xhr.send(formData)
  })
}

export async function startProcessing(payload: {
  recording_id: string
  title_hint?: string
  cook_name?: string
  language_hint?: string
  use_demo_mode?: boolean
}): Promise<RecordingRecord> {
  const res = await fetch(`${API_BASE}/api/recordings/process`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return handleJson<RecordingRecord>(res)
}

export async function startDemoSession(cookName = 'Dadi'): Promise<RecordingRecord> {
  const res = await fetch(`${API_BASE}/api/recordings/demo-session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dish_key: 'gajar_ka_halwa', cook_name: cookName }),
  })
  return handleJson<RecordingRecord>(res)
}

export async function getRecordingStatus(id: string): Promise<RecordingRecord> {
  const res = await fetch(`${API_BASE}/api/recordings/${encodeURIComponent(id)}/status`)
  return handleJson<RecordingRecord>(res)
}

export function formatSeconds(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds))
  const m = Math.floor(total / 60)
  const s = total % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

export async function getSubstitutes(
  recipeId: string,
  ingredientId: string,
  region: string,
  dietary: string[],
): Promise<SubstituteResponse> {
  const params = new URLSearchParams()
  if (region) params.set('region', region)
  dietary.forEach((d) => params.append('dietary', d))
  const qs = params.toString()
  const res = await fetch(
    `${API_BASE}/api/recipes/${encodeURIComponent(recipeId)}/ingredients/${encodeURIComponent(ingredientId)}/substitutes${qs ? `?${qs}` : ''}`,
  )
  return handleJson<SubstituteResponse>(res)
}

export async function getSharedRecipe(token: string): Promise<RecipeRecord> {
  const res = await fetch(`${API_BASE}/api/recipes/shared/${encodeURIComponent(token)}`)
  return handleJson<RecipeRecord>(res)
}

export function attachRecipeMedia(
  recipeId: string,
  file: File,
  onProgress: (percent: number) => void,
): Promise<RecipeRecord> {
  return new Promise((resolve, reject) => {
    const formData = new FormData()
    formData.append('file', file)
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}/api/recipes/${encodeURIComponent(recipeId)}/media`)
    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable) onProgress(Math.round((evt.loaded / evt.total) * 100))
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as RecipeRecord)
        } catch {
          reject(new Error('Invalid server response after upload.'))
        }
      } else {
        try {
          const body = JSON.parse(xhr.responseText)
          reject(new Error(body?.detail || `Upload failed (${xhr.status})`))
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`))
        }
      }
    }
    xhr.onerror = () => reject(new Error('Network error while uploading the recording.'))
    xhr.send(formData)
  })
}
