"""Synchronous client for the Bisibility REST API v1.

The client accepts both project API keys (``bsb_key_live_*``, scoped to a single
project) and personal access tokens (``bsb_pat_live_*``, scoped to all of the
user's projects). PAT routes without a project in the path target a project
via the ``X-Bisibility-Project`` header; pass ``project_id`` to the client to
send it on every request.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from importlib.metadata import PackageNotFoundError, version
from json import JSONDecodeError
from typing import Annotated, Any, Literal, TypeAlias, TypeVar, cast, get_args
from urllib.parse import quote, urlencode, urlsplit
from uuid import UUID

import httpx
from pydantic import AfterValidator, BaseModel, TypeAdapter, ValidationError

from .ai_catalog import AIResearchCatalog
from .analytics_consent import AccountAnalyticsConsent, UpdateAnalyticsConsentInput
from .api_additions import (
    DeleteMeInput,
    DevicePushToken,
    DomainVerificationInput,
    DomainVerificationResponse,
    ListSiteAuditPagesOptions,
    MeDeleted,
    RegisterDevicePushTokenInput,
    SearchPerformanceTotalsOptions,
    SearchPerformanceTotalsResponse,
    SiteAuditPageList,
    SiteAuditRunProgress,
)
from .defaults_review import (
    ProjectDefaultsPreview,
    assert_defaults_support,
    validate_preview_scope,
)
from .errors import (
    BisibilityApiError,
    BisibilityConfigurationError,
    BisibilityNetworkError,
    BisibilityResponseError,
    BisibilityScheduleConflictError,
    BisibilityScheduleReviewRequiredError,
    BisibilityTimeoutError,
    ScheduleConflictCode,
)
from .local_monitor_models_0 import (
    LocalMonitorPointHistoryResponse,
    LocalMonitorRunHistoryResponse,
    LocalMonitorRunResultResponse,
)
from .local_monitor_models_1 import LocalMonitorPointListingsResponse, LocalMonitorPointReport
from .local_monitor_options import (
    LocalMonitorExportOptions,
    LocalMonitorHistoryOptions,
    LocalMonitorReadOptions,
)
from .model_playground import (
    _RUN_UUID_PATTERN,
    ModelPlaygroundAdmission,
    ModelPlaygroundCatalog,
    ModelPlaygroundCatalogQuery,
    ModelPlaygroundCreateInput,
    ModelPlaygroundEstimate,
    ModelPlaygroundPreview,
    ModelPlaygroundPreviewInput,
    ModelPlaygroundRun,
)
from .models import (
    AddCompetitorInput,
    AgentReportResource,
    AgentReportSummary,
    AIAnalysisOutcome,
    AlertRule,
    AlertRuleDeleteResult,
    AlertRuleInput,
    AnalyzeBacklinksOptions,
    AnalyzeBrandVisibilityOptions,
    AnalyzeDomainOverviewOptions,
    ApiKey,
    ApiKeyCreateInput,
    BacklinksOutcome,
    BacklinksSnapshot,
    Capability,
    CloudImportChunkResponse,
    CloudImportCompatibility,
    CloudImportFinalizeResponse,
    CloudImportKeywordUploadChunk,
    CloudImportModel,
    CloudImportPackage,
    CloudImportSectionsUploadChunk,
    CloudImportSessionCreate,
    CloudImportSessionCreateResponse,
    CompareAIPromptsOptions,
    Competitor,
    CompetitorRemoveResult,
    ConnectProviderInput,
    CostEstimate,
    CostEstimateOptions,
    CreateAgentReportInput,
    CreatedApiKey,
    CreatedPersonalAccessToken,
    CreatedTeamInvite,
    CreateKeywordsInput,
    CreateKeywordsResponse,
    CreateProjectInput,
    CreateSavedKeywordsInput,
    CreateSavedKeywordsResponse,
    CreateSavedViewInput,
    CreateSignalInput,
    CreateTeamInviteInput,
    DataResponse,
    DomainOverviewHistoricalRow,
    DomainOverviewModuleResult,
    DomainOverviewOutcome,
    DomainOverviewRankedKeywordsPage,
    DomainOverviewRelevantPages,
    HealthResponse,
    IssuedMigrationToken,
    Keyword,
    KeywordBulkInput,
    KeywordBulkResponse,
    KeywordMatchRequest,
    KeywordMatchResponse,
    KeywordMetricsInput,
    KeywordMetricsResponse,
    KeywordResearchOptions,
    KeywordResearchResponse,
    ListAgentReportsOptions,
    ListCompetitorsResponse,
    ListKeywordsOptions,
    ListMigrationTokensResponse,
    ListRankChecksOptions,
    ListRankedKeywordSuggestionsOptions,
    ListResponse,
    ListSchedulesOptions,
    ListSearchPerformanceQueryStatsOptions,
    ListSignalsOptions,
    ListTrafficSnapshotsOptions,
    LivenessResponse,
    LoadDomainOverviewHistoryOptions,
    LoadDomainOverviewKeywordsOptions,
    LoadDomainOverviewPagesOptions,
    LoadMoreBacklinkRowsOptions,
    LocationSuggestion,
    Me,
    MigrationToken,
    MigrationTokenRevokeResult,
    MintMigrationTokenInput,
    NotificationPreferences,
    NotificationPreferencesPatch,
    NotificationPreferencesUpdated,
    OpenApiDocument,
    PageTrafficSnapshotsResponse,
    PaginationOptions,
    PersonalAccessToken,
    PersonalAccessTokenCreateInput,
    ProblemDetails,
    Project,
    ProjectContext,
    ProjectContextInput,
    ProjectDefaults,
    ProjectDefaultsPatch,
    ProjectOverview,
    ProjectOverviewOptions,
    Provider,
    ProviderBudgets,
    ProviderBudgetsUpdate,
    ProviderConnection,
    ProviderDisconnectResult,
    ProviderRate,
    ProviderSettingsInput,
    ProviderTestResult,
    RankCheck,
    RankCheckRunQueued,
    RankedKeywordSuggestionsResponse,
    RankHistoryExportOptions,
    RankHistoryExportResponse,
    RankHistoryExportRow,
    RankHistoryReportResponse,
    ReadinessResponse,
    RevokedTeamInvite,
    RunRankCheckInput,
    RunRankCheckResult,
    RunRankCheckResultAdapter,
    RunSiteAuditOptions,
    SavedKeyword,
    SavedKeywordDeleteResult,
    SavedView,
    SavedViewDeleteResult,
    SchedulePage,
    SearchLocationsOptions,
    SearchPerformanceQueryStatsResponse,
    Signal,
    SiteAuditReport,
    SitemapMonitor,
    SitemapMonitorListResponse,
    SitemapMonitorPatch,
    StoredResearchReportOptions,
    StoredResearchReportResponse,
    StoredResearchReportsResponse,
    TeamInvite,
    TeamInviteResendResult,
    TeamMember,
    TeamMemberMutationResult,
    TeamMemberRolePatch,
    TeamMemberRoleResult,
    TestProviderConnectionInput,
    TrafficSyncSummary,
    TriggeredAlert,
    TriggeredAlertMuteResult,
    TriggeredAlertsReadResult,
    UpdateKeywordInput,
    UpdateMeInput,
    UpdateProjectInput,
    Webhook,
    WebhookCreateInput,
    WebhookUpdateInput,
)
from .page_indexing import (
    ListPageIndexingUrlsOptions,
    PageIndexingReport,
    PageIndexingSettings,
    PageIndexingSettingsPatch,
    PageIndexingUrls,
)
from .prompt_research_suggestions import (
    PromptResearchSuggestionsGenerateInput,
    PromptResearchSuggestionsGeneration,
    PromptResearchSuggestionsPreview,
    PromptResearchSuggestionsPreviewInput,
)
from .prompt_tracker import (
    PromptResearchAcceptance,
    PromptResearchAcceptanceInput,
    PromptResearchSuggestions,
    PromptTrackerEvidenceOptions,
    PromptTrackerExport,
    PromptTrackerPreview,
    PromptTrackerPreviewInput,
    PromptTrackerPrompt,
    PromptTrackerPromptInput,
    PromptTrackerPromptPatch,
    PromptTrackerRun,
    PromptTrackerRunInput,
    PromptTrackerSample,
    PromptTrackerSchedule,
    PromptTrackerScheduleInput,
    PromptTrackerSchedulePatch,
    PromptTrackerTopic,
    PromptTrackerTopicInput,
    PromptTrackerTopicPatch,
    PromptTrackerTrendOptions,
    PromptTrackerTrends,
)
from .public_ids import PublicIdPrefix, ScheduleId, require_public_id
from .rank_check_runs import (
    ListRankCheckRunsOptions,
    RankCheckRunRead,
    _run_list_response_adapter,
    _run_response_adapter,
)
from .schedules import (
    CreateScheduleInput,
    PreviewScheduleInput,
    Schedule,
    ScheduleChangePreview,
    SetKeywordScheduleInput,
    UpdateScheduleInput,
)
from .search_index import (
    SearchIndexInspectionInput,
    SearchIndexInspections,
    SearchIndexSitemapResponse,
    SearchIndexSitemaps,
)
from .tracking_ids import require_tracking_id

DEFAULT_BASE_URL = "https://bisibility.com/api/v1"
RELATIVE_BASE_ORIGIN = "https://bisibility.local"
DEFAULT_MAX_RETRIES = 2
RETRYABLE_STATUS_CODES = frozenset({429, 503})
IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "PUT", "DELETE"})
IDEMPOTENCY_KEY_HEADER = "Idempotency-Key"
PROJECT_HEADER = "X-Bisibility-Project"
RETRY_BACKOFF_INITIAL_SECONDS = 0.5
RETRY_BACKOFF_CAP_SECONDS = 8.0
RETRY_AFTER_CAP_SECONDS = 60.0
_MISSING = object()

try:
    SDK_VERSION = version("bisibility")
except PackageNotFoundError:  # pragma: no cover - source tree without installed metadata
    SDK_VERSION = "0.21.0"
CLIENT_ID = f"bisibility-sdk-python/{SDK_VERSION}"
AUTH_TOKEN_PREFIXES = ("bsb_key_live_", "bsb_key_test_", "bsb_pat_live_", "mig_")


class _UnsetTimeout:
    pass


_UNSET_TIMEOUT = _UnsetTimeout()

QueryValue = date | datetime | int | float | str | bool | list[str] | None
QueryParams = Mapping[str, QueryValue]
T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class RequestOptions:
    headers: Mapping[str, str] | None = None
    idempotency_key: str | None = None
    timeout: float | httpx.Timeout | _UnsetTimeout | None = _UNSET_TIMEOUT


RequestOptionsLike: TypeAlias = RequestOptions | Mapping[str, Any] | None
ResponseModel: TypeAlias = "type[T] | TypeAdapter[T]"

# A bare union has no ``model_validate``, so the keyword-research response is
# validated through an adapter instead of a model class.
_KEYWORD_RESEARCH_RESPONSE: TypeAdapter[KeywordResearchResponse] = TypeAdapter(
    KeywordResearchResponse
)


_SCHEDULE_ID: TypeAdapter[ScheduleId] = TypeAdapter(ScheduleId)
_SCHEDULE_CREATE: TypeAdapter[CreateScheduleInput] = TypeAdapter(CreateScheduleInput)
_SCHEDULE_UPDATE: TypeAdapter[UpdateScheduleInput] = TypeAdapter(UpdateScheduleInput)
_SCHEDULE_PREVIEW: TypeAdapter[PreviewScheduleInput] = TypeAdapter(PreviewScheduleInput)


def _model_playground_run_adapter(
    project_id: str, run_id: str
) -> TypeAdapter[DataResponse[ModelPlaygroundRun]]:
    def match_scope(response: DataResponse[ModelPlaygroundRun]) -> DataResponse[ModelPlaygroundRun]:
        if response.data.project_id != project_id or response.data.run_id != run_id.lower():
            raise ValueError("Model Playground run response does not match the requested scope.")
        return response

    return TypeAdapter(Annotated[DataResponse[ModelPlaygroundRun], AfterValidator(match_scope)])


def _is_absolute_url(value: str) -> bool:
    return bool(urlsplit(value).scheme)


def _normalize_base_url(base_url: str | httpx.URL | None) -> str:
    raw = str(base_url or DEFAULT_BASE_URL).strip()
    if not raw:
        raise BisibilityConfigurationError("base_url cannot be empty.")
    return raw.rstrip("/")


def _encoded_path_segment(value: str, prefix: PublicIdPrefix) -> str:
    return quote(require_public_id(value, prefix), safe="")


def _encoded_natural_path_segment(value: str) -> str:
    return quote(value, safe="")


def _require_sitemap_url(value: object) -> str:
    message = "Expected an absolute HTTP or HTTPS sitemap URL of 1-2048 characters."
    if not isinstance(value, str) or not 1 <= len(value) <= 2048 or value in {".", ".."}:
        raise BisibilityConfigurationError(message)
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() in {"http", "https"} and parsed.hostname:
            return value
    except ValueError:
        pass
    raise BisibilityConfigurationError(message)


def _query_value(value: QueryValue) -> str | list[str] | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        normalized = value.astimezone(timezone.utc) if value.tzinfo else value
        return normalized.isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return value
    return str(value)


def _dump_jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", by_alias=True, exclude_unset=True)
    if isinstance(value, Mapping):
        return {str(key): _dump_jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_dump_jsonable(item) for item in value]
    return value


def _provider_connect_body(
    value: ConnectProviderInput | Mapping[str, Any] | None,
) -> object:
    """Normalize a connect payload onto the priority-only fallback contract.

    ``priority`` travels with the connect request. The deprecated ``primary=True``
    still maps to priority ``0``; ``primary=False`` remains a no-op.
    """
    if value is None:
        return _MISSING
    body = _dump_jsonable(value)
    if not isinstance(body, dict):  # pragma: no cover - constrained by the public signature
        return body
    primary = body.pop("primary", None)
    if primary is True:
        body["priority"] = 0
    return body


def _provider_settings_body(value: ProviderSettingsInput | Mapping[str, Any]) -> object:
    body = _dump_jsonable(value)
    if not isinstance(body, dict):  # pragma: no cover - constrained by the public signature
        return body
    primary = body.pop("primary", None)
    if primary is True:
        body["priority"] = 0
    return body


def _dump_options(
    value: BaseModel | Mapping[str, Any] | None,
    model: type[BaseModel],
) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, model):
        parsed = value
    else:
        parsed = model.model_validate(value)
    return parsed.model_dump(mode="python", by_alias=False, exclude_none=True, exclude_unset=True)


def _dump_body(
    value: BaseModel | Mapping[str, Any],
    model: type[BaseModel],
    *,
    exclude_none: bool | None = None,
) -> dict[str, Any]:
    """Validate a mapping body before it can cross the HTTP boundary.

    ``exclude_none`` defaults to ``True`` for most payloads (dropping unset
    optionals), except for :class:`CloudImportModel`. Patch payloads override
    it to ``False`` so an explicit ``field=None`` is sent as a JSON ``null``
    and clears the stored value, while fields the caller never set remain
    omitted by :pydata:`exclude_unset`.
    """
    parsed = value if isinstance(value, model) else model.model_validate(value)
    effective_exclude_none = (
        exclude_none if exclude_none is not None else not isinstance(parsed, CloudImportModel)
    )
    return parsed.model_dump(
        mode="python",
        by_alias=True,
        exclude_none=effective_exclude_none,
        exclude_unset=True,
    )


def _dump_cloud_import_chunk(
    value: CloudImportKeywordUploadChunk | CloudImportSectionsUploadChunk | Mapping[str, Any],
) -> dict[str, Any]:
    """Validate one discriminated cloud-import chunk before transport."""
    if isinstance(value, (CloudImportKeywordUploadChunk, CloudImportSectionsUploadChunk)):
        parsed = value
    elif value.get("kind") == "sections":
        parsed = CloudImportSectionsUploadChunk.model_validate(value)
    else:
        parsed = CloudImportKeywordUploadChunk.model_validate(value)
    return parsed.model_dump(mode="python", by_alias=True, exclude_unset=True)


def _coerce_request_options(value: RequestOptionsLike = None) -> RequestOptions:
    if value is None:
        return RequestOptions()
    if isinstance(value, RequestOptions):
        return value

    idempotency_key = value.get("idempotency_key", value.get("idempotencyKey"))
    timeout = value["timeout"] if "timeout" in value else _UNSET_TIMEOUT
    if not isinstance(timeout, (_UnsetTimeout, int, float, httpx.Timeout, type(None))):
        raise TypeError("timeout must be a number, httpx.Timeout, or None.")
    headers = value.get("headers")
    if headers is not None and not isinstance(headers, Mapping):
        raise TypeError("headers must be a mapping.")

    return RequestOptions(
        headers=cast(Mapping[str, str] | None, headers),
        idempotency_key=cast(str | None, idempotency_key),
        timeout=cast(float | httpx.Timeout | _UnsetTimeout | None, timeout),
    )


def _problem_from_json(value: Any) -> ProblemDetails | None:
    if not isinstance(value, Mapping):
        return None
    problem_type = value.get("type")
    title = value.get("title")
    status = value.get("status")
    if not isinstance(problem_type, str) and not (
        isinstance(title, str) and isinstance(status, int) and not isinstance(status, bool)
    ):
        return None
    normalized = dict(value)
    for name in ("type", "title", "detail", "instance", "docs_url", "code"):
        if name in normalized and not isinstance(normalized[name], str):
            normalized.pop(name)
    if "status" in normalized and (
        not isinstance(normalized["status"], int) or isinstance(normalized["status"], bool)
    ):
        normalized.pop("status")
    try:
        return ProblemDetails.model_validate(normalized)
    except ValidationError:
        return None


def _response_problem(response: httpx.Response) -> ProblemDetails | None:
    if not response.content or "json" not in response.headers.get("Content-Type", ""):
        return None
    try:
        return _problem_from_json(response.json())
    except JSONDecodeError:
        return None


def _is_nonretryable_503(response: httpx.Response) -> bool:
    if response.status_code != 503:
        return False
    problem = _response_problem(response)
    details = problem.details if problem is not None else None
    return isinstance(details, Mapping) and details.get("retryable") is False


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def _retry_after_seconds(headers: httpx.Headers) -> float | None:
    raw: str | None = headers.get("Retry-After")
    if raw is None:
        return None
    try:
        seconds = float(raw)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        seconds = max(0.0, (parsed - datetime.now(timezone.utc)).total_seconds())
    if seconds < 0:
        return None
    return min(seconds, RETRY_AFTER_CAP_SECONDS)


def _backoff_seconds(attempt: int) -> float:
    return min(RETRY_BACKOFF_INITIAL_SECONDS * (2.0**attempt), RETRY_BACKOFF_CAP_SECONDS)


class BisibilityClient:
    """Synchronous Bisibility API client.

    ``api_key`` accepts a project API key (``bsb_key_live_*`` or
    ``bsb_key_test_*``), a personal access token (``bsb_pat_live_*``), or a
    migration bearer (``mig_*``). PATs cover all of the user's projects; on
    routes without a project in the path the target project is chosen via the
    ``X-Bisibility-Project`` header (project ``id`` or public id). Pass
    ``project_id`` to send that header on every request; without it the API
    implies the project only when the user has exactly one, and answers
    ``400`` otherwise.

    Failed requests are retried up to ``max_retries`` times when the failure is
    an ``httpx`` transport error or a ``429``/``503`` response. Only requests
    that are safe to replay are retried: idempotent
    ``GET``/``HEAD``/``PUT``/``DELETE`` requests are always eligible, while
    non-idempotent ``POST``/``PATCH`` requests are retried only when an
    ``Idempotency-Key`` header is present
    (set via ``RequestOptions.idempotency_key``). The ``Retry-After``
    response header is honored when present (capped at 60 seconds); otherwise a
    capped exponential backoff is used. Set ``max_retries=0`` to disable retries.
    """

    base_url: str

    def __init__(
        self,
        *,
        api_key: str | None = None,
        project_id: str | None = None,
        base_url: str | httpx.URL | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | httpx.Timeout | None = 30.0,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: httpx.Client | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if max_retries < 0:
            raise BisibilityConfigurationError("max_retries cannot be negative.")
        if api_key is not None and not api_key.startswith(AUTH_TOKEN_PREFIXES):
            raise BisibilityConfigurationError(
                "api_key must use a current bsb_key_live_, bsb_key_test_, "
                "bsb_pat_live_, or mig_ prefix."
            )
        self.api_key = api_key
        self.project_id = (
            require_public_id(project_id, "prj", field="project_id")
            if project_id is not None
            else None
        )
        self.base_url = _normalize_base_url(base_url)
        self.max_retries = max_retries
        self._default_headers = dict(headers or {})
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=timeout, transport=transport)
        self.schedules = _SchedulesResource(self)
        self.model_playground = _ModelPlaygroundResource(self)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> BisibilityClient:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()

    def get_domain_verification(
        self, project_id: str, request_options: RequestOptionsLike = None
    ) -> DomainVerificationResponse:
        """Read the current proof, or None in data when no proof exists."""
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/domain-verification",
            response_model=DomainVerificationResponse,
            request_options=request_options,
        )

    def issue_domain_verification(
        self,
        project_id: str,
        input: DomainVerificationInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DomainVerificationResponse:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/domain-verification",
            body=_dump_body(input, DomainVerificationInput),
            response_model=DomainVerificationResponse,
            request_options=request_options,
        )

    def check_domain_verification(
        self, project_id: str, request_options: RequestOptionsLike = None
    ) -> DomainVerificationResponse:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/domain-verification/check",
            response_model=DomainVerificationResponse,
            request_options=request_options,
        )

    def get_project_context(
        self, project_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[ProjectContext]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/context",
            response_model=DataResponse[ProjectContext],
            request_options=request_options,
        )

    def update_project_context(
        self,
        project_id: str,
        input: ProjectContextInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[ProjectContext]:
        return self._request(
            "PATCH",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/context",
            body=_dump_body(input, ProjectContextInput),
            response_model=DataResponse[ProjectContext],
            request_options=request_options,
        )

    def list_agent_reports(
        self,
        project_id: str,
        options: ListAgentReportsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[AgentReportSummary]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/agent-reports",
            query=_dump_options(options, ListAgentReportsOptions),
            response_model=ListResponse[AgentReportSummary],
            request_options=request_options,
        )

    def create_agent_report(
        self,
        project_id: str,
        input: CreateAgentReportInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[AgentReportResource]:
        """Save external analysis; prompt_research and challenge_report are reserved kinds."""
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/agent-reports",
            body=_dump_body(input, CreateAgentReportInput),
            response_model=DataResponse[AgentReportResource],
            request_options=request_options,
        )

    def get_agent_report(
        self, project_id: str, report_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[AgentReportResource]:
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/agent-reports/"
                f"{_encoded_path_segment(report_id, 'agr')}"
            ),
            response_model=DataResponse[AgentReportResource],
            request_options=request_options,
        )

    def list_site_audits(
        self, project_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[list[AgentReportSummary]]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/site-audits",
            response_model=DataResponse[list[AgentReportSummary]],
            request_options=request_options,
        )

    def run_site_audit(
        self,
        project_id: str,
        input: RunSiteAuditOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[SiteAuditReport]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/site-audits",
            body=_dump_body(input or {}, RunSiteAuditOptions),
            response_model=DataResponse[SiteAuditReport],
            request_options=request_options,
        )

    def get_site_audit(
        self, project_id: str, report_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[SiteAuditReport]:
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/site-audits/"
                f"{_encoded_path_segment(report_id, 'agr')}"
            ),
            response_model=DataResponse[SiteAuditReport],
            request_options=request_options,
        )

    def get_site_audit_run(
        self, project_id: str, report_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[SiteAuditRunProgress]:
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/site-audits/"
                f"{_encoded_path_segment(report_id, 'agr')}/run"
            ),
            response_model=DataResponse[SiteAuditRunProgress],
            request_options=request_options,
        )

    def cancel_site_audit_run(
        self, project_id: str, report_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[SiteAuditRunProgress]:
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/site-audits/"
                f"{_encoded_path_segment(report_id, 'agr')}/cancel"
            ),
            response_model=DataResponse[SiteAuditRunProgress],
            request_options=request_options,
        )

    def resume_site_audit_run(
        self, project_id: str, report_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[SiteAuditRunProgress]:
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/site-audits/"
                f"{_encoded_path_segment(report_id, 'agr')}/resume"
            ),
            response_model=DataResponse[SiteAuditRunProgress],
            request_options=request_options,
        )

    def list_site_audit_pages(
        self,
        project_id: str,
        report_id: str,
        options: ListSiteAuditPagesOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[SiteAuditPageList]:
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/site-audits/"
                f"{_encoded_path_segment(report_id, 'agr')}/pages"
            ),
            query=_dump_options(options, ListSiteAuditPagesOptions),
            response_model=DataResponse[SiteAuditPageList],
            request_options=request_options,
        )

    def analyze_brand_visibility(
        self,
        project_id: str,
        input: AnalyzeBrandVisibilityOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[AIAnalysisOutcome]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/brand-visibility",
            body=_dump_body(input, AnalyzeBrandVisibilityOptions),
            response_model=DataResponse[AIAnalysisOutcome],
            request_options=request_options,
        )

    def compare_ai_prompts(
        self,
        project_id: str,
        input: CompareAIPromptsOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[AIAnalysisOutcome]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-explorer",
            body=_dump_body(input, CompareAIPromptsOptions),
            response_model=DataResponse[AIAnalysisOutcome],
            request_options=request_options,
        )

    def prompt_research_suggestions_preview(
        self,
        project_id: str,
        input: PromptResearchSuggestionsPreviewInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptResearchSuggestionsPreview]:
        parsed = PromptResearchSuggestionsPreviewInput.model_validate(input)
        body = parsed.model_dump(mode="json", exclude_unset=True)
        if body.get("credential_connection_id") is None:
            body.pop("credential_connection_id", None)
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}"
            "/prompt-research/suggestions/preview",
            body=body,
            response_model=DataResponse[PromptResearchSuggestionsPreview],
            request_options=request_options,
        )

    def prompt_research_suggestions_generate(
        self,
        project_id: str,
        input: PromptResearchSuggestionsGenerateInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptResearchSuggestionsGeneration]:
        key = _coerce_request_options(request_options).idempotency_key
        try:
            if not key:
                raise ValueError("missing key")
            if not re.fullmatch(
                r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", key
            ):
                raise ValueError("invalid UUID format")
            UUID(key)
        except ValueError as exc:
            raise BisibilityConfigurationError(
                "A stable UUID Idempotency-Key is required."
            ) from exc
        parsed = PromptResearchSuggestionsGenerateInput.model_validate(input)
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}"
                "/prompt-research/suggestions/generate"
            ),
            body=parsed.model_dump(mode="json", exclude_unset=True),
            response_model=DataResponse[PromptResearchSuggestionsGeneration],
            request_options=request_options,
        )

    def list_prompt_tracker_topics(
        self,
        project_id: str,
        input: Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[PromptTrackerTopic]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/topics",
            query=dict(input or {}),
            response_model=ListResponse[PromptTrackerTopic],
            request_options=request_options,
        )

    def create_prompt_tracker_topic(
        self,
        project_id: str,
        input: PromptTrackerTopicInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerTopic]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/topics",
            body=_dump_body(input, PromptTrackerTopicInput),
            response_model=DataResponse[PromptTrackerTopic],
            request_options=request_options,
        )

    def update_prompt_tracker_topic(
        self,
        project_id: str,
        id: str,
        input: PromptTrackerTopicPatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerTopic]:
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/topics/"
                f"{require_tracking_id(id, 'ait')}"
            ),
            body=_dump_body(input, PromptTrackerTopicPatch, exclude_none=False),
            response_model=DataResponse[PromptTrackerTopic],
            request_options=request_options,
        )

    def archive_prompt_tracker_topic(
        self, project_id: str, id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[PromptTrackerTopic]:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/topics/"
                f"{require_tracking_id(id, 'ait')}"
            ),
            response_model=DataResponse[PromptTrackerTopic],
            request_options=request_options,
        )

    def list_prompt_tracker_prompts(
        self,
        project_id: str,
        input: Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[PromptTrackerPrompt]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/prompts",
            query=dict(input or {}),
            response_model=ListResponse[PromptTrackerPrompt],
            request_options=request_options,
        )

    def create_prompt_tracker_prompt(
        self,
        project_id: str,
        input: PromptTrackerPromptInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerPrompt]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/prompts",
            body=_dump_body(input, PromptTrackerPromptInput),
            response_model=DataResponse[PromptTrackerPrompt],
            request_options=request_options,
        )

    def update_prompt_tracker_prompt(
        self,
        project_id: str,
        id: str,
        input: PromptTrackerPromptPatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerPrompt]:
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/prompts/"
                f"{require_tracking_id(id, 'aip')}"
            ),
            body=_dump_body(input, PromptTrackerPromptPatch, exclude_none=False),
            response_model=DataResponse[PromptTrackerPrompt],
            request_options=request_options,
        )

    def archive_prompt_tracker_prompt(
        self, project_id: str, id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[PromptTrackerPrompt]:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/prompts/"
                f"{require_tracking_id(id, 'aip')}"
            ),
            response_model=DataResponse[PromptTrackerPrompt],
            request_options=request_options,
        )

    def list_prompt_tracker_schedules(
        self,
        project_id: str,
        input: Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[PromptTrackerSchedule]:
        """Deprecated: use ``schedules.list`` with ``kind="ai"``."""
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/schedules",
            query=dict(input or {}),
            response_model=ListResponse[PromptTrackerSchedule],
            request_options=request_options,
        )

    def create_prompt_tracker_schedule(
        self,
        project_id: str,
        input: PromptTrackerScheduleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerSchedule]:
        """Deprecated: use ``schedules.create`` with ``kind="ai"``."""
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/schedules",
            body=_dump_body(input, PromptTrackerScheduleInput),
            response_model=DataResponse[PromptTrackerSchedule],
            request_options=request_options,
        )

    def update_prompt_tracker_schedule(
        self,
        project_id: str,
        id: str,
        input: PromptTrackerSchedulePatch | PromptTrackerScheduleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerSchedule]:
        """Deprecated: use ``schedules.update`` with an AI schedule ID."""
        if isinstance(input, PromptTrackerScheduleInput):
            # Normalize legacy callers who pass the full create input: the API
            # treats the PATCH as a partial, so promote to the patch model
            # before dumping and keep ``consent`` at the top level.
            input = PromptTrackerSchedulePatch.model_validate(
                input.model_dump(mode="python", exclude_unset=True, by_alias=False)
            )
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/schedules/"
                f"{require_tracking_id(id, 'ais')}"
            ),
            body=_dump_body(input, PromptTrackerSchedulePatch, exclude_none=False),
            response_model=DataResponse[PromptTrackerSchedule],
            request_options=request_options,
        )

    def archive_prompt_tracker_schedule(
        self, project_id: str, id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[PromptTrackerSchedule]:
        """Deprecated: use ``schedules.update`` with ``state="archived"``."""
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/schedules/"
                f"{require_tracking_id(id, 'ais')}"
            ),
            response_model=DataResponse[PromptTrackerSchedule],
            request_options=request_options,
        )

    def preview_prompt_tracker_run(
        self,
        project_id: str,
        input: PromptTrackerPreviewInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerPreview]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/runs/preview",
            body=_dump_body(input, PromptTrackerPreviewInput),
            response_model=DataResponse[PromptTrackerPreview],
            request_options=request_options,
        )

    def create_prompt_tracker_run(
        self,
        project_id: str,
        input: PromptTrackerRunInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerRun]:
        if not _coerce_request_options(request_options).idempotency_key:
            raise BisibilityConfigurationError("Idempotency-Key is required for tracking launch.")
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/runs",
            body=_dump_body(input, PromptTrackerRunInput),
            response_model=DataResponse[PromptTrackerRun],
            request_options=request_options,
        )

    def list_prompt_tracker_runs(
        self,
        project_id: str,
        input: Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[PromptTrackerRun]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/runs",
            query=dict(input or {}),
            response_model=ListResponse[PromptTrackerRun],
            request_options=request_options,
        )

    def get_prompt_tracker_run(
        self, project_id: str, id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[PromptTrackerRun]:
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/runs/"
                f"{require_tracking_id(id, 'air')}"
            ),
            response_model=DataResponse[PromptTrackerRun],
            request_options=request_options,
        )

    def list_prompt_tracker_samples(
        self,
        project_id: str,
        id: str,
        input: Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[PromptTrackerSample]:
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/runs/"
                f"{require_tracking_id(id, 'air')}/samples"
            ),
            query=dict(input or {}),
            response_model=ListResponse[PromptTrackerSample],
            request_options=request_options,
        )

    def cancel_prompt_tracker_run(
        self, project_id: str, id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[PromptTrackerRun]:
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/runs/"
                f"{require_tracking_id(id, 'air')}/cancel"
            ),
            response_model=DataResponse[PromptTrackerRun],
            request_options=request_options,
        )

    def retry_prompt_tracker_run(
        self,
        project_id: str,
        id: str,
        input: PromptTrackerRunInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerRun]:
        if not _coerce_request_options(request_options).idempotency_key:
            raise BisibilityConfigurationError("Idempotency-Key is required for tracking retry.")
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/runs/"
                f"{require_tracking_id(id, 'air')}/retry"
            ),
            body=_dump_body(input, PromptTrackerRunInput),
            response_model=DataResponse[PromptTrackerRun],
            request_options=request_options,
        )

    def get_prompt_tracker_history(
        self,
        project_id: str,
        input: Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[PromptTrackerRun]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/history",
            query=dict(input or {}),
            response_model=ListResponse[PromptTrackerRun],
            request_options=request_options,
        )

    def get_prompt_tracker_trends(
        self,
        project_id: str,
        input: PromptTrackerTrendOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerTrends]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/trends",
            query=_dump_body(input, PromptTrackerTrendOptions),
            response_model=DataResponse[PromptTrackerTrends],
            request_options=request_options,
        )

    def export_prompt_tracker_evidence(
        self,
        project_id: str,
        input: PromptTrackerEvidenceOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptTrackerExport] | str:
        payload = _dump_body(input, PromptTrackerEvidenceOptions)
        if payload.get("format") == "csv":
            return self._request(
                "GET",
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/export",
                query=payload,
                parse_as="text",
                request_options=request_options,
            )
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-tracker/export",
            query=payload,
            response_model=DataResponse[PromptTrackerExport],
            request_options=request_options,
        )

    def suggest_prompt_research_prompts(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptResearchSuggestions]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/prompt-research/suggestions",
            body={},
            response_model=DataResponse[PromptResearchSuggestions],
            request_options=request_options,
        )

    def accept_prompt_research_suggestions(
        self,
        project_id: str,
        input: PromptResearchAcceptanceInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[PromptResearchAcceptance]:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}"
            "/prompt-research/suggestions/accept",
            body=_dump_body(input, PromptResearchAcceptanceInput),
            response_model=DataResponse[PromptResearchAcceptance],
            request_options=request_options,
        )

    def get_ai_research_catalog(
        self, project_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[AIResearchCatalog]:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/ai-catalog",
            response_model=DataResponse[AIResearchCatalog],
            request_options=request_options,
        )

    def get_health(self, request_options: RequestOptionsLike = None) -> HealthResponse:
        return self._request(
            "GET",
            "/health",
            accepted_status_codes=frozenset({503}),
            response_model=HealthResponse,
            auth=False,
            request_options=request_options,
        )

    def get_liveness(self, request_options: RequestOptionsLike = None) -> LivenessResponse:
        return self._request(
            "GET",
            "/liveness",
            response_model=LivenessResponse,
            auth=False,
            request_options=request_options,
        )

    def get_readiness(self, request_options: RequestOptionsLike = None) -> ReadinessResponse:
        return self._request(
            "GET",
            "/readiness",
            accepted_status_codes=frozenset({503}),
            response_model=ReadinessResponse,
            auth=False,
            request_options=request_options,
        )

    def get_open_api(self, request_options: RequestOptionsLike = None) -> OpenApiDocument:
        return self._request(
            "GET",
            "/openapi.json",
            response_model=OpenApiDocument,
            auth=False,
            request_options=request_options,
        )

    def get_capabilities(
        self,
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[list[Capability]]:
        return self._request(
            "GET",
            "/capabilities",
            response_model=DataResponse[list[Capability]],
            auth=False,
            request_options=request_options,
        )

    def get_llms_text(self, request_options: RequestOptionsLike = None) -> str:
        return self._request(
            "GET",
            "/llms.txt",
            auth=False,
            parse_as="text",
            request_options=request_options,
        )

    def get_provider_rates(
        self,
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[list[ProviderRate]]:
        """List public provider rate cards via GET /provider-rates (no auth)."""
        return self._request(
            "GET",
            "/provider-rates",
            response_model=DataResponse[list[ProviderRate]],
            auth=False,
            request_options=request_options,
        )

    def get_cost_estimate(
        self,
        options: CostEstimateOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[CostEstimate]:
        """Estimate monthly rank-check cost via GET /cost-estimate (no auth).

        ``keywords`` is required; ``locations``, ``devices``, ``frequency``,
        ``provider``, ``option`` and ``plan`` are optional and fall back to the
        server defaults (1 location, 1 device, daily checks on ``dataforseo``).
        """
        params = _dump_options(options, CostEstimateOptions)
        return self._request(
            "GET",
            "/cost-estimate",
            query={
                "devices": params.get("devices"),
                "frequency": params.get("frequency"),
                "keywords": params.get("keywords"),
                "locations": params.get("locations"),
                "option": params.get("option"),
                "plan": params.get("plan"),
                "provider": params.get("provider"),
            },
            response_model=DataResponse[CostEstimate],
            auth=False,
            request_options=request_options,
        )

    def search_locations(
        self,
        options: SearchLocationsOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[LocationSuggestion]:
        filters = _dump_options(options, SearchLocationsOptions)
        return self._request(
            "GET",
            "/locations/search",
            query={
                "country": filters.get("country"),
                "limit": filters.get("limit"),
                "q": filters.get("q"),
            },
            response_model=ListResponse[LocationSuggestion],
            request_options=request_options,
        )

    def list_projects(self, request_options: RequestOptionsLike = None) -> ListResponse[Project]:
        return self._request(
            "GET",
            "/projects",
            response_model=ListResponse[Project],
            request_options=request_options,
        )

    def get_analytics_consent(
        self, request_options: RequestOptionsLike = None
    ) -> AccountAnalyticsConsent:
        """Read account analytics permission; replay is browser-local."""
        return self._request(
            "GET",
            "/me/analytics-consent",
            response_model=AccountAnalyticsConsent,
            request_options=request_options,
        )

    def update_analytics_consent(
        self,
        input: UpdateAnalyticsConsentInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> AccountAnalyticsConsent:
        """Store an explicit idempotent account analytics decision."""
        return self._request(
            "PUT",
            "/me/analytics-consent",
            body=_dump_body(input, UpdateAnalyticsConsentInput),
            response_model=AccountAnalyticsConsent,
            request_options=request_options,
        )

    def delete_me(
        self, input: DeleteMeInput | Mapping[str, Any], request_options: RequestOptionsLike = None
    ) -> MeDeleted:
        """Permanently delete the account after server authorization and email confirmation."""
        return self._request(
            "DELETE",
            "/me",
            body=_dump_body(input, DeleteMeInput),
            response_model=MeDeleted,
            request_options=request_options,
        )

    def list_device_push_tokens(
        self, request_options: RequestOptionsLike = None
    ) -> ListResponse[DevicePushToken]:
        return self._request(
            "GET",
            "/me/push-tokens",
            response_model=ListResponse[DevicePushToken],
            request_options=request_options,
        )

    def register_device_push_token(
        self,
        input: RegisterDevicePushTokenInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DevicePushToken:
        return self._request(
            "POST",
            "/me/push-tokens",
            body=_dump_body(input, RegisterDevicePushTokenInput),
            response_model=DevicePushToken,
            request_options=request_options,
        )

    def delete_device_push_token(
        self, push_token_id: str, request_options: RequestOptionsLike = None
    ) -> DevicePushToken:
        return self._request(
            "DELETE",
            f"/me/push-tokens/{_encoded_path_segment(push_token_id, 'dpt')}",
            response_model=DevicePushToken,
            request_options=request_options,
        )

    def get_me(self, request_options: RequestOptionsLike = None) -> Me:
        return self._request(
            "GET",
            "/me",
            response_model=Me,
            request_options=request_options,
        )

    def update_me(
        self,
        input: UpdateMeInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Me:
        return self._request(
            "PATCH",
            "/me",
            body=input,
            response_model=Me,
            request_options=request_options,
        )

    def list_my_tokens(
        self,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[PersonalAccessToken]:
        return self._request(
            "GET",
            "/me/tokens",
            response_model=ListResponse[PersonalAccessToken],
            request_options=request_options,
        )

    def create_my_token(
        self,
        input: PersonalAccessTokenCreateInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> CreatedPersonalAccessToken:
        return self._request(
            "POST",
            "/me/tokens",
            body=input,
            response_model=CreatedPersonalAccessToken,
            request_options=request_options,
        )

    def revoke_my_token(
        self,
        token_id: str,
        request_options: RequestOptionsLike = None,
    ) -> PersonalAccessToken:
        return self._request(
            "DELETE",
            f"/me/tokens/{_encoded_path_segment(token_id, 'pat')}",
            response_model=PersonalAccessToken,
            request_options=request_options,
        )

    def create_project(
        self,
        input: CreateProjectInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Project:
        return self._request(
            "POST",
            "/projects",
            body=input,
            response_model=Project,
            request_options=request_options,
        )

    def get_project(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> Project:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}",
            response_model=Project,
            request_options=request_options,
        )

    def update_project(
        self,
        project_id: str,
        input: UpdateProjectInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Project:
        """Update a project's ``name`` and/or ``domain`` via PATCH /projects/{id}.

        At least one of ``name`` or ``domain`` must be provided; the server
        rejects an empty patch.
        """
        return self._request(
            "PATCH",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}",
            body=input,
            response_model=Project,
            request_options=request_options,
        )

    def delete_project(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> Project:
        """Delete a project via DELETE /projects/{id}.

        Returns the project resource as it existed before deletion.
        """
        return self._request(
            "DELETE",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}",
            response_model=Project,
            request_options=request_options,
        )

    def get_project_defaults(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> ProjectDefaults:
        """Get project-level keyword defaults via GET /projects/{id}/defaults."""
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/defaults",
            response_model=ProjectDefaults,
            request_options=request_options,
        )

    def get_project_overview(
        self,
        project_id: str,
        options: ProjectOverviewOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ProjectOverview:
        """Get a numeric project overview, optionally filtered by range, device, and tag."""
        filters = _dump_options(options, ProjectOverviewOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/overview",
            query={
                "range": filters.get("range"),
                "device": filters.get("device"),
                "tag": filters.get("tag"),
            },
            response_model=ProjectOverview,
            request_options=request_options,
        )

    def match_project_keywords(
        self,
        project_id: str,
        input: KeywordMatchRequest | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> KeywordMatchResponse:
        """Match request texts to stored project keywords and their markets.

        Each row includes ``matched_text`` (the normalized request text) and
        ``text`` (the stored keyword text). ``meta.truncated_texts`` identifies
        normalized texts whose matching-market rows are partial.
        """
        body = _dump_options(input, KeywordMatchRequest)
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/keyword-matches",
            body=body,
            response_model=KeywordMatchResponse,
            request_options=request_options,
        )

    def update_project_defaults(
        self,
        project_id: str,
        input: ProjectDefaultsPatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> ProjectDefaults:
        """Update project-level keyword defaults via PATCH /projects/{id}/defaults.

        Accepts schedule fields (``frequency``, ``cron_expression``, ``timezone``,
        ``jitter_minutes``), ``serp_stop_on_match``, and default-market selectors.
        When ``location_key`` is omitted, ``country`` and ``device`` must be provided
        together.
        """
        patch = (
            input
            if isinstance(input, ProjectDefaultsPatch)
            else ProjectDefaultsPatch.model_validate(input)
        )
        opts = _coerce_request_options(request_options)
        if patch.review is not None:
            require_public_id(project_id, "prj", field="project_id")
            key = patch.review.idempotency_key.strip()
            if (
                key != patch.review.idempotency_key
                or not (8 <= len(key) <= 128)
                or any(ord(char) < 32 or ord(char) == 127 for char in key)
            ):
                raise BisibilityConfigurationError("Invalid defaults review command key.")
            if opts.idempotency_key is not None and opts.idempotency_key.strip() != key:
                raise BisibilityConfigurationError(
                    "Defaults review and request command keys must agree."
                )
            assert_defaults_support(self.get_capabilities(request_options))
            opts = replace(opts, idempotency_key=key)
        return self._request(
            "PATCH",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/defaults",
            body=patch,
            response_model=ProjectDefaults,
            request_options=opts,
        )

    def preview_project_defaults(
        self,
        project_id: str,
        input: ProjectDefaultsPatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> ProjectDefaultsPreview:
        patch = (
            input
            if isinstance(input, ProjectDefaultsPatch)
            else ProjectDefaultsPatch.model_validate(input)
        )
        if patch.review is not None:
            raise BisibilityConfigurationError("Preview accepts draft settings only.")
        require_public_id(project_id, "prj", field="project_id")
        assert_defaults_support(self.get_capabilities(request_options))
        preview = self._request(
            "PATCH",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/defaults",
            body=patch,
            query={"preview_only": "true"},
            suppress_idempotency_key=True,
            response_model=ProjectDefaultsPreview,
            request_options=request_options,
        )
        return validate_preview_scope(preview, project_id)

    def list_api_keys(
        self,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[ApiKey]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            "/api-keys",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[ApiKey],
            request_options=request_options,
        )

    def create_api_key(
        self,
        input: ApiKeyCreateInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> CreatedApiKey:
        return self._request(
            "POST",
            "/api-keys",
            body=input,
            response_model=CreatedApiKey,
            request_options=request_options,
        )

    def revoke_api_key(
        self,
        key_id: str,
        request_options: RequestOptionsLike = None,
    ) -> ApiKey:
        return self._request(
            "DELETE",
            f"/api-keys/{_encoded_path_segment(key_id, 'key')}",
            response_model=ApiKey,
            request_options=request_options,
        )

    def list_project_api_keys(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[ApiKey]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/api-keys",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[ApiKey],
            request_options=request_options,
        )

    def create_project_api_key(
        self,
        project_id: str,
        input: ApiKeyCreateInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> CreatedApiKey:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/api-keys",
            body=input,
            response_model=CreatedApiKey,
            request_options=request_options,
        )

    def list_webhooks(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[Webhook]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/webhooks",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[Webhook],
            request_options=request_options,
        )

    def create_webhook(
        self,
        project_id: str,
        input: WebhookCreateInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Webhook:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/webhooks",
            body=input,
            response_model=Webhook,
            request_options=request_options,
        )

    def update_webhook(
        self,
        project_id: str,
        webhook_id: str,
        input: WebhookUpdateInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Webhook:
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/webhooks/"
                f"{_encoded_path_segment(webhook_id, 'we')}"
            ),
            body=input,
            response_model=Webhook,
            request_options=request_options,
        )

    def delete_webhook(
        self,
        project_id: str,
        webhook_id: str,
        request_options: RequestOptionsLike = None,
    ) -> Webhook:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/webhooks/"
                f"{_encoded_path_segment(webhook_id, 'we')}"
            ),
            response_model=Webhook,
            request_options=request_options,
        )

    def list_keywords(
        self,
        project_id: str,
        options: ListKeywordsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[Keyword]:
        filters = _dump_options(options, ListKeywordsOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/keywords",
            query={
                "cursor": filters.get("cursor"),
                "filter[country]": filters.get("country"),
                "filter[device]": filters.get("device"),
                "filter[intent]": filters.get("intent"),
                "filter[position_gt]": filters.get("position_gt"),
                "filter[position_lt]": filters.get("position_lt"),
                "filter[tag]": filters.get("tag"),
                "filter[topic]": filters.get("topic"),
                "limit": filters.get("limit"),
                "search": filters.get("search"),
                "sort": filters.get("sort"),
            },
            response_model=ListResponse[Keyword],
            request_options=request_options,
        )

    def list_ranked_keyword_suggestions(
        self,
        project_id: str,
        options: ListRankedKeywordSuggestionsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> RankedKeywordSuggestionsResponse:
        filters = _dump_options(options, ListRankedKeywordSuggestionsOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/ranked-keyword-suggestions",
            query={
                "connection_id": filters.get("connection_id"),
                "fresh": filters.get("fresh"),
                "limit": filters.get("limit"),
                "offset": filters.get("offset"),
            },
            response_model=RankedKeywordSuggestionsResponse,
            request_options=request_options,
        )

    def research_keywords(
        self,
        project_id: str,
        options: KeywordResearchOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> KeywordResearchResponse:
        """Research keywords from one seed.

        This operation requires API write scope because a cache miss can spend the
        project's provider budget. Set ``estimate_only`` for a free dry run.
        """
        filters = _dump_options(options, KeywordResearchOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/keyword-research",
            query={
                "connection_id": filters.get("connection_id"),
                "estimate_only": filters.get("estimate_only"),
                "fresh": filters.get("fresh"),
                "include_clickstream": filters.get("include_clickstream"),
                "max_cost_cents": filters.get("max_cost_cents"),
                "mode": filters.get("mode"),
                "result_limit": filters.get("result_limit"),
                "seed": filters.get("seed"),
            },
            paid=not filters.get("estimate_only"),
            response_model=_KEYWORD_RESEARCH_RESPONSE,
            request_options=request_options,
        )

    def analyze_backlinks(
        self,
        project_id: str,
        options: AnalyzeBacklinksOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[BacklinksOutcome]:
        """Analyze backlinks for a target or return a free estimate.

        This operation requires API write scope because a cache miss can spend the
        project's provider budget. Set ``estimate_only`` for a free dry run, which
        answers with a cost-only :class:`BacklinksEstimate` instead of a
        :class:`BacklinksSnapshot`; use ``isinstance`` to tell them apart.
        """
        filters = _dump_options(options, AnalyzeBacklinksOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/backlinks",
            query={
                "target": filters.get("target"),
                "target_scope": filters.get("target_scope"),
                "include_subdomains": filters.get("include_subdomains"),
                "result_limit": filters.get("result_limit"),
                "mode": filters.get("mode"),
                "estimate_only": filters.get("estimate_only"),
                "fresh": filters.get("fresh"),
                "max_cost_cents": filters.get("max_cost_cents"),
            },
            paid=not filters.get("estimate_only"),
            response_model=DataResponse[BacklinksOutcome],
            request_options=request_options,
        )

    def load_more_backlink_rows(
        self,
        project_id: str,
        options: LoadMoreBacklinkRowsOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[BacklinksSnapshot]:
        """Load more rows into an unexpired backlinks snapshot.

        This operation always answers with a snapshot; it has no estimate mode.
        Pass ``snapshot_ref`` from the latest successful analyze or append response.
        Each append returns a replacement reference and only the newly fetched rows.
        Missing or stale references raise ``BisibilityApiError`` with HTTP 409
        ``snapshot_expired`` before the server dispatches paid I/O.
        """
        body = _dump_options(options, LoadMoreBacklinkRowsOptions)
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/backlinks/rows",
            body=body,
            response_model=DataResponse[BacklinksSnapshot],
            request_options=request_options,
        )

    def analyze_domain_overview(
        self,
        project_id: str,
        options: AnalyzeDomainOverviewOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[DomainOverviewOutcome]:
        """Analyze a domain or return a free estimate.

        Non-estimate requests can spend the project's provider budget and must
        include an explicit ``max_cost_cents`` accepted by the API.
        """
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/domain-overview/analyze",
            body=_dump_body(options, AnalyzeDomainOverviewOptions),
            response_model=DataResponse[DomainOverviewOutcome],
            request_options=request_options,
        )

    def load_domain_overview_history(
        self,
        project_id: str,
        options: LoadDomainOverviewHistoryOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[DomainOverviewModuleResult[list[DomainOverviewHistoricalRow]]]:
        """Load the priced historical index series for an unexpired snapshot."""
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/domain-overview/history",
            body=_dump_body(options, LoadDomainOverviewHistoryOptions),
            response_model=DataResponse[
                DomainOverviewModuleResult[list[DomainOverviewHistoricalRow]]
            ],
            request_options=request_options,
        )

    def load_domain_overview_keywords(
        self,
        project_id: str,
        options: LoadDomainOverviewKeywordsOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[DomainOverviewModuleResult[DomainOverviewRankedKeywordsPage]]:
        """Load one priced page of ranked keywords for an unexpired snapshot."""
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/domain-overview/keywords",
            body=_dump_body(options, LoadDomainOverviewKeywordsOptions),
            response_model=DataResponse[
                DomainOverviewModuleResult[DomainOverviewRankedKeywordsPage]
            ],
            request_options=request_options,
        )

    def load_domain_overview_pages(
        self,
        project_id: str,
        options: LoadDomainOverviewPagesOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[DomainOverviewModuleResult[DomainOverviewRelevantPages]]:
        """Load one priced relevant-pages page for an unexpired snapshot."""
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/domain-overview/pages",
            body=_dump_body(options, LoadDomainOverviewPagesOptions),
            response_model=DataResponse[DomainOverviewModuleResult[DomainOverviewRelevantPages]],
            request_options=request_options,
        )

    def get_keyword_metrics(
        self,
        project_id: str,
        input: KeywordMetricsInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> KeywordMetricsResponse:
        """Hydrate keyword metrics for up to 700 keywords.

        This operation requires API write scope because cache misses can spend the
        project's provider budget. Set ``estimate_only`` for a free dry run.
        """
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/keyword-metrics",
            body=input,
            response_model=KeywordMetricsResponse,
            request_options=request_options,
        )

    def add_keywords(
        self,
        project_id: str,
        input: CreateKeywordsInput,
        request_options: RequestOptionsLike = None,
    ) -> CreateKeywordsResponse:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/keywords",
            body=input,
            response_model=CreateKeywordsResponse,
            request_options=request_options,
        )

    def create_keywords(
        self,
        project_id: str,
        input: CreateKeywordsInput,
        request_options: RequestOptionsLike = None,
    ) -> CreateKeywordsResponse:
        return self.add_keywords(project_id, input, request_options=request_options)

    def get_keyword(self, keyword_id: str, request_options: RequestOptionsLike = None) -> Keyword:
        return self._request(
            "GET",
            f"/keywords/{_encoded_path_segment(keyword_id, 'kw')}",
            response_model=Keyword,
            request_options=request_options,
        )

    def update_keyword(
        self,
        keyword_id: str,
        input: UpdateKeywordInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Keyword:
        return self._request(
            "PATCH",
            f"/keywords/{_encoded_path_segment(keyword_id, 'kw')}",
            body=input,
            response_model=Keyword,
            request_options=request_options,
        )

    def set_keyword_target_url(
        self,
        keyword_id: str,
        target_url: str | None,
        request_options: RequestOptionsLike = None,
    ) -> Keyword:
        return self.update_keyword(
            keyword_id,
            {"target_url": target_url},
            request_options=request_options,
        )

    def delete_keyword(
        self,
        keyword_id: str,
        request_options: RequestOptionsLike = None,
    ) -> Keyword | None:
        return self._request(
            "DELETE",
            f"/keywords/{_encoded_path_segment(keyword_id, 'kw')}",
            response_model=Keyword,
            request_options=request_options,
        )

    def bulk_update_keywords(
        self,
        input: KeywordBulkInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> KeywordBulkResponse:
        """Update keywords in bulk.

        Deprecated: use set_keyword_schedule instead of the set_frequency operation.
        """
        parsed = (
            input if isinstance(input, KeywordBulkInput) else KeywordBulkInput.model_validate(input)
        )
        body = _dump_body(parsed, KeywordBulkInput)
        if parsed.operation == "set_schedule":
            body["schedule_id"] = parsed.schedule_id
        return self._request(
            "POST",
            "/keywords/bulk",
            body=body,
            response_model=KeywordBulkResponse,
            request_options=request_options,
        )

    def set_keyword_schedule(
        self,
        input: SetKeywordScheduleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> KeywordBulkResponse:
        """Assign keywords to a rank schedule. Pass schedule_id=None for Manual."""
        body = _dump_body(input, SetKeywordScheduleInput, exclude_none=False)
        return self.bulk_update_keywords(
            {**body, "operation": "set_schedule"}, request_options=request_options
        )

    def list_rank_checks(
        self,
        keyword_id: str,
        options: ListRankChecksOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[RankCheck]:
        filters = _dump_options(options, ListRankChecksOptions)
        return self._request(
            "GET",
            f"/keywords/{_encoded_path_segment(keyword_id, 'kw')}/rank-checks",
            query={
                "cursor": filters.get("cursor"),
                "limit": filters.get("limit"),
                "since": filters.get("since"),
                "status": filters.get("status"),
                "until": filters.get("until"),
            },
            response_model=ListResponse[RankCheck],
            request_options=request_options,
        )

    def list_rank_check_runs(
        self,
        project_id: str,
        options: ListRankCheckRunsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[RankCheckRunRead]:
        """Read project runs, including unlaunched and deferred outcomes."""
        filters = _dump_options(options, ListRankCheckRunsOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/rank-check-runs",
            query=filters,
            response_model=_run_list_response_adapter(project_id),
            request_options=request_options,
        )

    def get_rank_check_run(
        self,
        project_id: str,
        run_id: str,
        request_options: RequestOptionsLike = None,
    ) -> RankCheckRunRead:
        """Read an existing run without launching another measurement."""
        project = _encoded_path_segment(project_id, "prj")
        run = _encoded_path_segment(run_id, "rcr")
        return self._request(
            "GET",
            f"/projects/{project}/rank-check-runs/{run}",
            response_model=_run_response_adapter(project_id, run_id),
            request_options=request_options,
        )

    def run_rank_check(
        self,
        keyword_id: str,
        input: RunRankCheckInput | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
        *,
        async_mode: bool = False,
    ) -> RunRankCheckResult:
        """Run a rank check for a keyword via POST /keywords/{id}/checks.

        How the check executes belongs to the deployment, not to this call.
        Where a background worker owns execution the server answers ``202
        Accepted`` with the queued run, and where checks run inline it answers
        ``201 Created`` with the finished check. Narrow the result on
        ``status``, or call ``run_rank_check_and_wait``. ``async_mode`` is kept
        for compatibility and no longer changes what the server does.
        """
        body: object = _MISSING
        if input is not None:
            dumped = _dump_jsonable(input)
            if dumped:
                body = dumped
        # The adapter validates the union; the transport only needs a model_validate callable.
        return cast(
            RunRankCheckResult,
            self._request(
                "POST",
                f"/keywords/{_encoded_path_segment(keyword_id, 'kw')}/checks",
                body=body,
                query={"async": True} if async_mode else None,
                response_model=RunRankCheckResultAdapter,
                request_options=request_options,
            ),
        )

    def run_rank_check_and_wait(
        self,
        keyword_id: str,
        input: RunRankCheckInput | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
        *,
        timeout_seconds: float = 120.0,
        poll_interval_seconds: float = 1.0,
    ) -> RankCheck:
        """Run a rank check and return the finished check.

        A queued run is followed to its result through the ``run_id`` carried by
        every rank check. Raises ``BisibilityTimeoutError`` when the deadline
        passes before the check finishes.
        """
        started = self.run_rank_check(keyword_id, input, request_options)
        if not isinstance(started, RankCheckRunQueued):
            return started
        deadline = time.monotonic() + timeout_seconds
        while True:
            history = self.list_rank_checks(keyword_id, {"limit": 50}, request_options)
            for check in history.data:
                if check.run_id == started.id and check.status in ("completed", "failed"):
                    return check
            if time.monotonic() >= deadline:
                raise BisibilityTimeoutError(f"Rank check run {started.id} did not finish in time.")
            time.sleep(min(poll_interval_seconds, max(0.0, deadline - time.monotonic())))

    def get_rank_check_result(
        self,
        check_id: str,
        request_options: RequestOptionsLike = None,
    ) -> RankCheck:
        return self._request(
            "GET",
            f"/rank-checks/{_encoded_path_segment(check_id, 'check')}",
            response_model=RankCheck,
            request_options=request_options,
        )

    def create_signal(
        self,
        signal_input: CreateSignalInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Signal:
        """Ingest a signal via POST /signals.

        ``source`` (one of ``"deploy"``, ``"cms"``, ``"api"``) and ``type``
        (matching ``category.event``, e.g. ``"deploy.completed"``) are required.
        ``payload`` must serialize to 8KB or less and ``url`` must be http(s).
        The signal is attached to the project the API key is scoped to.
        """
        if not isinstance(signal_input, CreateSignalInput):
            signal_input = CreateSignalInput.model_validate(signal_input)
        return self._request(
            "POST",
            "/signals",
            body=signal_input,
            response_model=Signal,
            request_options=request_options,
        )

    def list_project_signals(
        self,
        project_id: str,
        options: ListSignalsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[Signal]:
        """List a project's signals via GET /projects/{id}/signals.

        Signals are returned newest first. Supports ``source``, ``type``,
        ``from``/``to`` (pass ``from_`` or ``"from"``) time-range filters and
        cursor pagination.
        """
        filters = _dump_options(options, ListSignalsOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/signals",
            query={
                "cursor": filters.get("cursor"),
                "from": filters.get("from_"),
                "limit": filters.get("limit"),
                "source": filters.get("source"),
                "to": filters.get("to"),
                "type": filters.get("type"),
            },
            response_model=ListResponse[Signal],
            request_options=request_options,
        )

    def list_traffic_snapshots(
        self,
        project_id: str,
        options: ListTrafficSnapshotsOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> PageTrafficSnapshotsResponse:
        filters = _dump_options(options, ListTrafficSnapshotsOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/analytics/traffic-snapshots",
            query={
                "end_date": filters.get("end_date"),
                "limit": filters.get("limit"),
                "offset": filters.get("offset"),
                "path": filters.get("path"),
                "start_date": filters.get("start_date"),
            },
            response_model=PageTrafficSnapshotsResponse,
            request_options=request_options,
        )

    def get_search_performance_totals(
        self,
        project_id: str,
        options: SearchPerformanceTotalsOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> SearchPerformanceTotalsResponse:
        """Read all-query web totals for inclusive Pacific dates without starting an import."""
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/analytics/totals",
            query=_dump_options(options, SearchPerformanceTotalsOptions),
            response_model=SearchPerformanceTotalsResponse,
            request_options=request_options,
        )

    def list_search_performance_query_stats(
        self,
        project_id: str,
        options: ListSearchPerformanceQueryStatsOptions | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> SearchPerformanceQueryStatsResponse:
        filters = _dump_options(options, ListSearchPerformanceQueryStatsOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/analytics/query-stats",
            query={
                "connection_id": filters.get("connection_id"),
                "end_date": filters.get("end_date"),
                "limit": filters.get("limit"),
                "query": filters.get("query"),
                "start_date": filters.get("start_date"),
            },
            response_model=SearchPerformanceQueryStatsResponse,
            request_options=request_options,
        )

    def sync_project_traffic(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> TrafficSyncSummary:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/analytics/sync",
            response_model=TrafficSyncSummary,
            request_options=request_options,
        )

    def list_alert_rules(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[AlertRule]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/alert-rules",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[AlertRule],
            request_options=request_options,
        )

    def create_alert_rule(
        self,
        project_id: str,
        input: AlertRuleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> AlertRule:
        body = _dump_body(input, AlertRuleInput)
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/alert-rules",
            body=body,
            response_model=AlertRule,
            request_options=request_options,
        )

    def update_alert_rule(
        self,
        rule_id: str,
        input: AlertRuleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> AlertRule:
        body = _dump_body(input, AlertRuleInput)
        return self._request(
            "PATCH",
            f"/alert-rules/{_encoded_path_segment(rule_id, 'alr')}",
            body=body,
            response_model=AlertRule,
            request_options=request_options,
        )

    def delete_alert_rule(
        self,
        rule_id: str,
        request_options: RequestOptionsLike = None,
    ) -> AlertRuleDeleteResult:
        return self._request(
            "DELETE",
            f"/alert-rules/{_encoded_path_segment(rule_id, 'alr')}",
            response_model=AlertRuleDeleteResult,
            request_options=request_options,
        )

    def list_triggered_alerts(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[TriggeredAlert]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/triggered-alerts",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[TriggeredAlert],
            request_options=request_options,
        )

    def mute_triggered_alert(
        self,
        project_id: str,
        alert_id: str,
        request_options: RequestOptionsLike = None,
    ) -> TriggeredAlertMuteResult:
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/triggered-alerts/"
                f"{_encoded_path_segment(alert_id, 'al')}/mute"
            ),
            response_model=TriggeredAlertMuteResult,
            request_options=request_options,
        )

    def mark_project_alerts_read(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> TriggeredAlertsReadResult:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/triggered-alerts/mark-read",
            response_model=TriggeredAlertsReadResult,
            request_options=request_options,
        )

    def export_rank_history(
        self,
        project_id: str,
        options: RankHistoryExportOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> RankHistoryExportResponse | RankHistoryReportResponse | str:
        filters = _dump_options(options, RankHistoryExportOptions)
        path = f"/projects/{_encoded_path_segment(project_id, 'prj')}/exports/rank-history"
        query = {
            "cursor": filters.get("cursor"),
            "format": filters.get("format"),
            "granularity": filters.get("granularity"),
            "keyword_id": filters.get("keyword_ids"),
            "limit": filters.get("limit"),
            "range": filters.get("range"),
            "version": filters.get("version"),
            "stream": filters.get("stream"),
            "basis": filters.get("basis"),
            "from": filters.get("from_"),
            "to": filters.get("to"),
            "aggregation": filters.get("aggregation"),
        }
        if filters.get("format") == "csv":
            return self._request(
                "GET",
                path,
                parse_as="text",
                query=query,
                request_options=request_options,
            )
        if filters.get("version") == "2":
            return self._request(
                "GET",
                path,
                query=query,
                response_model=RankHistoryReportResponse,
                request_options=request_options,
            )
        return self._request(
            "GET",
            path,
            query=query,
            response_model=ListResponse[RankHistoryExportRow],
            request_options=request_options,
        )

    def list_local_monitor_runs(
        self,
        project_id: str,
        monitor_id: str,
        options: LocalMonitorHistoryOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> LocalMonitorRunHistoryResponse:
        filters = _dump_options(
            options.model_dump(mode="python", by_alias=True, exclude_none=True, exclude_unset=True)
            if isinstance(options, BaseModel)
            else options,
            LocalMonitorHistoryOptions,
        )
        project = _encoded_path_segment(project_id, "prj")
        monitor = _encoded_path_segment(monitor_id, "lmn")
        path = f"/projects/{project}/local-monitors/{monitor}/runs"
        query = {("from" if key == "from_" else key): value for key, value in filters.items()}
        return self._request(
            "GET",
            path,
            query=query,
            response_model=LocalMonitorRunHistoryResponse,
            request_options=request_options,
        )

    def get_local_monitor_run_result(
        self,
        project_id: str,
        monitor_id: str,
        run_id: str,
        options: LocalMonitorReadOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> LocalMonitorRunResultResponse:
        filters = _dump_options(
            options.model_dump(mode="python", by_alias=True, exclude_none=True, exclude_unset=True)
            if isinstance(options, BaseModel)
            else options,
            LocalMonitorReadOptions,
        )
        project = _encoded_path_segment(project_id, "prj")
        monitor = _encoded_path_segment(monitor_id, "lmn")
        run = _encoded_path_segment(run_id, "lmr")
        path = f"/projects/{project}/local-monitors/{monitor}/runs/{run}/results"
        query = {("from" if key == "from_" else key): value for key, value in filters.items()}
        return self._request(
            "GET",
            path,
            query=query,
            response_model=LocalMonitorRunResultResponse,
            request_options=request_options,
        )

    def list_local_monitor_point_listings(
        self,
        project_id: str,
        monitor_id: str,
        run_id: str,
        target_id: str,
        options: LocalMonitorReadOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> LocalMonitorPointListingsResponse:
        filters = _dump_options(
            options.model_dump(mode="python", by_alias=True, exclude_none=True, exclude_unset=True)
            if isinstance(options, BaseModel)
            else options,
            LocalMonitorReadOptions,
        )
        project = _encoded_path_segment(project_id, "prj")
        monitor = _encoded_path_segment(monitor_id, "lmn")
        run = _encoded_path_segment(run_id, "lmr")
        target = _encoded_path_segment(target_id, "lmt")
        path = f"/projects/{project}/local-monitors/{monitor}/runs/{run}/points/{target}/listings"
        query = {("from" if key == "from_" else key): value for key, value in filters.items()}
        return self._request(
            "GET",
            path,
            query=query,
            response_model=LocalMonitorPointListingsResponse,
            request_options=request_options,
        )

    def list_local_monitor_point_history(
        self,
        project_id: str,
        monitor_id: str,
        run_id: str,
        target_id: str,
        options: LocalMonitorHistoryOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> LocalMonitorPointHistoryResponse:
        filters = _dump_options(
            options.model_dump(mode="python", by_alias=True, exclude_none=True, exclude_unset=True)
            if isinstance(options, BaseModel)
            else options,
            LocalMonitorHistoryOptions,
        )
        project = _encoded_path_segment(project_id, "prj")
        monitor = _encoded_path_segment(monitor_id, "lmn")
        run = _encoded_path_segment(run_id, "lmr")
        target = _encoded_path_segment(target_id, "lmt")
        path = f"/projects/{project}/local-monitors/{monitor}/runs/{run}/points/{target}/history"
        query = {("from" if key == "from_" else key): value for key, value in filters.items()}
        return self._request(
            "GET",
            path,
            query=query,
            response_model=LocalMonitorPointHistoryResponse,
            request_options=request_options,
        )

    def export_local_monitor_run(
        self,
        project_id: str,
        monitor_id: str,
        run_id: str,
        options: LocalMonitorExportOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> LocalMonitorPointReport | str:
        filters = _dump_options(
            options.model_dump(mode="python", by_alias=True, exclude_none=True, exclude_unset=True)
            if isinstance(options, BaseModel)
            else options,
            LocalMonitorExportOptions,
        )
        project = _encoded_path_segment(project_id, "prj")
        monitor = _encoded_path_segment(monitor_id, "lmn")
        run = _encoded_path_segment(run_id, "lmr")
        path = f"/projects/{project}/local-monitors/{monitor}/runs/{run}/export"
        query = {("from" if key == "from_" else key): value for key, value in filters.items()}
        if filters.get("format") == "csv":
            return self._request(
                "GET", path, query=query, parse_as="text", request_options=request_options
            )
        return self._request(
            "GET",
            path,
            query=query,
            response_model=LocalMonitorPointReport,
            request_options=request_options,
        )

    def get_page_indexing_report(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> PageIndexingReport:
        """Read stored completeness, freshness and reasons without calling Google.

        No Credits are charged. Results reflect Google's known indexed state, not
        a live test, and may be partial or delayed. complete=False means this is
        not a full-site census. Manual-only URLs do not affect report totals.
        """
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/search-index/report",
            response_model=PageIndexingReport,
            request_options=request_options,
        )

    def list_page_indexing_urls(
        self,
        project_id: str,
        options: ListPageIndexingUrlsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> PageIndexingUrls:
        """Read stored URLs, optionally with the latest 100 changes per URL.

        No Credits are charged and Google is not called. Results reflect Google's
        known indexed state, not a live test, and may be partial or delayed.
        Pass meta.next_cursor unchanged; limit is 1-100 (server default 50).
        changed_since includes stored tracked changes at or after that time, before pagination.
        history="true" includes history and its completeness flag. Manual-only URLs
        require source="manual". coverage_state="Unspecified" matches missing states
        in indexed/not_indexed groups; filter inspection_failed/not_checked by group
        alone. checked_at is the last Google result; inspection_failed_at is the
        last failed attempt.
        """
        filters = _dump_options(options, ListPageIndexingUrlsOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/search-index/urls",
            query={
                "group": filters.get("group"),
                "coverage_state": filters.get("coverage_state"),
                "sitemap": filters.get("sitemap"),
                "source": filters.get("source"),
                "search": filters.get("search"),
                "changed_since": filters.get("changed_since"),
                "cursor": filters.get("cursor"),
                "limit": filters.get("limit"),
                "history": filters.get("history"),
            },
            response_model=PageIndexingUrls,
            request_options=request_options,
        )

    def get_page_indexing_settings(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> PageIndexingSettings:
        """Read inspection settings and estimated shared usage, without Google calls.

        No Credits are charged. next_reset_at is Pacific midnight. Indexed results
        reflect Google's known state, not a live test, and may be partial or delayed.
        """
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/search-index/settings",
            response_model=PageIndexingSettings,
            request_options=request_options,
        )

    def update_page_indexing_settings(
        self,
        project_id: str,
        input: PageIndexingSettingsPatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> PageIndexingSettings:
        """Update at least one inspection setting; write scope is required.

        No Credits are charged and Google is not called. off disables background
        inspections; fixed uses a project daily limit of 0-2000; available_quota is
        self-host only. Manual and background inspections share the property counter
        and reset at Pacific midnight. RequestOptions.idempotency_key supports replay.
        Indexed results reflect Google's known state, not a live test, and may be
        partial or delayed.
        """
        return self._request(
            "PATCH",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/search-index/settings",
            body=_dump_body(input, PageIndexingSettingsPatch),
            response_model=PageIndexingSettings,
            request_options=request_options,
        )

    def list_search_index_sitemaps(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> SearchIndexSitemaps:
        """Read sitemaps from the connected property, with no Credits charged.

        Results reflect Google's known indexed state, not a live test, and may
        be partial or delayed.
        """
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/search-index/sitemaps",
            response_model=SearchIndexSitemaps,
            request_options=request_options,
        )

    def get_search_index_sitemap(
        self,
        project_id: str,
        path: str,
        request_options: RequestOptionsLike = None,
    ) -> SearchIndexSitemapResponse:
        """Read a full sitemap URL in the connected property, with no Credits charged.

        path must be an absolute HTTP or HTTPS URL of 1-2048 characters;
        otherwise, raises BisibilityConfigurationError.
        Pass the unencoded URL; it is encoded as one path segment. Results reflect
        Google's known indexed state, not a live test, and may be partial or delayed.
        """
        path = _require_sitemap_url(path)
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/search-index/sitemaps/"
                f"{_encoded_natural_path_segment(path)}"
            ),
            response_model=SearchIndexSitemapResponse,
            request_options=request_options,
        )

    def inspect_search_index_urls(
        self,
        project_id: str,
        input: SearchIndexInspectionInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> SearchIndexInspections:
        """Inspect 1-10 URLs in the connected property; write scope is required.

        No Credits are charged. Every URL sent to Google counts against the shared
        project daily inspection allowance, even on failure. This is an estimate
        because other tools consume quota too; it resets at Pacific midnight.
        URLs are normalized and deduplicated by the server before Google calls.
        Per-URL failures are returned even on HTTP 200. provider_rate_limited carries
        reset_at and scope (daily, minute, unknown) and stops further batch calls.
        Results reflect Google's known indexed state, not a live test, and may be
        partial or delayed. Use RequestOptions.idempotency_key to replay a response
        without another inspection.
        """
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/search-index/inspections",
            body=_dump_body(input, SearchIndexInspectionInput),
            response_model=SearchIndexInspections,
            request_options=request_options,
            paid=True,
        )

    def list_sitemap_monitors(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> SitemapMonitorListResponse:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/sitemap-monitors",
            response_model=ListResponse[SitemapMonitor],
            request_options=request_options,
        )

    def update_sitemap_monitor(
        self,
        project_id: str,
        monitor_id: str,
        input: SitemapMonitorPatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> SitemapMonitor:
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/sitemap-monitors/"
                f"{_encoded_path_segment(monitor_id, 'prj')}"
            ),
            body=input,
            response_model=SitemapMonitor,
            request_options=request_options,
        )

    def list_team_members(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[TeamMember]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/team/members",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[TeamMember],
            request_options=request_options,
        )

    def list_team_invites(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[TeamInvite]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/team/invites",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[TeamInvite],
            request_options=request_options,
        )

    def create_team_invite(
        self,
        project_id: str,
        input: CreateTeamInviteInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> CreatedTeamInvite:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/team/invites",
            body=input,
            response_model=CreatedTeamInvite,
            request_options=request_options,
        )

    def resend_team_invite(
        self,
        project_id: str,
        invite_id: str,
        request_options: RequestOptionsLike = None,
    ) -> TeamInviteResendResult:
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/team/invites/"
                f"{_encoded_path_segment(invite_id, 'inv')}/resend"
            ),
            response_model=TeamInviteResendResult,
            request_options=request_options,
        )

    def update_team_member_role(
        self,
        project_id: str,
        member_id: str,
        input: TeamMemberRolePatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> TeamMemberRoleResult:
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/team/members/"
                f"{_encoded_path_segment(member_id, 'mbr')}"
            ),
            body=input,
            response_model=TeamMemberRoleResult,
            request_options=request_options,
        )

    def remove_team_member(
        self,
        project_id: str,
        member_id: str,
        request_options: RequestOptionsLike = None,
    ) -> TeamMemberMutationResult:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/team/members/"
                f"{_encoded_path_segment(member_id, 'mbr')}"
            ),
            response_model=TeamMemberMutationResult,
            request_options=request_options,
        )

    def revoke_project_team_invite(
        self,
        project_id: str,
        invite_id: str,
        request_options: RequestOptionsLike = None,
    ) -> RevokedTeamInvite:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/team/invites/"
                f"{_encoded_path_segment(invite_id, 'inv')}"
            ),
            response_model=RevokedTeamInvite,
            request_options=request_options,
        )

    def revoke_team_invite(
        self,
        invite_id: str,
        request_options: RequestOptionsLike = None,
    ) -> RevokedTeamInvite:
        return self._request(
            "DELETE",
            f"/team/invites/{_encoded_path_segment(invite_id, 'inv')}",
            response_model=RevokedTeamInvite,
            request_options=request_options,
        )

    def list_stored_research_reports(
        self, project_id: str, request_options: RequestOptionsLike = None
    ) -> StoredResearchReportsResponse:
        """Read saved report summaries without starting provider work."""
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/research/reports",
            response_model=StoredResearchReportsResponse,
            request_options=request_options,
        )

    def get_stored_research_report(
        self,
        project_id: str,
        kind: Literal["backlinks", "domain_overview", "keyword_research"],
        options: StoredResearchReportOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> StoredResearchReportResponse:
        """Read a saved report; fresh_until is authoritative for freshness."""
        return self._request(
            "GET",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/research/reports/"
                f"{_encoded_natural_path_segment(kind)}"
            ),
            query=_dump_options(options, StoredResearchReportOptions),
            response_model=StoredResearchReportResponse,
            request_options=request_options,
        )

    def list_provider_budgets(
        self, project_id: str, request_options: RequestOptionsLike = None
    ) -> ListResponse[ProviderBudgets]:
        """Read the separate own-key and credit budgets of every connection."""
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/provider-budgets",
            response_model=ListResponse[ProviderBudgets],
            request_options=request_options,
        )

    def update_provider_budgets(
        self,
        project_id: str,
        provider_id: str,
        input: ProviderBudgetsUpdate | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> ProviderBudgets:
        """Omitted fields keep their budget; explicitly set None clears it."""
        parsed = (
            input
            if isinstance(input, ProviderBudgetsUpdate)
            else ProviderBudgetsUpdate.model_validate(input)
        )
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/providers/"
                f"{_encoded_natural_path_segment(provider_id)}/budgets"
            ),
            body=_dump_jsonable(parsed),
            response_model=ProviderBudgets,
            request_options=request_options,
        )

    def list_providers(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[Provider]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/providers",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[Provider],
            request_options=request_options,
        )

    def connect_provider(
        self,
        project_id: str,
        provider_id: str,
        input: ConnectProviderInput | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ProviderConnection:
        """Connect a provider to a project and place it in the fallback chain.

        ``priority`` is optional and travels with the connect request. ``0`` promotes
        the provider and renumbers the chain; any other value reorders it. Omit it to
        keep a reconnected provider's place and append a new one. The deprecated
        ``primary=True`` still maps to priority ``0``; ``primary=False`` is a no-op.

        A new SERP connection starts disabled unless no other SERP connection is
        enabled, and is placed after existing SERP connections.

        Analytics providers take their credentials in ``credentials``. For Plausible,
        ``credentials.login`` is the site domain configured in Plausible (its
        ``site_id``, such as ``example.com``) and defaults to the project domain when
        omitted, ``credentials.api_key`` is the Stats API token, and
        ``credentials.endpoint`` points at a self-hosted instance API.
        """
        path = (
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/providers/"
            f"{_encoded_natural_path_segment(provider_id)}/connect"
        )
        return self._request(
            "POST",
            path,
            body=_provider_connect_body(input),
            response_model=ProviderConnection,
            request_options=request_options,
        )

    def test_provider_connection(
        self,
        project_id: str,
        provider_id: str,
        input: TestProviderConnectionInput | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ProviderTestResult:
        """Probe a provider connection without saving it.

        A successful result reports ``message`` ``"Connected."``, or
        ``"Connected · <detail>."`` for analytics providers, where the detail names
        the resolved property or site. Stored credentials fill in whatever the input
        omits, and Plausible's ``login`` falls back to the project domain.
        """
        return self._request(
            "POST",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/providers/"
                f"{_encoded_natural_path_segment(provider_id)}/test"
            ),
            body=input if input is not None else _MISSING,
            response_model=ProviderTestResult,
            request_options=request_options,
        )

    def update_provider_settings(
        self,
        project_id: str,
        provider_id: str,
        input: ProviderSettingsInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> ProviderConnection:
        return self._request(
            "PATCH",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/providers/"
                f"{_encoded_natural_path_segment(provider_id)}"
            ),
            body=_provider_settings_body(input),
            response_model=ProviderConnection,
            request_options=request_options,
        )

    def set_provider_enabled(
        self,
        project_id: str,
        provider_id: str,
        enabled: bool,
        request_options: RequestOptionsLike = None,
    ) -> ProviderConnection:
        return self.update_provider_settings(
            project_id,
            provider_id,
            {"enabled": enabled},
            request_options=request_options,
        )

    def set_provider_priority(
        self,
        project_id: str,
        provider_id: str,
        priority: int,
        request_options: RequestOptionsLike = None,
    ) -> ProviderConnection:
        return self.update_provider_settings(
            project_id,
            provider_id,
            {"priority": priority},
            request_options=request_options,
        )

    def set_primary_provider(
        self,
        project_id: str,
        provider_id: str,
        primary: bool = True,
        request_options: RequestOptionsLike = None,
    ) -> ProviderConnection:
        """Deprecated: use ``set_provider_priority``; true maps to priority zero."""
        return self.update_provider_settings(
            project_id,
            provider_id,
            {"primary": primary},
            request_options=request_options,
        )

    def disconnect_provider(
        self,
        project_id: str,
        provider_id: str,
        request_options: RequestOptionsLike = None,
    ) -> ProviderDisconnectResult:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/providers/"
                f"{_encoded_natural_path_segment(provider_id)}"
            ),
            response_model=ProviderDisconnectResult,
            request_options=request_options,
        )

    def list_saved_views(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[SavedView]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/saved-views",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[SavedView],
            request_options=request_options,
        )

    def create_saved_view(
        self,
        project_id: str,
        input: CreateSavedViewInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> SavedView:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/saved-views",
            body=input,
            response_model=SavedView,
            request_options=request_options,
        )

    def delete_project_saved_view(
        self,
        project_id: str,
        view_id: str,
        request_options: RequestOptionsLike = None,
    ) -> SavedViewDeleteResult:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/saved-views/"
                f"{_encoded_path_segment(view_id, 'viw')}"
            ),
            response_model=SavedViewDeleteResult,
            request_options=request_options,
        )

    def delete_saved_view(
        self,
        view_id: str,
        request_options: RequestOptionsLike = None,
    ) -> SavedViewDeleteResult:
        return self._request(
            "DELETE",
            f"/saved-views/{_encoded_path_segment(view_id, 'viw')}",
            response_model=SavedViewDeleteResult,
            request_options=request_options,
        )

    def list_saved_keywords(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListResponse[SavedKeyword]:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/saved-keywords",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListResponse[SavedKeyword],
            request_options=request_options,
        )

    def create_saved_keywords(
        self,
        project_id: str,
        input: CreateSavedKeywordsInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> CreateSavedKeywordsResponse:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/saved-keywords",
            body=input,
            response_model=CreateSavedKeywordsResponse,
            request_options=request_options,
        )

    def delete_saved_keyword(
        self,
        project_id: str,
        saved_keyword_id: str,
        request_options: RequestOptionsLike = None,
    ) -> SavedKeywordDeleteResult:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/saved-keywords/"
                f"{_encoded_path_segment(saved_keyword_id, 'svkw')}"
            ),
            response_model=SavedKeywordDeleteResult,
            request_options=request_options,
        )

    def list_competitors(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> ListCompetitorsResponse:
        pagination = _dump_options(options, PaginationOptions)
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/competitors",
            query={"cursor": pagination.get("cursor"), "limit": pagination.get("limit")},
            response_model=ListCompetitorsResponse,
            request_options=request_options,
        )

    def add_competitor(
        self,
        project_id: str,
        input: AddCompetitorInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Competitor:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/competitors",
            body=input,
            response_model=Competitor,
            request_options=request_options,
        )

    def remove_project_competitor(
        self,
        project_id: str,
        competitor_id: str,
        request_options: RequestOptionsLike = None,
    ) -> CompetitorRemoveResult:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/competitors/"
                f"{_encoded_path_segment(competitor_id, 'cmp')}"
            ),
            response_model=CompetitorRemoveResult,
            request_options=request_options,
        )

    def remove_competitor(
        self,
        competitor_id: str,
        request_options: RequestOptionsLike = None,
    ) -> CompetitorRemoveResult:
        return self._request(
            "DELETE",
            f"/competitors/{_encoded_path_segment(competitor_id, 'cmp')}",
            response_model=CompetitorRemoveResult,
            request_options=request_options,
        )

    def get_notification_preferences(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> NotificationPreferences:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/notification-preferences",
            response_model=NotificationPreferences,
            request_options=request_options,
        )

    def update_notification_preferences(
        self,
        project_id: str,
        input: NotificationPreferencesPatch | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> NotificationPreferencesUpdated:
        return self._request(
            "PATCH",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/notification-preferences",
            body=_dump_body(input, NotificationPreferencesPatch),
            response_model=NotificationPreferencesUpdated,
            request_options=request_options,
        )

    def list_migration_tokens(
        self,
        project_id: str,
        request_options: RequestOptionsLike = None,
    ) -> ListMigrationTokensResponse:
        return self._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/migration-tokens",
            response_model=ListMigrationTokensResponse,
            request_options=request_options,
        )

    def mint_migration_token(
        self,
        project_id: str,
        input: MintMigrationTokenInput | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> IssuedMigrationToken:
        return self._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/migration-tokens",
            body=input if input is not None else _MISSING,
            response_model=IssuedMigrationToken,
            request_options=request_options,
        )

    def revoke_project_migration_token(
        self,
        project_id: str,
        token_id: str,
        request_options: RequestOptionsLike = None,
    ) -> MigrationTokenRevokeResult:
        return self._request(
            "DELETE",
            (
                f"/projects/{_encoded_path_segment(project_id, 'prj')}/migration-tokens/"
                f"{_encoded_path_segment(token_id, 'ferry')}"
            ),
            response_model=MigrationTokenRevokeResult,
            request_options=request_options,
        )

    def revoke_migration_token(
        self,
        token_id: str,
        request_options: RequestOptionsLike = None,
    ) -> MigrationTokenRevokeResult:
        return self._request(
            "DELETE",
            f"/migration-tokens/{_encoded_path_segment(token_id, 'ferry')}",
            response_model=MigrationTokenRevokeResult,
            request_options=request_options,
        )

    def get_cloud_import_compatibility(
        self,
        request_options: RequestOptionsLike = None,
    ) -> CloudImportCompatibility:
        """Preflight cloud import compatibility via GET /cloud/import/compatibility.

        Returns the app version, the latest applied migration and the list of
        export schema versions the server accepts. No authentication required.
        """
        return self._request(
            "GET",
            "/cloud/import/compatibility",
            response_model=CloudImportCompatibility,
            auth=False,
            request_options=request_options,
        )

    def import_cloud_export(
        self,
        package: CloudImportPackage | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> CloudImportFinalizeResponse:
        """Import an export package in one request via POST /cloud/import.

        Authenticate with a migration token (``Authorization: Bearer mig_...``)
        by passing it as the client ``api_key``. The full ``package`` is sent as
        the JSON body and the server answers ``201`` with the finalized import
        counts once the import completes.
        """
        body = _dump_body(package, CloudImportPackage)
        return self._request(
            "POST",
            "/cloud/import",
            body=body,
            response_model=CloudImportFinalizeResponse,
            request_options=request_options,
        )

    def create_cloud_import_session(
        self,
        session: CloudImportSessionCreate | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> CloudImportSessionCreateResponse:
        """Open a chunked cloud import session via POST /cloud/import/sessions.

        ``session`` declares export ``version`` 6 or 7, ``chunk_count``
        and required ``source_project_id`` (plus optional ``totals``). The
        response carries the ``imp_``-prefixed ``session_id`` used to upload
        chunks and the per-chunk size limits enforced by the server.
        Authenticate with a migration token passed as the client ``api_key``.
        """
        body = _dump_body(session, CloudImportSessionCreate)
        return self._request(
            "POST",
            "/cloud/import/sessions",
            body=body,
            response_model=CloudImportSessionCreateResponse,
            request_options=request_options,
        )

    def upload_cloud_import_chunk(
        self,
        session_id: str,
        index: int,
        chunk: CloudImportKeywordUploadChunk | CloudImportSectionsUploadChunk | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
        *,
        gzip: bool = False,
    ) -> CloudImportChunkResponse:
        """Upload one chunk via PUT /cloud/import/sessions/{sessionId}/chunks/{index}.

        ``chunk`` is a strict discriminated JSON body carrying a ``checksum``
        (``sha256:<hex>``), a ``kind`` (``"keywords"`` or ``"sections"``)
        and the matching payload.
        Set ``gzip=True`` when ``chunk`` is a gzip-compressed JSON body to send
        the ``Content-Encoding: gzip`` header. Authenticate with a migration
        token passed as the client ``api_key``.
        """
        options = _coerce_request_options(request_options)
        if gzip:
            headers = dict(options.headers or {})
            headers["Content-Encoding"] = "gzip"
            options = RequestOptions(
                headers=headers,
                idempotency_key=options.idempotency_key,
                timeout=options.timeout,
            )
        body = _dump_cloud_import_chunk(chunk)
        return self._request(
            "PUT",
            (f"/cloud/import/sessions/{_encoded_path_segment(session_id, 'imp')}/chunks/{index}"),
            body=body,
            response_model=CloudImportChunkResponse,
            request_options=options,
        )

    def finalize_cloud_import_session(
        self,
        session_id: str,
        request_options: RequestOptionsLike = None,
    ) -> CloudImportFinalizeResponse:
        """Finalize a chunked session via POST /cloud/import/sessions/{sessionId}/finalize.

        Called after every chunk has been uploaded; the server assembles the
        chunks, runs the import and answers ``200`` with the final counts.
        Authenticate with a migration token passed as the client ``api_key``.
        """
        return self._request(
            "POST",
            (f"/cloud/import/sessions/{_encoded_path_segment(session_id, 'imp')}/finalize"),
            response_model=CloudImportFinalizeResponse,
            request_options=request_options,
        )

    def _iterate_cursor(
        self,
        fetch_page: Callable[[dict[str, Any]], Any],
        initial_options: dict[str, Any],
    ) -> Iterator[Any]:
        cursor = initial_options.get("cursor")
        while True:
            page_options = dict(initial_options)
            if cursor is None:
                page_options.pop("cursor", None)
            else:
                page_options["cursor"] = cursor
            page = fetch_page(page_options)
            yield from page.data
            cursor = page.meta.next_cursor
            if cursor is None:
                return

    def iter_api_keys(
        self,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[ApiKey]:
        initial = _dump_options(options, PaginationOptions)
        return cast(
            Iterator[ApiKey],
            self._iterate_cursor(lambda page: self.list_api_keys(page, request_options), initial),
        )

    def iter_project_api_keys(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[ApiKey]:
        initial = _dump_options(options, PaginationOptions)
        return cast(
            Iterator[ApiKey],
            self._iterate_cursor(
                lambda page: self.list_project_api_keys(project_id, page, request_options), initial
            ),
        )

    def iter_webhooks(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[Webhook]:
        initial = _dump_options(options, PaginationOptions)
        return cast(
            Iterator[Webhook],
            self._iterate_cursor(
                lambda page: self.list_webhooks(project_id, page, request_options), initial
            ),
        )

    def iter_keywords(
        self,
        project_id: str,
        options: ListKeywordsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[Keyword]:
        initial = _dump_options(options, ListKeywordsOptions)
        return cast(
            Iterator[Keyword],
            self._iterate_cursor(
                lambda page: self.list_keywords(project_id, page, request_options), initial
            ),
        )

    def iter_rank_checks(
        self,
        keyword_id: str,
        options: ListRankChecksOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[RankCheck]:
        initial = _dump_options(options, ListRankChecksOptions)
        return cast(
            Iterator[RankCheck],
            self._iterate_cursor(
                lambda page: self.list_rank_checks(keyword_id, page, request_options), initial
            ),
        )

    def iter_project_signals(
        self,
        project_id: str,
        options: ListSignalsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[Signal]:
        initial = _dump_options(options, ListSignalsOptions)
        return cast(
            Iterator[Signal],
            self._iterate_cursor(
                lambda page: self.list_project_signals(project_id, page, request_options), initial
            ),
        )

    def _iter_project_list(
        self,
        project_id: str,
        list_method: Callable[[str, Mapping[str, Any], RequestOptionsLike], Any],
        options: PaginationOptions | Mapping[str, Any] | None,
        request_options: RequestOptionsLike,
    ) -> Iterator[Any]:
        initial = _dump_options(options, PaginationOptions)
        return self._iterate_cursor(
            lambda page: list_method(project_id, page, request_options), initial
        )

    def iter_agent_reports(
        self,
        project_id: str,
        options: ListAgentReportsOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[AgentReportSummary]:
        initial = _dump_options(options, ListAgentReportsOptions)
        return cast(
            Iterator[AgentReportSummary],
            self._iterate_cursor(
                lambda page: self.list_agent_reports(project_id, page, request_options), initial
            ),
        )

    def iter_alert_rules(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[AlertRule]:
        return cast(
            Iterator[AlertRule],
            self._iter_project_list(project_id, self.list_alert_rules, options, request_options),
        )

    def iter_triggered_alerts(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[TriggeredAlert]:
        return cast(
            Iterator[TriggeredAlert],
            self._iter_project_list(
                project_id, self.list_triggered_alerts, options, request_options
            ),
        )

    def iter_team_members(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[TeamMember]:
        return cast(
            Iterator[TeamMember],
            self._iter_project_list(project_id, self.list_team_members, options, request_options),
        )

    def iter_team_invites(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[TeamInvite]:
        return cast(
            Iterator[TeamInvite],
            self._iter_project_list(project_id, self.list_team_invites, options, request_options),
        )

    def iter_providers(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[Provider]:
        return cast(
            Iterator[Provider],
            self._iter_project_list(project_id, self.list_providers, options, request_options),
        )

    def iter_saved_views(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[SavedView]:
        return cast(
            Iterator[SavedView],
            self._iter_project_list(project_id, self.list_saved_views, options, request_options),
        )

    def iter_saved_keywords(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[SavedKeyword]:
        return cast(
            Iterator[SavedKeyword],
            self._iter_project_list(project_id, self.list_saved_keywords, options, request_options),
        )

    def iter_competitors(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[Competitor]:
        return cast(
            Iterator[Competitor],
            self._iter_project_list(project_id, self.list_competitors, options, request_options),
        )

    def iter_migration_tokens(
        self,
        project_id: str,
        options: PaginationOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> Iterator[MigrationToken]:
        initial = _dump_options(options, PaginationOptions)
        path = f"/projects/{_encoded_path_segment(project_id, 'prj')}/migration-tokens"
        return cast(
            Iterator[MigrationToken],
            self._iterate_cursor(
                lambda page: self._request(
                    "GET",
                    path,
                    query={"cursor": page.get("cursor"), "limit": page.get("limit")},
                    response_model=ListMigrationTokensResponse,
                    request_options=request_options,
                ),
                initial,
            ),
        )

    def _build_url(self, path: str, query: QueryParams | None = None) -> str:
        base_url = (
            self.base_url
            if _is_absolute_url(self.base_url)
            else f"{RELATIVE_BASE_ORIGIN}{self.base_url}"
        )
        url = f"{base_url}{'' if path.startswith('/') else '/'}{path}"
        if not query:
            return url

        query_items = {
            key: rendered
            for key, value in query.items()
            if (rendered := _query_value(value)) is not None
        }
        if not query_items:
            return url

        return f"{url}?{urlencode(query_items, doseq=True)}"

    def _request(
        self,
        method: str,
        path: str,
        *,
        accepted_status_codes: frozenset[int] = frozenset(),
        auth: bool = True,
        body: object = _MISSING,
        parse_as: Literal["text"] | None = None,
        paid: bool = False,
        query: QueryParams | None = None,
        request_options: RequestOptionsLike = None,
        response_model: ResponseModel[T] | None = None,
        suppress_idempotency_key: bool = False,
        unsafe_to_retry: bool = False,
    ) -> T:
        options = _coerce_request_options(request_options)
        url = self._build_url(path, query)
        if auth and not self.api_key:
            raise BisibilityConfigurationError(
                "api_key is required for this Bisibility API method."
            )

        headers = httpx.Headers(self._default_headers)
        if self.project_id:
            headers[PROJECT_HEADER] = self.project_id
        if options.headers:
            headers.update(options.headers)
        if suppress_idempotency_key:
            headers.pop(IDEMPOTENCY_KEY_HEADER, None)
        if PROJECT_HEADER in headers:
            headers[PROJECT_HEADER] = require_public_id(
                headers[PROJECT_HEADER],
                "prj",
                field=PROJECT_HEADER,
            )
        if auth:
            headers["Authorization"] = f"Bearer {self.api_key}"
        else:
            headers.pop("Authorization", None)
        if options.idempotency_key and not suppress_idempotency_key:
            headers["Idempotency-Key"] = options.idempotency_key
        if "User-Agent" not in headers:
            headers["User-Agent"] = CLIENT_ID
        headers["X-Bisibility-Client"] = CLIENT_ID
        if "X-Bisibility-Source" not in headers:
            headers["X-Bisibility-Source"] = "sdk"

        request_kwargs: dict[str, Any] = {"headers": headers}
        if not isinstance(options.timeout, _UnsetTimeout):
            request_kwargs["timeout"] = options.timeout
        if body is not _MISSING:
            request_kwargs["json"] = _dump_jsonable(body)

        response = self._send_with_retries(
            method,
            url,
            request_kwargs,
            accepted_status_codes=accepted_status_codes,
            paid=paid,
            suppress_idempotency_key=suppress_idempotency_key,
            unsafe_to_retry=unsafe_to_retry,
        )

        if (
            response.status_code < 200 or response.status_code >= 300
        ) and response.status_code not in accepted_status_codes:
            raise self._error_from_response(response, method, url)

        if parse_as == "text":
            return cast(T, response.text)

        return self._json_from_response(response, method, url, response_model)

    def _send_with_retries(
        self,
        method: str,
        url: str,
        request_kwargs: dict[str, Any],
        *,
        accepted_status_codes: frozenset[int] = frozenset(),
        paid: bool = False,
        suppress_idempotency_key: bool = False,
        unsafe_to_retry: bool = False,
    ) -> httpx.Response:
        headers: Mapping[str, str] = request_kwargs.get("headers") or {}
        retryable = not unsafe_to_retry and (
            method.upper() in IDEMPOTENT_METHODS
            or any(name.lower() == IDEMPOTENCY_KEY_HEADER.lower() for name in headers)
        )
        for attempt in range(self.max_retries + 1):
            retries_left = retryable and attempt < self.max_retries
            try:
                if suppress_idempotency_key and IDEMPOTENCY_KEY_HEADER in self._client.headers:
                    request = self._client.build_request(method, url, **request_kwargs)
                    request.headers.pop(IDEMPOTENCY_KEY_HEADER, None)
                    response = self._client.send(request)
                elif unsafe_to_retry:
                    response = self._client.request(
                        method, url, follow_redirects=False, **request_kwargs
                    )
                else:
                    response = self._client.request(method, url, **request_kwargs)
            except httpx.RequestError as exc:
                # A paid request may have reached the server before the response
                # was lost; the backend treats these GETs as non-idempotent and a
                # blind retry would risk double-billing the provider budget.
                if retries_left and not paid:
                    _sleep(_backoff_seconds(attempt))
                    continue
                raise BisibilityNetworkError(
                    "Network error while calling the Bisibility API.",
                    cause=exc,
                    method=method,
                    url=url,
                ) from exc

            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and response.status_code not in accepted_status_codes
                and retries_left
                and not _is_nonretryable_503(response)
            ):
                retry_after = _retry_after_seconds(response.headers)
                response.close()
                _sleep(retry_after if retry_after is not None else _backoff_seconds(attempt))
                continue

            return response

        raise AssertionError("unreachable")  # pragma: no cover

    def _json_from_response(
        self,
        response: httpx.Response,
        method: str,
        url: str,
        response_model: ResponseModel[T] | None,
    ) -> T:
        body = response.text
        if not body:
            return cast(T, None)

        try:
            parsed = response.json()
        except JSONDecodeError as exc:
            raise BisibilityResponseError(
                "Bisibility API returned invalid JSON.",
                body=body,
                cause=exc,
                method=method,
                status=response.status_code,
                url=url,
            ) from exc

        if response_model is None:
            return cast(T, parsed)

        validator: Callable[[Any], Any] | None
        if isinstance(response_model, TypeAdapter):
            validator = response_model.validate_python
        else:
            candidate = getattr(response_model, "model_validate", None)
            validator = candidate if callable(candidate) else None
        if validator is not None:
            try:
                return cast(T, validator(parsed))
            except ValidationError as exc:
                raise BisibilityResponseError(
                    "Bisibility API returned a response that violates the SDK contract.",
                    body=body,
                    cause=exc,
                    method=method,
                    status=response.status_code,
                    url=url,
                ) from exc
        return cast(T, parsed)

    def _error_from_response(
        self,
        response: httpx.Response,
        method: str,
        url: str,
    ) -> BisibilityApiError:
        body = response.text
        problem = _response_problem(response)
        message = (
            problem.detail
            if problem is not None and problem.detail
            else body or f"Bisibility API request failed with status {response.status_code}."
        )
        error_type: type[BisibilityApiError] = BisibilityApiError
        if problem is not None:
            if response.status_code == 428 and problem.code == "schedule_review_required":
                error_type = BisibilityScheduleReviewRequiredError
            elif response.status_code == 409 and problem.code in get_args(ScheduleConflictCode):
                error_type = BisibilityScheduleConflictError
        return error_type(
            message,
            body=body,
            headers=response.headers,
            method=method,
            problem=problem,
            status=response.status_code,
            url=url,
        )


class _SchedulesResource:
    def __init__(self, client: BisibilityClient) -> None:
        self._client = client

    def list(
        self,
        project_id: str,
        options: ListSchedulesOptions | Mapping[str, Any] | None = None,
        request_options: RequestOptionsLike = None,
    ) -> SchedulePage:
        """List project schedules. Omit state to include active and paused schedules."""
        filters = _dump_options(options, ListSchedulesOptions)
        return self._client._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/schedules",
            query={key: filters.get(key) for key in ("kind", "state", "cursor", "limit")},
            response_model=SchedulePage,
            request_options=request_options,
        )

    def get(
        self, project_id: str, schedule_id: str, request_options: RequestOptionsLike = None
    ) -> Schedule:
        """Read a rank, AI, local-monitor, or data-sync schedule."""
        schedule_id = _SCHEDULE_ID.validate_python(schedule_id)
        return self._client._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/schedules/{schedule_id}",
            response_model=Schedule,
            request_options=request_options,
        )

    def preview(
        self,
        project_id: str,
        input: PreviewScheduleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> ScheduleChangePreview:
        """Preview the costs and review requirements for a schedule change."""
        return self._client._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/schedules/preview",
            body=_SCHEDULE_PREVIEW.validate_python(input),
            response_model=ScheduleChangePreview,
            request_options=request_options,
            suppress_idempotency_key=True,
        )

    def create(
        self,
        project_id: str,
        input: CreateScheduleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Schedule:
        """Create a rank or AI schedule, including the review when required."""
        return self._client._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/schedules",
            body=_SCHEDULE_CREATE.validate_python(input),
            response_model=Schedule,
            request_options=request_options,
        )

    def update(
        self,
        project_id: str,
        schedule_id: str,
        input: UpdateScheduleInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> Schedule:
        """Update schedule properties, membership, or state."""
        schedule_id = _SCHEDULE_ID.validate_python(schedule_id)
        return self._client._request(
            "PATCH",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/schedules/{schedule_id}",
            body=_SCHEDULE_UPDATE.validate_python(input),
            response_model=Schedule,
            request_options=request_options,
        )


class _ModelPlaygroundCatalogResource:
    def __init__(self, client: BisibilityClient) -> None:
        self._client = client

    def get(
        self,
        project_id: str,
        query: ModelPlaygroundCatalogQuery | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[ModelPlaygroundCatalog]:
        """Read the catalog for a project-owned provider connection."""
        return self._client._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/model-playground/catalog",
            query=_dump_body(query, ModelPlaygroundCatalogQuery),
            response_model=DataResponse[ModelPlaygroundCatalog],
            request_options=request_options,
        )


class _ModelPlaygroundRunsResource:
    def __init__(self, client: BisibilityClient) -> None:
        self._client = client

    def estimate(
        self,
        project_id: str,
        input: ModelPlaygroundPreviewInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[ModelPlaygroundEstimate]:
        """Get a free, non-binding estimate with read scope."""
        return self._client._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/model-playground/runs/estimate",
            body=_dump_body(input, ModelPlaygroundPreviewInput),
            response_model=DataResponse[ModelPlaygroundEstimate],
            request_options=request_options,
            suppress_idempotency_key=True,
        )

    def preview(
        self,
        project_id: str,
        input: ModelPlaygroundPreviewInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[ModelPlaygroundPreview]:
        """Get a binding quote with write scope, without dispatching model work."""
        return self._client._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/model-playground/runs/preview",
            body=_dump_body(input, ModelPlaygroundPreviewInput),
            response_model=DataResponse[ModelPlaygroundPreview],
            request_options=request_options,
            suppress_idempotency_key=True,
        )

    def create(
        self,
        project_id: str,
        input: ModelPlaygroundCreateInput | Mapping[str, Any],
        request_options: RequestOptionsLike = None,
    ) -> DataResponse[ModelPlaygroundAdmission]:
        """Submit a paid run exactly once with a caller-chosen idempotency key."""
        options = _coerce_request_options(request_options)
        key = options.idempotency_key
        if not isinstance(key, str) or not 1 <= len(key.strip()) <= 200:
            raise BisibilityConfigurationError(
                "Model Playground create requires an idempotency_key of 1 to 200 characters."
            )
        return self._client._request(
            "POST",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/model-playground/runs",
            body=_dump_body(input, ModelPlaygroundCreateInput),
            response_model=DataResponse[ModelPlaygroundAdmission],
            request_options=replace(options, idempotency_key=key.strip()),
            unsafe_to_retry=True,
        )

    def get(
        self, project_id: str, run_id: str, request_options: RequestOptionsLike = None
    ) -> DataResponse[ModelPlaygroundRun]:
        """Read retained run state and results by UUID."""
        if not isinstance(run_id, str) or not re.fullmatch(_RUN_UUID_PATTERN, run_id):
            raise BisibilityConfigurationError("Model Playground run ID must be a UUID.")
        return self._client._request(
            "GET",
            f"/projects/{_encoded_path_segment(project_id, 'prj')}/model-playground/runs/{run_id}",
            response_model=_model_playground_run_adapter(project_id, run_id),
            request_options=request_options,
        )


class _ModelPlaygroundResource:
    def __init__(self, client: BisibilityClient) -> None:
        self.catalog = _ModelPlaygroundCatalogResource(client)
        self.runs = _ModelPlaygroundRunsResource(client)


def create_bisibility_client(
    *,
    api_key: str | None = None,
    project_id: str | None = None,
    base_url: str | httpx.URL | None = None,
    headers: Mapping[str, str] | None = None,
    timeout: float | httpx.Timeout | None = 30.0,
    max_retries: int = DEFAULT_MAX_RETRIES,
    http_client: httpx.Client | None = None,
    transport: httpx.BaseTransport | None = None,
) -> BisibilityClient:
    return BisibilityClient(
        api_key=api_key,
        project_id=project_id,
        base_url=base_url,
        headers=headers,
        timeout=timeout,
        max_retries=max_retries,
        http_client=http_client,
        transport=transport,
    )
