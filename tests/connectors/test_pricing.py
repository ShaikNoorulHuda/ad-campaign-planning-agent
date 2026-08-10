from connectors.pricing import PricingConnector


def test_calculates_total_across_slots():
    conn = PricingConnector()
    slots = [
        {
            "screen_id": "RO-ZX-00",
            "channel": "Roadside",
            "weekly_rate_gbp": 1800.0,
            "available_weeks": [1, 2, 3, 4],
        },
        {
            "screen_id": "RA-ZX-00",
            "channel": "Rail",
            "weekly_rate_gbp": 2600.0,
            "available_weeks": [1, 2, 3, 4],
        },
    ]
    result = conn.calculate(slots=slots, weeks=4)
    assert result["total_gbp"] == 1800.0 * 4 + 2600.0 * 4
    assert len(result["breakdown"]) == 2
    assert result["breakdown"][0]["weeks_booked"] == 4


def test_caps_weeks_booked_to_availability():
    conn = PricingConnector()
    slots = [
        {
            "screen_id": "RO-ZX-00",
            "channel": "Roadside",
            "weekly_rate_gbp": 1000.0,
            "available_weeks": [1, 2],
        },
    ]
    result = conn.calculate(slots=slots, weeks=4)
    assert result["breakdown"][0]["weeks_booked"] == 2
    assert result["total_gbp"] == 2000.0
