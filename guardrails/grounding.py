"""Grounding check — the proxy for hallucination risk described in the spec.

Heuristic: a sentence that reads as a brand/compliance claim (contains one
of CLAIM_KEYWORDS) must carry a `[doc-id]`-style citation somewhere in the
same sentence. Not a semantic check — a deliberately simple, inspectable
rule matching how agent/prompts.py instructs the agent to cite. Used both
for the one-shot repair pass in agent/loop.py and as the ops dashboard's
grounding-score metric.
"""

import re

_CITATION_RE = re.compile(r"\[[a-z0-9-]+\]")
_CLAIM_KEYWORDS = [
    "must", "require", "prohibited", "compliant", "compliance", "guidance",
    "mandatory", "rule",
]

DISCLAIMER_BANNER = (
    "_Note: some statements below could not be automatically verified against "
    "source documents._"
)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?!\[)|(?<=\])\s+(?=[A-Z])", text) if s.strip()]


def _is_claim(sentence: str) -> bool:
    lowered = sentence.lower()
    return any(keyword in lowered for keyword in _CLAIM_KEYWORDS)


def find_uncited_claims(text: str) -> list[str]:
    return [s for s in _sentences(text) if _is_claim(s) and not _CITATION_RE.search(s)]


def grounding_score(text: str) -> float:
    claims = [s for s in _sentences(text) if _is_claim(s)]
    if not claims:
        return 1.0
    cited = [s for s in claims if _CITATION_RE.search(s)]
    return round(len(cited) / len(claims), 4)


def build_repair_prompt(uncited_claims: list[str]) -> str:
    bullet_list = "\n".join(f"- {claim}" for claim in uncited_claims)
    return (
        "The following statements in your proposal need a [doc-id] citation "
        "from search_compliance, or must be removed if no source supports "
        "them:\n" + bullet_list
    )
