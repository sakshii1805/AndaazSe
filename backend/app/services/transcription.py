from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Tuple

from app.config import get_settings
from app.models.schemas import TranscriptSegment
from app.services.video_processor import format_timestamp

logger = logging.getLogger(__name__)

PRESERVED_TOKENS = [
    "andaaz se",
    "thoda sa",
    "thodi si",
    "achhe se",
    "bhuno",
    "bhun",
    "katori",
    "swad anusaar",
    "khushboo",
    "chutki bhar",
    "mutthi",
    "gaadha",
    "tadka",
    "chammach",
    "ghee",
    "khoya",
    "mawa",
]


def extract_preserved_expressions(text: str) -> List[str]:
    low = text.lower()
    return [tok for tok in PRESERVED_TOKENS if tok in low]


def transcribe_audio_with_openai(
    audio_path: Path,
    language_hint: str = "hinglish",
    cook_name: str = "Dadi",
) -> Tuple[List[TranscriptSegment], bool]:
    """Use OpenAI Whisper API when OPENAI_API_KEY is configured.

    Preserves original spoken Hindi/Hinglish/English words and timestamps.
    """
    settings = get_settings()
    if not settings.openai_configured:
        return [], False

    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        prompt = (
            "Preserve original Hindi, Hinglish, and English cooking terms exactly as spoken, "
            "including expressions like 'andaaz se', 'thoda sa', 'achhe se', 'bhuno', 'katori', "
            "'khushboo', 'ghee', 'doodh', 'elaichi', and 'tadka'."
        )
        with audio_path.open("rb") as f:
            kwargs = {
                "model": settings.openai_whisper_model,
                "file": f,
                "response_format": "verbose_json",
                "prompt": prompt,
                "timestamp_granularities": ["segment"],
            }
            if language_hint == "hi" or language_hint == "hindi":
                kwargs["language"] = "hi"
            elif language_hint == "en" or language_hint == "english":
                kwargs["language"] = "en"

            resp = client.audio.transcriptions.create(**kwargs)

        raw_segments = getattr(resp, "segments", None) or []
        segments: List[TranscriptSegment] = []
        for idx, seg in enumerate(raw_segments):
            start = float(seg.get("start", 0.0) if isinstance(seg, dict) else getattr(seg, "start", 0.0))
            end = float(seg.get("end", start + 5.0) if isinstance(seg, dict) else getattr(seg, "end", start + 5.0))
            text = (seg.get("text", "") if isinstance(seg, dict) else getattr(seg, "text", "")).strip()
            if not text:
                continue
            segments.append(
                TranscriptSegment(
                    id=f"seg-{idx + 1}",
                    start_time=round(start, 2),
                    end_time=round(end, 2),
                    timestamp_label=format_timestamp(start),
                    speaker=cook_name,
                    original_text=text,
                    hinglish_text=text,
                    english_text=text,
                    language=language_hint,
                    is_cooking_instruction=True,
                    preserved_expressions=extract_preserved_expressions(text),
                )
            )
        if segments:
            return segments, True
    except Exception as exc:
        logger.warning("OpenAI Whisper transcription failed, using fallback transcript: %s", exc)

    return [], False
