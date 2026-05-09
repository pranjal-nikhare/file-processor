import json
from datetime import datetime
from typing import Self

from pydantic import BaseModel, model_validator


class ThreadMessage(BaseModel):
    text: str
    timestamp: datetime


class ThreadFile(BaseModel):
    file_name: str
    r2_key: str


class Thread(BaseModel):
    thread_id: str
    user_id: str
    files: list[ThreadFile] = []
    messages: list[ThreadMessage] = []
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _coerce_csv_fields(cls, data: dict) -> dict:
        # CSV stores files and messages as JSON strings
        if isinstance(data.get("files"), str):
            data["files"] = json.loads(data["files"] or "[]")
        if isinstance(data.get("messages"), str):
            data["messages"] = json.loads(data["messages"] or "[]")
        return data

    @classmethod
    def from_row(cls, row: dict) -> Self:
        return cls(**row)
