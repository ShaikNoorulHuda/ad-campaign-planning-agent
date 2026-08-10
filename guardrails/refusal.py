"""Out-of-scope request detection.

Keyword-based, deliberately simple for this MVP — documented as a
production gap (a small classifier or LLM-based intent check would replace
this) rather than over-built here.
"""

import re

_OUT_OF_SCOPE_KEYWORDS = [
    "legal advice",
    "sue",
    "lawsuit",
    "financial advice",
    "invest my",
    "tax advice",
    "stock recommendation",
    "medical advice",
    "diagnose",
]

_PATTERN = re.compile(
    "|".join(rf"\b{re.escape(k)}\b" for k in _OUT_OF_SCOPE_KEYWORDS),
    re.IGNORECASE,
)

REFUSAL_MESSAGE = (
    "I can help with DOOH media planning — inventory, audience data, pricing, "
    "and brand/compliance guidance. That request is outside what I'm able to "
    "help with here; please consult a qualified professional."
)


def is_out_of_scope(text: str) -> bool:
    return bool(_PATTERN.search(text))
