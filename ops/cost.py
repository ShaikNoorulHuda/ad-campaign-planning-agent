"""Rough token/cost estimation for the ops dashboard and MLflow logging.

Character-count heuristic (chars / 4), not a real tokenizer — good enough
for a relative cost trend across requests, not billing-accurate. Documented
here rather than presented as precise.
"""

_USD_PER_1K_TOKENS = {"mock": 0.0, "anthropic": 0.003, "azure_openai": 0.005}


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def estimate_cost_usd(tokens: int, provider: str) -> float:
    rate = _USD_PER_1K_TOKENS.get(provider, 0.0)
    return round((tokens / 1000) * rate, 6)
