from guardrails.grounding import find_uncited_claims, grounding_score, build_repair_prompt

CITED = "Alcohol creative is prohibited near schools. [brand-compliance-alcohol]"
UNCITED = "Alcohol creative is prohibited near schools."
NO_CLAIMS = "Roadside screens deliver strong reach for awareness campaigns."


def test_cited_claim_is_not_flagged():
    assert find_uncited_claims(CITED) == []
    assert grounding_score(CITED) == 1.0


def test_uncited_claim_is_flagged():
    flagged = find_uncited_claims(UNCITED)
    assert len(flagged) == 1
    assert grounding_score(UNCITED) == 0.0


def test_text_with_no_claims_scores_perfect():
    assert find_uncited_claims(NO_CLAIMS) == []
    assert grounding_score(NO_CLAIMS) == 1.0


def test_mixed_text_scores_partial_credit():
    text = f"{CITED} {UNCITED}"
    assert grounding_score(text) == 0.5


def test_repair_prompt_names_each_uncited_claim():
    prompt = build_repair_prompt([UNCITED])
    assert UNCITED in prompt
    assert "citation" in prompt.lower() or "cite" in prompt.lower()
