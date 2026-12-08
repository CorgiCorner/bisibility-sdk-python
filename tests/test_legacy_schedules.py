"""Compatibility calls supported by the 0.20.0 SDK."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from bisibility import (
    AsyncBisibilityClient,
    BisibilityClient,
    CreateKeywordInput,
    KeywordBulkInput,
    KeywordScheduleInput,
    PromptTrackerScheduleInput,
    UpdateKeywordInput,
)

PROJECT = "prj_abcdefghijklmnopqrstuvwx"
KEYWORD = "kw_abcdefghijklmnopqrstuvwx"
AI_SCHEDULE = "ais_abcdefghijklmnopqrstuvwx"
AT = "2026-11-18T12:00:00Z"
BASE_URL = "https://example.org/api/v1"
PROJECT_PATH = f"/api/v1/projects/{PROJECT}"


@pytest.mark.parametrize("asynchronous", [False, True])
def test_legacy_keyword_and_prompt_tracker_calls(asynchronous: bool) -> None:
    cadence = KeywordScheduleInput(frequency="weekly", cron_expression=None)
    keyword = {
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
        "schedule": {
            "cron_expression": None,
            "frequency": "weekly",
            "jitter_minutes": 60,
            "last_checked_at": None,
            "next_check_at": AT,
            "timezone": "UTC",
        },
        "tags": [],
        "target_url": None,
        "text": "example",
        "updated_at": AT,
    }
    configuration = {
        "prompt_ids": ["aip_abcdefghijklmnopqrstuvwx"],
        "configurations": [
            {
                "provider": "dataforseo",
                "endpoint": "example-endpoint",
                "engine": "google",
                "source": "google_aio",
                "model": None,
                "parameters": {"locale": "en-US"},
            }
        ],
    }
    schedule_input = PromptTrackerScheduleInput(
        name="Weekly prompts",
        cron="0 8 * * 1",
        timezone="UTC",
        configuration={
            **configuration,
            "credential_connection_id": "conn_abcdefghijklmnopqrstuvwx",
            "credential_version": "1",
            "budget_revision": "1",
            "consent_revision": "1",
            "deadline": AT,
            "consent": True,
        },
    )
    prompt_schedule = {
        "name": "Weekly prompts",
        "cron": "0 8 * * 1",
        "timezone": "UTC",
        "enabled": False,
        "next_run_at": None,
        "configuration": configuration,
        "id": AI_SCHEDULE,
        "created_at": AT,
        "updated_at": AT,
        "archived_at": None,
    }
    input_calls = [
        ("create_keywords", (PROJECT, CreateKeywordInput(keyword="example", schedule=cadence))),
        ("update_keyword", (KEYWORD, UpdateKeywordInput(frequency="weekly"))),
        ("update_keyword", (KEYWORD, UpdateKeywordInput(schedule=cadence))),
        (
            "bulk_update_keywords",
            (
                KeywordBulkInput(
                    operation="set_frequency", keyword_ids=[KEYWORD], frequency="weekly"
                ),
            ),
        ),
        ("list_prompt_tracker_schedules", (PROJECT,)),
        ("create_prompt_tracker_schedule", (PROJECT, schedule_input)),
        ("update_prompt_tracker_schedule", (PROJECT, AI_SCHEDULE, {"name": "Renamed"})),
        ("archive_prompt_tracker_schedule", (PROJECT, AI_SCHEDULE)),
    ]
    schedule_wire = {"frequency": "weekly", "cronExpression": None}
    schedule_path = PROJECT_PATH + "/prompt-tracker/schedules"
    keyword_path = f"/api/v1/keywords/{KEYWORD}"
    bulk_result = {
        "operation": "set_frequency",
        "results": [{"keyword_id": KEYWORD, "status": "updated"}],
    }
    exchanges = [
        (
            "POST",
            PROJECT_PATH + "/keywords",
            {"keyword": "example", "schedule": schedule_wire},
            {"created": 1, "skipped": 0, "results": [{"keyword": keyword, "status": "created"}]},
        ),
        ("PATCH", keyword_path, {"frequency": "weekly"}, keyword),
        ("PATCH", keyword_path, {"schedule": schedule_wire}, keyword),
        (
            "POST",
            "/api/v1/keywords/bulk",
            {"operation": "set_frequency", "keyword_ids": [KEYWORD], "frequency": "weekly"},
            bulk_result,
        ),
        ("GET", schedule_path, None, {"data": [prompt_schedule], "meta": {"next_cursor": None}}),
        (
            "POST",
            schedule_path,
            schedule_input.model_dump(exclude_unset=True, by_alias=True),
            {"data": prompt_schedule},
        ),
        ("PATCH", f"{schedule_path}/{AI_SCHEDULE}", {"name": "Renamed"}, {"data": prompt_schedule}),
        ("DELETE", f"{schedule_path}/{AI_SCHEDULE}", None, {"data": prompt_schedule}),
    ]
    remaining = iter(exchanges)

    def handler(request: httpx.Request) -> httpx.Response:
        verb, path, body, response = next(remaining)
        actual = json.loads(request.content) if request.content else None
        assert (request.method, request.url.path, actual) == (verb, path, body)
        return httpx.Response(200, json=response)

    options = {
        "api_key": "bsb_key_test_legacy_fixture",
        "base_url": BASE_URL,
        "transport": httpx.MockTransport(handler),
    }
    if asynchronous:

        async def run():
            async with AsyncBisibilityClient(**options) as client:
                return [await getattr(client, name)(*args) for name, args in input_calls]

        results = asyncio.run(run())
    else:
        with BisibilityClient(**options) as client:
            results = [getattr(client, name)(*args) for name, args in input_calls]

    assert [result.model_dump(exclude_unset=True) for result in results] == [
        exchange[3] for exchange in exchanges
    ]
