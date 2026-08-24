import json
from openai import (
    OpenAI,
    APIConnectionError,
    APIError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from pydantic import ValidationError

from app.services.llm.base import SummarizerProvider, MeetingSummary, SummarizationError
from app.services.llm.prompts import SYSTEM_PROMPT, build_user_prompt

# Transient errors worth retrying (rate limit, timeout, 5xx, connection drop). These are
# APIError subclasses, so they must be checked/re-raised before the generic `except APIError`
# fallback below -- otherwise that fallback would swallow them without ever retrying.
RETRYABLE_ERRORS = (RateLimitError, APITimeoutError, InternalServerError, APIConnectionError)

RESPONSE_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "meeting_summary",
        "schema": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "key_decisions": {"type": "array", "items": {"type": "string"}},
                "action_items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "task": {"type": "string"},
                            "owner": {"type": ["string", "null"]},
                            "deadline": {"type": ["string", "null"]},
                        },
                        "required": ["task", "owner", "deadline"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["summary", "key_decisions", "action_items"],
            "additionalProperties": False,
        },
        "strict": True,
    },
}


class OpenAISummarizer(SummarizerProvider):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def summarize(self, transcript: str) -> MeetingSummary:
        if not transcript.strip():
            raise SummarizationError("Transcript is empty; nothing to summarize")
        try:
            raw = self._call_llm(transcript)
        except RETRYABLE_ERRORS as exc:
            raise SummarizationError(f"Failed after retries: {exc}") from exc
        try:
            data = json.loads(raw)
            return MeetingSummary.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise SummarizationError(f"LLM returned malformed summary JSON: {exc}") from exc

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception_type(RETRYABLE_ERRORS),
        reraise=True,
    )
    def _call_llm(self, transcript: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(transcript)},
                ],
                response_format=RESPONSE_SCHEMA,
            )
            content = response.choices[0].message.content
            if content is None:
                # The model returned a refusal or was blocked by a content filter --
                # not a malformed-JSON case, so raise directly rather than letting
                # json.loads(None) blow up with a raw TypeError.
                raise SummarizationError(
                    "LLM returned no summary content (possible refusal or content filter)"
                )
            return content
        except RETRYABLE_ERRORS:
            raise
        except APIError as exc:
            raise SummarizationError(f"OpenAI API error: {exc}") from exc
