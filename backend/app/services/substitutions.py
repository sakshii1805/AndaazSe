"""Smart ingredient substitution.

A curated knowledge base of common Indian-kitchen ingredients and what to use instead when
the original is hard to find. Design rules:

* Ratios are always RELATIVE to the original ("about the same", "use less"). We never emit
  grams or spoons, because the recipe's own amount may be unknown ("thoda sa").
* Options are ranked by how close they taste, then by how easy they are to find in the
  user's region.
* Anything not in the knowledge base can fall back to an AI suggestion, which is sanitised
  and clearly labelled as AI-generated.

Pure Python (no pydantic), so it can be unit-tested without the web stack.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

# Dietary tags an option satisfies: v=vegan, d=dairy_free, g=gluten_free, n=nut_free
TAG_NAMES = {"v": "vegan", "d": "dairy_free", "g": "gluten_free", "n": "nut_free"}
DIETARY_FILTERS = set(TAG_NAMES.values())
TIER_ORDER = {"close": 0, "workable": 1, "last_resort": 2}

SPECIALTY = frozenset({"IN", "US", "UK", "CA", "AU", "AE"})  # where Indian grocers are common
ALL = "all"


def O(name, ratio, impact, where, match, tags="vdgn", avail=ALL, note=None) -> Dict[str, Any]:
    return {"name": name, "ratio": ratio, "flavor_impact": impact, "where_to_find": where,
            "match": match, "tags": [TAG_NAMES[c] for c in tags], "avail": avail, "notes": note}


def E(key, aliases, options, exclude=(), heads_up=None) -> Dict[str, Any]:
    return {"key": key, "aliases": list(aliases), "exclude": list(exclude), "options": list(options), "heads_up": heads_up}


GROCER = "Indian / South Asian grocery, or online"
ANY = "Any supermarket"

KNOWLEDGE: List[Dict[str, Any]] = [
    E("hing (asafoetida)", ["hing", "heeng", "asafoetida", "asafetida"], [
        O("Garlic powder (with a pinch of onion powder)", "About the same pinch, then taste", "Gives the savoury, onion-garlic depth; less sulphurous", ANY, "close",
          note="Not suitable for no-onion-no-garlic (Jain) cooking."),
        O("Finely minced garlic or garlic chives", "A little; fry briefly in the oil first", "Sharper and fresher than hing", ANY, "workable",
          note="Not suitable for no-onion-no-garlic (Jain) cooking."),
        O("Leave it out", "Omit", "The dish is a little flatter, most noticeable in dals and vegetables", "-", "last_resort"),
    ], heads_up="Many hing packs are blended with wheat flour. Choose one labelled gluten-free if that matters."),
    E("kasuri methi (dried fenugreek leaves)", ["kasuri methi", "kasoori methi", "dried fenugreek leaves", "dried methi", "methi leaves"], [
        O("Fresh or frozen methi (fenugreek) leaves", "More than the dried amount; cook until the moisture is gone", "Closest flavour; slightly less concentrated", GROCER, "close", avail=SPECIALTY),
        O("Fenugreek seeds, toasted and ground", "A tiny pinch; they are much more bitter", "Bitter and maple-like, but harsher", GROCER, "workable", avail=SPECIALTY),
        O("Celery leaves (fresh or dried)", "A small handful", "Herby with a mild bitterness", ANY, "last_resort"),
    ]),
    E("ghee", ["ghee", "clarified butter"], [
        O("Clarified butter", "Same amount", "Same thing, sold under a different name", ANY, "close", tags="gn"),
        O("Unsalted butter", "Same amount", "Less nutty; can brown or burn at high heat", ANY, "close", tags="gn", note="Cut back added salt if you use salted butter."),
        O("Coconut oil", "Same amount", "Adds a mild coconut note; good dairy-free swap", ANY, "workable", tags="vdgn"),
        O("Neutral oil (sunflower, canola)", "Same amount", "Loses the rich, nutty aroma", ANY, "last_resort", tags="vdgn"),
    ]),
    E("khoya / mawa", ["khoya", "mawa", "khova", "mawa khoya"], [
        O("Full-fat milk powder cooked with a little ghee and milk", "Cook into a soft dough, then use as khoya", "Close; slightly less caramelised", ANY, "close", tags="gn"),
        O("Ricotta, cooked down until dry", "Use in place of khoya, cook out the moisture", "Milder and grainier", ANY, "workable", tags="gn"),
        O("Sweetened condensed milk", "Use less, and cut the sugar in the recipe", "Sweeter and smoother", ANY, "last_resort", tags="gn"),
    ]),
    E("paneer", ["paneer"], [
        O("Queso fresco / queso panela", "Same amount", "Soft and mild; closest texture", "Mexican section of US supermarkets", "close", tags="gn", avail=frozenset({"US", "CA"})),
        O("Firm tofu, pressed well", "Same amount", "Neutral and softer; no tang", ANY, "workable", tags="vdgn"),
        O("Halloumi", "Same amount", "Salty and squeaky; holds shape", ANY, "workable", tags="gn", note="Skip added salt. It will not crumble like paneer."),
        O("Pressed cottage cheese", "Same amount", "Crumbly and mild", ANY, "last_resort", tags="gn"),
    ]),
    E("jaggery (gur)", ["jaggery", "gur", "gud", "gul"], [
        O("Dark brown sugar", "Same amount", "Sweet with molasses depth", ANY, "close"),
        O("Muscovado or coconut sugar", "Same amount", "Deep, caramel-like", ANY, "close"),
        O("Maple syrup", "A little less, and reduce other liquid", "Smooth sweetness, maple flavour", ANY, "workable"),
    ]),
    E("curry leaves", ["curry leaves", "curry leaf", "kadi patta", "kadhi patta", "curry patta", "kari patta"], [
        O("Frozen or dried curry leaves", "Same amount of frozen; more of dried", "Closest; dried is weaker", GROCER, "close", avail=SPECIALTY),
        O("A strip of lime zest", "A small strip", "Adds citrus lift, not the same aroma", ANY, "last_resort"),
        O("Leave them out", "Omit", "You lose a distinctive aroma but the dish still works", "-", "last_resort"),
    ], heads_up="There is no true substitute for curry leaves. Frozen ones from an Indian grocer are worth seeking out."),
    E("amchur (dry mango powder)", ["amchur", "amchoor", "aamchur", "dry mango powder", "mango powder"], [
        O("Lemon or lime juice", "A splash at a time, added near the end", "Sour but wetter and brighter", ANY, "close"),
        O("Tamarind paste", "A little; it is stronger", "Sweet-sour, darker colour", GROCER, "workable"),
        O("Grated tart green apple", "A small amount", "Fruity sourness", ANY, "last_resort"),
    ]),
    E("tamarind (imli)", ["tamarind", "imli"], [
        O("Lime juice with a pinch of brown sugar", "Add gradually and taste", "Bright and sweet-sour", ANY, "close"),
        O("Pomegranate molasses", "Use less; it is stronger", "Fruity, tangy, darker", "Middle Eastern aisle", "workable"),
    ]),
    E("garam masala", ["garam masala"], [
        O("Mix of ground cumin, coriander, cinnamon, black pepper and a tiny pinch of clove", "About the same total amount", "Close if you balance it gently", ANY, "close"),
        O("Curry powder", "A little less", "More turmeric and chilli; looks more yellow", ANY, "workable"),
        O("Allspice", "A small amount", "Warm and sweet", ANY, "last_resort"),
    ]),
    E("cardamom (elaichi)", ["cardamom", "elaichi", "ilaichi", "illaichi"], [
        O("Cinnamon with a pinch of nutmeg", "About the same total amount", "Warm and sweet, less floral", ANY, "workable"),
        O("Allspice", "A little less", "Warm, a bit peppery", ANY, "last_resort"),
        O("A few drops of vanilla extract (desserts only)", "Just a few drops", "Sweet aroma, no spice", ANY, "last_resort"),
    ]),
    E("saffron (kesar)", ["saffron", "kesar", "kesari"], [
        O("Turmeric, for colour", "A very small pinch", "Colour only, and too much tastes earthy", ANY, "workable", note="This replaces the colour, not the flavour."),
        O("Safflower (kusum), sometimes sold as 'Mexican saffron'", "Same amount", "Colour with a faint flavour", "Latin American or Indian grocers", "workable", avail=SPECIALTY),
        O("Yellow food colour plus a drop of rose water", "A tiny amount", "Colour and a hint of floral aroma", ANY, "last_resort"),
    ]),
    E("rose / kewra water", ["kewra", "kewda", "rose water", "gulab jal", "rosewater"], [
        O("Kewra or rose water (the other one)", "Use less; they are strong", "Floral; rose is sweeter than kewra", GROCER, "close", avail=SPECIALTY),
        O("Orange blossom water", "Use less", "Floral and citrusy", "Middle Eastern aisle", "workable"),
        O("A few drops of vanilla extract", "Just a few drops", "Sweet aroma, not floral", ANY, "last_resort"),
    ]),
    E("green chilli", ["green chili", "green chilli", "green chillies", "green chilies", "hari mirch"], [
        O("Serrano pepper", "Same number", "Very similar heat", ANY, "close"),
        O("Jalapeño", "Use a little more; remove seeds for less heat", "Milder and thicker-walled", ANY, "workable"),
        O("Cayenne or red chilli flakes", "A pinch at a time; add with the spices", "Dried heat, no fresh green flavour", ANY, "last_resort"),
    ]),
    E("coriander leaves", ["coriander leaves", "fresh coriander", "dhania", "cilantro", "dhaniya"], [
        O("Cilantro (the same herb)", "Same amount", "Identical; the name used in the US and Canada", ANY, "close"),
        O("Flat-leaf parsley with a squeeze of lime", "Same amount", "Fresh and green, less citrusy", ANY, "workable"),
    ]),
    E("ginger (adrak)", ["ginger", "adrak"], [
        O("Jarred ginger paste", "Same amount", "Close; may contain salt or vinegar", ANY, "close"),
        O("Ground ginger", "About one-quarter as much; add with the spices", "Warmer, less fresh", ANY, "workable"),
    ], exclude=("garlic", "paste")),
    E("cumin seeds (jeera)", ["cumin", "jeera", "zeera", "cumin seeds"], [
        O("Ground cumin", "A little less; add after the onions so it does not burn", "Same flavour, no popping seeds", ANY, "close"),
        O("Caraway seeds", "A little less", "Similar and slightly sweeter", ANY, "workable"),
    ]),
    E("mustard seeds (rai)", ["mustard seeds", "mustard seed", "rai", "sarson seeds", "black mustard"], [
        O("Yellow mustard seeds", "Same amount", "Milder; pops the same way", ANY, "close"),
        O("Mustard powder", "A pinch, mixed with a little water", "Pungent; it will not pop", ANY, "workable"),
        O("Leave them out", "Omit", "You lose some tempering crunch", "-", "last_resort"),
    ], exclude=("oil",)),
    E("besan (gram flour)", ["besan", "gram flour"], [
        O("Chickpea flour / garbanzo bean flour", "Same amount", "The same thing under another label", "Health-food aisle or online", "close"),
    ], heads_up="In Italian shops it is called farina di ceci."),
    E("toor dal (arhar)", ["toor dal", "arhar dal", "tur dal", "toor", "arhar"], [
        O("Yellow split peas", "Same amount; cook a little longer", "Very close", ANY, "close"),
        O("Masoor dal (red lentils)", "Same amount; cooks faster", "Creamier, milder", ANY, "workable"),
    ]),
    E("curd / dahi (yogurt)", ["curd", "dahi", "yogurt", "yoghurt"], [
        O("Plain full-fat yogurt", "Same amount", "Same thing", ANY, "close", tags="gn"),
        O("Greek yogurt thinned with a little water", "Same amount", "Thicker and tangier", ANY, "close", tags="gn"),
        O("Unsweetened coconut or soy yogurt", "Same amount", "Milder, slightly sweet", ANY, "workable", tags="vdg"),
    ]),
    E("cream / malai", ["cream", "malai", "fresh cream"], [
        O("Heavy cream (double cream in the UK)", "Same amount", "Rich and neutral", ANY, "close", tags="gn"),
        O("Coconut cream", "Same amount", "Adds a coconut note; dairy-free", ANY, "workable", tags="vdg"),
    ], exclude=("ice", "coconut", "sour")),
    E("tej patta (Indian bay leaf)", ["tej patta", "tejpatta", "indian bay leaf"], [
        O("Bay leaf", "Same number of leaves", "Milder and different in flavour", ANY, "workable"),
        O("A small piece of cinnamon stick", "A small piece", "Sweeter and warmer", ANY, "workable"),
    ]),
    E("ajwain (carom seeds)", ["ajwain", "carom", "carom seeds", "ajowan"], [
        O("Thyme (fresh or dried)", "A bit more; it is milder", "Similar thyme-like aroma", ANY, "close"),
        O("Caraway seeds", "A little less", "Earthy and slightly sweet", ANY, "workable"),
    ]),
    E("black salt (kala namak)", ["black salt", "kala namak"], [
        O("Regular salt with a squeeze of lemon", "Same amount", "Loses the sulphurous, eggy note", ANY, "workable"),
    ], heads_up="Pink Himalayan salt is not the same as black salt."),
    E("fresh coconut", ["coconut", "nariyal", "grated coconut", "fresh coconut"], [
        O("Frozen grated coconut", "Same amount", "Closest to fresh", GROCER, "close", avail=SPECIALTY),
        O("Unsweetened desiccated coconut, soaked in warm water or milk", "Soak 10 minutes, then use", "Drier and less juicy", ANY, "close"),
    ], exclude=("oil", "milk", "cream", "sugar", "water", "yogurt")),
    E("rava / suji", ["rava", "suji", "sooji", "semolina"], [
        O("Cream of Wheat (plain, not instant flavoured)", "Same amount", "Very close", "US supermarkets", "close", tags="vdn", avail=frozenset({"US", "CA"})),
        O("Fine semolina", "Same amount", "The same thing under another name", ANY, "close", tags="vdn"),
        O("Fine cornmeal", "Same amount", "Different texture; gluten-free", ANY, "last_resort", tags="vdgn"),
    ]),
    E("atta (whole wheat flour)", ["atta", "chapati flour", "roti flour"], [
        O("Fine whole wheat flour mixed half and half with all-purpose flour", "Same total amount; add water gradually", "Softer rotis; ordinary wholemeal flour is coarser", ANY, "workable", tags="vdn"),
    ], heads_up="Ordinary wholemeal flour is coarser than atta and absorbs less water."),
    E("dry fruits / nuts", ["dry fruits", "dry fruit", "nuts", "almonds", "cashews", "cashew", "pistachios", "pistachio", "almond"], [
        O("Any mix of almonds, cashews or pistachios", "Same amount; use what you have", "Flavour shifts slightly", ANY, "close", tags="vdg"),
        O("Pumpkin or sunflower seeds", "Same amount", "Nut-free crunch", ANY, "workable", tags="vdgn"),
        O("Raisins or dried cranberries", "Less; they are sweeter", "Sweet and chewy", ANY, "last_resort", tags="vdgn"),
    ]),
]

# ------------------------------------------------------------------ helpers

_REGION_ALIASES = {
    "in": "IN", "india": "IN", "us": "US", "usa": "US", "united states": "US", "america": "US",
    "uk": "UK", "gb": "UK", "united kingdom": "UK", "england": "UK", "britain": "UK",
    "ca": "CA", "canada": "CA", "au": "AU", "australia": "AU", "nz": "AU", "new zealand": "AU",
    "ae": "AE", "uae": "AE", "gulf": "AE", "dubai": "AE", "eu": "EU", "europe": "EU",
}


def normalize_region(region: Optional[str]) -> Optional[str]:
    if not region or not region.strip():
        return None
    key = region.strip().lower()
    return _REGION_ALIASES.get(key, "OTHER" if key not in {"any", "anywhere", "all"} else None)


def normalize_dietary(values: Iterable[str]) -> List[str]:
    out = []
    for v in values or []:
        k = v.strip().lower().replace("-", "_").replace(" ", "_")
        if k in DIETARY_FILTERS and k not in out:
            out.append(k)
    return out


def _clean(text: Optional[str]) -> str:
    low = re.sub(r"\([^)]*\)", " ", (text or "").lower())
    return " ".join(re.sub(r"[^\w\s/]", " ", low).split())


def find_entry(*names: Optional[str]) -> Optional[Dict[str, Any]]:
    """Longest-alias match across the ingredient's names; excluded words veto an entry."""
    texts = [_clean(n) for n in names if n]
    best, best_len = None, 0
    for entry in KNOWLEDGE:
        for alias in entry["aliases"]:
            for text in texts:
                if not re.search(r"\b" + re.escape(alias) + r"\b", text):
                    continue
                if any(re.search(r"\b" + re.escape(x) + r"\b", text) for x in entry["exclude"]):
                    continue
                if len(alias) > best_len:
                    best, best_len = entry, len(alias)
    return best


_ABSOLUTE = re.compile(r"\d+(?:\.\d+)?\s*(?:g|gm|gms|grams?|kg|ml|l|litres?|liters?|tbsp|tsp|tablespoons?|teaspoons?|cups?|oz)\b", re.I)


def sanitize_ratio(ratio: Optional[str]) -> str:
    """Ratios must stay relative. Reject anything that looks like an invented measurement."""
    r = (ratio or "").strip()
    if not r or _ABSOLUTE.search(r):
        return "Start with a little and taste"
    return r[:120]


def _finish_option(opt: Dict[str, Any], region: Optional[str], source: str) -> Dict[str, Any]:
    avail = opt.get("avail", ALL)
    easy: Optional[bool] = None
    if region:
        easy = True if avail == ALL else region in avail
    return {
        "name": opt["name"], "ratio": sanitize_ratio(opt["ratio"]), "flavor_impact": opt["flavor_impact"],
        "where_to_find": opt["where_to_find"],
        "match": opt["match"] if opt.get("match") in TIER_ORDER else "workable", "tags": opt["tags"],
        "notes": opt.get("notes"), "easy_to_find": easy, "source": source,
    }


def _ai_substitutes(name: str, region: Optional[str], dietary: Sequence[str]) -> List[Dict[str, Any]]:
    from app.agents.llm import run_json_agent  # lazy: keeps this module testable offline

    system = (
        "You are a careful Indian-cooking advisor. Suggest at most 4 substitutes for one ingredient. "
        "Only suggest real, commonly available ingredients. ratio MUST be relative to the original "
        "('same amount', 'use less', 'a pinch') and must never contain grams, spoons or cups. "
        "match is one of close, workable, last_resort. If there is no good substitute, say so with "
        "a single 'Leave it out' option. Reply with ONLY JSON."
    )
    prompt = (
        f"Ingredient: {name}. Cook lives in: {region or 'unknown'}. Dietary needs: {', '.join(dietary) or 'none'}.\n"
        'Return {"substitutes":[{"name","ratio","flavor_impact","where_to_find","match","notes"}]}.'
    )
    data = run_json_agent("substitution", system, prompt)
    items = (data or {}).get("substitutes", []) if isinstance(data, dict) else []
    out = []
    for it in items[:4]:
        if not isinstance(it, dict) or not str(it.get("name") or "").strip():
            continue
        match = it.get("match") if it.get("match") in TIER_ORDER else "workable"
        out.append({"name": str(it["name"]).strip()[:80], "ratio": it.get("ratio") or "", "flavor_impact": str(it.get("flavor_impact") or "")[:160],
                    "where_to_find": str(it.get("where_to_find") or "")[:100], "match": match, "tags": [],
                    "avail": ALL, "notes": (str(it["notes"])[:160] if it.get("notes") else None)})
    return out


def get_substitutes(
    name: str,
    hindi_name: Optional[str] = None,
    region: Optional[str] = None,
    dietary: Iterable[str] = (),
    certainty: Optional[str] = None,
    ai_fn: Optional[Callable[[str, Optional[str], Sequence[str]], List[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    region_code = normalize_region(region)
    diet = normalize_dietary(dietary)
    entry = find_entry(name, hindi_name)

    source, matched_as, heads_up = "none", None, None
    options: List[Dict[str, Any]] = []
    if entry:
        source, matched_as, heads_up = "curated", entry["key"], entry["heads_up"]
        options = [dict(o) for o in entry["options"]]
        if diet:
            wanted = set(diet)
            options = [o for o in options if wanted <= set(o["tags"])]
    else:
        try:
            options = (ai_fn or _ai_substitutes)(name, region_code, diet)
        except Exception:
            options = []
        if options:
            source = "ai"
            heads_up = "These are AI suggestions, not from a verified list. Taste as you go."

    finished = [_finish_option(o, region_code, source) for o in options]
    finished.sort(key=lambda o: (TIER_ORDER.get(o["match"], 1), 0 if o["easy_to_find"] in (True, None) else 1))

    if certainty == "needs_confirmation":
        qty = ("The recording doesn't give an exact amount for this ingredient, so swaps are shown as proportions of "
               "the original. Start with less, taste, and adjust.")
    else:
        qty = "Proportions are relative to the amount in the recipe. Swaps change the flavour, so taste and adjust."

    if not finished and diet and entry:
        qty = "No listed substitute matches those dietary needs. Try removing a filter, or ask a family member."

    return {"ingredient_name": name, "matched_as": matched_as, "region": region_code, "dietary": diet,
            "source": source, "quantity_note": qty, "heads_up": heads_up, "substitutes": finished}
