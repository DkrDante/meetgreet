from abc import ABC, abstractmethod
from pydantic import BaseModel


class ActionItem(BaseModel):
    task: str
    owner: str | None = None
    deadline: str | None = None


class MeetingSummary(BaseModel):
    summary: str
    key_decisions: list[str]
    action_items: list[ActionItem]


class SummarizationError(Exception):
    pass


class SummarizerProvider(ABC):
    @abstractmethod
    def summarize(self, transcript: str) -> MeetingSummary:
        ...
