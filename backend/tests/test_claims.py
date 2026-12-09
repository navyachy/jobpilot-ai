"""The claim check flags strong wording that the user's facts don't support."""

from app.modules.claims import unsupported_terms
from app.modules.matching import ground_fit

REFS = {
    "E1": {
        "id": "e-1",
        "label": "Data Analyst at BrightCart",
        "text": "Experience: Data Analyst at BrightCart (Jun 2022 to present). "
                "Achievements: Built weekly sales dashboards used by 40 managers",
    },
}


def test_unsupported_terms_are_found():
    assert unsupported_terms("I led the team", "Led a team of five analysts") == []
    assert unsupported_terms("Owned the roadmap end-to-end", "Built dashboards") == ["owned", "end-to-end"]


def test_embellished_advice_is_flagged():
    raw = {"score": 65, "summary": "", "matched": [], "gaps": [{
        "requirement": "Senior level experience in data platforms",
        "kind": "real",
        "advice": "Emphasize your independent ownership of BI tools at BrightCart.",
        "evidence": ["E1"],
    }]}
    gap = ground_fit(raw, REFS)["gaps"][0]
    assert gap["unsupported_terms"] == ["ownership", "independent"]
    assert gap["evidence"][0]["text"].startswith("Experience: Data Analyst")


def test_honest_advice_is_not_flagged():
    raw = {"score": 65, "summary": "", "matched": [], "gaps": [{
        "requirement": "Senior level experience in data platforms",
        "kind": "real",
        "advice": "This role asks for senior-level experience. Mention the weekly dashboards "
                  "you built for 40 managers.",
        "evidence": ["E1"],
    }]}
    assert ground_fit(raw, REFS)["gaps"][0]["unsupported_terms"] == []