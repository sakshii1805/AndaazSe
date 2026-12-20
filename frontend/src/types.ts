export type MeasurementCertainty =
  | 'exact'
  | 'approximate'
  | 'traditional'
  | 'needs_confirmation'

export type RecordingStatus =
  | 'uploaded'
  | 'queued'
  | 'processing'
  | 'completed'
  | 'failed'

export interface TranscriptSegment {
  id: string
  start_time: number
  end_time: number
  timestamp_label: string
  speaker: string
  original_text: string
  hinglish_text?: string | null
  english_text: string
  language: string
  is_cooking_instruction: boolean
  preserved_expressions: string[]
}

export interface VisualFrameInfo {
  frame_id: string
  timestamp: number
  timestamp_label: string
  image_url: string
  detected_action: string
  visual_cue: string
  dominant_color_hex?: string | null
  warmth_score?: number | null
  motion_score?: number | null
  confidence: number
}

export interface AgentStageStatus {
  key: string
  agent_name: string
  title: string
  description: string
  status: 'pending' | 'running' | 'completed' | 'warning' | 'failed'
  progress: number
  started_at?: string | null
  completed_at?: string | null
  summary?: string | null
  logs: string[]
}

export interface RecordingRecord {
  id: string
  filename: string
  content_type: string
  media_type: 'video' | 'audio'
  size_bytes: number
  duration_seconds?: number | null
  storage_backend: string
  storage_key: string
  media_url: string
  title_hint?: string | null
  cook_name: string
  language_hint: string
  is_demo: boolean
  status: RecordingStatus
  progress_percent: number
  current_stage?: string | null
  processing_mode: string
  error_message?: string | null
  recipe_id?: string | null
  stages: AgentStageStatus[]
  transcript: TranscriptSegment[]
  frames: VisualFrameInfo[]
  created_at: string
  updated_at: string
}

export interface IngredientItem {
  id: string
  name: string
  hindi_name?: string | null
  quantity_display: string
  original_expression?: string | null
  ai_interpretation?: string | null
  certainty: MeasurementCertainty
  confirmed_by_user: boolean
  user_note?: string | null
  preparation_note?: string | null
  timestamp?: number | null
  visual_evidence?: string | null
  visual_estimate?: string | null
}

export interface RecipeStep {
  id: string
  step_number: number
  title: string
  instruction: string
  beginner_tip?: string | null
  visual_cue: string
  original_quote?: string | null
  english_quote?: string | null
  speaker: string
  start_time: number
  end_time: number
  timestamp_label: string
  frame_url?: string | null
  detected_visual_action?: string | null
  alignment_confidence: number
  alignment_status: 'matched' | 'partial' | 'uncertain'
  uncertainty_warning?: string | null
  verified_by_user?: boolean
  duration_hint?: string | null
}

export interface WisdomQuote {
  speaker: string
  original: string
  english: string
  timestamp: string
}

export interface RecipeRecord {
  id: string
  recording_id?: string | null
  title: string
  subtitle?: string | null
  introduction: string
  cook_name: string
  family_relation: string
  region: string
  category: string
  language: string
  prep_time_minutes?: number | null
  cook_time_minutes?: number | null
  prep_time_label: string
  cook_time_label: string
  servings_label: string
  difficulty: string
  thumbnail_url?: string | null
  media_url?: string | null
  media_type: string
  is_demo: boolean
  processing_mode: string
  ingredients: IngredientItem[]
  steps: RecipeStep[]
  wisdom_quotes: WisdomQuote[]
  tips_and_tricks: string[]
  common_mistakes: string[]
  transcript: TranscriptSegment[]
  measurement_summary: Record<string, number>
  tags: string[]
  share_token?: string | null
  created_at: string
  updated_at: string
}

export interface HealthResponse {
  status: string
  app_name: string
  storage_backend: string
  database_backend: string
  ai_mode: string
  strands_sdk_available: boolean
  opencv_available: boolean
  openai_configured: boolean
  s3_configured: boolean
  mongo_configured: boolean
}

export interface SubstituteOption {
  name: string
  ratio: string
  flavor_impact: string
  where_to_find: string
  match: 'close' | 'workable' | 'last_resort'
  tags: string[]
  notes?: string | null
  easy_to_find?: boolean | null
  source: 'curated' | 'ai'
}

export interface SubstituteResponse {
  ingredient_id: string
  ingredient_name: string
  matched_as?: string | null
  region?: string | null
  dietary: string[]
  source: 'curated' | 'ai' | 'none'
  quantity_note: string
  heads_up?: string | null
  substitutes: SubstituteOption[]
}
