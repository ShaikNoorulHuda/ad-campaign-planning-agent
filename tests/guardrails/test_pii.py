from guardrails.pii import redact_pii


def test_redacts_email():
    text = "Contact me at jane.doe@example.com for details."
    result = redact_pii(text)
    assert "jane.doe@example.com" not in result
    assert "[REDACTED_EMAIL]" in result


def test_redacts_uk_phone_number():
    text = "Call me on 07911 123456 tomorrow."
    result = redact_pii(text)
    assert "07911 123456" not in result
    assert "[REDACTED_PHONE]" in result


def test_redacts_card_like_number():
    text = "Card is 4111 1111 1111 1111 expiring soon."
    result = redact_pii(text)
    assert "4111 1111 1111 1111" not in result
    assert "[REDACTED_CARD]" in result


def test_leaves_ordinary_text_untouched():
    text = "Plan a 4-week campaign in Zone X, budget £50k, audience commuters."
    assert redact_pii(text) == text


def test_card_redaction_preserves_surrounding_space():
    text = "Card is 4111 1111 1111 1111 expiring soon."
    result = redact_pii(text)
    assert result == "Card is [REDACTED_CARD] expiring soon."


def test_email_redaction_does_not_swallow_trailing_period():
    text = "email me at jane@example.com."
    result = redact_pii(text)
    assert result == "email me at [REDACTED_EMAIL]."


def test_sequence_of_unrelated_numbers_is_not_redacted_as_card():
    text = "Total 42000 28000 65000 12000 impressions"
    assert redact_pii(text) == text
