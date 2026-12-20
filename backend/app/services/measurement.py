from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from app.models.schemas import IngredientItem, MeasurementCertainty


# Grounded traditional Indian cooking expressions — NEVER fabricates exact gram/ml numbers.
EXPRESSION_RULES: List[Tuple[str, MeasurementCertainty, str]] = [
    (
        r"\b(thoda sa|thodi si|thoda|halka sa|zara sa|little bit|some)\b",
        MeasurementCertainty.NEEDS_CONFIRMATION,
        "Quantity unspecified in the recording; ask the cook to confirm approximate spoons or bowl size.",
    ),
    (
        r"\b(andaaz se|andaz se|apne hisaab se|jaise lage|to taste|swad anusaar|as needed|as per taste)\b",
        MeasurementCertainty.NEEDS_CONFIRMATION,
        "Guided by feel/taste rather than a fixed measure; start small and adjust to preference.",
    ),
    (
        r"\b(ek katori|do katori|aadhi katori|katori|bowl|cup|ek glass|glass|mutthi|chutki|chutki bhar|chamach|chammach|tbsp|tsp|pinch|handful)\b",
        MeasurementCertainty.TRADITIONAL,
        "Traditional household vessel/unit used; actual volume depends on the family's katori or spoon size.",
    ),
    (
        r"\b(lagbhag|approx|approximately|around|about|kareeb)\b",
        MeasurementCertainty.APPROXIMATE,
        "Approximate estimate mentioned verbally; safe to adjust slightly after visual check.",
    ),
    (
        r"\b(\d+(?:\.\d+)?\s*(?:kg|kilo|g|gm|grams|ml|l|litre|liter|litres|liters))\b",
        MeasurementCertainty.EXACT,
        "Exact metric measurement clearly stated in the recording.",
    ),
]


VISUAL_CUE_EXPRESSIONS: List[Tuple[str, str]] = [
    (
        r"colour change|color change|rang badal|rang badle",
        "Watch the recorded video to confirm the exact color transition before moving to the next step.",
    ),
    (
        r"khushboo|aroma|mehak|fragrant",
        "Audio/visual alone cannot capture aroma; wait until the raw smell fades and a warm roasted scent develops.",
    ),
    (
        r"achhe se bhuno|bhunna|bhuno|roast well",
        "Sauté patiently while stirring so moisture evaporates and the mixture deepens slightly without sticking or burning.",
    ),
    (
        r"gaadha|thick|reduce|sookh|dry out",
        "Continue simmering until excess liquid visibly reduces and the texture clings loosely to the spatula.",
    ),
    (
        r"ghee chhod|tel chhod|oil separate|ghee alag",
        "Look for a gentle sheen or tiny glossy droplets separating along the edges of the kadhai.",
    ),
]


def interpret_measurement_expression(
    original_expression: Optional[str],
) -> Tuple[MeasurementCertainty, str]:
    """Classify a spoken quantity expression conservatively without inventing numbers."""
    if not original_expression or not original_expression.strip():
        return (
            MeasurementCertainty.NEEDS_CONFIRMATION,
            "Quantity not mentioned clearly in the recording; confirm with the family cook.",
        )

    lowered = original_expression.lower().strip()
    for pattern, certainty, explanation in EXPRESSION_RULES:
        if re.search(pattern, lowered, flags=re.IGNORECASE):
            if "katori" in lowered:
                explanation = "Traditional bowl ('katori') measure used; exact size of the katori needs confirmation."
            elif "chutki" in lowered:
                explanation = "Traditional pinch ('chutki') measure; roughly between thumb and index finger, confirm if scaling."
            elif "mutthi" in lowered:
                explanation = "Traditional handful ('mutthi') measure; varies by hand size, confirm approximate count."
            elif "chamach" in lowered or "chammach" in lowered:
                explanation = "Household spoon ('chammach') referenced; confirm whether teaspoon or tablespoon."
            return certainty, explanation

    if re.search(r"\d+", lowered):
        return (
            MeasurementCertainty.APPROXIMATE,
            "Count/number mentioned without a standardized unit; verify vessel or ingredient size.",
        )

    return (
        MeasurementCertainty.NEEDS_CONFIRMATION,
        "Exact quantity not specified in the recording; ask for confirmation before cooking.",
    )


def detect_visual_cue_note(text: str) -> Optional[str]:
    lowered = text.lower()
    for pattern, note in VISUAL_CUE_EXPRESSIONS:
        if re.search(pattern, lowered, flags=re.IGNORECASE):
            return note
    return None


def compute_measurement_summary(ingredients: List[IngredientItem]) -> Dict[str, int]:
    summary = {
        "exact": 0,
        "approximate": 0,
        "traditional": 0,
        "needs_confirmation": 0,
        "confirmed_by_user": 0,
        "total": len(ingredients),
    }
    for ing in ingredients:
        key = ing.certainty.value if isinstance(ing.certainty, MeasurementCertainty) else str(ing.certainty)
        if key in summary:
            summary[key] += 1
        if ing.confirmed_by_user:
            summary["confirmed_by_user"] += 1
    return summary
