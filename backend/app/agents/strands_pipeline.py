"""The five Andaaz Se agents.

Each agent is a Strands `Agent` with its own system prompt, and every agent has a
deterministic safety net: if the model returns nothing usable, the input passes through
unchanged. Model output is always *verified* (see agent_logic) before it is trusted.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.agents import agent_logic as logic
from app.agents.llm import run_json_agent
from app.agents.prompts import (
    ACTION_RECOGNITION_AGENT_PROMPT,
    RECIPE_EXTRACTION_AGENT_PROMPT,
    RECIPE_GENERATION_AGENT_PROMPT,
    TIMELINE_ALIGNMENT_AGENT_PROMPT,
    TRANSCRIPTION_AGENT_PROMPT,
)

logger = logging.getLogger(__name__)

JSON_ONLY = " Reply with ONLY a JSON object, no prose."


def alignment_for_window(alignments, start, end, frame_ids):
    return logic.alignment_for_window(alignments, start, end, frame_ids)


def _measurement_tools() -> list:
    try:
        from app.agents.tools import classify_measurement_tool, detect_visual_cue_tool

        return [classify_measurement_tool, detect_visual_cue_tool]
    except Exception:  # tools need the full app; absent in isolated tests
        return []


def _fmt(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


# ------------------------------------------------------------ Agent 1: Transcription
def transcription_agent(segments: List[Any], language_hint: str = "hinglish", cook_name: str = "Dadi") -> List[Any]:
    """Whisper gives raw timestamped text. This agent adds what Whisper cannot:
    a Roman-script Hinglish rendering, an English gloss, speaker labels and a
    cooking-instruction vs. chatter flag. original_text is never modified."""
    by_id = {s.id: s for s in segments}
    system = (
        TRANSCRIPTION_AGENT_PROMPT
        + "\nYou receive Whisper segments. For each, return: hinglish_text (same words in Roman script, "
        "keep every cooking expression exactly), english_text (faithful English gloss; keep terms like "
        "'thoda sa' in quotes), is_cooking_instruction (false for greetings, stories, scolding, small talk), "
        "and speaker (use '" + cook_name + "' unless the words clearly show a different person, e.g. a child "
        "asking a question; then use 'Other'). Never add, drop or reorder content." + JSON_ONLY
    )
    for batch in logic.chunked(list(segments), 30):
        payload = [{"id": s.id, "time": s.timestamp_label, "text": s.original_text} for s in batch]
        prompt = 'Return {"segments":[{"id","hinglish_text","english_text","is_cooking_instruction","speaker"}]} for:\n' + json.dumps(payload, ensure_ascii=False)
        data = run_json_agent("transcription", system, prompt)
        for item in (data or {}).get("segments", []) if isinstance(data, dict) else []:
            seg = by_id.get(item.get("id"))
            if not seg:
                continue
            if str(item.get("hinglish_text") or "").strip():
                seg.hinglish_text = str(item["hinglish_text"]).strip()
            if str(item.get("english_text") or "").strip():
                seg.english_text = str(item["english_text"]).strip()
            if isinstance(item.get("is_cooking_instruction"), bool):
                seg.is_cooking_instruction = item["is_cooking_instruction"]
            speaker = str(item.get("speaker") or "").strip()
            if speaker and len(speaker) <= 30:
                seg.speaker = speaker
    return segments


# ------------------------------------------------- Agent 2: Cooking action recognition
def action_recognition_agent(frames: List[Any], frames_dir: Path) -> List[Any]:
    """Look at the real keyframes (vision model) and describe only what is visible.
    OpenCV warmth/motion metrics are passed along as hints and kept on the frame."""
    by_id = {f.frame_id: f for f in frames}
    for batch in logic.chunked(list(frames), 4):
        images: List[bytes] = []
        lines: List[str] = []
        for f in batch:
            path = frames_dir / Path(f.image_url).name
            if not path.exists():
                continue
            images.append(path.read_bytes())
            lines.append(
                f"Image {len(images)} = frame_id {f.frame_id} at {f.timestamp_label} "
                f"(OpenCV hints: warmth={f.warmth_score}, motion={f.motion_score})"
            )
        if not images:
            continue
        system = ACTION_RECOGNITION_AGENT_PROMPT + (
            "\nFor each image give detected_action (short phrase), visual_cue (what the food looks like: colour, "
            "texture, bubbles, steam) and confidence 0-1. If the image is dark, blurry or shows no cooking, say "
            "so with confidence below 0.3. Do not name ingredients you cannot see. "
            "Also report hand gestures: gesture (plain words, e.g. 'pinching two fingers over the pan', "
            "'tipping a spoon of ghee', or null if no hand gesture about an amount is visible), gesture_evidence "
            "('none', 'weak' or 'strong'; strong only if the amount is clearly visible, such as a full spoon held "
            "over the pan), and observed_amount (a qualitative phrase like 'one heaped spoon', only for strong "
            "evidence, otherwise null). Never give grams, millilitres or spoon counts as numbers." + JSON_ONLY
        )
        prompt = 'Return {"frames":[{"frame_id","detected_action","visual_cue","confidence","gesture","gesture_evidence","observed_amount"}]}.\n' + "\n".join(lines)
        data = run_json_agent("action_recognition", system, prompt, images=images)
        for item in (data or {}).get("frames", []) if isinstance(data, dict) else []:
            f = by_id.get(item.get("frame_id"))
            try:
                conf = float(item.get("confidence"))
            except (TypeError, ValueError):
                continue
            if not f or conf < 0.3:
                continue  # keep the OpenCV description when the vision model is unsure
            if str(item.get("detected_action") or "").strip():
                f.detected_action = str(item["detected_action"]).strip()
            if str(item.get("visual_cue") or "").strip():
                f.visual_cue = str(item["visual_cue"]).strip()
            f.confidence = round(min(conf, 0.95), 2)
            gesture = str(item.get("gesture") or "").strip()
            evidence = str(item.get("gesture_evidence") or "none").lower()
            if gesture and evidence in ("weak", "strong"):
                f.gesture, f.gesture_evidence = gesture[:140], evidence
                f.observed_amount = logic.sanitize_observed_amount(item.get("observed_amount")) if evidence == "strong" else None
    return frames


# --------------------------------------------------------- Agent 3: Timeline alignment
def timeline_alignment_agent(transcript: List[Any], frames: List[Any]) -> List[Dict[str, Any]]:
    """Match each spoken instruction to a frame. The agent judges whether the words and the
    picture describe the same action; timing and frame quality then cap the confidence."""
    instructions = [s for s in transcript if s.is_cooking_instruction]
    if not frames:
        return [
            {"segment_id": s.id, "start": s.start_time, "end": s.end_time, "frame_id": None, "confidence": 0.45,
             "status": "uncertain",
             "warning": "No video frames available (audio-only or unreadable video). Confirm visual cues manually."}
            for s in instructions
        ]

    tol = logic.frame_tolerance([f.timestamp for f in frames])
    frame_by_id = {f.frame_id: f for f in frames}
    judged: Dict[str, Dict[str, Any]] = {}

    system = TIMELINE_ALIGNMENT_AGENT_PROMPT + (
        "\nFor each instruction choose the candidate frame that shows the same action, or null if none does. "
        "semantic_match is 0-1: 1 means the picture clearly shows what was said. If the cook is talking ahead of "
        "or behind the action, lower it and explain in warning." + JSON_ONLY
    )
    for batch in logic.chunked(instructions, 12):
        payload = []
        for s in batch:
            cands = logic.nearest_frames(s.start_time, s.end_time, frames, 3)
            payload.append({
                "segment_id": s.id, "said": s.english_text, "window": f"{s.timestamp_label}-{_fmt(s.end_time)}",
                "candidates": [{"frame_id": c.frame_id, "at": c.timestamp_label, "action": c.detected_action, "cue": c.visual_cue} for c in cands],
            })
        prompt = 'Return {"alignments":[{"segment_id","frame_id","semantic_match","warning"}]} for:\n' + json.dumps(payload, ensure_ascii=False)
        data = run_json_agent("timeline_alignment", system, prompt)
        for item in (data or {}).get("alignments", []) if isinstance(data, dict) else []:
            judged[str(item.get("segment_id"))] = item

    results: List[Dict[str, Any]] = []
    for s in instructions:
        item = judged.get(s.id)
        cands = logic.nearest_frames(s.start_time, s.end_time, frames, 1)
        chosen = frame_by_id.get(str(item.get("frame_id"))) if item and item.get("frame_id") else None
        semantic: Optional[float] = None
        warning: Optional[str] = None
        if item:
            try:
                semantic = float(item.get("semantic_match"))
            except (TypeError, ValueError):
                semantic = None
            warning = (str(item["warning"]).strip() or None) if item.get("warning") else None
            if item.get("frame_id") is None:
                semantic = min(semantic if semantic is not None else 0.2, 0.2)
        chosen = chosen or (cands[0] if cands else None)
        delta = logic.window_distance(s.start_time, s.end_time, chosen.timestamp) if chosen else 999.0
        scored = logic.score_alignment(delta, tol, chosen.confidence if chosen else 0.0, semantic)
        if scored["status"] != "matched" and not warning:
            warning = (
                f"Nearest frame is {delta:.0f}s from this instruction. Check the recording to confirm."
                if delta > tol else
                "The picture and the words may not show the same action. Check the recording."
            )
        results.append({
            "segment_id": s.id, "start": s.start_time, "end": s.end_time,
            "frame_id": chosen.frame_id if chosen else None,
            "confidence": scored["confidence"], "status": scored["status"],
            "warning": None if scored["status"] == "matched" else warning,
        })
    return results


# ------------------------------------------------------- Agent 4: Recipe extraction
def recipe_extraction_agent(
    transcript: List[Any], cook_name: str, title_hint: Optional[str], frames: Optional[List[Any]] = None
) -> Optional[Dict[str, Any]]:
    """Ingredients, quantities and cooking stages, taken only from the cook's own words."""
    spoken = [s for s in transcript if s.is_cooking_instruction] or transcript
    lines = "\n".join(f"[{s.id} {s.timestamp_label}-{_fmt(s.end_time)}] {s.original_text}" for s in spoken)
    system = RECIPE_EXTRACTION_AGENT_PROMPT + (
        "\nUse the classify_measurement_tool for every vague quantity. quantity_display must repeat what was said "
        "('thoda sa', '1 katori') and may contain a number only if the cook said that number. If no amount is "
        "said, quantity_display is 'Not stated' and certainty is needs_confirmation." + JSON_ONLY
    )
    prompt = (
        f"Cook: {cook_name}. Title hint: {title_hint or 'infer from the transcript'}.\nTRANSCRIPT:\n{lines}\n\n"
        'Return {"title","dish_category","ingredients":[{"name","hindi_name","quantity_display","original_expression",'
        '"certainty","preparation_note","timestamp_seconds"}],"stages":[{"title","summary","start_time","end_time","segment_ids":[]}]}. '
        "certainty is one of exact, approximate, traditional, needs_confirmation. Times are numbers of seconds; "
        "timestamp_seconds is when the ingredient is first added or mentioned."
    )
    data = run_json_agent("recipe_extraction", system, prompt, tools=_measurement_tools())
    if not isinstance(data, dict) or not data.get("ingredients") and not data.get("stages"):
        return None
    full_text = " ".join(s.original_text for s in transcript)
    grounded = logic.ground_ingredients(data.get("ingredients") or [], full_text)
    for ing in grounded:  # the model may answer "01:10" or 70; normalise to seconds or None
        ing["timestamp"] = logic.to_seconds(ing.get("timestamp_seconds", ing.get("timestamp")))
    tol = logic.frame_tolerance([f.timestamp for f in frames]) if frames else 10.0
    data["ingredients"] = logic.link_gestures_to_ingredients(grounded, frames or [], tol)
    return data


# ------------------------------------------------------ Agent 5: Recipe generation
def recipe_generation_agent(
    extracted: Dict[str, Any],
    transcript: List[Any],
    frames: List[Any],
    alignments: List[Dict[str, Any]],
    cook_name: str,
    title_hint: Optional[str],
) -> Optional[Dict[str, Any]]:
    """Writes the beginner-friendly recipe. Ingredients come from Agent 4 verbatim, and every
    quote is checked against the transcript, so this agent cannot add or invent either."""
    seg_view = [{"id": s.id, "t": s.timestamp_label, "said": s.original_text, "english": s.english_text}
                for s in transcript if s.is_cooking_instruction][:80]
    frame_view = [{"id": f.frame_id, "t": f.timestamp_label, "action": f.detected_action, "cue": f.visual_cue} for f in frames]
    align_view = [{"segment": a["segment_id"], "frame": a["frame_id"], "status": a["status"]} for a in alignments]
    system = RECIPE_GENERATION_AGENT_PROMPT + (
        "\nWrite steps from the extracted stages. original_quote and every wisdom quote must be copied word for "
        "word from the transcript. visual_cue must come from the frames or the cook's own words; if neither shows "
        "one, write 'Check the recording at this moment.' Do not add ingredients, amounts, times or temperatures "
        "that were not stated. Use 'Needs confirmation' for unknown times. When the cook says to wait for a "
        "change before the next action ('jab colour change ho, tab doodh daalna'), the visual_cue is how the "
        "food looks in the frame just BEFORE that next action, taken from FRAMES." + JSON_ONLY
    )
    prompt = (
        f"Cook: {cook_name}. Title hint: {title_hint or ''}\nEXTRACTED:\n{json.dumps(extracted, ensure_ascii=False)}\n"
        f"TRANSCRIPT:\n{json.dumps(seg_view, ensure_ascii=False)}\nFRAMES:\n{json.dumps(frame_view, ensure_ascii=False)}\n"
        f"ALIGNMENT:\n{json.dumps(align_view)}\n\n"
        'Return {"title","subtitle","introduction","category","region","prep_time_label","cook_time_label","servings_label",'
        '"steps":[{"title","instruction","beginner_tip","visual_cue","original_quote","english_quote","start_time","end_time","duration_hint"}],'
        '"tips_and_tricks":[],"common_mistakes":[],"wisdom_quotes":[{"speaker","original","english","timestamp"}],"tags":[]}'
    )
    data = run_json_agent("recipe_generation", system, prompt)
    if not isinstance(data, dict) or not data.get("steps"):
        return None

    data["ingredients"] = extracted.get("ingredients", [])  # never regenerated
    for step in data["steps"]:
        step["original_quote"] = logic.verify_quote(step.get("original_quote"), transcript)
        if not step["original_quote"]:
            step["english_quote"] = None
    data["wisdom_quotes"] = [
        q for q in (data.get("wisdom_quotes") or []) if isinstance(q, dict) and logic.verify_quote(q.get("original"), transcript)
    ]
    return data
