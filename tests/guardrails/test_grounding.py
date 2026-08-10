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


def test_bare_markdown_header_is_not_flagged_as_uncited_claim():
    # "**Compliance & guidance:**" contains the claim keyword "compliance"
    # but is a section header, not a sentence-shaped claim — it must not be
    # counted as an uncited claim on its own.
    header_only = "**Compliance & guidance:**"
    assert find_uncited_claims(header_only) == []
    assert grounding_score(header_only) == 1.0


def test_multiline_multibullet_proposal_with_one_uncited_claim_is_flagged():
    # Regression test for the original defect: before the newline-aware
    # splitter, this entire multi-bullet, multi-line proposal (mirroring the
    # real shape of agent.providers.mock.MockProvider._draft_proposal's
    # output) collapsed into one "sentence," so the uncited compliance claim
    # was masked by the cited claim's citation elsewhere in the blob and the
    # whole thing scored 1.0.
    proposal = (
        "## Campaign Proposal — Zone X, 4 weeks, commuters audience\n"
        "\n"
        "**Budget**: £50,000 | **Estimated cost**: £40,000\n"
        "\n"
        "**Channels booked:**\n"
        "- Roadside (RO-ZX-00): 4 weeks, £4,000\n"
        "- Rail (RA-ZX-00): 4 weeks, £6,000\n"
        "\n"
        "**Audience fit:**\n"
        "- Roadside: avg dwell 8.0s, 5,000 impressions\n"
        "\n"
        "**Compliance & guidance:**\n"
        "- SOP: All DOOH bookings require 10 business days lead time... [sop-booking-lead-time]\n"
        "- Alcohol creative is prohibited near schools within 200m of a compliance zone.\n"
    )

    uncited = find_uncited_claims(proposal)
    assert any("prohibited near schools" in claim for claim in uncited)
    assert grounding_score(proposal) < 1.0
