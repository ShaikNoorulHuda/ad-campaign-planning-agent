from unittest.mock import MagicMock

from agent.tools import TOOL_SCHEMAS, build_dispatch_table


def test_tool_schemas_cover_all_four_tools():
    names = {t["name"] for t in TOOL_SCHEMAS}
    assert names == {
        "check_inventory",
        "get_audience_data",
        "calculate_pricing",
        "search_compliance",
    }
    for tool in TOOL_SCHEMAS:
        assert "description" in tool
        assert "input_schema" in tool
        assert tool["input_schema"]["type"] == "object"


def test_dispatch_table_routes_to_correct_connector():
    inventory = MagicMock()
    inventory.check_availability.return_value = [{"screen_id": "X"}]
    audience = MagicMock()
    pricing = MagicMock()
    retriever = MagicMock()

    table = build_dispatch_table(inventory, audience, pricing, retriever)

    result = table["check_inventory"]({"zone": "Zone X", "weeks": 4})
    assert result == [{"screen_id": "X"}]
    inventory.check_availability.assert_called_once_with(zone="Zone X", weeks=4)

    table["search_compliance"]({"query": "alcohol rules", "k": 2})
    retriever.search.assert_called_once_with(query="alcohol rules", k=2)
