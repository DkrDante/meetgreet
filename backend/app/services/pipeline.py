import logging
from pathlib import Path
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Meeting
from app.config import settings
from app.services.asr.base import TranscriptionError
from app.services.asr.whisper_provider import WhisperASRProvider
from app.services.asr.local_whisper_provider import LocalWhisperProvider
from app.services.llm.base import SummarizationError
from app.services.llm.openai_summarizer import OpenAISummarizer
from app.services.llm.ollama_summarizer import OllamaSummarizer

logger = logging.getLogger(__name__)


def get_asr_provider():
    if settings.asr_provider == "openai_whisper":
        return WhisperASRProvider(api_key=settings.openai_api_key, model=settings.whisper_model)
    if settings.asr_provider == "local_whisper":
        return LocalWhisperProvider(model_size=settings.local_whisper_model_size)
    raise ValueError(f"Unknown ASR provider: {settings.asr_provider}")


def get_llm_provider():
    if settings.llm_provider == "openai":
        return OpenAISummarizer(api_key=settings.openai_api_key, model=settings.llm_model)
    if settings.llm_provider == "ollama":
        return OllamaSummarizer(model=settings.llm_model, base_url=settings.ollama_base_url)
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")


def _set_status(db: Session, meeting: Meeting, **fields) -> None:
    for key, value in fields.items():
        setattr(meeting, key, value)
    db.add(meeting)
    db.commit()


def run_pipeline(meeting_id: str) -> None:
    db = SessionLocal()
    try:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            logger.error("Meeting %s not found for pipeline run", meeting_id)
            return

        _set_status(db, meeting, status="transcribing")
        try:
            asr = get_asr_provider()
            transcript = asr.transcribe(Path(meeting.audio_path))
        except TranscriptionError as exc:
            logger.warning("Transcription failed for %s: %s", meeting_id, exc)
            _set_status(db, meeting, status="failed", failed_stage="transcribing", failure_reason=str(exc))
            return

        _set_status(db, meeting, transcript=transcript, status="summarizing")
        try:
            llm = get_llm_provider()
            result = llm.summarize(transcript)
        except SummarizationError as exc:
            logger.warning("Summarization failed for %s: %s", meeting_id, exc)
            _set_status(db, meeting, status="failed", failed_stage="summarizing", failure_reason=str(exc))
            return

        _set_status(
            db,
            meeting,
            status="done",
            summary=result.summary,
            key_decisions=result.key_decisions,
            action_items=[item.model_dump() for item in result.action_items],
        )
    except Exception as exc:  # last-resort guard so a bug never leaves status stuck mid-pipeline
        logger.exception("Unhandled pipeline error for meeting %s", meeting_id)
        try:
            db.rollback()
            meeting = db.get(Meeting, meeting_id)
            if meeting is not None:
                _set_status(db, meeting, status="failed", failed_stage="pipeline", failure_reason=str(exc))
        except Exception:
            # Last-resort guard's own recovery failed (e.g. DB connection lost). Never let this
            # propagate — log it and leave the meeting in whatever status it last had rather than
            # crashing run_pipeline itself.
            logger.exception("Failed to record pipeline failure for meeting %s", meeting_id)
    finally:
        db.close()
