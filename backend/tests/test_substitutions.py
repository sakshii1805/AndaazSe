"""Run:  python -m tests.test_substitutions   (no keys or network needed)."""
import re

from app.services import substitutions as S


def names(res):
    return [o["name"] for o in res["substitutes"]]


def test_matching_english_and_hindi_names():
    assert S.get_substitutes("Asafoetida")["matched_as"].startswith("hing")
    assert S.get_substitutes("Hing powder")["matched_as"].startswith("hing")
    assert S.get_substitutes("Heeng", hindi_name=None)["matched_as"].startswith("hing")
    assert S.get_substitutes("Dried fenugreek leaves")["matched_as"].startswith("kasuri")
    assert S.get_substitutes("Elaichi")["matched_as"].startswith("cardamom")
    assert S.get_substitutes("Dahi")["matched_as"].startswith("curd")


def test_exclusions_prevent_wrong_matches():
    assert S.find_entry("ginger garlic paste") is None
    assert S.find_entry("coconut oil") is None
    assert S.find_entry("ice cream") is None
    assert S.find_entry("coconut milk") is None
    assert S.find_entry("mustard oil") is None
    assert S.find_entry("fresh ginger")["key"].startswith("ginger")


def test_longest_alias_wins():
    assert S.find_entry("kasuri methi")["key"].startswith("kasuri")


def test_dietary_filter():
    vegan = S.get_substitutes("Ghee", dietary=["vegan"])
    assert names(vegan) == ["Coconut oil", "Neutral oil (sunflower, canola)"]
    nutfree = S.get_substitutes("Dry fruits", dietary=["nut-free"])
    assert names(nutfree) == ["Pumpkin or sunflower seeds", "Raisins or dried cranberries"]
    none_left = S.get_substitutes("Paneer", dietary=["vegan", "nut_free", "dairy_free"])
    assert names(none_left) == ["Firm tofu, pressed well"]
    assert S.get_substitutes("Ghee", dietary=["nonsense"])["dietary"] == []   # unknown filters ignored


def test_region_ranking_and_flag():
    us = S.get_substitutes("Paneer", region="United States")
    assert us["region"] == "US" and names(us)[0] == "Queso fresco / queso panela"
    eu = S.get_substitutes("Paneer", region="Germany")
    assert eu["region"] == "OTHER"
    assert next(o for o in eu["substitutes"] if o["name"].startswith("Queso"))["easy_to_find"] is False
    assert S.get_substitutes("Paneer")["substitutes"][0]["easy_to_find"] is None   # no region given


def test_quality_ordering():
    res = S.get_substitutes("Kasuri methi", region="EU")
    tiers = [o["match"] for o in res["substitutes"]]
    assert tiers == sorted(tiers, key=lambda t: S.TIER_ORDER[t])
    # a close match that needs an Indian grocer still outranks a last-resort pantry item
    assert res["substitutes"][0]["match"] == "close"


def test_no_invented_absolute_quantities_anywhere():
    for entry in S.KNOWLEDGE:
        for o in entry["options"]:
            assert not S._ABSOLUTE.search(o["ratio"]), (entry["key"], o["ratio"])
            assert o["match"] in S.TIER_ORDER


def test_sanitize_ratio():
    assert S.sanitize_ratio("2 tbsp") == "Start with a little and taste"
    assert S.sanitize_ratio("250 g") == "Start with a little and taste"
    assert S.sanitize_ratio("About one-quarter as much") == "About one-quarter as much"
    assert S.sanitize_ratio("") == "Start with a little and taste"


def test_quantity_note_respects_unknown_amounts():
    unknown = S.get_substitutes("Ghee", certainty="needs_confirmation")
    assert "doesn't give an exact amount" in unknown["quantity_note"]
    known = S.get_substitutes("Ghee", certainty="exact")
    assert "relative" in known["quantity_note"]


def test_ai_fallback_is_labelled_and_sanitised():
    def fake_ai(name, region, diet):
        return [{"name": "Sorrel leaves", "ratio": "3 tbsp", "flavor_impact": "Sour", "where_to_find": "Farmers market",
                 "match": "bogus", "tags": [], "avail": S.ALL, "notes": None}]
    res = S.get_substitutes("Gongura", ai_fn=fake_ai)
    assert res["source"] == "ai" and "AI suggestions" in res["heads_up"]
    assert res["substitutes"][0]["ratio"] == "Start with a little and taste"   # invented "3 tbsp" removed
    assert res["substitutes"][0]["match"] == "workable"                        # bad tier repaired


def test_unknown_without_ai_returns_empty_not_invented():
    res = S.get_substitutes("Gongura", ai_fn=lambda *a: [])
    assert res["source"] == "none" and res["substitutes"] == []


def test_ai_errors_do_not_crash():
    def boom(*a):
        raise RuntimeError("no key")
    assert S.get_substitutes("Gongura", ai_fn=boom)["substitutes"] == []


if __name__ == "__main__":
    for n, fn in sorted(globals().items()):
        if n.startswith("test_"):
            fn(); print("PASS", n)
