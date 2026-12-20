"""Pure, dependency-free helpers used by the Andaaz Se agents.

Everything here is deterministic and unit-tested. The LLM agents propose; these
functions verify. That split is how we keep the "never fabricate" rule enforceable
rather than just a prompt request.
"""
from __future__ import annotations

import json
import re
import statistics
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

# --------------------------------------------------------------------------- JSON

def parse_json_block(text: str) -> Optional[Any]:
    """Extract the first JSON object/array from an LLM reply (handles ``` fences)."""
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", text).strip()
    for opener, closer in (("{", "}"), ("[", "]")):
        start = cleaned.find(opener)
        end = cleaned.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                continue
    return None


# ---------------------------------------------------------------- number grounding

_NUM_WORDS: Dict[str, float] = {
    "ek": 1, "one": 1, "two": 2, "teen": 3, "three": 3,
    "char": 4, "chaar": 4, "four": 4, "paanch": 5, "panch": 5, "five": 5,
    "chhe": 6, "che": 6, "six": 6, "saat": 7, "seven": 7, "aath": 8, "eight": 8,
    "nau": 9, "nine": 9, "das": 10, "ten": 10,
    "aadha": 0.5, "adha": 0.5, "aadhi": 0.5, "half": 0.5, "dedh": 1.5, "dhai": 2.5,
    "paav": 0.25, "quarter": 0.25,
}


def numbers_in_text(text: Optional[str]) -> Set[float]:
    """All quantities mentioned in text: digits, fractions and Hindi/English number words."""
    if not text:
        return set()
    low = text.lower()
    found: Set[float] = set()
    for whole, num, den in re.findall(r"(?:(\d+)\s+)?(\d+)\s*/\s*(\d+)", low):
        if int(den):
            frac = int(num) / int(den)
            found.add(round(frac, 3))
            if whole:
                found.add(round(int(whole) + frac, 3))
    stripped = re.sub(r"(?:\d+\s+)?\d+\s*/\s*\d+", " ", low)
    for n in re.findall(r"\d+(?:\.\d+)?", stripped):
        found.add(round(float(n), 3))
    # "do" is also the Hindi verb in "daal do" (put it in), so it only counts as 2 before a unit.
    if re.search(r"\bdo\s+(katori|katoriyan|chammach|chamach|chamche|cup|cups|glass|spoon|spoons|tbsp|tsp|mutthi|kilo|gram|litre|liter|piece|pieces|elaichi|laung|cloves|pinch)\b", low):
        found.add(2.0)
    for token in re.findall(r"[a-z]+", low):
        if token in _NUM_WORDS:
            found.add(float(_NUM_WORDS[token]))
    return found


def quantity_is_grounded(quantity_display: str, original_expression: Optional[str], transcript_text: str) -> bool:
    """True only if every number in the displayed quantity was actually spoken."""
    claimed = numbers_in_text(quantity_display)
    if not claimed:
        return True
    spoken = numbers_in_text(transcript_text) | numbers_in_text(original_expression)
    return claimed <= spoken


def ground_ingredients(ingredients: Iterable[Dict[str, Any]], transcript_text: str) -> List[Dict[str, Any]]:
    """Downgrade any ingredient whose quantity the cook never stated."""
    out: List[Dict[str, Any]] = []
    for raw in ingredients:
        ing = dict(raw)
        qty = str(ing.get("quantity_display") or "").strip()
        orig = ing.get("original_expression")
        certainty = str(ing.get("certainty") or "needs_confirmation").lower()
        if certainty not in {"exact", "approximate", "traditional", "needs_confirmation"}:
            certainty = "needs_confirmation"

        ungrounded = not quantity_is_grounded(qty, orig, transcript_text)
        exact_without_number = certainty == "exact" and not numbers_in_text(qty)
        if ungrounded or exact_without_number or not qty:
            ing["quantity_display"] = (str(orig).strip() if orig else "") or "Needs confirmation"
            ing["certainty"] = "needs_confirmation"
            ing["ai_interpretation"] = "The recording does not state a measurable quantity here, so please confirm it."
        else:
            ing["certainty"] = certainty
        out.append(ing)
    return out


# ------------------------------------------------------------------- quote checks

def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", "", (text or "").lower(), flags=re.UNICODE).split())


def verify_quote(quote: Optional[str], segments: Sequence[Any]) -> Optional[str]:
    """Return the quote only if it really occurs in the transcript (ignoring punctuation/case)."""
    if not quote:
        return None
    q = _norm(quote)
    if len(q) < 3:
        return None
    for seg in segments:
        for field in ("original_text", "hinglish_text"):
            hay = _norm(getattr(seg, field, "") or "")
            if hay and q in hay:
                return quote
    return None


# -------------------------------------------------------------------- alignment

def frame_tolerance(frame_times: Sequence[float]) -> float:
    """How far a frame may sit from speech and still count as the same moment.

    Frames are sparse, so tolerance scales with the median gap between them.
    """
    ts = sorted(frame_times)
    if len(ts) < 2:
        return 10.0
    gaps = [b - a for a, b in zip(ts, ts[1:])]
    return max(8.0, 0.6 * statistics.median(gaps))


def window_distance(start: float, end: float, t: float) -> float:
    if start <= t <= end:
        return 0.0
    return min(abs(t - start), abs(t - end))


def nearest_frames(start: float, end: float, frames: Sequence[Any], k: int = 3) -> List[Any]:
    return sorted(frames, key=lambda f: window_distance(start, end, f.timestamp))[:k]


def score_alignment(
    delta: float,
    tolerance: float,
    frame_confidence: float,
    semantic_match: Optional[float],
) -> Dict[str, Any]:
    """Blend timing, frame quality and the agent's semantic judgement into one honest score.

    The agent can only lower confidence, never lift it above what timing allows.
    """
    timing = 1.0 if delta <= tolerance else max(0.0, 1.0 - (delta - tolerance) / (1.5 * tolerance))
    ceiling = 0.55 + 0.41 * timing  # 0.96 for perfect timing, 0.55 when far apart
    semantic = 0.5 if semantic_match is None else max(0.0, min(1.0, semantic_match))
    blended = 0.4 * timing + 0.4 * semantic + 0.2 * max(0.0, min(1.0, frame_confidence))
    confidence = round(min(blended, ceiling), 2)
    status = "matched" if confidence >= 0.75 else "partial" if confidence >= 0.55 else "uncertain"
    if status == "matched" and delta > tolerance:  # never call it matched if the frame is outside the time window
        status = "partial"
    return {"confidence": confidence, "status": status}


def alignment_for_window(
    alignments: Sequence[Dict[str, Any]],
    start: float,
    end: float,
    frame_ids: Sequence[str],
) -> Optional[Dict[str, Any]]:
    """Pick the segment alignment that overlaps a recipe step most; same shape as align_timestamps_tool."""
    best: Optional[Dict[str, Any]] = None
    best_overlap = 0.0
    for a in alignments:
        overlap = min(end, a["end"]) - max(start, a["start"])
        if overlap > best_overlap or (overlap == best_overlap and best and a["confidence"] > best["confidence"] and overlap > 0):
            best, best_overlap = a, overlap
    if not best:
        return None
    idx = frame_ids.index(best["frame_id"]) if best.get("frame_id") in frame_ids else None
    return {
        "matched_index": idx,
        "alignment_confidence": best["confidence"],
        "alignment_status": best["status"],
        "uncertainty_warning": best.get("warning"),
    }


def chunked(items: Sequence[Any], size: int) -> List[Sequence[Any]]:
    return [items[i : i + size] for i in range(0, len(items), size)]
