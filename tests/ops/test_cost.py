from ops.cost import estimate_cost_usd, estimate_tokens


def test_estimate_tokens_scales_with_length():
    assert estimate_tokens("a" * 400) > estimate_tokens("a" * 40)
    assert estimate_tokens("") >= 1


def test_estimate_cost_zero_for_mock_provider():
    assert estimate_cost_usd(10_000, "mock") == 0.0


def test_estimate_cost_positive_for_paid_provider():
    assert estimate_cost_usd(10_000, "anthropic") > 0.0
