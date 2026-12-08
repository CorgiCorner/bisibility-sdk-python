"""Unified project schedule contracts."""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypeAlias

from pydantic import ConfigDict, Field, model_validator

from .model_base import BisibilityModel
from .public_ids import KeywordId, RankScheduleId, ScheduleId

ScheduleKindFilter: TypeAlias = Literal[
    "rank",
    "local_monitor",
    "ai",
    "domain_rating",
    "search_console_import",
    "page_indexing",
    "sitemap_fetch",
]
ScheduleStateFilter: TypeAlias = Literal["active", "paused", "archived"]

_Frequency: TypeAlias = Literal["paused", "manual", "daily", "weekly", "monthly", "custom_cron"]
_KeywordIds: TypeAlias = Annotated[list[KeywordId], Field(min_length=1, max_length=500)]
_RankName: TypeAlias = Annotated[str, Field(min_length=1, max_length=80)]
_AiName: TypeAlias = Annotated[str, Field(min_length=1, max_length=200)]
_AiCron: TypeAlias = Annotated[str, Field(min_length=1, max_length=200)]
_AiTimezone: TypeAlias = Annotated[str, Field(min_length=1, max_length=100)]


class ScheduleCadence(BisibilityModel):
    frequency: str
    cron_expression: str | None
    time_of_day: str | None
    timezone: str
    jitter_minutes: int | None


class ScheduleTarget(BisibilityModel):
    type: str
    ids: list[str] | None = None
    domain: str | None = None


class ScheduleTargetSummary(BisibilityModel):
    keywords: int | None = None
    prompts: int | None = None
    monitors: int | None = None
    targets: int | None = None


class Schedule(BisibilityModel):
    id: ScheduleId
    kind: str
    group: str
    actions: list[str]
    name: str
    state: str
    state_reason: str | None
    last_run_at: str | None
    last_run_status: str | None
    cadence: ScheduleCadence
    target: ScheduleTarget
    settings: dict[str, Any]
    limits: dict[str, Any]
    next_run_at: str | None
    monthly_cost_estimate_cents: int | float | None
    target_summary: ScheduleTargetSummary


class SchedulePreviewCapacity(BisibilityModel):
    exceeded: bool
    dimensions: dict[str, Any]


class ScheduleChangePreview(BisibilityModel):
    cost_before_cents: int | float | None
    cost_after_cents: int | float | None
    requires_review: bool
    review_reasons: list[str]
    capacity: SchedulePreviewCapacity | None
    expected_revision: str
    preview_token: str | None
    window_start: str


class _ScheduleInput(BisibilityModel):
    model_config = ConfigDict(extra="forbid")


class ScheduleReviewSubmission(_ScheduleInput):
    preview_token: str = Field(min_length=1, max_length=32768)
    expected_revision: str = Field(pattern=r"^[0-9]{1,100}$")
    window_start: str


class RankScheduleCadencePatch(_ScheduleInput):
    frequency: _Frequency | None = None
    cron_expression: str | None = None
    time_of_day: str | None = None
    timezone: str | None = None
    jitter_minutes: int | None = Field(default=None, ge=0, le=120)


class RankScheduleCadenceInput(RankScheduleCadencePatch):
    frequency: _Frequency


class RankScheduleSettingsPatch(_ScheduleInput):
    provider_policy: str | None = None
    serp_depth: Literal[10, 20, 50, 100] | None = None


class CreateRankSchedule(_ScheduleInput):
    kind: Literal["rank"]
    name: _RankName
    cadence: RankScheduleCadenceInput
    settings: RankScheduleSettingsPatch | None = None
    review: ScheduleReviewSubmission | None = None


class CreateAiSchedule(_ScheduleInput):
    kind: Literal["ai"]
    name: _AiName
    cron: _AiCron
    timezone: _AiTimezone
    configuration: dict[str, Any]
    enabled: bool | None = None
    consent: bool | None = None
    next_run_at: str | None = None
    review: ScheduleReviewSubmission | None = None


CreateScheduleInput: TypeAlias = Annotated[
    CreateRankSchedule | CreateAiSchedule, Field(discriminator="kind")
]


class ChangeScheduleState(_ScheduleInput):
    state: ScheduleStateFilter
    review: ScheduleReviewSubmission | None = None


class RankScheduleTarget(_ScheduleInput):
    keyword_ids: _KeywordIds


class UpdateRankSchedule(_ScheduleInput):
    kind: Literal["rank"]
    name: _RankName | None = None
    cadence: RankScheduleCadencePatch | None = None
    settings: RankScheduleSettingsPatch | None = None
    state: Literal["active", "paused"] | None = None
    target: RankScheduleTarget | None = None
    review: ScheduleReviewSubmission | None = None

    @model_validator(mode="after")
    def _separate_membership_from_properties(self) -> UpdateRankSchedule:
        if self.target is not None and self.model_fields_set.intersection(
            {"name", "cadence", "settings", "state"}
        ):
            raise ValueError("Update schedule membership separately from schedule properties.")
        return self


class UpdateAiSchedule(_ScheduleInput):
    kind: Literal["ai"]
    name: _AiName | None = None
    cron: _AiCron | None = None
    timezone: _AiTimezone | None = None
    configuration: dict[str, Any] | None = None
    enabled: bool | None = None
    consent: bool | None = None
    next_run_at: str | None = None
    state: Literal["active", "paused"] | None = None
    review: ScheduleReviewSubmission | None = None


UpdateScheduleInput: TypeAlias = ChangeScheduleState | UpdateRankSchedule | UpdateAiSchedule


class _KeywordScheduleAssignment(_ScheduleInput):
    keyword_ids: _KeywordIds
    schedule_id: RankScheduleId | None


class SetKeywordScheduleInput(_KeywordScheduleAssignment):
    """Assign keywords to a rank schedule, or pass None to move them to Manual."""

    review: ScheduleReviewSubmission | None = None


class PreviewScheduleCreate(_ScheduleInput):
    operation: Literal["create"]
    schedule: CreateScheduleInput


class PreviewScheduleUpdate(_ScheduleInput):
    operation: Literal["update"]
    schedule_id: ScheduleId
    schedule: UpdateScheduleInput


class PreviewKeywordSchedule(_KeywordScheduleAssignment):
    operation: Literal["set_schedule"]


class PreviewKeywordFrequency(_ScheduleInput):
    operation: Literal["set_frequency"] = Field(
        deprecated="Use operation='set_schedule' to preview schedule assignment."
    )
    keyword_ids: _KeywordIds
    frequency: _Frequency | None = Field(default=None, deprecated="Use schedule_id.")
    schedule: dict[str, Any] | None = Field(default=None, deprecated="Use schedule_id.")


class PreviewKeywordCreate(_ScheduleInput):
    operation: Literal["create_keywords"]
    # The preview endpoint accepts the same payload as add_keywords.
    keywords: Any


PreviewScheduleInput: TypeAlias = Annotated[
    PreviewScheduleCreate
    | PreviewScheduleUpdate
    | PreviewKeywordSchedule
    | PreviewKeywordFrequency
    | PreviewKeywordCreate,
    Field(discriminator="operation"),
]
