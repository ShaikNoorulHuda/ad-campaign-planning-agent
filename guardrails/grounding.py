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
    "must",
    "require",
    "prohibited",
    "compliant",
    "compliance",
    "guidance",
    "mandatory",
    "rule",
]

# Split on sentence-end whitespace, but not right before a citation bracket
# (keeps "claim. [doc-id]" as one sentence so grounding_score can see the
# citation attached to its claim). Also split after "] Capital" so a
# citation doesn't glue two adjacent claim sentences together. Also split on
# one-or-more newlines (markdown bullets/headers each become their own
# segment), unless the newline is immediately followed by a citation bracket
# (keeps a citation that starts its own line attached to the preceding
# claim rather than orphaning it into its own segment). Known tradeoff:
# this can also split mid-sentence if a bracket happens to be followed by a
# capitalized non-sentence-initial word (e.g. "See [ref] For Example...") —
# acceptable given this is a deliberately simple heuristic, not a semantic
# parser.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])[ \t]+(?!\[)|(?<=\])\s+(?=[A-Z])|\n+(?!\s*\[)")

DISCLAIMER_BANNER = (
    "_Note: some statements below could not be automatically verified against " "source documents._"
)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]


# A segment with this many words or fewer is treated as a header/label, not
# a sentence-shaped claim, regardless of keyword match — guards against bare
# markdown headers/labels like "**Compliance & guidance:**" becoming their
# own segment (now that the splitter breaks on newlines) and tripping the
# keyword check on a section title rather than an actual claim. Named for
# what it excludes (<=), not a minimum a claim must reach (>=) — a segment
# needs strictly more than this many words to be eligible.
_HEADER_MAX_WORDS = 4


def _is_claim(sentence: str) -> bool:
    if len(sentence.split()) <= _HEADER_MAX_WORDS:
        return False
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
