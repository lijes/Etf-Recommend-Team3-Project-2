from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    investment_amount: Annotated[int, Field(gt=0)]
    options_version: Literal["v1.0.0"]
    investment_period_id: Literal["1y", "3y", "5y"]
    theme_id: Literal[
        "semiconductor",
        "secondary_battery",
        "automotive",
        "finance",
        "bio_healthcare",
        "ai_robotics",
        "k_content",
        "eco_friendly",
    ]
    risk_profile_id: Literal["conservative", "balanced", "growth", "aggressive"]


RecommendationValidationRequest = RecommendationRequest


class RecommendationValidationResponse(BaseModel):
    valid: Literal[True] = True


class MetricValue(BaseModel):
    id: str
    label: str
    value: float
    unit: str
    observation_start: str | None
    observation_end: str


class ThemeEvidence(BaseModel):
    field: str
    matched_keyword: str
    matched_text: str


class FilterResult(BaseModel):
    id: str
    label: str
    passed: bool
    reason: str


class CandidateResult(BaseModel):
    rank: int
    etf_code: str
    official_name: str
    index_name: str | None
    score: float
    metrics: list[MetricValue]
    theme_evidence: list[ThemeEvidence]
    filter_results: list[FilterResult]


class RecommendationResult(BaseModel):
    result_id: str
    status: str
    candidate_count: int
    as_of_date: str | None
    collected_at: str
    source: Literal["KRX"]
    data_mode: Literal["LIVE_API"]
    options_version: str
    rule_version: str
    theme_mapping_version: str
    classification_map_version: str
    observation_period: str
    request_summary: dict[str, object]
    message: str
    excluded_count: int = 0
    excluded_reasons: list[str] = Field(default_factory=list)
    data_quality: dict[str, object] = Field(default_factory=dict)
    candidates: list[CandidateResult] = Field(default_factory=list)


class RecommendationErrorBody(BaseModel):
    code: str
    message: str
    retryable: bool = False
