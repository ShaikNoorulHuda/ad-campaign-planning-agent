import pytest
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


def test_rejects_path_traversal_in_log_event(tmp_path):
    """Verify that path traversal attempts (../, etc.) raise ValueError."""
    logger = AuditLogger(audit_log_dir=str(tmp_path))
    with pytest.raises(ValueError, match="invalid session_id"):
        logger.log_event("../evil", "tool_call", {})
    with pytest.raises(ValueError, match="invalid session_id"):
        logger.log_event("../../etc/passwd", "tool_call", {})
    with pytest.raises(ValueError, match="invalid session_id"):
        logger.log_event("session/with/slash", "tool_call", {})


def test_rejects_path_traversal_in_read_session(tmp_path):
    """Verify that path traversal attempts in read also raise ValueError."""
    logger = AuditLogger(audit_log_dir=str(tmp_path))
    with pytest.raises(ValueError, match="invalid session_id"):
        logger.read_session("../evil")
    with pytest.raises(ValueError, match="invalid session_id"):
        logger.read_session("../../etc/passwd")


def test_handles_non_serializable_objects(tmp_path):
    """Verify that non-JSON-serializable objects degrade gracefully to strings."""
    logger = AuditLogger(audit_log_dir=str(tmp_path))

    class CustomObject:
        def __str__(self):
            return "CustomObject instance"

    # This should not raise; the CustomObject should be converted to a string
    logger.log_event("session-1", "tool_result", {"obj": CustomObject()})

    events = logger.read_session("session-1")
    assert len(events) == 1
    assert "obj" in events[0]["payload"]
    # The object should be stringified
    assert "CustomObject instance" in events[0]["payload"]["obj"]
