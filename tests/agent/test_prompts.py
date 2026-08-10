from agent.prompts import PROMPT_VERSION, SYSTEM_PROMPT


def test_prompt_version_is_semver_string():
    parts = PROMPT_VERSION.split(".")
    assert len(parts) == 3
    assert all(p.isdigit() for p in parts)


def test_system_prompt_documents_all_tools_and_rules():
    for tool_name in [
        "check_inventory",
        "get_audience_data",
        "calculate_pricing",
        "search_compliance",
    ]:
        assert tool_name in SYSTEM_PROMPT
    assert "budget" in SYSTEM_PROMPT.lower()
    assert "citation" in SYSTEM_PROMPT.lower() or "cite" in SYSTEM_PROMPT.lower()
