"""Model Playground request and retained-result contracts."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import ConfigDict, Field

from .model_base import BisibilityModel
from .public_ids import AgentReportId, ConnectionId, ProjectId

ModelPlaygroundProviderId: TypeAlias = Literal[
    "openai", "anthropic", "openrouter", "vercel_ai_gateway"
]
ModelPlaygroundSearchMode: TypeAlias = Literal[
    "off",
    "openai_web_search",
    "anthropic_web_search_20250305",
    "openrouter_web_exa",
    "gateway_perplexity_search",
]
ModelPlaygroundAllowedProvider: TypeAlias = Literal[
    "alibaba",
    "anthropic",
    "azure",
    "baseten",
    "bedrock",
    "bfl",
    "boundless",
    "browserbase",
    "bytedance",
    "callstack",
    "cerebras",
    "claudeaws",
    "cohere",
    "crusoe",
    "deepinfra",
    "deepseek",
    "digitalocean",
    "elevenlabs",
    "elorian",
    "exa",
    "fireworks",
    "fish-audio",
    "friendli",
    "gmicloud",
    "google",
    "groq",
    "heygen",
    "humansand",
    "inception",
    "inceptron",
    "inference-net",
    "interfaze",
    "klingai",
    "liquid",
    "meituan",
    "meta",
    "minimax",
    "mistral",
    "mixedbread",
    "modal",
    "moonshotai",
    "morph",
    "nace-ai",
    "nebius",
    "novita",
    "nvidia",
    "openai",
    "parallel",
    "parasail",
    "pareto",
    "particle",
    "perplexity",
    "poolside",
    "prodia",
    "quiverai",
    "recraft",
    "reflection",
    "relace",
    "runinfra",
    "runware",
    "sail-research",
    "sakana",
    "scaledown",
    "stealth",
    "stepfun",
    "streamlake",
    "subconscious",
    "tako",
    "telnyx",
    "tencent",
    "thinkingmachines",
    "togetherai",
    "topaz",
    "typesafe-ai",
    "vertex",
    "voyage",
    "wafer",
    "xai",
    "xiaomi",
    "zai",
]

_RUN_UUID_PATTERN = (
    r"^(?:[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}|"
    r"00000000-0000-0000-0000-000000000000|ffffffff-ffff-ffff-ffff-ffffffffffff)$"
)
_Uuid: TypeAlias = Annotated[str, Field(pattern=_RUN_UUID_PATTERN)]
_WorkspaceId: TypeAlias = Annotated[str, Field(pattern=r"^wrkspc_[A-Za-z0-9]{1,64}$")]
_Identifier: TypeAlias = Annotated[
    str, Field(max_length=256, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")
]
_AttemptId: TypeAlias = Annotated[str, Field(min_length=1, max_length=256)]
_Language: TypeAlias = Annotated[str, Field(pattern=r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,4})?$")]
_Amount: TypeAlias = Annotated[str, Field(pattern=r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")]
_Currency: TypeAlias = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
_Country: TypeAlias = Annotated[str, Field(pattern=r"^[A-Z]{2}$")]


class _PlaygroundInput(BisibilityModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class _PlaygroundResponse(BisibilityModel):
    model_config = ConfigDict(strict=True)


class ModelPlaygroundCatalogQuery(_PlaygroundInput):
    provider_id: ModelPlaygroundProviderId
    connection_id: ConnectionId
    workspace_id: _WorkspaceId | None = None


class ModelPlaygroundSearchInput(_PlaygroundInput):
    mode: ModelPlaygroundSearchMode
    country_code: _Country | None = None
    max_calls: int | None = Field(default=None, ge=1, le=10)


class ModelPlaygroundColumnSettingsInput(_PlaygroundInput):
    max_output_tokens: int = Field(ge=16, le=4096)
    search: ModelPlaygroundSearchInput
    allowed_providers: list[ModelPlaygroundAllowedProvider] | None = Field(
        default=None, min_length=1, max_length=16
    )
    temperature: float | None = Field(default=None, ge=0, le=2)
    workspace_id: _WorkspaceId | None = None


class ModelPlaygroundPaymentInput(_PlaygroundInput):
    funding_source: Literal["byok"]
    option_id: _Identifier


class ModelPlaygroundColumnInput(_PlaygroundInput):
    column_id: _Uuid
    connection_id: ConnectionId
    model_id: _Identifier
    payment: ModelPlaygroundPaymentInput
    provider_id: ModelPlaygroundProviderId
    settings: ModelPlaygroundColumnSettingsInput
    source_kind: Literal["raw_model"]


class ModelPlaygroundPreviewInput(_PlaygroundInput):
    version: Literal[1]
    prompt: str = Field(min_length=1)
    response_language: _Language
    columns: list[ModelPlaygroundColumnInput] = Field(min_length=1, max_length=6)


class ModelPlaygroundConfirmation(_PlaygroundInput):
    nonce: _Uuid
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    attempt_ids: list[_AttemptId] = Field(min_length=1)


class ModelPlaygroundCreateInput(_PlaygroundInput):
    version: Literal[1]
    quote_id: _Uuid
    consent: Literal["non_guaranteed_estimate_v1"]
    confirm_unknown: ModelPlaygroundConfirmation | None = None


class ModelPlaygroundCapabilityEvidence(_PlaygroundResponse):
    documentation_url: str
    fixture_revision: str | None
    reviewed_at: str


class ModelPlaygroundCatalogSearch(_PlaygroundResponse):
    country_hint: bool
    evidence: ModelPlaygroundCapabilityEvidence
    max_calls: int | None
    mode: str


class ModelPlaygroundCatalogModel(_PlaygroundResponse):
    availability: str
    capability_version: str
    max_output_tokens: int
    model_id: str
    protocol: str
    provider_id: str
    search: list[ModelPlaygroundCatalogSearch]
    source_kind: Literal["raw_model"]
    temperature: bool
    text: ModelPlaygroundCapabilityEvidence


class ModelPlaygroundCatalogRecognition(_PlaygroundResponse):
    recognition: str
    skipped_entries: int
    traversal: Literal["complete"]


class ModelPlaygroundCatalog(_PlaygroundResponse):
    version: Literal[1]
    capability_version: str
    expires_at: str
    fetched_at: str
    models: list[ModelPlaygroundCatalogModel]
    provider_id: str
    recognition: ModelPlaygroundCatalogRecognition | None = None
    workspace_id: _WorkspaceId | None = None


class ModelPlaygroundEstimatedMoney(_PlaygroundResponse):
    amount: _Amount
    basis: Literal["rate_card"]
    certainty: Literal["estimated"]
    currency: _Currency
    rate_card_version: str


class ModelPlaygroundUnknownMoney(_PlaygroundResponse):
    amount: None
    basis: Literal["unknown"]
    certainty: Literal["unknown"]
    currency: _Currency
    rate_card_version: None


class ModelPlaygroundForecast(_PlaygroundResponse):
    column_id: _Uuid
    complete: bool
    money: ModelPlaygroundEstimatedMoney | ModelPlaygroundUnknownMoney = Field(
        discriminator="certainty"
    )


class ModelPlaygroundEstimate(_PlaygroundResponse):
    version: Literal[1]
    estimated_at: str
    budget_available: bool
    forecasts: list[ModelPlaygroundForecast]


class ModelPlaygroundPreview(_PlaygroundResponse):
    version: Literal[1]
    quote_id: _Uuid
    expires_at: str
    forecasts: list[ModelPlaygroundForecast]


class ModelPlaygroundAdmissionRefusal(_PlaygroundResponse):
    reason: str
    quote_invalidated: Literal[True]


class ModelPlaygroundAttempt(_PlaygroundResponse):
    id: _AttemptId
    column_id: _Uuid
    state: str


class ModelPlaygroundAdmitted(_PlaygroundResponse):
    kind: Literal["admitted"]
    quote_id: _Uuid
    run_id: _Uuid
    column_attempts: dict[str, _AttemptId]
    attempts: list[ModelPlaygroundAttempt]
    replayed: bool
    earlier_attempt_unconfirmed: bool
    replacement_refusal: ModelPlaygroundAdmissionRefusal | None = None


class ModelPlaygroundConfirmationRequired(_PlaygroundResponse):
    kind: Literal["confirmation_required"]
    earlier_attempt_unconfirmed: Literal[True]
    nonce: _Uuid
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    attempt_ids: list[_AttemptId]


class ModelPlaygroundNotDispatched(ModelPlaygroundAdmissionRefusal):
    kind: Literal["not_dispatched"]


ModelPlaygroundAdmission: TypeAlias = Annotated[
    ModelPlaygroundAdmitted | ModelPlaygroundConfirmationRequired | ModelPlaygroundNotDispatched,
    Field(discriminator="kind"),
]


class ModelPlaygroundReadSearch(_PlaygroundResponse):
    mode: str
    country_code: _Country | None = None
    max_calls: int | None = None


class ModelPlaygroundReadSettings(_PlaygroundResponse):
    max_output_tokens: int
    search: ModelPlaygroundReadSearch
    allowed_providers: list[str] | None = None
    temperature: float | None = None
    workspace_id: _WorkspaceId | None = None


class ModelPlaygroundReadPayment(_PlaygroundResponse):
    funding_source: str
    option_id: str


class ModelPlaygroundReadColumn(_PlaygroundResponse):
    column_id: _Uuid
    connection_id: (
        ConnectionId | Literal["platform:openai", "platform:anthropic", "platform:openrouter"]
    )
    model_id: str
    payment: ModelPlaygroundReadPayment
    provider_id: str
    settings: ModelPlaygroundReadSettings
    source_kind: Literal["raw_model"]


class ModelPlaygroundSource(_PlaygroundResponse):
    source_id: str
    title: str | None
    url: str


class ModelPlaygroundCitation(ModelPlaygroundSource):
    occurrence_id: str
    start: int | None
    end: int | None


class ModelPlaygroundSourceTotals(_PlaygroundResponse):
    omitted: int | None
    total: int | None


class ModelPlaygroundConsultedSources(ModelPlaygroundSourceTotals):
    sources: list[ModelPlaygroundSource]
    truncated: bool


class ModelPlaygroundReportedMoney(_PlaygroundResponse):
    amount: _Amount
    basis: str
    certainty: Literal["reported"]
    currency: _Currency
    rate_card_version: None


class ModelPlaygroundCostScope(_PlaygroundResponse):
    excludes: list[str]
    includes: list[str]
    kind: str
    unknown: list[str]


class ModelPlaygroundReportedCost(_PlaygroundResponse):
    money: ModelPlaygroundReportedMoney
    scope: ModelPlaygroundCostScope


class ModelPlaygroundUpstreamInference(_PlaygroundResponse):
    input: ModelPlaygroundReportedMoney | None
    output: ModelPlaygroundReportedMoney | None
    total: ModelPlaygroundReportedMoney | None


class ModelPlaygroundCostEvidence(_PlaygroundResponse):
    local_estimate: ModelPlaygroundEstimatedMoney | None
    provider_reported: ModelPlaygroundReportedCost | None
    upstream_inference: ModelPlaygroundUpstreamInference | None
    upstream_inference_discard_reason: Literal["inconsistent"] | None = None


class ModelPlaygroundCurrency(_PlaygroundResponse):
    code: _Currency
    kind: Literal["currency"]


class ModelPlaygroundReceiptAmount(_PlaygroundResponse):
    certainty: str
    unit: ModelPlaygroundCurrency
    value: _Amount | None


class ModelPlaygroundReceiptOption(_PlaygroundResponse):
    connection_id: ConnectionId
    funding_source: Literal["byok"]
    id: str
    payable_unit: ModelPlaygroundCurrency
    provider_id: str
    provider_label: str


class ModelPlaygroundReceipt(_PlaygroundResponse):
    action_id: str
    charge: ModelPlaygroundReceiptAmount
    cost_evidence: Literal["mismatch"] | None = None
    option: ModelPlaygroundReceiptOption
    provider_cost: ModelPlaygroundReceiptAmount
    quote_id: str | None
    state: str


class ModelPlaygroundCacheWrite(_PlaygroundResponse):
    tokens: int | None
    ttl_seconds: int


class ModelPlaygroundUsage(_PlaygroundResponse):
    cache_read_input_tokens: int | None
    cache_write_input_tokens: int | None
    cache_writes: list[ModelPlaygroundCacheWrite]
    completeness: str
    input_cache_accounting: str
    input_tokens: int | None
    output_tokens: int | None
    reasoning_tokens: int | None
    search_calls: int | None
    search_content_tokens: int | None


class ModelPlaygroundRoutingAttempt(_PlaygroundResponse):
    credential_source: str
    outcome: str


class ModelPlaygroundRoutingAttemptCredentials(_PlaygroundResponse):
    version: Literal[1]
    completeness: str
    attempts: list[ModelPlaygroundRoutingAttempt]


class ModelPlaygroundTruncation(_PlaygroundResponse):
    application: bool
    citations: bool
    metadata: Literal[True] | None = None
    provider: bool


class ModelPlaygroundRunResult(_PlaygroundResponse):
    version: Literal[1]
    actual_model_id: str | None
    actual_provider_id: str | None
    answer: str | None
    citation_totals: ModelPlaygroundSourceTotals | None = None
    citations: list[ModelPlaygroundCitation]
    column: ModelPlaygroundReadColumn
    consulted_sources: ModelPlaygroundConsultedSources | None = None
    cost_evidence: ModelPlaygroundCostEvidence | None = None
    duration_ms: int
    failure: str | None
    finished_at: str
    payment_receipt: ModelPlaygroundReceipt | None
    provider_cost: ModelPlaygroundReportedMoney | ModelPlaygroundUnknownMoney = Field(
        discriminator="certainty"
    )
    provider_request_id: str | None
    raw_evidence_id: str | None
    resolved_workspace_id: _WorkspaceId | None = None
    routing_attempt_credentials: ModelPlaygroundRoutingAttemptCredentials | None = None
    routing_violation: Literal["provider_outside_allowed_set"] | None = None
    started_at: str
    state: str
    truncation: ModelPlaygroundTruncation
    usage: ModelPlaygroundUsage


class ModelPlaygroundRunColumn(_PlaygroundResponse):
    attempt_id: str | None
    attempt_state: str | None
    column: ModelPlaygroundReadColumn
    result: ModelPlaygroundRunResult | None
    result_issue: str | None
    state: str


class ModelPlaygroundRun(_PlaygroundResponse):
    version: Literal[1]
    run_id: _Uuid
    project_id: ProjectId
    report_id: AgentReportId | None
    prompt: str
    response_language: _Language
    columns: list[ModelPlaygroundRunColumn]
