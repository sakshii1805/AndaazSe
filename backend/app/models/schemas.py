from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MeasurementCertainty(str, Enum):
    EXACT = "exact"
    APPROXIMATE = "approximate"
    TRADITIONAL = "traditional"
    NEEDS_CONFIRMATION = "needs_confirmation"


class ProcessingStageKey(str, Enum):
    TRANSCRIPTION = "transcription"
    ACTION_RECOGNITION = "action_recognition"
    TIMELINE_ALIGNMENT = "timeline_alignment"
    RECIPE_EXTRACTION = "recipe_extraction"
    RECIPE_GENERATION = "recipe_generation"


class RecordingStatus(str, Enum):
    UPLOADED = "uploaded"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class TranscriptSegment(BaseModel):
    id: str
    start_time: float
    end_time: float
    timestamp_label: str
    speaker: str = "Dadi"
    original_text: str
    hinglish_text: Optional[str] = None
    english_text: str
    language: str = "hinglish"
    is_cooking_instruction: bool = True
    preserved_expressions: List[str] = Field(default_factory=list)


class VisualFrameInfo(BaseModel):
    frame_id: str
    timestamp: float
    timestamp_label: str
    image_url: str
    detected_action: str
    visual_cue: str
    dominant_color_hex: Optional[str] = None
    warmth_score: Optional[float] = None
    motion_score: Optional[float] = None
    confidence: float = 0.85
    gesture: Optional[str] = None  # e.g. pinching fingers over the pan
    gesture_evidence: str = "none"  # none | weak | strong
    observed_amount: Optional[str] = None  # qualitative only, kept for strong evidence


class AgentStageStatus(BaseModel):
    key: ProcessingStageKey
    agent_name: str
    title: str
    description: str
    status: str = "pending"  # pending | running | completed | warning | failed
    progress: int = 0
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    summary: Optional[str] = None
    logs: List[str] = Field(default_factory=list)


class RecordingRecord(BaseModel):
    id: str
    filename: str
    content_type: str
    media_type: str  # video | audio
    size_bytes: int
    duration_seconds: Optional[float] = None
    storage_backend: str = "local"  # s3 | local
    storage_key: str
    media_url: str
    title_hint: Optional[str] = None
    cook_name: str = "Dadi"
    language_hint: str = "hinglish"
    is_demo: bool = False
    status: RecordingStatus = RecordingStatus.UPLOADED
    progress_percent: int = 0
    current_stage: Optional[str] = None
    processing_mode: str = "demo"  # live_strands | hybrid_openai | demo
    error_message: Optional[str] = None
    recipe_id: Optional[str] = None
    stages: List[AgentStageStatus] = Field(default_factory=list)
    transcript: List[TranscriptSegment] = Field(default_factory=list)
    frames: List[VisualFrameInfo] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class IngredientItem(BaseModel):
    id: str
    name: str
    hindi_name: Optional[str] = None
    quantity_display: str
    original_expression: Optional[str] = None
    ai_interpretation: Optional[str] = None
    certainty: MeasurementCertainty = MeasurementCertainty.NEEDS_CONFIRMATION
    confirmed_by_user: bool = False
    user_note: Optional[str] = None
    preparation_note: Optional[str] = None
    timestamp: Optional[float] = None
    visual_evidence: Optional[str] = None  # what the video shows (gesture) when the amount was not stated
    visual_estimate: Optional[str] = None  # qualitative estimate, only with strong evidence; never auto-applied


class RecipeStep(BaseModel):
    id: str
    step_number: int
    title: str
    instruction: str
    beginner_tip: Optional[str] = None
    visual_cue: str
    original_quote: Optional[str] = None
    english_quote: Optional[str] = None
    speaker: str = "Dadi"
    start_time: float = 0.0
    end_time: float = 15.0
    timestamp_label: str = "00:00"
    frame_url: Optional[str] = None
    detected_visual_action: Optional[str] = None
    alignment_confidence: float = 0.9
    alignment_status: str = "matched"  # matched | partial | uncertain
    uncertainty_warning: Optional[str] = None
    verified_by_user: bool = False
    duration_hint: Optional[str] = None


class RecipeRecord(BaseModel):
    id: str
    recording_id: Optional[str] = None
    title: str
    subtitle: Optional[str] = None
    introduction: str
    cook_name: str = "Dadi"
    family_relation: str = "Grandmother"
    region: str = "North India"
    category: str = "Dessert"
    language: str = "hinglish"
    prep_time_minutes: Optional[int] = None
    cook_time_minutes: Optional[int] = None
    prep_time_label: str = "Needs confirmation"
    cook_time_label: str = "Needs confirmation"
    servings_label: str = "4–6 servings (approx.)"
    difficulty: str = "Beginner-friendly"
    thumbnail_url: Optional[str] = None
    media_url: Optional[str] = None
    media_type: str = "video"
    is_demo: bool = False
    processing_mode: str = "demo"
    ingredients: List[IngredientItem] = Field(default_factory=list)
    steps: List[RecipeStep] = Field(default_factory=list)
    wisdom_quotes: List[Dict[str, str]] = Field(default_factory=list)
    tips_and_tricks: List[str] = Field(default_factory=list)
    common_mistakes: List[str] = Field(default_factory=list)
    transcript: List[TranscriptSegment] = Field(default_factory=list)
    measurement_summary: Dict[str, int] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    share_token: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class ProcessRecordingRequest(BaseModel):
    recording_id: str
    title_hint: Optional[str] = None
    cook_name: Optional[str] = None
    language_hint: Optional[str] = None
    use_demo_mode: Optional[bool] = None


class DemoSessionRequest(BaseModel):
    dish_key: str = "gajar_ka_halwa"
    cook_name: str = "Dadi"


class RecipeUpdateRequest(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    introduction: Optional[str] = None
    cook_name: Optional[str] = None
    region: Optional[str] = None
    category: Optional[str] = None
    prep_time_label: Optional[str] = None
    cook_time_label: Optional[str] = None
    servings_label: Optional[str] = None
    ingredients: Optional[List[IngredientItem]] = None
    steps: Optional[List[RecipeStep]] = None
    tips_and_tricks: Optional[List[str]] = None
    common_mistakes: Optional[List[str]] = None
    tags: Optional[List[str]] = None


class HealthResponse(BaseModel):
    status: str = "ok"
    app_name: str
    storage_backend: str
    database_backend: str
    ai_mode: str
    strands_sdk_available: bool
    opencv_available: bool
    openai_configured: bool
    s3_configured: bool
    mongo_configured: bool
    extra: Dict[str, Any] = Field(default_factory=dict)


class SubstituteOption(BaseModel):
    name: str
    ratio: str
    flavor_impact: str = ""
    where_to_find: str = ""
    match: str = "workable"  # close | workable | last_resort
    tags: List[str] = Field(default_factory=list)  # vegan, dairy_free, gluten_free, nut_free
    notes: Optional[str] = None
    easy_to_find: Optional[bool] = None  # None when no region was given
    source: str = "curated"  # curated | ai


class SubstituteResponse(BaseModel):
    ingredient_id: str
    ingredient_name: str
    matched_as: Optional[str] = None
    region: Optional[str] = None
    dietary: List[str] = Field(default_factory=list)
    source: str = "none"  # curated | ai | none
    quantity_note: str
    heads_up: Optional[str] = None
    substitutes: List[SubstituteOption] = Field(default_factory=list)
