"""Regex-based PII redaction.

Applied both before any prompt leaves the process to an LLM provider, and
again on stored/displayed content, per the design's PII boundary.

Known limitation, stated here deliberately: regex detection is leaky — it
misses names, addresses, and context-dependent identifiers, and can
false-positive on ordinary numbers. A production system would use a
dedicated PII engine (e.g. Microsoft Presidio, or a cloud DLP API) with
entity-recognition models, not pattern matching.
"""

import re

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Mobile-format-focused (07xxx); does not match landlines or country-code-prefixed numbers.
_PHONE_RE = re.compile(r"\b0\d{3,4}[\s-]?\d{5,6}\b")
# Pattern ends on a digit, not optional separator, to avoid consuming trailing whitespace.
_CARD_RE = re.compile(r"\b\d(?:[\s-]?\d){12,18}\b")


def redact_pii(text: str) -> str:
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = _CARD_RE.sub("[REDACTED_CARD]", text)
    text = _PHONE_RE.sub("[REDACTED_PHONE]", text)
    return text
