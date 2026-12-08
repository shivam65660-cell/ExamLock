"""Pure exam-event policy helpers; informational browser focus/resume events do not count."""

from __future__ import annotations


def evaluate_event(policy: str, threshold: int, current_count: int, event_type: str) -> tuple[int, str]:
    """Return (updated_violation_count, resulting_session_status).

    These events are recorded for audit context but do not increment the
    violation count or trigger a lock:
      - mobile_resume: the student returned from a mobile background state.
      - window_blur: can be caused by a click/focus transfer into the
        cross-origin Google Forms iframe, so it is not reliable evidence of
        leaving the exam.

    Actual page hiding (visibility_hidden/mobile_background), context-menu
    attempts, restricted keyboard shortcuts, fullscreen exit, and page exit
    keep their configured violation behaviour.
    """
    informational = event_type in {"mobile_resume", "window_blur"}
    new_count = current_count + (0 if informational else 1)
    terminate = (
        (policy == "immediate" and not informational and event_type != "time_expired")
        or (not informational and new_count >= threshold)
        or event_type == "time_expired"
    )
    if terminate and event_type != "time_expired":
        status = "terminated"
    elif event_type == "time_expired":
        status = "completed"
    else:
        status = "in_progress"
    return new_count, status
