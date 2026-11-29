from __future__ import annotations

from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, field_validator


class NewsArticle(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str
    originallink: str | None = None
    link: str
    description: str
    pubDate: str

    @field_validator("originallink", "link")
    @classmethod
    def validate_http_url(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return value
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("news links must use http or https")
        return value


class CandidateNewsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    result_id: str
    etf_code: str
    official_name: str
    status: Literal["completed", "no_results"]
    provider: Literal["NAVER_API_HUB"] = "NAVER_API_HUB"
    last_build_date: str | None
    received_at: datetime
    total: int
    items: list[NewsArticle]
