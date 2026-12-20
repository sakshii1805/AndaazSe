"""Run:  python -m tests.test_agents   (or pytest). Needs no API keys or network."""
from types import SimpleNamespace as NS

from app.agents import agent_logic as L
from app.agents import llm, strands_pipeline as sp


def seg(i, a, b, text, instr=True):
    return NS(id=f"seg-{i}", start_time=a, end_time=b, timestamp_label=f"{int(a)//60:02d}:{int(a)%60:02d}",
              original_text=text, hinglish_text=text, english_text=text, is_cooking_instruction=instr, speaker="Dadi")


def frame(i, t, action="stirring", conf=0.9):
    return NS(frame_id=f"frm-{i}", timestamp=t, timestamp_label=f"{int(t)//60:02d}:{int(t)%60:02d}",
              detected_action=action, visual_cue="glossy orange", confidence=conf, image_url=f"/x/{i}.jpg",
              warmth_score=0.4, motion_score=10)


def test_numbers_and_grounding():
    assert L.numbers_in_text("ek katori doodh") == {1.0}
    assert L.numbers_in_text("1 1/2 cup") == {0.5, 1.5}
    assert L.quantity_is_grounded("thoda sa", None, "thoda sa ghee daal do")        # no number claimed
    assert L.quantity_is_grounded("1 katori", "ek katori", "ek katori doodh")        # ek == 1
    assert not L.quantity_is_grounded("2 tbsp", None, "thoda sa ghee daal do")       # invented number
    assert L.quantity_is_grounded("2 tablespoons", None, "do chammach ghee")          # "do" before a unit = 2
    assert not L.quantity_is_grounded("500 g", "ek kilo", "ek kilo gajar")


def test_ground_ingredients_downgrades_invented():
    out = L.ground_ingredients(
        [{"name": "ghee", "quantity_display": "2 tbsp", "certainty": "exact", "original_expression": "thoda sa ghee"},
         {"name": "milk", "quantity_display": "1 katori", "certainty": "traditional", "original_expression": "ek katori doodh"},
         {"name": "salt", "quantity_display": "", "certainty": "exact"}],
        "thoda sa ghee garam karenge ek katori doodh")
    assert out[0]["certainty"] == "needs_confirmation" and out[0]["quantity_display"] == "thoda sa ghee"
    assert out[1]["certainty"] == "traditional" and out[1]["quantity_display"] == "1 katori"
    assert out[2]["quantity_display"] == "Needs confirmation"


def test_verify_quote():
    segs = [seg(1, 0, 5, "Ab doodh daal do, aur achhe se bhuno.")]
    assert L.verify_quote("ab doodh daal do", segs)
    assert L.verify_quote("Ab dahi daal do", segs) is None


def test_parse_json_block():
    assert L.parse_json_block('```json\n{"a": 1}\n```') == {"a": 1}
    assert L.parse_json_block("no json here") is None


def test_alignment_scoring_caps_agent():
    tol = L.frame_tolerance([15, 75, 125, 198])
    close = L.score_alignment(0, tol, 0.9, 1.0)
    assert close["status"] == "matched" and close["confidence"] <= 0.96
    far = L.score_alignment(80, tol, 0.9, 1.0)          # agent says perfect, timing says no
    assert far["status"] != "matched"
    mismatch = L.score_alignment(0, tol, 0.9, 0.1)
    assert mismatch["status"] != "matched"


def test_pipeline_with_stub_model():
    transcript = [seg(1, 10, 20, "gajar grate kar lo"), seg(2, 70, 80, "ab ghee mein bhuno"),
                  seg(3, 90, 95, "arrey beta aaj school kaisa tha", instr=True)]
    frames = [frame(1, 15, "grating"), frame(2, 75, "stirring in ghee")]

    def stub(name, system, prompt, images):
        if name == "transcription":
            return {"segments": [{"id": "seg-3", "english_text": "How was school today?", "is_cooking_instruction": False,
                                  "hinglish_text": "arrey beta aaj school kaisa tha", "speaker": "Dadi"}]}
        if name == "timeline_alignment":
            return {"alignments": [{"segment_id": "seg-1", "frame_id": "frm-1", "semantic_match": 0.95, "warning": None},
                                   {"segment_id": "seg-2", "frame_id": None, "semantic_match": 0.9, "warning": "Camera cut away"}]}
        if name == "recipe_extraction":
            return {"ingredients": [{"name": "ghee", "quantity_display": "3 tbsp", "certainty": "exact", "original_expression": "ghee"}],
                    "stages": [{"title": "Grate", "start_time": 10, "end_time": 20}]}
        if name == "recipe_generation":
            return {"steps": [{"title": "Grate", "instruction": "Grate carrots", "original_quote": "gajar grate kar lo", "english_quote": "grate carrots",
                               "start_time": 10, "end_time": 20},
                              {"title": "Fake", "instruction": "x", "original_quote": "something never said", "english_quote": "y", "start_time": 70, "end_time": 80}],
                    "wisdom_quotes": [{"speaker": "Dadi", "original": "never said this", "english": "", "timestamp": "00:00"}],
                    "ingredients": [{"name": "INVENTED saffron"}]}

    llm.set_runner_override(stub)
    try:
        t = sp.transcription_agent(transcript, cook_name="Dadi")
        assert t[2].is_cooking_instruction is False and t[2].english_text == "How was school today?"
        assert t[0].original_text == "gajar grate kar lo"                      # original untouched

        al = sp.timeline_alignment_agent(t, frames)
        assert len(al) == 2                                                  # chatter excluded
        assert al[0]["status"] == "matched"
        assert al[1]["status"] != "matched" and al[1]["warning"]             # agent said no frame

        ex = sp.recipe_extraction_agent(t, "Dadi", None)
        assert ex["ingredients"][0]["certainty"] == "needs_confirmation"     # "3 tbsp" never spoken

        gen = sp.recipe_generation_agent(ex, t, frames, al, "Dadi", None)
        assert gen["ingredients"] == ex["ingredients"]                       # no invented saffron
        assert gen["steps"][0]["original_quote"] == "gajar grate kar lo"
        assert gen["steps"][1]["original_quote"] is None                     # fabricated quote stripped
        assert gen["wisdom_quotes"] == []

        win = sp.alignment_for_window(al, 10, 20, ["frm-1", "frm-2"])
        assert win["matched_index"] == 0 and win["alignment_status"] == "matched"
    finally:
        llm.set_runner_override(None)


def test_no_frames_is_uncertain():
    al = sp.timeline_alignment_agent([seg(1, 0, 5, "x")], [])
    assert al[0]["status"] == "uncertain" and al[0]["warning"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
