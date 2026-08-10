import pytest

from connectors.errors import ConnectorError
from connectors.inventory import SyntheticInventoryConnector


def test_returns_slots_for_all_channels_by_default():
    conn = SyntheticInventoryConnector(seed=42)
    slots = conn.check_availability(zone="Zone X", weeks=4)
    channels = {s.channel for s in slots}
    assert channels == {"Roadside", "Rail", "Mall", "Airport"}
    assert all(s.zone == "Zone X" for s in slots)
    assert all(s.weekly_rate_gbp > 0 for s in slots)


def test_filters_by_requested_channels():
    conn = SyntheticInventoryConnector(seed=42)
    slots = conn.check_availability(zone="Zone X", weeks=4, channels=["Rail"])
    assert all(s.channel == "Rail" for s in slots)
    assert len(slots) > 0


def test_deterministic_given_same_seed():
    conn_a = SyntheticInventoryConnector(seed=7)
    conn_b = SyntheticInventoryConnector(seed=7)
    assert conn_a.check_availability(zone="Zone X", weeks=4) == conn_b.check_availability(
        zone="Zone X", weeks=4
    )


def test_raises_on_unknown_channel():
    conn = SyntheticInventoryConnector(seed=42)
    with pytest.raises(ConnectorError, match="unknown channel"):
        conn.check_availability(zone="Zone X", weeks=4, channels=["InvalidChannel"])
    with pytest.raises(ConnectorError, match="unknown channel"):
        conn.check_availability(zone="Zone X", weeks=4, channels=["Rail", "FakeChannel"])
