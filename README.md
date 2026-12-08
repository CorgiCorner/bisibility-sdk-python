# bisibility

> Part of [bisibility](https://github.com/CorgiCorner/bisibility) - open-source SEO platform
> you can self-host and automate. This repository contains the Python SDK
> for the Bisibility REST API.
>
> [Docs](https://bisibility.com/docs) ·
> [API reference](https://bisibility.com/docs/api/overview) ·
> [Roadmap](https://bisibility.com/roadmap)
>
> SDK version: **0.21.0**. Published versions are listed on [PyPI](https://pypi.org/project/bisibility/).

Python SDK for the Bisibility REST API.

## Install

```sh
pip install bisibility
```

For local development:

```sh
pip install -e .[dev]
```

## Quickstart

```python
import os

from bisibility import BisibilityClient

bisibility = BisibilityClient(api_key=os.environ["BISIBILITY_API_KEY"])

projects = bisibility.list_projects()
project_id = projects.data[0].id if projects.data else None

if project_id:
    created = bisibility.create_keywords(
        project_id,
        {
            "keywords": [
                {
                    "keyword": "rank tracker api",
                    "target_url": "https://example.com/rank-tracker",
                    "tags": ["api"],
                }
            ]
        },
    )

    keyword_id = created.results[0].keyword.id if created.results else None
    if keyword_id:
        check = bisibility.run_rank_check_and_wait(keyword_id)
        print(check.position, check.ranking_url)
```

## Configuration

```python
import os

from bisibility import BisibilityClient

bisibility = BisibilityClient(
    api_key=os.environ["BISIBILITY_API_KEY"],
    base_url="https://bisibility.com/api/v1",
    project_id=os.environ.get("BISIBILITY_PROJECT_ID"),
    timeout=30.0,
)
```

`base_url` should point at the API v1 root. Protected methods send
`Authorization: Bearer <api_key>`. Write methods accept `RequestOptions` with an
`idempotency_key`, which maps to the server `Idempotency-Key` header.

The client accepts project API keys (`bsb_key_live_...` or `bsb_key_test_...`) and
personal access tokens (`bsb_pat_live_...`). For a PAT with multiple project memberships,
set `project_id` to a project ID returned by `list_projects`; the client sends it
as `X-Bisibility-Project` on project-implicit routes. PAT methods include
`get_me`, `create_project`, personal-token self-management, project API-key
minting, and webhook CRUD.

Legacy `bsk_...` and `bsp_...` credentials are not accepted by the v3 contract.

### Async client

`AsyncBisibilityClient` exposes the same API operations as `BisibilityClient`
through `httpx.AsyncClient`. Use `async with` to close an owned HTTP client, or
call `await client.aclose()` explicitly:

```python
import os

from bisibility import AsyncBisibilityClient


async def list_all_keywords(project_id: str) -> None:
    async with AsyncBisibilityClient(
        api_key=os.environ["BISIBILITY_API_KEY"],
        project_id=os.environ.get("BISIBILITY_PROJECT_ID"),
    ) as bisibility:
        async for keyword in bisibility.iter_keywords(project_id, {"limit": 100}):
            print(keyword.text)
```

`create_async_bisibility_client()` is the factory counterpart to
`create_bisibility_client()`. Async requests preserve the same authentication,
timeouts, retries, validation, errors, and cursor filters as the synchronous
client. Retry delays and `run_rank_check_and_wait` polling are cancellable and
do not block the event loop.

### Public IDs and v3 cursors

Every resource identifier at the HTTP boundary is a strict lowercase public ID:
`<prefix>_[a-z][a-z0-9]{23}`. The SDK rejects raw database IDs, legacy IDs,
wrong prefixes, uppercase characters, and malformed suffixes before sending a
request. The same validation is applied to typed request bodies, project header,
and ID-bearing API responses. A malformed success response raises
`BisibilityResponseError`.

The SDK registry is: `agr`, `al`, `alr`, `audit`, `check`, `cmp`, `conn`, `dpt`, `dwh`,
`ferry`, `imp`, `inv`, `key`, `kw`, `mbr`, `ntf`, `pat`, `prj`, `rcr`, `sid`, `sig`,
`svkw`, `tag`, `usr`, `viw`, and `we`. Import
`PUBLIC_ID_PREFIXES` or `public_id_pattern()` when another component needs the
same contract.

List operations accept and return opaque v3 cursors. Pass `meta.next_cursor`
back unchanged; the SDK rejects legacy, unversioned, and malformed cursors
before a request is sent or a success response is returned.

Cloud transfer supports package versions 6 and 7, plus metadata-only version 5
packages. Project, cloud-import, and transfer-token identifiers follow the same
public-ID rules.

The examples below reuse `project_id` and `keyword_id` values returned by the
API, as shown in the quickstart, instead of embedding synthetic resource IDs.

The default timeout is 30 seconds per attempt. Pass `timeout=None` to the client
to opt out globally, or `RequestOptions(timeout=None)` for one request. The SDK
sends `User-Agent: bisibility-sdk-python/<version>` unless you supplied a user
agent, and always sends the matching `X-Bisibility-Client` header. Every request also declares its
origin with `X-Bisibility-Source: sdk` for usage reporting; a default header you pass to the
client with the same name wins.

### Retries

Failed requests are retried automatically up to `max_retries` times (default 2)
when the failure is an `httpx` transport error or a `429`/`503` response. Only
requests that are safe to replay are retried: idempotent
`GET`/`HEAD`/`PUT`/`DELETE` requests are always eligible, while non-idempotent
`POST`/`PATCH` requests are retried only when an `Idempotency-Key` header is present (set via
`RequestOptions(idempotency_key=...)`). When
the server sends a `Retry-After` header in seconds or HTTP-date form, the client
waits that long (capped at 60 seconds); otherwise it uses capped exponential
backoff (0.5s, 1s, 2s, ... up to 8s). Set `max_retries=0` to disable retries.
A 503 problem with `details.retryable` set to JSON `false` returns immediately.
Model Playground paid run creation sends a single attempt with the caller's key.

```python
bisibility = BisibilityClient(api_key="bsb_key_live_...", max_retries=3)
```

```python
from bisibility import RequestOptions

bisibility.create_api_key(
    {"name": "CI"},
    request_options=RequestOptions(idempotency_key="request-123"),
)
```

## Methods

- Discovery: `get_health`, `get_liveness`, `get_readiness`, `get_open_api`, `get_capabilities`,
  `get_llms_text`
- Public cost (no auth): `get_provider_rates`, `get_cost_estimate`
- Projects: `list_projects`, `get_project`, `update_project`, `delete_project`,
  `get_project_defaults`, `update_project_defaults`. A defaults patch replaces the
  schedule fields (`frequency`, `cron_expression`, `jitter_minutes`, `timezone`) as a
  whole, while `serp_depth` (`10`, `20`, `50`, or `100`) and `serp_stop_on_match` keep
  their stored value when omitted.
- API keys: `list_api_keys`, `create_api_key`, `revoke_api_key`
- Keywords: `list_keywords`, `create_keywords`, `add_keywords`, `get_keyword`,
  `update_keyword`, `set_keyword_target_url`, `delete_keyword`, `bulk_update_keywords`,
  `set_keyword_schedule`
- Schedules: `schedules.list`, `schedules.get`, `schedules.preview`, `schedules.create`,
  `schedules.update`
- Model Playground: `model_playground.catalog.get`, `model_playground.runs.estimate`,
  `model_playground.runs.preview`, `model_playground.runs.create`, `model_playground.runs.get`
- Keyword research: `research_keywords` for one seed and `get_keyword_metrics` for
  batches of up to 700 keywords. Both require API write scope because a cache miss can
  spend provider budget. Pass `estimate_only=True` for a free cache-aware dry run and
  `max_cost_cents` for a best-effort request guard. A dry run answers with a cost-only
  `KeywordResearchEstimate`; every other call answers with a `KeywordResearchResult`.
  Result source diagnostics report `ok`, `failed`, or `skipped`, including a
  machine-readable reason when applicable. Both methods expose nullable provider
  metrics, cache metadata, and paid BYO-key cost.
- Backlinks: `analyze_backlinks` and `load_more_backlink_rows`. Analyze with
  `estimate_only=True` for a free dry run that answers with a cost-only
  `BacklinksEstimate`; every other call answers with a `BacklinksSnapshot`.
  `load_more_backlink_rows` has no estimate mode and always answers with a snapshot.
- Domain overview: `analyze_domain_overview`, `load_domain_overview_history`,
  `load_domain_overview_keywords`, and `load_domain_overview_pages`. Analyze with
  `estimate_only=True` before a paid request; every operation that may spend requires an
  explicit `max_cost_cents`, including `0` for a cache-only attempt. Responses preserve
  snake_case market, snapshot, module, provider-cost, ranked-keyword, and relevant-page fields.
- Rank checks: `list_rank_checks`, `run_rank_check`, `run_rank_check_and_wait`,
  `get_rank_check_result`
- Signals: `create_signal`, `list_project_signals`
- Alert rules: `list_alert_rules`, `create_alert_rule`, `update_alert_rule`,
  `delete_alert_rule`, `list_triggered_alerts`, `mute_triggered_alert`,
  `mark_project_alerts_read`
- Rank-history export: `export_rank_history` for typed cursor-paginated JSON or raw CSV text
- Sitemap monitors: `list_sitemap_monitors`, `update_sitemap_monitor`. A project has at
  most one monitor, so a monitor's `id` is its project's id.
- Page indexing: `list_search_index_sitemaps`, `get_search_index_sitemap`,
  `inspect_search_index_urls`, `get_page_indexing_report`, `list_page_indexing_urls`,
  `get_page_indexing_settings`, `update_page_indexing_settings`
- Team: `list_team_members`, `list_team_invites`, `create_team_invite`,
  `revoke_project_team_invite`, `revoke_team_invite`
- Providers: `list_providers`, `connect_provider`, `test_provider_connection`,
  `update_provider_settings`, `set_provider_enabled`, `set_provider_priority`,
  `set_primary_provider` (deprecated; use `set_provider_priority`), `disconnect_provider`
- Saved views: `list_saved_views`, `create_saved_view`, `delete_project_saved_view`,
  `delete_saved_view`
- Saved keywords: `list_saved_keywords`, `create_saved_keywords`, `delete_saved_keyword`.
  `create_saved_keywords` accepts plain strings or `SavedKeywordInput` items and returns
  `saved_count`, `duplicate_count`, and a per-keyword `results` list
- Competitors: `list_competitors`, `add_competitor`, `remove_project_competitor`,
  `remove_competitor`
- Notification preferences: `get_notification_preferences`, `update_notification_preferences`
- Migration tokens: `list_migration_tokens`, `mint_migration_token`,
  `revoke_project_migration_token`, `revoke_migration_token`
- Cloud import: `get_cloud_import_compatibility`, `import_cloud_export`,
  `create_cloud_import_session`, `upload_cloud_import_chunk`,
  `finalize_cloud_import_session`

### Research workspace

The client provides typed project context, agent report, Brand Visibility, prompt
comparison, and site audit methods. Agent reports use strict `agr_` IDs, and
`iter_agent_reports` preserves report-kind filters while following v3 cursors.
AI analysis methods require `max_cost_cents` and distinguish estimates from saved
results.

### Cloud import

The client accepts version 6 and 7 packages. Version 7 requires a
`location_key` for every keyword; version 6 uses legacy market names without
that field. Both versions require history rows to include `normalizationVersion`,
`provider`, `requestedDepth`, `position`, `previousPosition`, and `rankingUrl`
alongside `checkedAt`. Nullable history fields remain explicit JSON nulls.
Version 5 is accepted only without ranking history. Sessions require version 6 or 7.
`get_cloud_import_compatibility` returns integer versions advertised by the server,
including versions this SDK cannot yet send.

Every package must use strict
snake_case top-level keys and include all five section arrays, even when they
are empty. Package, session, chunk, and response identifiers are validated as
typed public IDs before a request is sent.

```python
from bisibility import CloudImportPackage, CloudImportSessionCreate

package = CloudImportPackage(
    version=7,
    project_id=project_id,
    keywords=[],
    alert_rules=[],
    competitors=[],
    notification_preferences=[],
    saved_views=[],
)

session = CloudImportSessionCreate(
    version=7,
    chunk_count=1,
    source_project_id=project_id,
)
```

The nested `CloudImportKeyword`, `CloudImportCompetitor`, `CloudImportAlertRule`,
`CloudImportNotificationPreference`, and `CloudImportSavedView` models mirror
the API schema. Alert targets are a discriminated union with `type="keyword"`
or `type="tag"`; arbitrary fields and legacy aliases are rejected.

List methods return `ListResponse[T]` with `data` and `meta.next_cursor`. Resource
methods return pydantic models matching the Bisibility API response shape.

Keyword research uses a single seed and a result limit of 100, 300, or 500. Metrics
requests accept at most 700 keywords per call, matching the REST contract. Split larger
batches explicitly so each response retains its own cache counts and provider cost.

Cursor-paginated resources also expose lazy `iter_*` generators. They preserve
the supplied filters, request pages only as needed, and stop when
`meta.next_cursor` is `None`:

```python
from bisibility import ListKeywordsOptions

for keyword in bisibility.iter_keywords(
    project_id,
    ListKeywordsOptions(tag="Product", limit=100),
):
    print(keyword.text)
```

Iterators are available for keywords, rank checks, signals, API keys (including
project API keys), webhooks, alert rules, triggered alerts, team members, team
invites, providers, saved views, saved keywords, competitors, and migration
tokens.
The async client exposes the same `iter_*` names as async iterators.

### Domain overview

Domain Overview reads public search-index estimates for a domain or subdomain. A cache miss can
spend the project's connected provider account, so obtain the current price before explicitly
accepting it:

```python
from math import ceil

from bisibility import AnalyzeDomainOverviewOptions, DomainOverviewEstimate

estimate = bisibility.analyze_domain_overview(
    project_id,
    AnalyzeDomainOverviewOptions(
        target="example.com",
        location_code=2840,
        language_code="en",
        estimate_only=True,
    ),
)
if not isinstance(estimate.data, DomainOverviewEstimate):
    raise RuntimeError("Expected a Domain Overview estimate")

report = bisibility.analyze_domain_overview(
    project_id,
    AnalyzeDomainOverviewOptions(
        target="example.com",
        location_code=2840,
        language_code="en",
        max_cost_cents=ceil(estimate.data.estimated_cost_cents),
    ),
)
```

History and additional keyword/page loads use their dedicated option models and also require
`max_cost_cents`. Cached-only callers can pass `0`; the API returns a problem response instead of
silently spending when the requested data is not cached.

### Backlinks and keyword-research estimates

`analyze_backlinks` and `research_keywords` can spend the project's connected provider
account on a cache miss, so both take `estimate_only=True` for a free, cache-aware dry
run. A dry run answers with a cost-only model that carries no report fields at all, so
an estimate can never be mistaken for an empty profile or an empty result set. Check
which one you received with `isinstance`:

```python
from math import ceil

from bisibility import AnalyzeBacklinksOptions, BacklinksEstimate, BacklinksSnapshot

estimate = bisibility.analyze_backlinks(
    project_id,
    AnalyzeBacklinksOptions(target="example.com", target_scope="site", estimate_only=True),
).data
if not isinstance(estimate, BacklinksEstimate):
    raise RuntimeError("Expected a backlinks estimate")

# `cost_cents` is `0` while `cached` is true, and equals `estimated_cost_cents` otherwise.
snapshot = bisibility.analyze_backlinks(
    project_id,
    AnalyzeBacklinksOptions(
        target="example.com",
        target_scope="site",
        max_cost_cents=ceil(estimate.estimated_cost_cents),
    ),
).data
if not isinstance(snapshot, BacklinksSnapshot):
    raise RuntimeError("Expected a backlinks snapshot")
print(snapshot.summary.backlinks_total, len(snapshot.rows))
```

`BacklinksEstimate` carries `target`, `target_scope`, `include_subdomains`, `cached`,
`cached_until`, `provider`, `cost_cents`, `estimate`, and `estimated_cost_cents`, and
nothing else. `BacklinksSnapshot` carries the report and no estimate fields.
`load_more_backlink_rows` always answers with a snapshot.

To append rows, pass the opaque `snapshot_ref` from the latest successful analyze
or load-more response unchanged. Although optional in the SDK for compatibility,
the server requires a current reference. Missing or stale references raise
`BisibilityApiError` with HTTP 409 and problem type
`https://bisibility.com/problems/snapshot_expired` before any paid I/O.
Each append returns only newly fetched rows and a replacement reference:

```python
from bisibility import LoadMoreBacklinkRowsOptions

all_rows = list(snapshot.rows)
snapshot = bisibility.load_more_backlink_rows(
    project_id,
    LoadMoreBacklinkRowsOptions(
        target=snapshot.target,
        target_scope=snapshot.target_scope,
        include_subdomains=snapshot.include_subdomains,
        limit=100,
        snapshot_ref=snapshot.snapshot_ref,
    ),
).data
all_rows.extend(snapshot.rows)
# Use this updated snapshot.snapshot_ref for the next load-more request.
```

`research_keywords` works the same way, without the `data` envelope:

```python
from bisibility import KeywordResearchEstimate, KeywordResearchOptions

response = bisibility.research_keywords(
    project_id,
    KeywordResearchOptions(seed="rank tracker", estimate_only=True),
)
if isinstance(response, KeywordResearchEstimate):
    for source in response.sources:
        print(source.source, source.cost_cents, source.cached)
else:
    print(response.total_count, len(response.rows))
```

A `KeywordResearchEstimate` reports `estimate`, `cached`, `cost_cents`, `provider`,
`connections`, and one `{source, cost_cents, cached}` entry per planned source. Source
`status`, `returned`, and `reason` belong to `KeywordResearchResult`, because a dry run
fetches nothing and so has no source outcome to report.

### Webhook secret rotation

To rotate a webhook secret, set `hmac_secret` on `WebhookUpdateInput` to a
non-empty string. Sending a null, empty, or whitespace-only secret is rejected.
Omit `hmac_secret` entirely to leave the existing secret unchanged; omitted
fields are not included in the PATCH request.

All SDK-defined exceptions derive from `BisibilityError`. `BisibilityApiError`
also exposes `is_rate_limit`, `is_not_found`, and `retry_after_seconds` helpers.
Problem responses follow RFC 9457 and preserve extension members; sensitive
response headers are removed before an API error is exposed.

`list_keywords` supports `country`, `device`, `tag`, `topic`, `intent`,
`position_gt`/`position_lt`, `search` and `sort` filters via
`ListKeywordsOptions` (or a plain dict); `topic` and `intent` match the keyword
classification fields, case-insensitively.

### Signals

Ingest deploy/CMS/API events as signals and read them back per project.
`create_signal` requires `source` (`"deploy"`, `"cms"`, or `"api"`) and `type`
(shaped like `category.event`, e.g. `"deploy.completed"`); `payload` must
serialize to 8KB or less. `list_project_signals` returns signals newest first
and accepts `source`, `type` and a `from`/`to` time range (use the `from_`
field name, or the `"from"` key in a dict).

```python
from bisibility import CreateSignalInput, ListSignalsOptions

emitted = bisibility.create_signal(
    CreateSignalInput(
        source="deploy",
        type="deploy.completed",
        payload={"version": "1.2.3"},
        url="https://example.com/releases/1",
    )
)

signals = bisibility.list_project_signals(
    project_id,
    ListSignalsOptions(source="deploy", from_="2026-07-01T00:00:00Z"),
)
```

### Public cost estimates

`get_provider_rates` and `get_cost_estimate` are public discovery endpoints and
work without an API key. `get_cost_estimate` requires `keywords` and accepts
`locations`, `devices` (1-2), `frequency` (`"daily"`, `"weekly"`,
`"monthly"`), `provider`, and a flat-rate `option` or plan `plan` selector.
Both return a `DataResponse` whose `data` is typed (`list[ProviderRate]` and
`CostEstimate`).

```python
from bisibility import BisibilityClient, CostEstimateOptions

anonymous = BisibilityClient()  # no api_key needed for these calls

rates = anonymous.get_provider_rates()
estimate = anonymous.get_cost_estimate(
    CostEstimateOptions(keywords=248, frequency="daily", provider="dataforseo")
)
print(estimate.data.monthly_cost_usd)
```

### Queued rank checks

How a requested check executes belongs to the deployment, not to the call.
Where a background worker owns execution the server answers `202 Accepted` with
the queued run, and where checks run inline it answers `201 Created` with the
finished check. `run_rank_check` returns that union.

```python
started = bisibility.run_rank_check(keyword_id)
if isinstance(started, RankCheckRunQueued):
    print(f"Queued as run {started.id}")
```

Every rank check carries the `run_id` of the run that produced it, which is how
a queued run is followed to its result. `run_rank_check_and_wait` does that
polling and returns the finished check, raising `BisibilityTimeoutError` when
the deadline passes.

```python
check = bisibility.run_rank_check_and_wait(keyword_id, timeout_seconds=120)
print(check.position, check.ranking_url)
```

`async_mode` is retained for compatibility and no longer changes what the
server does.

## Typed Inputs

Plain dictionaries are supported for request bodies, and pydantic input models are
available when you want validation and editor completion.

```python
from bisibility import CreateKeywordInput, CreateKeywordsBatch

created = bisibility.create_keywords(
    project_id,
    CreateKeywordsBatch(
        keywords=[
            CreateKeywordInput(
                keyword="rank tracker",
                target_url="https://example.com/rank-tracker",
                tags=["api"],
                schedule_id=None,  # Manual. Use a rank schedule ID for recurring checks.
            )
        ]
    ),
)
```

New app-surface endpoints also have typed request models. Plain dictionaries remain supported.

```python
from bisibility import (
    AlertRuleInput,
    ApiKeyCreateInput,
    ConnectProviderInput,
    ProjectDefaultsPatch,
    ProviderCredentialsInput,
    UpdateProjectInput,
)

project = bisibility.update_project(project_id, UpdateProjectInput(name="Marketing site"))

defaults = bisibility.update_project_defaults(
    project_id,
    ProjectDefaultsPatch(frequency="daily", location_key="US/Texas/Austin"),
)

api_key = bisibility.create_api_key(ApiKeyCreateInput(name="CI"))

rule = bisibility.create_alert_rule(
    project_id,
    AlertRuleInput(
        channels=["email"],
        condition_type="threshold",
        name="Ranking drop",
        target_type="all",
        threshold_position=10,
    ),
)

provider = bisibility.connect_provider(
    project_id,
    "serpapi",
    ConnectProviderInput(
        credentials=ProviderCredentialsInput(api_key="serpapi-secret"),
        priority=0,
    ),
)

# New SERP connections start disabled unless no other SERP connection is enabled.
# `connect_provider` sends `priority` with the connect request. `0` promotes the provider
# and renumbers the fallback chain; any other value reorders it. Omit it to keep a
# reconnected provider's place and append a new one. Legacy `primary=True` maps to zero;
# `primary=False` is a no-op.
# For "plausible", `login` is the site domain configured in Plausible (its `site_id`) and
# defaults to the project domain when omitted, `api_key` is the Stats API token, and the
# optional `endpoint` points at a self-hosted instance API.
analytics = bisibility.connect_provider(
    project_id,
    "plausible",
    ConnectProviderInput(
        credentials=ProviderCredentialsInput(
            api_key="plausible-stats-api-token",
            login="example.com",
            endpoint="https://plausible.example.com/api",
        ),
    ),
)

# A successful `test_provider_connection` reports "Connected.", or
# "Connected · <detail>." for analytics providers, where the detail names the
# resolved property or site.
print(bisibility.test_provider_connection(project_id, "plausible").message)
```

## Account analytics consent

Account analytics permission is separate from browser replay. A null decision timestamp
means pending. These authenticated account operations require a personal token; the server
also enforces supported first-party authorization. An update sends only the explicit
analytics boolean and preserves a refusal (`false`) in the request.

```python
consent = bisibility.get_analytics_consent()
bisibility.update_analytics_consent({"analytics": False})
```

Both methods are also available on `AsyncBisibilityClient` using `await`.

## Errors

Non-2xx API responses raise `BisibilityApiError`. The RFC problem details body is
available on `error.problem` when the server returns one. Its machine-readable
code is available as `error.code`.

```python
from bisibility import BisibilityApiError

try:
    bisibility.get_keyword("kw_z9y8x7w6v5u4t3s2r1q0p9n8")
except BisibilityApiError as error:
    print(error.status, error.problem.detail if error.problem else error.body)
```

## License

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Saved reports and provider budgets

Saved report reads never invoke a provider. Use `fresh_until` to determine freshness;
`state` is `fresh` or `stale`, while a domain report keeps its data outcome in `data_state`.
Own-key and credit budgets are independent. Omit a field to keep it and explicitly clear
a surface to remove its budget. Credit budgets always use cents.

```python
saved = client.list_stored_research_reports(project_id)
report = client.get_stored_research_report(project_id, "keyword_research", {"seed": "example", "result_limit": 100})
budgets = client.list_provider_budgets(project_id)
client.update_provider_budgets(project_id, "dataforseo", {"own": {"app": None}, "credits": {"programmatic": {"amount_per_month": 500, "unit": "cents"}}})
```

The same methods are available with `await` on `AsyncBisibilityClient`.

## Project schedules

Both clients provide the same schedule and Model Playground resources.

| Method | Purpose |
| --- | --- |
| `schedules.list(project_id, options)` | Filter by kind or state and continue with `page.meta.next_cursor`. |
| `schedules.get(project_id, schedule_id)` | Read a schedule by its public `sch_`, `ais_`, `lmn_`, or `dsy_` ID. |
| `schedules.preview(project_id, input)` | Review a proposed change and its estimated costs. |
| `schedules.create(project_id, input)` | Create a rank or AI schedule. |
| `schedules.update(project_id, schedule_id, input)` | Update schedule properties, membership, or state. |
| `set_keyword_schedule(input)` | Use a rank schedule ID or `None` to move the keywords to Manual. |

If preview requires approval, submit its `preview_token`, `expected_revision`, and
`window_start` as `review` with the write. A
`BisibilityScheduleReviewRequiredError` has status 428 and code
`schedule_review_required`. A `BisibilityScheduleConflictError` has status 409
and code `schedule_review_stale`, `data_sync_connection_required`, or
`schedule_local_conflict`. Both inherit from `BisibilityApiError` and expose the
server problem. Preview omits the idempotency key. With a personal access token,
select the project for `set_keyword_schedule` using the client's `project_id`
or a per-request `X-Bisibility-Project` header.

Use `schedule_id` when adding or updating keywords. The legacy `schedule` and
`frequency` inputs and bulk operation `set_frequency` are deprecated. Read
membership from `keyword.schedule.schedule_id` and `keyword.schedule.schedule_state`
when the response includes a schedule.

## Model Playground

| Method | Purpose |
| --- | --- |
| `model_playground.catalog.get(project_id, query)` | Read supported models for a project-owned provider connection. |
| `model_playground.runs.estimate(project_id, draft)` | Get a free, non-binding estimate. |
| `model_playground.runs.preview(project_id, draft)` | Create a binding quote without dispatching model work. |
| `model_playground.runs.create(project_id, input, request_options)` | Submit a paid run using an explicit replay key. |
| `model_playground.runs.get(project_id, run_id)` | Read state and retained results by run UUID. |

Estimate and preview take a `ModelPlaygroundPreviewInput` and omit replay keys.
For a paid run, pass the reviewed quote ID and consent in `ModelPlaygroundCreateInput`
and a caller-chosen `RequestOptions(idempotency_key=...)` for that exact payload.
All five methods return an envelope with a typed `data` value. The
`runs.create` response can be `admitted`, `confirmation_required`, or
`not_dispatched`. When admitted, read the result with the returned `run_id`.
Money fields keep decimal strings and preserve unknown amounts as `None`.

## Prompt Tracker

Prompt Tracker methods manage project topics, immutable prompt revisions, runs,
samples, history, comparable trends, and evidence exports. The four legacy
Prompt Tracker schedule methods are deprecated. List with `schedules.list` and
`kind="ai"`, create with `schedules.create` and `kind="ai"`, and use
`schedules.update` to edit or set `state="archived"`. Editable prompt
suggestions are Prompt Research. Tracking resource IDs use `ait_`, `aip_`, `apr_`,
`ais_`, `air_`, and `asm_`.
Preview before launching paid work, pass the preview credential/budget/consent revisions, and
provide explicit consent plus an `Idempotency-Key` for launch or retry. Preview never submits a
provider task. Preserve the returned decimal USD strings, null amounts, unknown measurement
states, original observation times, and cited sources. Model API tests and consumer observations
remain distinct evidence sources.

The free AI research catalog supplies current model and locale choices. Prompt comparison
supports hard caps and explicitly consented provider actual-cost mode. Actual-cost mode requires
`non_guaranteed_estimate_v1` acknowledgement and an advisory estimate limit; execution also
requires the estimate credential reference and a stable UUID. An advisory limit is not a
guaranteed maximum charge.

Model prompt generation uses `prompt_research_suggestions_preview` followed by
`prompt_research_suggestions_generate`. Review all five context fields, selected competitors, model
and market. The complete reviewed snapshot must fit within 5000 serialized Unicode characters.
Generation requires the unexpired frozen preview, explicit paid consent and a stable UUID
`idempotency_key` request option. Forecasts are not guaranteed maximum costs. Accepted edits
retain `generation_reference`; provider dataset prompts require `provider_dataset_reference`.
Generated drafts have no measured popularity, and unknown USD costs remain null.

## Response evidence compatibility

Rank checks expose optional `observation_completeness`, and keywords expose optional
`latest_check` and `latest_successful_check`. Older responses can omit these fields.
Only complete coverage supports absence within the requested depth; a positive position
remains valid with unknown or truncated coverage. A newer failure retains the prior success.

Site backlinks normally have 12 history months. A successful partial snapshot has
`history: []` and `history_unavailable: true`; preserve its summary, rows and confirmed cost.
Page scope does not request history. Missing availability metadata uses the legacy default.
A failed summary remains an HTTP error with current-response evidence in problem `details`:
`cost_cents: null` is an unknown total, while `known_summary_cost_cents` is confirmed.

## Read rank-check runs

`list_rank_check_runs(project_id, options={"segment": "history", "limit": 50})`
and `get_rank_check_run(project_id, run_id)` read existing project runs on both
sync and async clients. They include blocked, cancelled and deferred outcomes
without requiring a completed rank-check row or launching a measurement. Lists
support `history` or `planned` segments, comma-separated `status`, `cursor` and
limits from 1 to 200. Preserve the returned cursor when continuing a list.
The typed run exposes terminal and polling state, nullable usage and native
estimates, and counts; future status and outcome values remain readable.

## Versioned retained history export

Opt in with version 2 to retain report quality, metric versions, frozen selection
and signed continuation cursors. Keep stream, basis, from/to and keyword selection
unchanged on every page. The default remains legacy v1 rows. Observations include
bounded normalized items; opaque CID strings retain all original digits. The
recorded-at attempts stream also contains actual run/item variants without checks,
including cancelled, deferred and blocked outcomes. Full-project exports retain
explicit project-only runs; selected exports report unresolved membership exclusions.
CSV contains a complete bounded report manifest and accepts no cursor. Oversized
sources fail with 413, and changed signed snapshots fail with 409.

See the [rank-history contract](https://bisibility.com/docs/api/rank-history).

### Retained Local monitor reads

`list_local_monitor_runs`, `get_local_monitor_run_result`,
`list_local_monitor_point_listings`, `list_local_monitor_point_history`, and
`export_local_monitor_run` are available on the sync and async clients.
They only issue GET requests: setup, paid collection, schedules and rematching are separate actions.
Use `lmn_…` monitor, `lmr_…` run and `lmt_…` target IDs with the project's `prj_…` ID.
Selections accept exact UTC millisecond instants (`2026-10-12T12:00:00.000Z`);
history cursors are opaque strings of 1–8000 characters. Do not reconstruct them.

```python
result = client.get_local_monitor_run_result(project_id, monitor_id, run_id,
    options={"as_of": "2026-10-12T12:00:00.000Z"})
csv = client.export_local_monitor_run(project_id, monitor_id, run_id,
    options={"version": "1", "format": "csv"})
```

History time is `occurrence_created_at`, not provider observation time.
Nullable timestamps/ranks/axes and freshness `policy_epoch` remain explicit;
unknown or stale evidence is never replaced with absence or rank zero.
CID stays an opaque string, including values beyond safe numeric ranges.
Response metadata can add new values without making old clients reject the page;
report version and resource ID namespaces remain strict.
JSON export preserves its camelCase retained-report contract; CSV is the exact
server export text. All five methods honor the existing authentication, timeout,
cancellation, error and request-options behavior.

Project defaults previews require the server capability `reviewed_project_defaults: v1`. Call `preview_project_defaults` with a draft, show its signed preview and impact, then explicitly submit the same draft with `ProjectDefaultsReview`. Preserve the returned revision as a string and reuse one command key for retries. Async clients expose the same two-step flow. Preview never changes project settings.

Notification check summaries use `check_notification_setting` (`all`, `important`, or `none`),
`check_notification_top_n` and `check_notification_position_move` (integers from 1 to 100),
and `provider_incident_in_app`. `update_notification_preferences` returns
`NotificationPreferencesUpdated` with optional typed `warnings`. The deprecated `check_in_app`
remains readable for compatibility; the server ignores writes and returns a warning.

Rank checks expose optional `comparison_allowed`, `result_completeness`, `returned_depth`, and
`evidence_projection`. Run reads expose `evidence_projections` with check IDs; legacy exports and
observation or logical-check report records expose `evidence_projection`. Nullable evidence and
recovery values preserve unknowns, and missing additive fields remain compatible with older
servers. `result_completeness` and response notification settings accept future string values.
## Page indexing

These operations use the project's connected Search Console property and return
Google's indexed state as already known to Google, not a live test. Results may be
partial or delayed. All operations are free of Credits charges.

```python
from bisibility import BisibilityClient, RequestOptions

with BisibilityClient(api_key="bsb_pat_live_example") as client:
    project_id = "prj_a00000000000000000000000"
    sitemaps = client.list_search_index_sitemaps(project_id)
    if sitemaps.sitemaps:
        detail = client.get_search_index_sitemap(project_id, sitemaps.sitemaps[0].path)
    inspected = client.inspect_search_index_urls(
        project_id,
        {"urls": ["https://example.com/", "https://example.com/pricing"]},
        request_options=RequestOptions(idempotency_key="page-indexing-example-001"),
    )
    for result in inspected.results:
        print(result.url, result.inspection, result.error)

    report = client.get_page_indexing_report(project_id)
    print(report.complete, report.remaining, report.discovery_complete)
    urls = client.list_page_indexing_urls(
        project_id, {"group": "not_indexed", "history": "true", "limit": 50}
    )
    if urls.meta.next_cursor is not None:
        next_page = client.list_page_indexing_urls(
            project_id,
            {
                "group": "not_indexed",
                "history": "true",
                "limit": 50,
                "cursor": urls.meta.next_cursor,
            },
        )
    settings = client.get_page_indexing_settings(project_id)
    saved = client.update_page_indexing_settings(
        project_id,
        {"budget_mode": "fixed", "inspection_daily_limit": 100},
        request_options=RequestOptions(idempotency_key="page-indexing-settings-001"),
    )
```

`get_search_index_sitemap` requires an absolute HTTP or HTTPS URL of 1-2048 characters; otherwise, it raises `BisibilityConfigurationError`.

Inspection requires write scope and accepts 1-10 URLs within the connected property.
The server normalizes URLs and deduplicates them before calling Google. Every URL
sent to Google counts against a shared project daily inspection allowance, even
when the call fails. The allowance is an estimate because other tools consume
quota too; manual and background inspections share it and it resets at Pacific
midnight. URLs admitted but not sent are released. Check per-URL errors even on
HTTP 200: `provider_rate_limited` includes `reset_at` and `scope` (`daily`, `minute`,
`unknown`) and stops further calls in that batch. Reuse an idempotency key to replay
the response without another inspection. The same methods are available on
`AsyncBisibilityClient` with `await`.

Report, URL list and settings reads use stored data without calling Google. Report
totals cover current sitemap URLs and keyword targets; `complete=False` means the
report is not a full-site census. `discovery_complete` and `discovered_at` describe
the candidate inventory. `oldest_result_at` and `newest_result_at` describe result
freshness; each reason also has a required, nullable `oldest_result_at` for its
oldest stored result. `estimated_days_remaining` estimates the unchecked remainder
in fixed mode and is null without a fixed daily allowance.

URL filters are `group`, `coverage_state`, `sitemap`, `source`, `search`,
`changed_since`, `cursor`, `limit` (1-100, default 50) and `history` (`"true"` or
`"false"`, default `"false"`).
Pass `meta.next_cursor` unchanged and retain the filters on the next page.
For example, `{"changed_since": "2026-10-24T12:00:00Z"}` includes URLs with a stored
tracked change at or after that time, before pagination. The filter accepts a
timezone-aware `datetime` or ISO 8601 string with an offset and sends RFC 3339 UTC;
invalid values and timestamps without an offset are rejected.
Manual-only URLs require `source="manual"` and do not affect report totals.
`coverage_state="Unspecified"` matches missing Google states in `indexed` and
`not_indexed`; filter `inspection_failed` and `not_checked` by group alone.
`checked_at` is the last Google result time; `inspection_failed_at` records the last
failed attempt. Optional `history` contains up to 100 recent `changes` with
`previous` and `next` states and a `complete` flag.

Settings updates require write scope and at least one setting. `off` disables
background inspections; explicit inspections still use the fixed allowance.
`fixed` sets a daily limit of 0-2000 URLs. `available_quota` is self-host only;
use `available_modes` to read supported modes. Settings expose estimated usage,
`last429_kind`, `last429_at` and `next_reset_at` at Pacific midnight. Shared property
usage is also estimated because other tools consume Google quota.

### Saved-view definitions and API additions

`SavedView.definition` provides typed keyword and competitor definitions for versions
1 and 2. Both keyword versions retain `filters.ai_overview_shown`, including explicit
`False`; version 2 supports `report_scope.view="ai_overviews"`. Older responses may
omit the definition or the filter, which defaults to `False`. Pass
`{"config": {"filters": {"ai_overview_shown": False}}, "name": "Example"}` to
`create_saved_view` to persist an explicit false filter. Normalized definitions are
returned by both create and list operations.

Provider methods accept `pagespeed` for connect, disconnect, test, settings, and budgets.
`get_domain_verification`, `issue_domain_verification`, and `check_domain_verification`
manage project-domain proofs; `data=None` means no proof exists.
`get_site_audit_run`, `cancel_site_audit_run`, `resume_site_audit_run`, and
`list_site_audit_pages` use project and `agr_` report IDs. Page reads accept offset
0-100000 and limit 1-100; `next_offset=None` ends pagination. Reads do not start a crawl.

`get_search_performance_totals` returns all-query web totals, freshness and an optional
previous period for inclusive Pacific dates. `delete_me` requires the account email
and server-enforced deletion authorization. `list_device_push_tokens`,
`register_device_push_token`, and `delete_device_push_token` manage `dpt_` device
registrations; responses contain only token suffixes. Every new method is available
on both clients and accepts the existing `request_options`.

`create_agent_report` accepts external report kinds; `prompt_research` and
`challenge_report` are reserved producer kinds.
