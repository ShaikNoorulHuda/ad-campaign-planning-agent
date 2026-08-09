from connectors.crm import SyntheticCRMConnector


def test_known_client_returns_history():
    conn = SyntheticCRMConnector()
    result = conn.get_client_history("Northwind Retail")
    assert result["client_name"] == "Northwind Retail"
    assert result["is_returning_client"] is True
    assert len(result["past_campaigns"]) >= 1


def test_unknown_client_returns_empty_history():
    conn = SyntheticCRMConnector()
    result = conn.get_client_history("Some Brand Nobody Has Heard Of")
    assert result["is_returning_client"] is False
    assert result["past_campaigns"] == []
