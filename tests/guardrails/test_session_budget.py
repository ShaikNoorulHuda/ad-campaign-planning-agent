import pytest

from guardrails.session_budget import SessionBudgetExceeded, SessionBudgetTracker


def test_allows_requests_under_limit():
    tracker = SessionBudgetTracker(max_requests_per_session=2, max_tool_calls_per_session=10)
    tracker.check_and_increment_request("s1")
    tracker.check_and_increment_request("s1")  # 2nd is still allowed


def test_raises_once_request_limit_exceeded():
    tracker = SessionBudgetTracker(max_requests_per_session=1, max_tool_calls_per_session=10)
    tracker.check_and_increment_request("s1")
    with pytest.raises(SessionBudgetExceeded):
        tracker.check_and_increment_request("s1")


def test_raises_once_tool_call_limit_exceeded():
    tracker = SessionBudgetTracker(max_requests_per_session=10, max_tool_calls_per_session=1)
    tracker.check_and_increment_tool_call("s1")
    with pytest.raises(SessionBudgetExceeded):
        tracker.check_and_increment_tool_call("s1")


def test_sessions_tracked_independently():
    tracker = SessionBudgetTracker(max_requests_per_session=1, max_tool_calls_per_session=10)
    tracker.check_and_increment_request("s1")
    tracker.check_and_increment_request("s2")  # different session, not exhausted
