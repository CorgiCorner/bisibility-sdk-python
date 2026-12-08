from __future__ import annotations

import asyncio
import json
from copy import deepcopy

import httpx
import pytest
from pydantic import ValidationError

from bisibility import (
    AsyncBisibilityClient,
    BisibilityApiError,
    BisibilityClient,
    BisibilityConfigurationError,
    BisibilityNetworkError,
    BisibilityResponseError,
    BisibilityScheduleConflictError,
    BisibilityScheduleReviewRequiredError,
    CreateKeywordInput,
    CreateKeywordsBatch,
    ListSchedulesOptions,
    ModelPlaygroundAdmitted,
    ModelPlaygroundConfirmationRequired,
    ModelPlaygroundNotDispatched,
    RequestOptions,
    ScheduleReviewSubmission,
    SetKeywordScheduleInput,
    UpdateKeywordInput,
)

PROJECT = "prj_abcdefghijklmnopqrstuvwx"
KEYWORD = "kw_abcdefghijklmnopqrstuvwx"
RANK_SCHEDULE = "sch_abcdefghijklmnopqrstuvwx"
CONNECTION = "conn_abcdefghijklmnopqrstuvwx"
COLUMN = "3856bc97-f42c-4f3e-bb9b-f7b991292441"
QUOTE = "9d4daac2-a5f8-4fa5-aeec-35c14e1678da"
RUN = "936b005e-b435-4ebd-8386-a71894a045c0"
REPORT = "agr_abcdefghijklmnopqrstuvwx"
AT = "2026-11-18T12:00:00Z"
CURSOR = "eyJ2IjozLCJvIjoxfQ"
BASE = "https://example.org/api/v1"
PROJECT_PATH = f"/api/v1/projects/{PROJECT}"
REVIEW = {"preview_token": "review-token", "expected_revision": "17", "window_start": AT}

SCHEDULE = {
    "id": RANK_SCHEDULE,
    "kind": "rank",
    "group": "tracking",
    "actions": ["read"],
    "name": "Weekday rankings",
    "state": "active",
    "state_reason": None,
    "last_run_at": None,
    "last_run_status": None,
    "cadence": {
        "frequency": "weekly",
        "cron_expression": None,
        "time_of_day": None,
        "timezone": "UTC",
        "jitter_minutes": 0,
    },
    "target": {"type": "keywords", "ids": [KEYWORD]},
    "settings": {},
    "limits": {},
    "next_run_at": AT,
    "monthly_cost_estimate_cents": 12.5,
    "target_summary": {"keywords": 1},
}

SCHEDULE_PREVIEW = {
    "cost_before_cents": None,
    "cost_after_cents": 12.5,
    "requires_review": True,
    "review_reasons": ["cost_increase"],
    "capacity": {"exceeded": False, "dimensions": {"keywords": 1}},
    **REVIEW,
}

CATALOG_QUERY = {
    "provider_id": "vercel_ai_gateway",
    "connection_id": CONNECTION,
    "workspace_id": "wrkspc_example",
}
CATALOG = {
    "version": 1,
    "capability_version": "example-v1",
    "expires_at": AT,
    "fetched_at": AT,
    "provider_id": "future_provider",
    "models": [
        {
            "availability": "fixture_verified",
            "capability_version": "example-v1",
            "max_output_tokens": 500,
            "model_id": "example-model",
            "protocol": "responses",
            "provider_id": "vercel_ai_gateway",
            "search": [],
            "source_kind": "raw_model",
            "temperature": True,
            "text": {
                "documentation_url": "https://example.com/model",
                "fixture_revision": None,
                "reviewed_at": AT,
            },
        }
    ],
    "workspace_id": "wrkspc_example",
}
COLUMN_INPUT = {
    "column_id": COLUMN,
    "connection_id": CONNECTION,
    "model_id": "example-model",
    "payment": {"funding_source": "byok", "option_id": "example-option"},
    "provider_id": "vercel_ai_gateway",
    "settings": {
        "workspace_id": "wrkspc_example",
        "max_output_tokens": 500,
        "search": {"mode": "off"},
        "temperature": 0,
    },
    "source_kind": "raw_model",
}
DRAFT = {
    "version": 1,
    "prompt": "Explain example.com",
    "response_language": "en",
    "columns": [COLUMN_INPUT],
}
CREATE = {"version": 1, "quote_id": QUOTE, "consent": "non_guaranteed_estimate_v1"}
UNKNOWN_MONEY = {
    "amount": None,
    "basis": "unknown",
    "certainty": "unknown",
    "currency": "USD",
    "rate_card_version": None,
}
ESTIMATE = {
    "version": 1,
    "estimated_at": AT,
    "budget_available": False,
    "forecasts": [{"column_id": COLUMN, "complete": False, "money": UNKNOWN_MONEY}],
}
PREVIEW = {
    "version": 1,
    "quote_id": QUOTE,
    "expires_at": AT,
    "forecasts": [
        {
            "column_id": COLUMN,
            "complete": True,
            "money": {
                "amount": "0.000012",
                "basis": "rate_card",
                "certainty": "estimated",
                "currency": "USD",
                "rate_card_version": "example-rates",
            },
        }
    ],
}
ADMITTED = {
    "kind": "admitted",
    "quote_id": QUOTE,
    "run_id": RUN,
    "column_attempts": {COLUMN: "attempt-1"},
    "attempts": [{"id": "attempt-1", "column_id": COLUMN, "state": "admitted"}],
    "replayed": False,
    "earlier_attempt_unconfirmed": False,
}
RUN_RESULT = {
    "version": 1,
    "run_id": RUN,
    "project_id": PROJECT,
    "report_id": REPORT,
    "prompt": DRAFT["prompt"],
    "response_language": "en",
    "columns": [
        {
            "column": COLUMN_INPUT,
            "attempt_id": "attempt-1",
            "attempt_state": "observed",
            "result_issue": None,
            "state": "completed",
            "result": {
                "version": 1,
                "column": COLUMN_INPUT,
                "state": "completed",
                "actual_model_id": "example-model",
                "actual_provider_id": None,
                "provider_request_id": None,
                "failure": None,
                "answer": "Example",
                "citations": [],
                "started_at": AT,
                "finished_at": AT,
                "duration_ms": 1,
                "truncation": {"provider": False, "application": False, "citations": False},
                "usage": {
                    "completeness": "partial",
                    "input_tokens": 12,
                    "output_tokens": None,
                    "reasoning_tokens": None,
                    "cache_read_input_tokens": None,
                    "cache_write_input_tokens": None,
                    "input_cache_accounting": "unknown",
                    "cache_writes": [],
                    "search_calls": None,
                    "search_content_tokens": None,
                },
                "provider_cost": UNKNOWN_MONEY,
                "payment_receipt": None,
                "raw_evidence_id": None,
            },
        }
    ],
}
KEY = RequestOptions(idempotency_key="create-example")
OPTIONS = {"headers": {"Idempotency-Key": "options-header"}, "idempotency_key": "options-key"}


@pytest.fixture(params=["sync", "async"])
def call(request, monkeypatch):
    monkeypatch.setattr("bisibility.client._sleep", lambda _: None)

    async def no_sleep(_: float) -> None:
        pass

    monkeypatch.setattr("bisibility.async_client.asyncio.sleep", no_sleep)

    def invoke(handler, operation, *args, transport_headers=None, follow_redirects=False, **kwargs):
        def method_for(client):
            target = client
            for part in operation.split("."):
                target = getattr(target, part)
            return target

        transport_options = {
            "transport": httpx.MockTransport(handler),
            "headers": transport_headers,
            "follow_redirects": follow_redirects,
        }
        client_options = {
            "api_key": "bsb_key_test_mocked_sdks",
            "base_url": BASE,
            "headers": {"Idempotency-Key": "default-key"},
            "max_retries": 2,
        }
        if request.param == "sync":
            with httpx.Client(**transport_options) as transport_client:
                with BisibilityClient(http_client=transport_client, **client_options) as client:
                    return method_for(client)(*args, **kwargs)

        async def run():
            async with httpx.AsyncClient(**transport_options) as transport_client:
                async with AsyncBisibilityClient(
                    http_client=transport_client, **client_options
                ) as client:
                    return await method_for(client)(*args, **kwargs)

        return asyncio.run(run())

    return invoke


def no_request(request):
    pytest.fail(f"Unexpected request to {request.url.path}")


def problem(status, code, details=None):
    return httpx.Response(
        status,
        headers={"Content-Type": "application/problem+json", "Retry-After": "0"},
        json={
            "type": f"https://example.org/problems/{code}",
            "title": "Problem",
            "detail": "Review the operation.",
            "status": status,
            "code": code,
            "details": details,
        },
    )


def test_schedules_list_preserves_filters_and_cursor(call):
    def handle(request):
        assert request.method == "GET"
        assert request.url.path == PROJECT_PATH + "/schedules"
        expected = {"kind": "rank", "state": "paused", "limit": "1"}
        if "cursor" in request.url.params:
            assert request.url.params == httpx.QueryParams(**expected, cursor=CURSOR)
            return httpx.Response(200, json={"data": [], "meta": {"next_cursor": None}})
        assert request.url.params == httpx.QueryParams(expected)
        return httpx.Response(200, json={"data": [SCHEDULE], "meta": {"next_cursor": CURSOR}})

    filters = ListSchedulesOptions(kind="rank", state="paused", limit=1)
    page = call(handle, "schedules.list", PROJECT, filters)
    assert page.data[0].monthly_cost_estimate_cents == 12.5
    assert page.meta.next_cursor == CURSOR
    filters.cursor = page.meta.next_cursor
    assert call(handle, "schedules.list", PROJECT, filters).data == []


@pytest.mark.parametrize("prefix", ["sch", "ais", "lmn", "dsy"])
def test_schedule_get_accepts_every_public_schedule_id(call, prefix):
    schedule_id = f"{prefix}_abcdefghijklmnopqrstuvwx"

    def handle(request):
        assert request.method == "GET"
        assert request.url.path == f"{PROJECT_PATH}/schedules/{schedule_id}"
        return httpx.Response(200, json={**SCHEDULE, "id": schedule_id, "state": "future_state"})

    assert call(handle, "schedules.get", PROJECT, schedule_id).state == "future_state"


@pytest.mark.parametrize("method", ["get", "update"])
def test_schedule_path_rejects_other_ids(call, method):
    args = () if method == "get" else ({"state": "paused"},)
    with pytest.raises(ValidationError, match="string_pattern_mismatch"):
        call(no_request, f"schedules.{method}", PROJECT, KEYWORD, *args)


@pytest.mark.parametrize("method", ["preview", "create", "update"])
def test_schedule_writes_preserve_the_wire_contract(call, method):
    if method == "preview":
        path, verb, status, response = "/schedules/preview", "POST", 200, SCHEDULE_PREVIEW
        body = {"operation": "set_schedule", "keyword_ids": [KEYWORD], "schedule_id": None}
        args = (PROJECT, body)
    elif method == "create":
        path, verb, status, response = "/schedules", "POST", 201, SCHEDULE
        body = {
            "kind": "rank",
            "name": "Example",
            "cadence": {"frequency": "weekly", "cron_expression": None, "jitter_minutes": 0},
            "review": REVIEW,
        }
        args = (PROJECT, body)
    else:
        path, verb, status, response = f"/schedules/{RANK_SCHEDULE}", "PATCH", 200, SCHEDULE
        body = {"kind": "rank", "cadence": {"time_of_day": None}, "review": REVIEW}
        args = (PROJECT, RANK_SCHEDULE, body)

    def handle(request):
        assert request.method == verb
        assert request.url.path == PROJECT_PATH + path
        assert json.loads(request.content) == body
        if method == "preview":
            assert "Idempotency-Key" not in request.headers
        else:
            assert request.headers["Idempotency-Key"] == KEY.idempotency_key
        return httpx.Response(status, json=response)

    result = call(
        handle,
        f"schedules.{method}",
        *args,
        request_options=OPTIONS if method == "preview" else KEY,
        transport_headers={"Idempotency-Key": "transport-key"},
    )
    assert result.model_dump(exclude_unset=True) == response


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("list", ({"state": "running"},)),
        ("create", ({"kind": "rank", "name": "Missing cadence"},)),
        (
            "update",
            (
                RANK_SCHEDULE,
                {"kind": "rank", "name": "Mixed", "target": {"keyword_ids": [KEYWORD]}},
            ),
        ),
        ("preview", ({"operation": "set_schedule", "keyword_ids": [KEYWORD]},)),
        (
            "preview",
            ({"operation": "update", "schedule_id": KEYWORD, "schedule": {"state": "paused"}},),
        ),
    ],
)
def test_schedule_requests_are_validated_before_transport(call, method, args):
    with pytest.raises(ValidationError):
        call(no_request, f"schedules.{method}", PROJECT, *args)


@pytest.mark.parametrize("schedule_id", [RANK_SCHEDULE, None])
def test_set_keyword_schedule_reuses_bulk_endpoint(call, schedule_id):
    def handle(request):
        assert request.method == "POST"
        assert request.url.path == "/api/v1/keywords/bulk"
        assert request.headers["X-Bisibility-Project"] == PROJECT
        assert request.headers["Idempotency-Key"] == "bulk-key"
        assert json.loads(request.content) == {
            "operation": "set_schedule",
            "keyword_ids": [KEYWORD],
            "schedule_id": schedule_id,
            "review": REVIEW,
        }
        return httpx.Response(200, json={"operation": "set_schedule", "results": []})

    response = call(
        handle,
        "set_keyword_schedule",
        SetKeywordScheduleInput(
            schedule_id=schedule_id,
            keyword_ids=[KEYWORD],
            review=ScheduleReviewSubmission(**REVIEW),
        ),
        {"headers": {"X-Bisibility-Project": PROJECT}, "idempotency_key": "bulk-key"},
    )
    assert response.operation == "set_schedule"


def test_bulk_set_schedule_requires_selection_including_explicit_null(call):
    with pytest.raises(ValidationError, match="set_schedule requires schedule_id"):
        call(
            no_request,
            "bulk_update_keywords",
            {"operation": "set_schedule", "keyword_ids": [KEYWORD]},
        )


def test_keyword_schedule_fields_preserve_membership_and_nulls(call):
    observed = {
        "country": "United States",
        "created_at": AT,
        "device": "desktop",
        "id": KEYWORD,
        "language_code": "en",
        "language_label": "English",
        "latest_position": None,
        "location": "United States",
        "location_key": "US",
        "previous_position": None,
        "project_id": PROJECT,
        "ranking_url": None,
        "tags": [],
        "target_url": None,
        "text": "example",
        "updated_at": AT,
        "schedule": {
            "frequency": "weekly",
            "cron_expression": None,
            "jitter_minutes": 0,
            "timezone": "UTC",
            "last_checked_at": None,
            "next_check_at": AT,
            "schedule_id": RANK_SCHEDULE,
            "schedule_state": "active",
        },
    }

    def handle(request):
        if request.method == "POST":
            body = {
                "keywords": [{"keyword": "example", "schedule_id": RANK_SCHEDULE}],
                "schedule_id": None,
                "review": REVIEW,
            }
            assert json.loads(request.content) == body
            return httpx.Response(
                201,
                json={
                    "created": 1,
                    "skipped": 0,
                    "results": [{"keyword": observed, "status": "created"}],
                },
            )
        assert json.loads(request.content) == {"review": REVIEW, "schedule_id": None}
        return httpx.Response(200, json=observed)

    review = ScheduleReviewSubmission(**REVIEW)
    created = call(
        handle,
        "add_keywords",
        PROJECT,
        CreateKeywordsBatch(
            keywords=[CreateKeywordInput(keyword="example", schedule_id=RANK_SCHEDULE)],
            schedule_id=None,
            review=review,
        ),
    )
    assert created.results[0].keyword.schedule.schedule_id == RANK_SCHEDULE
    changed = call(
        handle, "update_keyword", KEYWORD, UpdateKeywordInput(schedule_id=None, review=review)
    )
    assert changed.schedule.schedule_state == "active"


@pytest.mark.parametrize(
    ("status", "code", "error"),
    [
        (428, "schedule_review_required", BisibilityScheduleReviewRequiredError),
        (409, "schedule_review_stale", BisibilityScheduleConflictError),
        (409, "data_sync_connection_required", BisibilityScheduleConflictError),
        (409, "schedule_local_conflict", BisibilityScheduleConflictError),
        (409, "unrelated_conflict", BisibilityApiError),
        (409, "schedule_review_required", BisibilityApiError),
        (428, "schedule_local_conflict", BisibilityApiError),
    ],
)
def test_schedule_error_dispatch_preserves_server_problem(call, status, code, error):
    with pytest.raises(error) as caught:
        call(
            lambda _: problem(status, code, SCHEDULE_PREVIEW),
            "schedules.update",
            PROJECT,
            RANK_SCHEDULE,
            {"state": "active"},
        )
    assert type(caught.value) is error
    assert caught.value.status == status
    assert caught.value.code == code
    assert caught.value.problem.details["preview_token"] == REVIEW["preview_token"]


@pytest.mark.parametrize(
    ("name", "method", "suffix", "payload", "response"),
    [
        ("catalog.get", "GET", "/catalog", CATALOG_QUERY, CATALOG),
        ("runs.estimate", "POST", "/runs/estimate", DRAFT, ESTIMATE),
        ("runs.preview", "POST", "/runs/preview", DRAFT, PREVIEW),
        ("runs.create", "POST", "/runs", CREATE, ADMITTED),
        ("runs.get", "GET", f"/runs/{RUN.upper()}", RUN.upper(), RUN_RESULT),
    ],
)
@pytest.mark.parametrize("transport_headers", [None, {"Idempotency-Key": "transport-key"}])
def test_playground_wire_shapes_and_header_policy(
    call, name, method, suffix, payload, response, transport_headers
):
    def handle(request):
        assert request.method == method
        assert request.url.path == PROJECT_PATH + "/model-playground" + suffix
        if name == "catalog.get":
            assert request.url.params == httpx.QueryParams(CATALOG_QUERY)
        if method == "POST":
            assert json.loads(request.content) == payload
        if name in {"runs.estimate", "runs.preview"}:
            assert "Idempotency-Key" not in request.headers
        if name == "runs.create":
            assert request.headers["Idempotency-Key"] == "create-example"
        return httpx.Response(200, json={"data": response})

    result = call(
        handle,
        f"model_playground.{name}",
        PROJECT,
        payload,
        request_options=KEY if name == "runs.create" else OPTIONS,
        transport_headers=transport_headers,
    )
    assert result.data.model_dump(exclude_unset=True) == response


@pytest.mark.parametrize(
    ("wire", "cls"),
    [
        (ADMITTED, ModelPlaygroundAdmitted),
        (
            {
                "kind": "confirmation_required",
                "earlier_attempt_unconfirmed": True,
                "nonce": QUOTE,
                "content_hash": "a" * 64,
                "attempt_ids": ["attempt-1"],
            },
            ModelPlaygroundConfirmationRequired,
        ),
        (
            {
                "kind": "not_dispatched",
                "reason": "future_refusal",
                "quote_invalidated": True,
            },
            ModelPlaygroundNotDispatched,
        ),
    ],
)
def test_playground_create_admission_variants(call, wire, cls):
    result = call(
        lambda _: httpx.Response(200, json={"data": wire}),
        "model_playground.runs.create",
        PROJECT,
        CREATE,
        KEY,
    )
    assert isinstance(result.data, cls)


@pytest.mark.parametrize(
    "client_options",
    [
        None,
        {"headers": {"Idempotency-Key": "header-only"}},
        {"idempotency_key": ""},
        {"idempotency_key": "   "},
        {"idempotency_key": 12},
        {"idempotency_key": "x" * 201},
    ],
)
def test_paid_create_rejects_missing_or_invalid_key_before_transport(call, client_options):
    with pytest.raises(BisibilityConfigurationError, match="idempotency_key"):
        call(no_request, "model_playground.runs.create", PROJECT, CREATE, client_options)


@pytest.mark.parametrize("failure", ["429", "503", "network", "redirect"])
def test_paid_create_sends_at_most_once_with_explicit_key(call, failure):
    hits = []

    def handle(request):
        hits.append(request)
        if failure == "network":
            raise httpx.ReadError("response lost", request=request)
        if failure == "redirect":
            return httpx.Response(307, headers={"Location": f"{BASE}/redirect"})
        return problem(int(failure), "retry_later", {"retryable": True})

    error = BisibilityNetworkError if failure == "network" else BisibilityApiError
    with pytest.raises(error):
        call(handle, "model_playground.runs.create", PROJECT, CREATE, KEY, follow_redirects=True)
    assert len(hits) == 1


@pytest.mark.parametrize(
    ("retryable", "status", "expected_visits"),
    [
        (False, 503, 1),
        (True, 503, 2),
        ("false", 503, 2),
        (False, 429, 2),
    ],
)
def test_problem_retryable_false_only_stops_503_retries(call, retryable, status, expected_visits):
    hits = []

    def handle(request):
        hits.append(request)
        if len(hits) == 1:
            return problem(status, "temporary", {"retryable": retryable})
        return httpx.Response(200, json={"data": CATALOG})

    if expected_visits == 1:
        with pytest.raises(BisibilityApiError) as caught:
            call(handle, "model_playground.catalog.get", PROJECT, CATALOG_QUERY)
        assert caught.value.problem.details["retryable"] is False
    else:
        assert (
            call(handle, "model_playground.catalog.get", PROJECT, CATALOG_QUERY).data.version == 1
        )
    assert len(hits) == expected_visits


def test_playground_rejects_invalid_path_uuid_before_transport(call):
    with pytest.raises(BisibilityConfigurationError, match="must be a UUID"):
        call(no_request, "model_playground.runs.get", PROJECT, "short-or/raw-id")


@pytest.mark.parametrize("method", ["catalog.get", "runs.estimate", "runs.preview"])
def test_playground_connection_id_is_validated_before_transport(call, method):
    if method == "catalog.get":
        payload = {**CATALOG_QUERY, "connection_id": PROJECT}
    else:
        payload = {**DRAFT, "columns": [{**COLUMN_INPUT, "connection_id": "platform:openai"}]}
    with pytest.raises(ValidationError, match="connection_id"):
        call(no_request, f"model_playground.{method}", PROJECT, payload)


@pytest.mark.parametrize(
    ("method", "payload", "response"),
    [
        ("catalog.get", CATALOG_QUERY, {**CATALOG, "models": [{"model_id": "incomplete"}]}),
        ("runs.estimate", DRAFT, {**ESTIMATE, "budget_available": "false"}),
        ("runs.preview", DRAFT, {**PREVIEW, "forecasts": [{"money": []}]}),
        ("runs.create", CREATE, {**ADMITTED, "column_attempts": {COLUMN: 1}}),
        ("runs.get", RUN, {**RUN_RESULT, "columns": [{"result": {"version": 1}}]}),
    ],
)
def test_playground_invalid_success_responses_raise_response_error(call, method, payload, response):
    with pytest.raises(BisibilityResponseError):
        call(
            lambda _: httpx.Response(200, json={"data": response}),
            f"model_playground.{method}",
            PROJECT,
            payload,
            KEY,
        )


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("project_id", "prj_bbcdefghijklmnopqrstuvwx"),
        ("run_id", QUOTE),
        ("report_id", PROJECT),
    ],
)
def test_playground_retained_run_rejects_bad_scope_or_report_id(call, key, value):
    with pytest.raises(BisibilityResponseError):
        call(
            lambda _: httpx.Response(200, json={"data": {**RUN_RESULT, key: value}}),
            "model_playground.runs.get",
            PROJECT,
            RUN,
        )


def test_schedule_response_rejects_an_unrelated_id(call):
    response = deepcopy(SCHEDULE)
    response["id"] = PROJECT
    with pytest.raises(BisibilityResponseError):
        call(lambda _: httpx.Response(200, json=response), "schedules.get", PROJECT, RANK_SCHEDULE)


@pytest.mark.parametrize(
    ("method", "args", "body"),
    [
        (
            "create",
            (),
            {
                "kind": "ai",
                "name": "Weekly prompts",
                "cron": "0 8 * * 1",
                "timezone": "UTC",
                "configuration": {"prompts": ["example.com"]},
                "enabled": False,
                "next_run_at": None,
            },
        ),
        ("update", (RANK_SCHEDULE,), {"kind": "rank", "target": {"keyword_ids": [KEYWORD]}}),
        ("update", (RANK_SCHEDULE,), {"state": "archived"}),
        (
            "preview",
            (),
            {
                "operation": "update",
                "schedule_id": RANK_SCHEDULE,
                "schedule": {"state": "paused"},
            },
        ),
        (
            "preview",
            (),
            {
                "operation": "create",
                "schedule": {"kind": "rank", "name": "Example", "cadence": {"frequency": "weekly"}},
            },
        ),
        (
            "preview",
            (),
            {"operation": "set_frequency", "keyword_ids": [KEYWORD], "frequency": "weekly"},
        ),
        (
            "preview",
            (),
            {"operation": "create_keywords", "keywords": {"keywords": ["example.com"]}},
        ),
    ],
)
def test_schedule_accepts_each_request_variant(call, method, args, body):
    def handle(request):
        assert json.loads(request.content) == body
        return httpx.Response(200, json=SCHEDULE_PREVIEW if method == "preview" else SCHEDULE)

    call(handle, f"schedules.{method}", PROJECT, *args, body)


def test_paid_create_forwards_explicit_confirmation(call):
    body = {
        **CREATE,
        "confirm_unknown": {"nonce": QUOTE, "content_hash": "a" * 64, "attempt_ids": ["attempt-1"]},
    }

    def handle(request):
        assert json.loads(request.content) == body
        assert request.headers["Idempotency-Key"] == "create-confirmed"
        return httpx.Response(200, json={"data": ADMITTED})

    call(
        handle,
        "model_playground.runs.create",
        PROJECT,
        body,
        RequestOptions(idempotency_key="create-confirmed"),
    )
