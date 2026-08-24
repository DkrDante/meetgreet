from datetime import datetime
from pydantic import BaseModel


class ActionItemSchema(BaseModel):
    task: str
    owner: str | None = None
    deadline: str | None = None


class MeetingListItem(BaseModel):
    id: str
    filename: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MeetingDetail(BaseModel):
    id: str
    filename: str
    status: str
    failed_stage: str | None
    failure_reason: str | None
    transcript: str | None
    summary: str | None
    key_decisions: list[str] | None
    action_items: list[ActionItemSchema] | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UploadResponse(BaseModel):
    id: str
    status: str
