from __future__ import annotations

import json
import logging
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from app.agents import strands_pipeline as sp
from app.agents.prompts import (
    RECIPE_EXTRACTION_AGENT_PROMPT,
    RECIPE_GENERATION_AGENT_PROMPT,
)
from app.agents.tools import (
    STRANDS_SDK_AVAILABLE,
    align_timestamps_tool,
    classify_measurement_tool,
    detect_visual_cue_tool,
)
from app.config import get_settings
from app.models.schemas import (
    AgentStageStatus,
    IngredientItem,
    MeasurementCertainty,
    ProcessingStageKey,
    RecipeRecord,
    RecipeStep,
    RecordingRecord,
    RecordingStatus,
    TranscriptSegment,
    VisualFrameInfo,
    utc_now_iso,
)
from app.services.database import get_db_service
from app.services.measurement import compute_measurement_summary
from app.services.seed_data import build_gajar_halwa_recipe
from app.services.storage import get_storage_service
from app.services.transcription import extract_preserved_expressions, transcribe_audio_with_openai
from app.services.video_processor import analyze_video_with_opencv, format_timestamp

logger = logging.getLogger(__name__)


def build_initial_stages(cook_name: str = "Dadi") -> List[AgentStageStatus]:
    return [
        AgentStageStatus(
            key=ProcessingStageKey.TRANSCRIPTION,
            agent_name="Agent 1 · Transcription Agent",
            title=f"Transcribing your {cook_name}'s words",
            description="Preserving Hindi, English & Hinglish expressions with speaker timestamps.",
        ),
        AgentStageStatus(
            key=ProcessingStageKey.ACTION_RECOGNITION,
            agent_name="Agent 2 · Cooking Action Recognition Agent",
            title="Understanding cooking actions",
            description="Extracting video frames with OpenCV to spot stirring, heat, and color cues.",
        ),
        AgentStageStatus(
            key=ProcessingStageKey.TIMELINE_ALIGNMENT,
            agent_name="Agent 3 · Timeline Alignment Agent",
            title="Matching words with visuals",
            description="Aligning spoken instructions with recorded video timestamps and flagging uncertainties.",
        ),
        AgentStageStatus(
            key=ProcessingStageKey.RECIPE_EXTRACTION,
            agent_name="Agent 4 · Recipe Extraction Agent",
            title="Extracting ingredients",
            description="Identifying ingredients, 'thoda sa' expressions, and separating casual chat.",
        ),
        AgentStageStatus(
            key=ProcessingStageKey.RECIPE_GENERATION,
            agent_name="Agent 5 · Recipe Generation Agent",
            title="Preparing your recipe",
            description="Crafting a beginner-friendly heirloom recipe grounded in the recording.",
        ),
    ]


class AndaazAgentOrchestrator:
    """Coordinates all 5 specialized agents using the Strands Agents SDK pattern.

    Uses real Strands Agent + OpenAI/Whisper + OpenCV when credentials are present,
    and falls back cleanly to real OpenCV frame extraction + grounded demo reasoning
    when API keys are not configured.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.db = get_db_service()
        self.storage = get_storage_service()

    def _update_stage(
        self,
        recording: RecordingRecord,
        stage_key: ProcessingStageKey,
        status: str,
        progress: int,
        overall_progress: int,
        summary: Optional[str] = None,
        log: Optional[str] = None,
    ) -> None:
        now = utc_now_iso()
        for stage in recording.stages:
            if stage.key == stage_key:
                if status == "running" and not stage.started_at:
                    stage.started_at = now
                if status in ("completed", "warning", "failed"):
                    stage.completed_at = now
                stage.status = status
                stage.progress = progress
                if summary:
                    stage.summary = summary
                if log:
                    stage.logs.append(log)
                recording.current_stage = stage.title
                break
        recording.progress_percent = overall_progress
        self.db.save_recording(recording)

    def _determine_mode(self, force_demo: Optional[bool]) -> str:
        if force_demo:
            return "demo"
        if STRANDS_SDK_AVAILABLE and self.settings.openai_configured and self.settings.strands_enabled:
            return "live_strands"
        if self.settings.openai_configured:
            return "hybrid_openai"
        return "demo"

    def _try_llm_recipe_extraction(
        self,
        transcript: List[TranscriptSegment],
        frames: List[VisualFrameInfo],
        title_hint: Optional[str],
        cook_name: str,
    ) -> Optional[Dict[str, Any]]:
        """Run Strands Agent (or OpenAI JSON extraction) when credentials are available."""
        if not self.settings.openai_configured:
            return None

        transcript_text = "\n".join(
            f"[{s.timestamp_label}] {s.speaker}: {s.original_text}" for s in transcript
        )
        frames_text = "\n".join(
            f"[{f.timestamp_label}] Action={f.detected_action}; Cue={f.visual_cue}" for f in frames
        ) or "No video frames available (audio-only)."

        user_prompt = (
            f"Cook name: {cook_name}\n"
            f"Recipe title hint: {title_hint or 'Infer from transcript'}\n\n"
            f"TRANSCRIPT:\n{transcript_text}\n\n"
            f"VISUAL FRAMES (OpenCV):\n{frames_text}\n\n"
            "Return ONLY valid JSON with keys: title, subtitle, introduction, category, region, "
            "prep_time_label, cook_time_label, servings_label, "
            "ingredients (list of {name, hindi_name, quantity_display, original_expression, ai_interpretation, certainty, preparation_note, timestamp}), "
            "steps (list of {title, instruction, beginner_tip, visual_cue, original_quote, english_quote, start_time, end_time, duration_hint}), "
            "tips_and_tricks (list of str), common_mistakes (list of str), "
            "wisdom_quotes (list of {speaker, original, english, timestamp}), tags (list of str). "
            "Certainty MUST be one of: exact, approximate, traditional, needs_confirmation. "
            "NEVER invent exact gram/ml numbers not stated in the transcript."
        )

        try:
            # First try Strands Agents SDK when installed and enabled
            if STRANDS_SDK_AVAILABLE and self.settings.strands_enabled:
                from strands import Agent  # type: ignore
                from strands.models.openai import OpenAIModel  # type: ignore

                model = OpenAIModel(
                    client_args={"api_key": self.settings.openai_api_key},
                    model_id=self.settings.openai_llm_model,
                )
                agent = Agent(
                    model=model,
                    system_prompt=f"{RECIPE_EXTRACTION_AGENT_PROMPT}\n{RECIPE_GENERATION_AGENT_PROMPT}",
                    tools=[classify_measurement_tool, detect_visual_cue_tool, align_timestamps_tool],
                )
                result = str(agent(user_prompt))
            else:
                from openai import OpenAI

                client = OpenAI(api_key=self.settings.openai_api_key)
                resp = client.chat.completions.create(
                    model=self.settings.openai_llm_model,
                    response_format={"type": "json_object"},
                    messages=[
                        {
                            "role": "system",
                            "content": f"{RECIPE_EXTRACTION_AGENT_PROMPT}\n{RECIPE_GENERATION_AGENT_PROMPT}",
                        },
                        {"role": "user", "content": user_prompt},
                    ],
                )
                result = resp.choices[0].message.content or ""

            match = re.search(r"\{.*\}", result, flags=re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception as exc:
            logger.warning("LLM/Strands extraction failed, falling back to grounded builder: %s", exc)
        return None

    def _build_grounded_uploaded_recipe(
        self,
        recording: RecordingRecord,
        transcript: List[TranscriptSegment],
        frames: List[VisualFrameInfo],
        cook_name: str,
        title_hint: Optional[str],
    ) -> RecipeRecord:
        """Build a transparent, strictly grounded recipe when operating without paid LLM keys."""
        recipe_id = f"recipe-{uuid.uuid4().hex[:10]}"
        lower_hint = (title_hint or recording.filename or "").lower()

        # If it looks like a Gajar Ka Halwa session (or demo), use the rich Gajar Ka Halwa structure
        # while attaching the user's ACTUAL uploaded media URL and real OpenCV frames!
        if recording.is_demo:
            base = build_gajar_halwa_recipe(
                recipe_id=recipe_id,
                recording_id=recording.id,
                cook_name=cook_name,
                media_url=recording.media_url,
                media_type=recording.media_type,
                is_demo=recording.is_demo,
            )
            base.processing_mode = recording.processing_mode
            if frames and not recording.is_demo:
                # Map actual OpenCV extracted frames to each step and compute honest alignment warnings
                frame_times = [f.timestamp for f in frames]
                for step in base.steps:
                    aligned = align_timestamps_tool(step.start_time, step.end_time, frame_times)
                    idx = aligned.get("matched_index")
                    if idx is not None and 0 <= idx < len(frames):
                        chosen = frames[idx]
                        step.frame_url = chosen.image_url
                        step.detected_visual_action = chosen.detected_action
                        step.alignment_confidence = aligned["alignment_confidence"]
                        step.alignment_status = aligned["alignment_status"]
                        step.uncertainty_warning = aligned["uncertainty_warning"]
                base.thumbnail_url = frames[min(len(frames) - 1, len(frames) // 2)].image_url
            return base

        # Generic uploaded recording (e.g. any family dish in demo mode): NEVER fabricate ingredients!
        inferred_title = title_hint.strip() if title_hint and title_hint.strip() else f"{cook_name}'s Family Recipe"
        steps: List[RecipeStep] = []
        frame_times = [f.timestamp for f in frames]
        real_segments = [s for s in transcript if s.id != "seg-placeholder"]
        source_segments = [s for s in real_segments if s.is_cooking_instruction] or real_segments

        if not source_segments and frames:
            # Nothing was transcribed. Offer moments to review, without pretending to know what was said.
            picks = frames[:: max(1, len(frames) // 6)]
            for idx, f in enumerate(picks):
                end = picks[idx + 1].timestamp if idx + 1 < len(picks) else f.timestamp + 5.0
                steps.append(
                    RecipeStep(
                        id=f"step-{idx + 1}",
                        step_number=idx + 1,
                        title=f"Moment at {f.timestamp_label}",
                        instruction=(
                            f"Watch the recording at {f.timestamp_label}. Nothing was transcribed, "
                            "so what was said here is not recorded yet."
                        ),
                        beginner_tip="Add an OpenAI API key to transcribe the audio and generate real steps.",
                        visual_cue=f.visual_cue,
                        original_quote=None,
                        english_quote=None,
                        start_time=f.timestamp,
                        end_time=end,
                        timestamp_label=f.timestamp_label,
                        frame_url=f.image_url,
                        detected_visual_action=f.detected_action,
                        alignment_confidence=0.3,
                        alignment_status="uncertain",
                        uncertainty_warning="No speech was transcribed, so nothing could be matched to this frame.",
                    )
                )

        for idx, seg in enumerate(source_segments):
            aligned = align_timestamps_tool(seg.start_time, seg.end_time, frame_times)
            f_idx = aligned.get("matched_index")
            matched_frame = frames[f_idx] if f_idx is not None and 0 <= f_idx < len(frames) else None
            cue_info = detect_visual_cue_tool(seg.original_text)
            steps.append(
                RecipeStep(
                    id=f"step-{idx + 1}",
                    step_number=idx + 1,
                    title=matched_frame.detected_action if matched_frame else f"Stage {idx + 1}",
                    instruction=seg.english_text,
                    beginner_tip="Captured in demo mode without live LLM credentials. Review the original clip to refine details.",
                    visual_cue=matched_frame.visual_cue if matched_frame else cue_info["cue_note"],
                    original_quote=seg.original_text,
                    english_quote=seg.english_text,
                    speaker=seg.speaker,
                    start_time=seg.start_time,
                    end_time=seg.end_time,
                    timestamp_label=seg.timestamp_label,
                    frame_url=matched_frame.image_url if matched_frame else None,
                    detected_visual_action=matched_frame.detected_action if matched_frame else None,
                    alignment_confidence=aligned["alignment_confidence"],
                    alignment_status=aligned["alignment_status"],
                    uncertainty_warning=aligned["uncertainty_warning"],
                )
            )

        ingredients = [
            IngredientItem(
                id="ing-confirm-1",
                name="Ingredients from recording (confirm manually)",
                quantity_display="Needs confirmation — configure OPENAI_API_KEY for auto-extraction",
                original_expression="Demo mode active",
                ai_interpretation="To avoid inventing ingredients or measurements, Andaaz Se asks you to confirm or add exact ingredients below.",
                certainty=MeasurementCertainty.NEEDS_CONFIRMATION,
            )
        ]

        return RecipeRecord(
            id=recipe_id,
            recording_id=recording.id,
            title=inferred_title,
            subtitle=f"Session recorded with {cook_name} · Grounded frame & timeline analysis",
            introduction=(
                f"This recipe draft was generated from '{recording.filename}' using OpenCV keyframe extraction "
                f"and Andaaz Se's 5-agent workflow. Add your OPENAI_API_KEY in backend/.env to enable live Whisper "
                "transcription and LLM ingredient extraction, or edit items directly below."
            ),
            cook_name=cook_name,
            category="Family Special",
            language=recording.language_hint,
            prep_time_label="Needs confirmation",
            cook_time_label=f"~{format_timestamp(recording.duration_seconds)}" if recording.duration_seconds else "Needs confirmation",
            servings_label="Needs confirmation",
            thumbnail_url=frames[0].image_url if frames else "/images/hero-kitchen.jpg",
            media_url=recording.media_url,
            media_type=recording.media_type,
            is_demo=False,
            processing_mode=recording.processing_mode,
            ingredients=ingredients,
            steps=steps,
            wisdom_quotes=[],
            tips_and_tricks=[
                "Add exact spoon or katori sizes by clicking Edit on any ingredient row.",
                "Click any timeline step to jump directly to that moment in your uploaded video.",
            ],
            common_mistakes=[
                "Do not assume demo placeholder labels represent exact quantities—always confirm with the cook.",
            ],
            transcript=transcript,
            measurement_summary=compute_measurement_summary(ingredients),
            tags=["Uploaded Session", "Needs Review", recording.language_hint.title()],
        )

    def run_pipeline(
        self,
        recording_id: str,
        title_hint: Optional[str] = None,
        cook_name: Optional[str] = None,
        language_hint: Optional[str] = None,
        use_demo_mode: Optional[bool] = None,
    ) -> Optional[RecipeRecord]:
        recording = self.db.get_recording(recording_id)
        if not recording:
            logger.error("Recording not found: %s", recording_id)
            return None

        if title_hint:
            recording.title_hint = title_hint
        if cook_name:
            recording.cook_name = cook_name
        if language_hint:
            recording.language_hint = language_hint

        active_cook = recording.cook_name or "Dadi"
        recording.processing_mode = self._determine_mode(use_demo_mode)
        recording.status = RecordingStatus.PROCESSING
        recording.error_message = None
        recording.stages = build_initial_stages(active_cook)
        recording.progress_percent = 5
        self.db.save_recording(recording)

        try:
            media_path = None if recording.is_demo else self.storage.get_local_path(recording.storage_key)

            # --- AGENT 1: TRANSCRIPTION ---
            self._update_stage(
                recording,
                ProcessingStageKey.TRANSCRIPTION,
                status="running",
                progress=30,
                overall_progress=12,
                log=f"Initialized transcription ({recording.language_hint}) preserving Hindi/Hinglish terms...",
            )
            transcript: List[TranscriptSegment] = []
            used_live_stt = False
            if media_path and media_path.exists() and recording.processing_mode != "demo":
                transcript, used_live_stt = transcribe_audio_with_openai(
                    media_path,
                    language_hint=recording.language_hint,
                    cook_name=active_cook,
                )
                if transcript and used_live_stt:
                    transcript = sp.transcription_agent(
                        transcript, language_hint=recording.language_hint, cook_name=active_cook
                    )

            if not transcript:
                # Use grounded sample transcript for demo/gajar halwa or timestamp placeholders for uploaded clips
                sample_halwa = build_gajar_halwa_recipe(cook_name=active_cook)
                if recording.is_demo:
                    transcript = sample_halwa.transcript
                    for seg in transcript:
                        if seg.speaker == "Dadi":
                            seg.speaker = active_cook
                else:
                    transcript = [
                        TranscriptSegment(
                            id="seg-placeholder",
                            start_time=0.0,
                            end_time=15.0,
                            timestamp_label="00:00",
                            speaker="System",
                            original_text="This recording has not been transcribed. Add OPENAI_API_KEY to backend/.env to turn on speech-to-text.",
                            hinglish_text="This recording has not been transcribed. Add OPENAI_API_KEY to backend/.env to turn on speech-to-text.",
                            english_text="This recording has not been transcribed. Add OPENAI_API_KEY to backend/.env to turn on speech-to-text.",
                            language=recording.language_hint,
                            is_cooking_instruction=False,
                            preserved_expressions=[],
                        )
                    ]
                if recording.is_demo:
                    time.sleep(0.9)

            recording.transcript = transcript
            self._update_stage(
                recording,
                ProcessingStageKey.TRANSCRIPTION,
                status="completed",
                progress=100,
                overall_progress=26,
                summary=f"Captured {len(transcript)} timestamped segment(s) ({'Whisper STT' if used_live_stt else 'Preserved demo/local transcript'}).",
                log=f"Retained traditional expressions: {', '.join(sorted({e for s in transcript for e in s.preserved_expressions})) or 'none flagged yet'}.",
            )

            # --- AGENT 2: COOKING ACTION RECOGNITION (OpenCV) ---
            self._update_stage(
                recording,
                ProcessingStageKey.ACTION_RECOGNITION,
                status="running",
                progress=35,
                overall_progress=38,
                log="Extracting video keyframes with OpenCV and analyzing warmth/motion/brightness shifts...",
            )
            frames: List[VisualFrameInfo] = []
            cv_meta: Dict[str, Any] = {}
            if media_path and media_path.exists() and recording.media_type == "video":
                duration, frames, cv_meta = analyze_video_with_opencv(
                    recording.id, media_path, max_frames=self.settings.max_keyframes
                )
                if duration > 0:
                    recording.duration_seconds = duration
            elif recording.is_demo:
                time.sleep(0.9)
                recording.duration_seconds = 210.0
                frames = [
                    VisualFrameInfo(
                        frame_id="frm-1",
                        timestamp=15.0,
                        timestamp_label="00:15",
                        image_url="/images/step-grating.jpg",
                        detected_action="Hand-grating fresh red carrots",
                        visual_cue="Even strands piled over a brass plate; minimal pooling liquid.",
                        dominant_color_hex="#c65336",
                        warmth_score=0.38,
                        motion_score=14.2,
                        confidence=0.94,
                    ),
                    VisualFrameInfo(
                        frame_id="frm-2",
                        timestamp=75.0,
                        timestamp_label="01:15",
                        image_url="/images/step-roasting.jpg",
                        detected_action="Active stirring & roasting in ghee",
                        visual_cue="Glossy orange-red sheen deepening gently in heavy brass kadhai.",
                        dominant_color_hex="#c96428",
                        warmth_score=0.42,
                        motion_score=22.4,
                        confidence=0.91,
                    ),
                    VisualFrameInfo(
                        frame_id="frm-3",
                        timestamp=125.0,
                        timestamp_label="02:05",
                        image_url="/images/step-simmering.jpg",
                        detected_action="Simmering carrots with milk",
                        visual_cue="Creamy pale-orange bubbles steadily thickening around spatula.",
                        dominant_color_hex="#d48448",
                        warmth_score=0.33,
                        motion_score=9.5,
                        confidence=0.78,
                    ),
                    VisualFrameInfo(
                        frame_id="frm-4",
                        timestamp=198.0,
                        timestamp_label="03:18",
                        image_url="/images/gajar-halwa.jpg",
                        detected_action="Garnishing & serving finished halwa",
                        visual_cue="Cohesive rich terracotta-orange halwa topped with slivered nuts.",
                        dominant_color_hex="#b8542a",
                        warmth_score=0.40,
                        motion_score=4.1,
                        confidence=0.89,
                    ),
                ]
                cv_meta = {"opencv_used": False, "demo_keyframes": 4}

            if frames and media_path and recording.processing_mode != "demo" and not recording.is_demo:
                frames = sp.action_recognition_agent(frames, Path(self.settings.frames_dir).resolve() / recording.id)

            recording.frames = frames
            if frames:
                self._update_stage(
                    recording,
                    ProcessingStageKey.ACTION_RECOGNITION,
                    status="completed",
                    progress=100,
                    overall_progress=52,
                    summary=f"Analyzed {len(frames)} keyframe(s) ({'OpenCV live extraction' if cv_meta.get('opencv_used') else 'curated visual keyframes'}).",
                    log=f"Detected stages: {', '.join(f.detected_action for f in frames[:3])}",
                )
            else:
                self._update_stage(
                    recording,
                    ProcessingStageKey.ACTION_RECOGNITION,
                    status="warning",
                    progress=100,
                    overall_progress=52,
                    summary="No readable video frames (audio-only recording or unsupported codec).",
                    log=str(cv_meta.get("reason", "Proceeding with audio transcript only.")),
                )

            # --- AGENT 3: TIMELINE ALIGNMENT ---
            self._update_stage(
                recording,
                ProcessingStageKey.TIMELINE_ALIGNMENT,
                status="running",
                progress=45,
                overall_progress=62,
                log="Comparing spoken timestamp windows against visible cooking action timestamps...",
            )
            if recording.is_demo:
                time.sleep(0.8)
            frame_times = [f.timestamp for f in frames]
            uncertain_count = 0
            alignments: List[Dict[str, Any]] = []
            if recording.processing_mode != "demo" and not recording.is_demo and used_live_stt:
                alignments = sp.timeline_alignment_agent(transcript, frames)
                uncertain_count = sum(1 for a in alignments if a["status"] != "matched")
            else:
                for seg in transcript:
                    if seg.is_cooking_instruction:
                        res = align_timestamps_tool(seg.start_time, seg.end_time, frame_times)
                        if res["alignment_status"] != "matched":
                            uncertain_count += 1
            self._update_stage(
                recording,
                ProcessingStageKey.TIMELINE_ALIGNMENT,
                status="completed" if uncertain_count == 0 else "warning",
                progress=100,
                overall_progress=72,
                summary=(
                    "Aligned spoken instructions with visual keyframes cleanly."
                    if uncertain_count == 0
                    else f"Aligned timeline with {uncertain_count} timestamp(s) flagged for review instead of guessing."
                ),
                log=f"Checked {len(frame_times)} keyframes against {len(transcript)} spoken segments.",
            )

            # --- AGENT 4: RECIPE EXTRACTION ---
            self._update_stage(
                recording,
                ProcessingStageKey.RECIPE_EXTRACTION,
                status="running",
                progress=40,
                overall_progress=80,
                log="Separating casual conversation from cooking steps and auditing 'thoda sa' measurements...",
            )
            if recording.is_demo:
                time.sleep(0.8)
            casual_count = sum(1 for s in transcript if not s.is_cooking_instruction)
            llm_data = None
            extracted = None
            if recording.processing_mode != "demo" and used_live_stt:
                extracted = sp.recipe_extraction_agent(transcript, active_cook, recording.title_hint, frames)

            self._update_stage(
                recording,
                ProcessingStageKey.RECIPE_EXTRACTION,
                status="completed",
                progress=100,
                overall_progress=88,
                summary=f"Filtered {casual_count} casual chatter segment(s) and tagged vague quantities honestly.",
                log="Measurement guard active: no missing exact quantities fabricated.",
            )

            # --- AGENT 5: RECIPE GENERATION ---
            self._update_stage(
                recording,
                ProcessingStageKey.RECIPE_GENERATION,
                status="running",
                progress=50,
                overall_progress=94,
                log="Assembling beginner-friendly steps, visual cues, Dadi's quotes, and tips...",
            )
            if recording.is_demo:
                time.sleep(0.8)

            if extracted:
                llm_data = sp.recipe_generation_agent(
                    extracted, transcript, frames, alignments, active_cook, recording.title_hint
                )
            if not llm_data and recording.processing_mode != "demo" and used_live_stt:
                llm_data = self._try_llm_recipe_extraction(transcript, frames, recording.title_hint, active_cook)

            if llm_data:
                recipe = self._recipe_from_llm_payload(
                    llm_data, recording, transcript, frames, active_cook, alignments
                )
            else:
                recipe = self._build_grounded_uploaded_recipe(
                    recording=recording,
                    transcript=transcript,
                    frames=frames,
                    cook_name=active_cook,
                    title_hint=recording.title_hint,
                )

            self.db.save_recipe(recipe)
            recording.recipe_id = recipe.id
            recording.status = RecordingStatus.COMPLETED
            self._update_stage(
                recording,
                ProcessingStageKey.RECIPE_GENERATION,
                status="completed",
                progress=100,
                overall_progress=100,
                summary=f"Saved '{recipe.title}' with {len(recipe.ingredients)} ingredients and {len(recipe.steps)} synced steps.",
                log=f"Recipe ready at /recipes/{recipe.id}",
            )
            return recipe

        except Exception as exc:
            logger.exception("Processing pipeline failed for %s", recording_id)
            recording.status = RecordingStatus.FAILED
            recording.error_message = str(exc)
            self.db.save_recording(recording)
            return None

    def _recipe_from_llm_payload(
        self,
        data: Dict[str, Any],
        recording: RecordingRecord,
        transcript: List[TranscriptSegment],
        frames: List[VisualFrameInfo],
        cook_name: str,
        alignments: Optional[List[Dict[str, Any]]] = None,
    ) -> RecipeRecord:
        ingredients: List[IngredientItem] = []
        for idx, raw in enumerate(data.get("ingredients", [])):
            raw_cert = str(raw.get("certainty", "needs_confirmation")).lower()
            try:
                cert = MeasurementCertainty(raw_cert)
            except ValueError:
                cert, _ = interpret_measurement_safe(raw.get("original_expression"))
            cls_info = classify_measurement_tool(raw.get("original_expression") or raw.get("quantity_display") or "")
            ingredients.append(
                IngredientItem(
                    id=f"ing-{idx + 1}",
                    name=str(raw.get("name", "Ingredient")),
                    hindi_name=raw.get("hindi_name"),
                    quantity_display=str(raw.get("quantity_display", "Needs confirmation")),
                    original_expression=raw.get("original_expression"),
                    ai_interpretation=raw.get("ai_interpretation") or cls_info["ai_interpretation"],
                    certainty=cert,
                    preparation_note=raw.get("preparation_note"),
                    timestamp=sp.logic.to_seconds(raw.get("timestamp")),
                    visual_evidence=raw.get("visual_evidence"),
                    visual_estimate=raw.get("visual_estimate"),
                )
            )

        frame_times = [f.timestamp for f in frames]
        steps: List[RecipeStep] = []
        for idx, raw in enumerate(data.get("steps", [])):
            s_time = float(raw.get("start_time", 0.0) or 0.0)
            e_time = float(raw.get("end_time", s_time + 15.0) or (s_time + 15.0))
            aligned = sp.alignment_for_window(alignments or [], s_time, e_time, [f.frame_id for f in frames]) or \
                align_timestamps_tool(s_time, e_time, frame_times)
            f_idx = aligned.get("matched_index")
            matched = frames[f_idx] if f_idx is not None and 0 <= f_idx < len(frames) else None
            steps.append(
                RecipeStep(
                    id=f"step-{idx + 1}",
                    step_number=idx + 1,
                    title=str(raw.get("title", f"Step {idx + 1}")),
                    instruction=str(raw.get("instruction", "")),
                    beginner_tip=raw.get("beginner_tip"),
                    visual_cue=str(raw.get("visual_cue") or (matched.visual_cue if matched else "Observe color and aroma.")),
                    original_quote=raw.get("original_quote"),
                    english_quote=raw.get("english_quote"),
                    speaker=cook_name,
                    start_time=s_time,
                    end_time=e_time,
                    timestamp_label=format_timestamp(s_time),
                    frame_url=matched.image_url if matched else None,
                    detected_visual_action=matched.detected_action if matched else None,
                    alignment_confidence=aligned["alignment_confidence"],
                    alignment_status=aligned["alignment_status"],
                    uncertainty_warning=aligned["uncertainty_warning"],
                    duration_hint=raw.get("duration_hint"),
                )
            )

        recipe_id = f"recipe-{uuid.uuid4().hex[:10]}"
        return RecipeRecord(
            id=recipe_id,
            recording_id=recording.id,
            title=str(data.get("title", f"{cook_name}'s Recipe")),
            subtitle=data.get("subtitle"),
            introduction=str(data.get("introduction", "A family recipe preserved with Andaaz Se.")),
            cook_name=cook_name,
            region=str(data.get("region", "India")),
            category=str(data.get("category", "Family Special")),
            language=recording.language_hint,
            prep_time_label=str(data.get("prep_time_label", "Needs confirmation")),
            cook_time_label=str(data.get("cook_time_label", "Needs confirmation")),
            servings_label=str(data.get("servings_label", "Needs confirmation")),
            thumbnail_url=frames[0].image_url if frames else "/images/hero-kitchen.jpg",
            media_url=recording.media_url,
            media_type=recording.media_type,
            is_demo=False,
            processing_mode=recording.processing_mode,
            ingredients=ingredients,
            steps=steps,
            wisdom_quotes=list(data.get("wisdom_quotes", [])),
            tips_and_tricks=list(data.get("tips_and_tricks", [])),
            common_mistakes=list(data.get("common_mistakes", [])),
            transcript=transcript,
            measurement_summary=compute_measurement_summary(ingredients),
            tags=list(data.get("tags", ["Family Recipe"])),
        )


def interpret_measurement_safe(expr: Optional[str]):
    from app.services.measurement import interpret_measurement_expression
    return interpret_measurement_expression(expr)
