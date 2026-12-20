from __future__ import annotations

from typing import Any, Dict, List

# Attempt to register real Strands @tool decorator if strands-agents SDK is installed.
try:
    from strands import tool as strands_tool  # type: ignore

    STRANDS_SDK_AVAILABLE = True
except Exception:
    STRANDS_SDK_AVAILABLE = False

    def strands_tool(fn):  # type: ignore
        return fn


from app.services.measurement import detect_visual_cue_note, interpret_measurement_expression


@strands_tool
def classify_measurement_tool(expression: str) -> Dict[str, Any]:
    """Classify a spoken Hindi/Hinglish/English measurement expression without inventing exact quantities."""
    certainty, explanation = interpret_measurement_expression(expression)
    return {
        "original_expression": expression,
        "certainty": certainty.value,
        "ai_interpretation": explanation,
    }


@strands_tool
def detect_visual_cue_tool(instruction_text: str) -> Dict[str, Any]:
    """Detect implicit visual/sensory cooking cues such as 'colour change', 'khushboo', or 'achhe se bhuno'."""
    cue = detect_visual_cue_note(instruction_text)
    return {
        "instruction_text": instruction_text,
        "has_sensory_cue": cue is not None,
        "cue_note": cue or "Observe the corresponding video frame to confirm the stage.",
    }


@strands_tool
def align_timestamps_tool(
    speech_start: float,
    speech_end: float,
    frame_timestamps: List[float],
) -> Dict[str, Any]:
    """Match a spoken instruction timestamp window against available video frame timestamps."""
    if not frame_timestamps:
        return {
            "matched_index": None,
            "alignment_confidence": 0.45,
            "alignment_status": "uncertain",
            "uncertainty_warning": "No video frames available (audio-only recording or unreadable codec). Confirm visual cues manually.",
        }

    midpoint = (speech_start + speech_end) / 2.0
    best_idx = min(range(len(frame_timestamps)), key=lambda i: abs(frame_timestamps[i] - midpoint))
    delta = abs(frame_timestamps[best_idx] - midpoint)

    if delta <= 8.0:
        return {
            "matched_index": best_idx,
            "alignment_confidence": round(max(0.84, 0.96 - delta * 0.012), 2),
            "alignment_status": "matched",
            "uncertainty_warning": None,
        }
    if delta <= 18.0:
        return {
            "matched_index": best_idx,
            "alignment_confidence": round(max(0.68, 0.82 - (delta - 8.0) * 0.012), 2),
            "alignment_status": "partial",
            "uncertainty_warning": f"Nearest video keyframe is {delta:.0f}s away from this spoken instruction. Verify the exact cooking moment in the recording.",
        }
    return {
        "matched_index": best_idx,
        "alignment_confidence": 0.54,
        "alignment_status": "uncertain",
        "uncertainty_warning": f"Spoken timing and nearest visible frame differ by {delta:.0f}s. Do not assume they show the same action without checking the clip.",
    }
