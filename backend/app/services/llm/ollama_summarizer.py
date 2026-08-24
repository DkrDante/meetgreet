import json

from openai import APIConnectionError, OpenAI
from pydantic import ValidationError

from app.services.llm.base import MeetingSummary, SummarizationError, SummarizerProvider
from app.services.llm.prompts import SYSTEM_PROMPT, build_user_prompt


class OllamaSummarizer(SummarizerProvider):
    def __init__(self, model: str = "llama3:8b", base_url: str = "http://localhost:11434/v1"):
        self._client = OpenAI(api_key="ollama", base_url=base_url)
        self._model = model

    def summarize(self, transcript: str) -> MeetingSummary:
        if not transcript.strip():
            raise SummarizationError("Transcript is empty; nothing to summarize")

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(transcript)},
                ],
                response_format={"type": "json_object"},
            )
        except APIConnectionError as exc:
            raise SummarizationError(
                f"Could not reach local Ollama server: {exc}"
            ) from exc

        content = response.choices[0].message.content if response.choices else None
        if content is None:
            raise SummarizationError("Local LLM returned no summary content")

        try:
            data = json.loads(content)
            return MeetingSummary.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise SummarizationError(f"Local LLM returned malformed summary JSON: {exc}") from exc
