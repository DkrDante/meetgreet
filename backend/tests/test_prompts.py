from app.services.llm.prompts import SYSTEM_PROMPT, build_user_prompt
from app.services.llm.base import ActionItem, MeetingSummary


def test_system_prompt_defines_decision_vs_action_item():
    assert "KEY DECISION" in SYSTEM_PROMPT
    assert "ACTION ITEM" in SYSTEM_PROMPT
    assert "null" in SYSTEM_PROMPT


def test_build_user_prompt_includes_transcript():
    prompt = build_user_prompt("Alice: let's ship Friday.")
    assert "Alice: let's ship Friday." in prompt


def test_meeting_summary_allows_empty_lists():
    summary = MeetingSummary(summary="Short chat, nothing decided.", key_decisions=[], action_items=[])
    assert summary.key_decisions == []
    assert summary.action_items == []


def test_action_item_defaults_owner_and_deadline_to_none():
    item = ActionItem(task="Send notes")
    assert item.owner is None
    assert item.deadline is None
