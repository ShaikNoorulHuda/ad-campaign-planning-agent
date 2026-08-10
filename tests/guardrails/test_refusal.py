from guardrails.refusal import is_out_of_scope


def test_flags_legal_advice_request():
    assert is_out_of_scope("Can you give me legal advice on this ad contract dispute?")


def test_flags_financial_advice_request():
    assert is_out_of_scope("Should I invest my savings in this client's stock?")


def test_does_not_flag_normal_campaign_brief():
    assert not is_out_of_scope("Plan a 4-week campaign in Zone X, budget £50k, audience commuters.")


def test_does_not_false_positive_on_sue_substring():
    assert not is_out_of_scope("there's an issue with the creative asset")
