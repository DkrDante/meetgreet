import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Meeting
from app.services import pipeline as pipeline_module
from app.services.asr.base import TranscriptionError
from app.services.llm.base import MeetingSummary, ActionItem, SummarizationError


class FakeASR:
    def __init__(self, text=None, error=None):
        self._text, self._error = text, error

    def transcribe(self, audio_path):
        if self._error:
            raise self._error
        return self._text


class FakeLLM:
    def __init__(self, result=None, error=None):
        self._result, self._error = result, error

    def summarize(self, transcript):
        if self._error:
            raise self._error
        return self._result


@pytest.fixture()
def session_local(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(bind=engine)
    TestSessionLocal = sessionmaker(bind=engine)
    monkeypatch.setattr(pipeline_module, "SessionLocal", TestSessionLocal)
    return TestSessionLocal


def _create_meeting(session_local) -> str:
    db = session_local()
    meeting = Meeting(filename="test.mp3", audio_path="/tmp/test.mp3", status="uploaded")
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    db.close()
    return meeting.id


def test_pipeline_success_path(session_local, monkeypatch):
    meeting_id = _create_meeting(session_local)
    monkeypatch.setattr(pipeline_module, "get_asr_provider", lambda: FakeASR(text="hello world"))
    monkeypatch.setattr(
        pipeline_module,
        "get_llm_provider",
        lambda: FakeLLM(
            result=MeetingSummary(
                summary="Short recap",
                key_decisions=["Use Postgres"],
                action_items=[ActionItem(task="Send deck", owner="Priya", deadline="Friday")],
            )
        ),
    )

    pipeline_module.run_pipeline(meeting_id)

    db = session_local()
    meeting = db.get(Meeting, meeting_id)
    assert meeting.status == "done"
    assert meeting.transcript == "hello world"
    assert meeting.summary == "Short recap"
    assert meeting.key_decisions == ["Use Postgres"]
    assert meeting.action_items == [{"task": "Send deck", "owner": "Priya", "deadline": "Friday"}]


def test_pipeline_transcription_failure(session_local, monkeypatch):
    meeting_id = _create_meeting(session_local)
    monkeypatch.setattr(
        pipeline_module, "get_asr_provider", lambda: FakeASR(error=TranscriptionError("corrupt audio"))
    )

    pipeline_module.run_pipeline(meeting_id)

    db = session_local()
    meeting = db.get(Meeting, meeting_id)
    assert meeting.status == "failed"
    assert meeting.failed_stage == "transcribing"
    assert "corrupt audio" in meeting.failure_reason


def test_pipeline_summarization_failure(session_local, monkeypatch):
    meeting_id = _create_meeting(session_local)
    monkeypatch.setattr(pipeline_module, "get_asr_provider", lambda: FakeASR(text="hello world"))
    monkeypatch.setattr(
        pipeline_module, "get_llm_provider", lambda: FakeLLM(error=SummarizationError("malformed json"))
    )

    pipeline_module.run_pipeline(meeting_id)

    db = session_local()
    meeting = db.get(Meeting, meeting_id)
    assert meeting.status == "failed"
    assert meeting.failed_stage == "summarizing"
    assert "malformed json" in meeting.failure_reason


def test_pipeline_outer_recovery_failure_does_not_propagate(session_local, monkeypatch):
    """If the outer catch-all's own recovery attempt (db.get + _set_status) itself raises
    (e.g. a lost DB connection), run_pipeline must swallow it and return normally instead
    of crashing — otherwise a job can be left silently stuck with no failed_stage/failure_reason
    ever recorded.
    """
    meeting_id = _create_meeting(session_local)

    # A non-TranscriptionError bug falls through the inner except block and is only caught
    # by the outer catch-all.
    def broken_asr_provider():
        raise RuntimeError("boom")

    monkeypatch.setattr(pipeline_module, "get_asr_provider", broken_asr_provider)

    original_set_status = pipeline_module._set_status
    call_count = {"n": 0}

    def flaky_set_status(db, meeting, **fields):
        call_count["n"] += 1
        if call_count["n"] == 1:
            # First call: the "transcribing" transition succeeds normally.
            return original_set_status(db, meeting, **fields)
        # Second call: the outer except block's own recovery attempt fails.
        raise RuntimeError("db connection lost")

    monkeypatch.setattr(pipeline_module, "_set_status", flaky_set_status)

    # Must not raise.
    pipeline_module.run_pipeline(meeting_id)

    db = session_local()
    meeting = db.get(Meeting, meeting_id)
    # Recovery failed, so the meeting is left in whatever status it last successfully
    # reached rather than "failed" — the key guarantee is that run_pipeline didn't crash.
    assert meeting.status == "transcribing"
