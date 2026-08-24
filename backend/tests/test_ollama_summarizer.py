import json
from unittest.mock import MagicMock, patch

import pytest
from openai import APIConnectionError

from app.services.llm.base import SummarizationError
from app.services.llm.ollama_summarizer import OllamaSummarizer


def _make_provider():
    return OllamaSummarizer(model="llama3:8b", base_url="http://localhost:11434/v1")


def _fake_completion(content):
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


def test_summarize_raises_summarization_error_on_none_content():
    provider = _make_provider()
    with patch.object(
        provider._client.chat.completions, "create", return_value=_fake_completion(None)
    ):
        with pytest.raises(SummarizationError):
            provider.summarize("some transcript")


def test_summarize_wraps_connection_error_when_ollama_unreachable():
    provider = _make_provider()
    with patch.object(
        provider._client.chat.completions,
        "create",
        side_effect=APIConnectionError(request=MagicMock()),
    ):
        with pytest.raises(SummarizationError):
            provider.summarize("some transcript")
