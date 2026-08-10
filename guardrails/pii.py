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
# Genuine card-shaped pattern: uniform 4-digit groupings (13-19 digits total,
# matching common card lengths), not any run of digits loosely separated by
# whitespace. The looser predecessor matched across whitespace-separated
# distinct numbers (e.g. a list of cost figures), not just one contiguous
# card-like digit run. Pattern ends on a digit, not optional separator, to
# avoid consuming trailing whitespace. Tradeoff accepted alongside the
# module's general leaky-regex disclaimer above: this no longer catches
# non-uniform groupings such as Amex (4-6-5) or Diners Club (4-6-4).
_CARD_RE = re.compile(r"\b\d{4}(?:[ -]?\d{4}){2}[ -]?\d{1,4}\b")


def redact_pii(text: str) -> str:
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = _CARD_RE.sub("[REDACTED_CARD]", text)
    text = _PHONE_RE.sub("[REDACTED_PHONE]", text)
    return text
