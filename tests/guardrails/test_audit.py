from guardrails.audit import AuditLogger


def test_log_then_read_round_trips(tmp_path):
    logger = AuditLogger(audit_log_dir=str(tmp_path))
    logger.log_event("session-1", "tool_call", {"name": "check_inventory"})
    logger.log_event("session-1", "final_response", {"text": "done"})

    events = logger.read_session("session-1")
    assert len(events) == 2
    assert events[0]["event_type"] == "tool_call"
    assert events[0]["session_id"] == "session-1"
    assert "timestamp" in events[0]
    assert events[1]["payload"] == {"text": "done"}


def test_read_unknown_session_returns_empty_list(tmp_path):
    logger = AuditLogger(audit_log_dir=str(tmp_path))
    assert logger.read_session("nope") == []


def test_sessions_are_isolated(tmp_path):
    logger = AuditLogger(audit_log_dir=str(tmp_path))
    logger.log_event("session-a", "tool_call", {})
    logger.log_event("session-b", "tool_call", {})
    assert len(logger.read_session("session-a")) == 1
    assert len(logger.read_session("session-b")) == 1
