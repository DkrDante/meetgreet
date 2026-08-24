import json
from unittest.mock import MagicMock, patch
import pytest
from openai import APIConnectionError, APIError, InternalServerError, RateLimitError, APITimeoutError

from app.services.llm.base import SummarizationError
from app.services.llm.openai_summarizer import OpenAISummarizer


def _make_provider():
    return OpenAISummarizer(api_key="test-key", model="gpt-4o-mini")


def _fake_completion(content: str):
    message = MagicMock(content=content)
    choice = MagicMock(message=message)
    return MagicMock(choices=[choice])


def test_summarize_raises_on_empty_transcript():
    provider = _make_provider()
    with pytest.raises(SummarizationError):
        provider.summarize("   ")


def test_summarize_parses_valid_json_response():
    provider = _make_provider()
    payload = json.dumps(
        {
            "summary": "Team agreed to launch Friday.",
            "key_decisions": ["Launch on Friday"],
            "action_items": [{"task": "Send invite", "owner": "Sam", "deadline": "Thursday"}],
        }
    )
    with patch.object(
        provider._client.chat.completions, "create", return_value=_fake_completion(payload)
    ):
        result = provider.summarize("Sam: let's launch Friday.")

    assert result.summary == "Team agreed to launch Friday."
    assert result.key_decisions == ["Launch on Friday"]
    assert result.action_items[0].owner == "Sam"


def test_summarize_raises_on_malformed_json():
    provider = _make_provider()
    with patch.object(
        provider._client.chat.completions, "create", return_value=_fake_completion("not json")
    ):
        with pytest.raises(SummarizationError):
            provider.summarize("some transcript")


def test_summarize_wraps_api_error():
    provider = _make_provider()
    with patch.object(
        provider._client.chat.completions,
        "create",
        side_effect=APIError("boom", request=MagicMock(), body=None),
    ):
        with pytest.raises(SummarizationError):
            provider.summarize("some transcript")


def test_summarize_wraps_retry_exhaustion_on_rate_limit():
    """Test that rate limit errors after retries are exhausted are wrapped in SummarizationError."""
    provider = _make_provider()
    mock_response = MagicMock()
    rate_limit_error = RateLimitError("rate limited", response=mock_response, body=None)
    with patch.object(
        provider._client.chat.completions,
        "create",
        side_effect=rate_limit_error,
    ):
        with pytest.raises(SummarizationError) as exc_info:
            provider.summarize("some transcript")
        assert "Failed after retries" in str(exc_info.value)


def test_summarize_wraps_retry_exhaustion_on_timeout():
    """Test that API timeout errors after retries are exhausted are wrapped in SummarizationError."""
    provider = _make_provider()
    timeout_error = APITimeoutError("timeout")
    # APITimeoutError is a special exception without response/body
    with patch.object(
        provider._client.chat.completions,
        "create",
        side_effect=timeout_error,
    ):
        with pytest.raises(SummarizationError) as exc_info:
            provider.summarize("some transcript")
        assert "Failed after retries" in str(exc_info.value)


def test_summarize_raises_summarization_error_on_none_content():
    """A refusal or content-filter response comes back with message.content=None.
    json.loads(None) would raise a raw TypeError; summarize() must instead raise
    SummarizationError so the pipeline records failed_stage='summarizing' rather
    than falling through to its generic catch-all."""
    provider = _make_provider()
    with patch.object(
        provider._client.chat.completions, "create", return_value=_fake_completion(None)
    ):
        with pytest.raises(SummarizationError) as exc_info:
            provider.summarize("some transcript")
        assert "refusal" in str(exc_info.value) or "content" in str(exc_info.value)


def test_summarize_retries_then_raises_on_internal_server_error(monkeypatch):
    """5xx errors (InternalServerError) must be retried, per the design spec, and once
    retries are exhausted the raw OpenAI exception must be wrapped as SummarizationError."""
    provider = _make_provider()
    monkeypatch.setattr(OpenAISummarizer._call_llm.retry, "sleep", lambda _: None)
    server_error = InternalServerError(
        "internal server error", response=MagicMock(status_code=500), body=None
    )
    with patch.object(
        provider._client.chat.completions,
        "create",
        side_effect=server_error,
    ) as mock_create:
        with pytest.raises(SummarizationError) as exc_info:
            provider.summarize("some transcript")
        assert "Failed after retries" in str(exc_info.value)
    assert mock_create.call_count == 3


def test_summarize_retries_then_raises_on_api_connection_error(monkeypatch):
    """Connection drops (APIConnectionError) must be retried too, and wrapped as
    SummarizationError once retries are exhausted."""
    provider = _make_provider()
    monkeypatch.setattr(OpenAISummarizer._call_llm.retry, "sleep", lambda _: None)
    connection_error = APIConnectionError(request=MagicMock())
    with patch.object(
        provider._client.chat.completions,
        "create",
        side_effect=connection_error,
    ) as mock_create:
        with pytest.raises(SummarizationError) as exc_info:
            provider.summarize("some transcript")
        assert "Failed after retries" in str(exc_info.value)
    assert mock_create.call_count == 3
