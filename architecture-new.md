# Architecture — Project Harness

> **Purpose.** This document is the only specification a coding agent needs to scaffold a project that follows this architecture end to end. It is project- and language-agnostic in scope (it assumes Python + FastAPI + SQLAlchemy + a queue, because those are the only reasonable defaults for the patterns described; anything else can be substituted as long as the equivalent boundary layers exist).
>
> **How to read.** The doc is normative. Every rule is binding. Every checklist item is an audit gate. Grep checks are run as part of CI.
>
> **How to extend.** Every rule lives in exactly one section. Adding a verb to a closed set, a folder name to the allowed list, or a forbidden pattern elsewhere is a rule change — it must be reflected in this doc and in the audit greps.

## Table of contents

1. [Top-level layout](#1-top-level-layout)
2. [Feature layout (universal)](#2-feature-layout-universal)
3. [Folders and files per feature](#3-folders-and-files-per-feature)
4. [Recursive split](#4-recursive-split)
5. [Naming — closed verb sets](#5-naming--closed-verb-sets)
6. [Domain classes — anemic, everywhere](#6-domain-classes--anemic-everywhere)
7. [Layer contract — domains / usecases / adapters](#7-layer-contract--domains--usecases--adapters)
8. [`domains/<aggregate>.py` — operations](#8-domainsaggregatepy--operations)
9. [`usecases/<aggregate>.py` — orchestrators](#9-usecasesaggregatepy--orchestrators)
10. [`adapters/http.py` and `adapters/job.py`](#10-adaptershttppy-and-adaptersjobpy)
11. [Cross-feature rules](#11-cross-feature-rules)
12. [Domain column names](#12-domain-column-names)
13. [Table names](#13-table-names)
14. [Class names](#14-class-names)
15. [Optional subsystems](#15-optional-subsystems)
16. [`app/` — framework and infrastructure](#16-app--framework-and-infrastructure)
17. [`app/api/` — HTTP entry](#17-appapi--http-entry)
18. [`app/clients/` — external services](#18-appclients--external-services)
19. [`app/db/` — persistence plumbing](#19-appdb--persistence-plumbing)
20. [`app/queue/` — async workers (optional)](#20-appqueue--async-workers-optional)
21. [`app/observability/` — logging, metrics, signing](#21-appobservability--logging-metrics-signing)
22. [`app/security/` — encryption and secrets](#22-appsecurity--encryption-and-secrets)
23. [`app/errors.py`, `app/request_context.py`, `app/settings.py`, `app/infrastructure.py`](#23-apperrorspy-apprequest_contextpy-appsettingspy-appinfrastructurepy)
24. [Tests layout](#24-tests-layout)
25. [Migrations layout](#25-migrations-layout)
26. [Adding a new feature — worked walkthrough](#26-adding-a-new-feature--worked-walkthrough)
27. [Where does this code go? — decision tree](#27-where-does-this-code-go--decision-tree)
28. [Audit — what the validator produces](#28-audit--what-the-validator-produces)
29. [Appendix — quick checklist for the agent](#appendix--quick-checklist-for-the-agent)

---

## 1. Top-level layout

Every project that follows this doc has exactly one canonical layout:

```text
project_root/
├── docs/
│   └── architecture.md             ← this document
├── src/
│   ├── app/                         ← framework, infrastructure, external clients
│   │   ├── __init__.py
│   │   ├── api/                     ← FastAPI app, router wiring, error→HTTP mapping
│   │   ├── clients/                 ← outbound clients (grouped by capability, not by feature)
│   │   ├── db/                      ← SQLAlchemy Base, mixins, session manager, error translator
│   │   ├── queue/                   ← async work dispatcher, poller, reaper  *(optional)*
│   │   ├── observability/           ← logging, log context, latency monitor, signing context
│   │   ├── security/                ← encryption, key provider
│   │   ├── errors.py                ← canonical domain error classes
│   │   ├── request_context.py       ← RequestContext (HTTP + job unified)
│   │   ├── settings.py              ← Pydantic settings (env, secrets)
│   │   ├── infrastructure.py        ← infra bootstrap (DB engine, redis, http clients)
│   │   └── swagger.py               ← OpenAPI customization
│   └── features/                    ← business logic, one folder per bounded context
│       ├── feature_a/
│       ├── feature_b/
│       └── ...
├── tests/
│   ├── app/                         ← tests for src/app/*
│   ├── features/                    ← mirror of src/features/*
│   │   └── _architecture/           ← executable grep checks from this doc
│   ├── conftest.py
│   └── conftest.py
├── alembic/                         ← SQL migrations (one folder, version files in versions/)
├── alembic.ini
├── pyproject.toml
└── docker-compose.yml
```

**Mandatory**

- `src/app/` and `src/features/` are the two top-level packages. No third.
- `tests/app/`, `tests/features/` mirror the two source trees.
- Every file under `src/features/<feature>/` is part of exactly one feature.

**Forbidden**

- A third top-level source package (`src/services/`, `src/lib/`, `src/common/`, `src/shared/`).
- Mixing feature code into `src/app/`.
- Mixing framework code into `src/features/`.

**Checklist**

- [ ] `ls src/` shows exactly `app/` and `features/`.
- [ ] `ls src/features/` shows only bounded-context folders.
- [ ] No `from src.app.features` or `from features` outside the standard package layout.

---

## 2. Feature layout (universal)

Every feature folder has the same shape:

```text
features/<feature>/
├── __init__.py                       ← must be empty
├── adapters/                         ← framework boundary (HTTP + queue jobs)
│   ├── __init__.py                   ← must be empty
│   ├── http.py                       ← http_<verb> handlers
│   ├── job.py                        ← job_<verb> handlers + register(dispatch)  *(optional)*
│   └── model.py                      ← request/response DTOs, shared adapter types
├── domains/                          ← SQL operations + aggregate-root rows
│   ├── __init__.py                   ← must be empty
│   ├── <aggregate>.py                ← one file per aggregate root, operations only
│   └── model.py                      ← SQLAlchemy rows, Pydantic mirrors, value objects
└── usecases/                         ← orchestrators (compose operations + clients)
    ├── __init__.py                   ← must be empty
    ├── <aggregate>.py                ← one file per aggregate root, orchestration only
    └── model.py                      ← cross-aggregate typed values, internal DTOs
```

Three layers, never four, never two. A feature that has no HTTP route still has `adapters/__init__.py` (empty). A feature that has no async workers still has `adapters/job.py` (may be a stub `register(dispatch) -> None`).

All imports are explicit. Every `__init__.py` is empty — no re-exports of public surfaces, no `__all__` lists, no module-level aliases. Consumers always import the exact submodule they need, e.g. `from features.<feature>.domains.<aggregate> import <operation>` or `from features.<feature>.adapters.http import <router>`. The trade-off:

- `from features.<feature>.domains import x` does **not** resolve — there is no flat namespace.
- The submodule path is stable across refactors (per the §4 split rules) so import statements survive a recursive split without churn.

**Mandatory**

- `adapters/`, `domains/`, `usecases/` exist in every feature.
- Each layer has a `model.py` for shared types and a `<aggregate>.py` (or split folder) per aggregate root.
- Every `__init__.py` is empty (zero bytes). The framework discovers routers via `app/api/router.py` reading `from features.<feature>.adapters.http import ...` directly.

**Forbidden**

- A fourth layer (`services/`, `controllers/`, `use_cases/`, `repositories/`, `aggregates/`, `handlers/`, `infra/`).
- `functions/`, `workflows/`, `domain/` as feature subfolder names — they are synonyms for `domains/` and `usecases/` respectively and are not used here.
- Co-locating operations and orchestrators in the same file.
- Any re-export, `__all__` list, or module-level alias inside an `__init__.py`.
- Any `import` statement located inside a function body (all imports — stdlib, third-party, and from project modules — must live at the top of the file). Inline `import` statements, including `from x import y` re-typing / fallback imports, are forbidden everywhere under `src/features/` (and under `src/app/`). Move the import to the top of the module.

**Checklist**

- [ ] `ls src/features/<feature>/` shows exactly `adapters/`, `domains/`, `usecases/`.
- [ ] Each layer has a `model.py`.
- [ ] Each aggregate root has a `<aggregate>.py` in its layer (or a split folder, see §4).
- [ ] Every `__init__.py` under `src/features/<feature>/**` is empty (`wc -c` returns 0).
- [ ] Every `import` statement in any `.py` under `src/features/` is at module level (no inline / function-local imports).

---

## 3. Folders and files per feature

### 3.1 `adapters/`

Owns the framework boundary.

**Files**

- `http.py` — one `http_<verb>(http_request, ...)` per HTTP route. ≤15 lines of glue.
- `job.py` — one `job_<verb>(session, job)` per queue task kind. May be empty (`pass`) if the feature has no async work.
- `model.py` — request bodies, response DTOs, wire shapes. Pydantic only.
- `__init__.py` — must be empty (§2). Framework reads routers and the `register(dispatch)` symbol from `adapters.http` / `adapters.job` directly.

**Imports allowed**: `fastapi.*`, `app.queue.*`, `app.api.*`, `app.errors.*`, `app.request_context`, `app.settings`, `app.infrastructure`, `app.observability.*`, `app.security.*`, `features.<own>.usecases.*`, `features.<own>.domains.model`, `features.<other>.domains.model` (types only).

**Imports forbidden**: `features.<other>.usecases.*`, `features.<other>.adapters.*`, `sqlalchemy.*` (unless for session typing only), direct HTTP client libraries.

**Checklist**

- [ ] No `import fastapi` outside `adapters/http.py`.
- [ ] No `from app.queue.model import (WorkItem|HandlerResult|WorkOutcome)` outside `adapters/job.py`.
- [ ] `adapters/__init__.py` is empty.

### 3.2 `domains/`

Owns SQL operations and aggregate-root rows.

**Files**

- `<aggregate>.py` — operations (`create`, `find_by_id`, `update`, `delete`, ...). One file per aggregate root.
- `model.py` — SQLAlchemy ORM rows, Pydantic domain mirrors, value objects, event classes. Anemic (§6).
- `__init__.py` — must be empty (§2). Callers import the per-aggregate submodule directly, e.g. `from features.<feature>.domains.<aggregate> import <operation>`.

**Imports allowed**: `sqlalchemy.*`, `app.db.*`, `app.errors`, `app.security` (encryption helpers), `features.<own>.domains.model`, `features.<other>.domains.<aggregate>` (operations only).

**Imports forbidden**: `fastapi.*`, `app.queue.*`, `app.clients.*`, `app.api.*`, `app.settings`, `app.infrastructure`, `app.observability.*`, `features.<other>.usecases.*`, `features.<other>.adapters.*`, `import logging`.

**Checklist**

- [ ] No `from app.{queue,clients,settings,db.something_other_than_Base_and_mixins_and_errors_translate,api}` in `domains/*.py`.
- [ ] No `import logging` in `domains/*.py`.
- [ ] No `session.commit()` / `session.rollback()` in `domains/*.py`.
- [ ] `domains/__init__.py` is empty.

### 3.3 `usecases/`

Owns orchestration. Composes operations from the same feature and from other features, calls external clients directly, enqueues work, never raises a domain error.

**Files**

- `<aggregate>.py` — orchestrators (`process`, `dispatch`, `handle`, `reconcile`, ...). One file per aggregate root that orchestrates ≥2 things.
- `model.py` — internal DTOs that flow between orchestrators, cross-aggregate typed values.
- `__init__.py` — must be empty (§2). HTTP adapters import the per-aggregate submodule directly.

**Imports allowed**: `sqlalchemy.orm.Session` (for type), `app.queue.*` (only `enqueue_work`), `app.clients.*`, `app.errors.*` (only to catch and translate to `None`/`False`), `app.settings`, `app.observability.*`, `app.db.session_manager.open_db_session` (sub-transaction carve-out — see below), `features.<own>.domains.*`, `features.<other>.domains.<aggregate>` (operations only).

**Imports forbidden**: `fastapi.*`, `app.queue.model.{WorkItem,HandlerResult,WorkOutcome}`, `app.api.*`, `features.<other>.usecases.*`, `features.<other>.adapters.*`, `import logging` (sparse INFO/WARNING allowed in orchestrators).

**Sub-transaction carve-out.** A usecase that orchestrates two logically independent persistence outcomes (e.g. "auto-upload header media to Meta and record its handle" + "submit the template to Meta") may import `app.db.session_manager.open_db_session` and open a **short-lived sub-session** that commits on its own, so the first outcome survives even if the second one raises. The outer session the adapter opened is not affected. Rules:

- The sub-session is opened **only inside the orchestrator's own body** — never in `domains/`, never at module import time, never inside a loop over a public collection.
- The sub-session is used **only for the independent sub-step** (e.g. the meta-upload step). The rest of the orchestrator continues on the outer session.
- The sub-session does not call back into another orchestrator. It calls domain operations and external clients only.
- The handler does not gain a new session — the adapter still opens exactly one session and calls exactly one usecase. The sub-session is internal to that one usecase.

When this carve-out is used, the orchestrator carries a one-line comment naming the independent sub-step (e.g. `# sub-transaction: auto-uploaded header handle must persist across template-create failure`).

**Checklist**

- [ ] No `from fastapi` in `usecases/*.py`.
- [ ] No `raise NotFoundError|ConflictError|ValidationError(` in `usecases/*.py`.
- [ ] No `from features.<other>.usecases import` in any `usecases/*.py`.
- [ ] `usecases/__init__.py` is empty.

### 3.4 Multi-aggregate feature (one feature, many roots)

A feature owns N aggregate roots (N ≥ 1). Each root is a peer (per §12.1), and each root gets its own pair of files. The feature's `domains/model.py` declares every row class the feature owns — every root plus every contained child of every root. Child rows never get their own file pair (per §12.1); they ride on their parent root's pair.

Final shape with two peer roots `a` and `b`:

```text
features/<feature>/
├── adapters/
│   ├── __init__.py                   ← must be empty
│   ├── http.py                      ← features may have http handlers that span both roots
│   ├── job.py
│   └── model.py
├── domains/
│   ├── __init__.py                   ← must be empty
│   ├── model.py                     ← every row class: root_a, root_b, plus any 1:1 / 1:N children of either
│   ├── a.py                         ← operations on root a (and on a's children)
│   └── b.py                         ← operations on root b (and on b's children)
└── usecases/
    ├── __init__.py                   ← must be empty
    ├── model.py
    ├── a.py                         ← orchestrators that touch root a (may compose b — see §3.5)
    └── b.py                         ← orchestrators that touch root b (may compose a — see §3.5)
```

**Mechanical rules**

- The same feature folder hosts both roots; there is no per-aggregate subfolder.
- One `domains/model.py` per feature, never one per root.
- One `usecases/model.py` per feature, never one per root.
- Every `__init__.py` is empty. Callers resolve a root's surface by importing its submodule directly: `from features.<feature>.domains.a import <op>` and `from features.<feature>.usecases.b import <orchestrator>`. The submodule path is stable across refactors so consumers do not need to track which `<root>.py` operations moved to during a §4 split.
- A `domains/<root>.py` may contain operations on contained children of that root (per §12.1). It does not contain operations on a peer root's row class.
- A `domains/<root>.py` may not import `usecases.*` (per §3.2 imports-forbidden list); cross-root composition happens via `usecases/`, not via `domains/` reaching into a peer's operations directly.
- Adapters may import orchestrators from any root in the same feature; they do not have per-root HTTP splits — there is one `adapters/http.py`, one `adapters/job.py`.
- Recursive split (§4) applies independently to each root's operations file and to each root's orchestrator file.

**Checklist (in addition to §3.1 / §3.2 / §3.3)**

- [ ] For every row class in `domains/model.py`, exactly one `domains/<root>.py` contains its operations (`<root>` = the row's aggregate root per §12.1).
- [ ] No `domains/<root_a>.py` imports `domains/<root_b>.py` — composition across roots happens in `usecases/`, never in `domains/`.
- [ ] `adapters/http.py` and `adapters/job.py` exist once per feature, regardless of how many roots the feature owns.

### 3.5 Cross-root composition inside one feature

Two peer roots in the same feature may compose each other freely **from inside `usecases/` only**. The orchestrator of root A may call operations of root B and may call orchestrators of root B if root B's orchestrator has `(session, ctx, ...)` and the composition needs framework context.

> **The composed call must itself obey §8.** When the orchestrator of root A calls an operation of root B, root B's operation must be a single SQL/Redis primitive — not a function that internally fans out into other public functions, no matter where those live. If root B's primitive needs other primitives to complete its work, the orchestrator of root A calls each one explicitly. Composition chains live in `usecases/`; primitive leaves live in `domains/`.

The §9 rule "Usecases do NOT compose within the same feature" applies only to **same-root** sub-steps. It is expressly permitted to compose across distinct roots in the same feature. The reasons:

- The two roots share a `tenant_id`, share a transaction, and share `RequestContext`. Cross-root composition is intra-process and intra-transaction.
- Both roots already exist in the same `domains/model.py`. The composition adds no new boundary.
- Composition through cross-feature primitives would require the doc to invent a split between two roots in the same feature, which §3.4 forbids.

Concretely:

```python
# features/<feature>/usecases/a.py  (root a orchestrator composing root b operations)

from features.<feature>.domains import a as a_op
from features.<feature>.domains import b as b_op        # peer root, same feature

def process_a(session, ctx, *, a_id: str, b_id: str) -> AggregateA:
    b_op.assert_active(session, b_id=b_id)              # cross-root primitive call
    a = a_op.find_by_id(session, a_id=a_id)
    a_op.apply_a_state(session, a_id=a_id, ...)
    return a
```

**Restrictions**

- Composition must stay in `usecases/`; it must not happen inside `domains/`.
- The composed root's orchestrator may itself be called, but only when the orchestrator's signature fits (it takes `(session, ctx, ...)`). Direct operations calls are preferred over orchestrator-to-orchestrator calls; orchestrator chains imply multi-step composition that the agent must verify is correct (§9 same-feature carve-out).
- Cross-root composition never reaches `app.clients.*` from a primitive — clients stay at the orchestrator boundary (§3.2 import-forbidden list still holds).
- The §11 cross-feature grep does **not** forbid `from features.<own>.domains.<root_b> import b_op` inside `usecases/root_a.py`. The grep only forbids `from features.<other>.usecases`.

**Checklist**

- [ ] No `from features.<own>.domains import ...` inside `domains/<root>.py` that pulls a peer's operations; composition across roots happens only in `usecases/`.
- [ ] No `usecases/<root>.py` orchestrator reaches `app.clients.*` from another `usecases/<root>.py` — client calls are leaf operations of an orchestrator, never chained through another orchestrator.
- [ ] A refactor that drops one root from the feature removes the file pair but does not leave dangling imports in the surviving root's orchestrator.

---

## 4. Recursive split

A `<name>.py` file and a `<name>/` folder at the same path are interchangeable once the file crosses 800 lines. The folder's leaf files split by action role:

```text
domains/template/
├── __init__.py                       ← must be empty
├── find.py                           ← find_*, list_*, count_*, exists_*
├── record.py                         ← create, bulk_create, remove, delete
├── apply.py                          ← apply_*, update_*, transition_*, mark_*
├── validate.py                       ← all validate_*
└── build.py                          ← build_*, render_*, normalize_*
```

Same shape in `usecases/`:

```text
usecases/template/
├── __init__.py                       ← must be empty
├── process.py                        ← process_*, dispatch_*, handle_*
├── reconcile.py                      ← reconcile_*, sync_*, refresh_*
└── route.py                          ← route_*, fan_out_*
```

Same shape in `adapters/`:

```text
adapters/http/
├── __init__.py                       ← must be empty
├── template.py                       ← http_template_* handlers
└── developer_config.py               ← http_developer_config_* handlers
```

The 800-line threshold is a tripwire, not a target. Files comfortably under it stay flat. Files close to it are warnings, not obligations.

Because every `__init__.py` is empty (§2), the split does not require any re-export edit. Existing import statements that go through the parent submodule (e.g. `from features.<feature>.domains.template import find_by_id`) keep resolving through the folder's `template/` package because Python exposes the submodule path unchanged — the leaves are still importable as `template.find`, `template.record`, etc.

### 4.1 Naming inside a split folder

- Verb-led by default, matching the leading verb of the functions inside.
- `apply.py` for state transitions spanning multiple verbs (`apply_meta_status`, `update_meta_id_and_status` — no single verb dominates).
- No rigid trailing noun. The action name is free-form.
- No name duplication inside the folder: each verb role gets one file.

### 4.2 The split is recursive

A leaf file inside a folder that itself crosses 800 lines becomes its own folder at the same path. Depth has no upper limit. Each split folder's `__init__.py` is empty — see §2.

**Checklist**

- [ ] No `.py` file under `domains/`, `usecases/`, or `adapters/{http,job}.py` exceeds 800 lines.
- [ ] Every file inside a split folder is verb-led or `apply.py`.
- [ ] Every `__init__.py` (including those inside split folders) is empty.

---

## 5. Naming — closed verb sets

Two categories of public functions, two separate naming rules:

- **Operations** — anything that mutates state, queries a persistence layer, or sends a message. Verb-led, one verb per name. Lives in `domains/`.
- **Orchestrators** — composes operations across the same feature and across features, holds framework context. Verb-led from a different closed set. Lives in `usecases/`.
- **Helpers** — pure computations or property-style getters, no session, no client, no context. Noun-phrase. May live in any layer.

A function is an operation when its signature is `session + primitive values` AND it does one of: read, write, mutate, send, receive.

A function is an orchestrator when its signature includes `RequestContext` (or any in-process framework context). Orchestrators compose operations and never raise a domain error.

### 5.1 Closed operations verb set

| Category | Verbs |
|---|---|
| Reads | `find`, `get`, `list`, `count`, `search`, `fetch`, `bulk_find`, `scan`, `exists`, `rank`, `suggest` |
| Writes | `create`, `bulk_create`, `record`, `insert`, `update`, `bulk_update`, `patch`, `delete`, `bulk_delete`, `soft_delete`, `remove`, `save`, `bulk_save`, `upsert`, `append`, `prepend`, `replace`, `assign`, `supersede`, `void`, `reverse` |
| State changes | `apply`, `transition`, `mark`, `unmark`, `set`, `unset`, `toggle`, `enable`, `disable`, `activate`, `deactivate`, `suspend`, `resume`, `archive`, `unarchive`, `approve`, `reject`, `publish`, `unpublish`, `grant`, `revoke`, `lock`, `unlock`, `open`, `close`, `start`, `stop`, `pause`, `renew` |
| Computations | `build`, `compute`, `calculate`, `derive`, `resolve`, `lookup`, `normalize`, `serialize`, `deserialize`, `format`, `parse`, `validate`, `check`, `verify`, `assert`, `ensure`, `generate` |
| Transformations | `encrypt`, `decrypt`, `hash`, `sign`, `verify_signature`, `encode`, `decode`, `compress`, `decompress`, `convert`, `map`, `translate`, `render`, `merge`, `split`, `join`, `flatten`, `unflatten`, `clone`, `copy` |
| Cache / IO | `cache`, `invalidate`, `read`, `write`, `load`, `store`, `upload`, `download`, `stream`, `pipe`, `batch`, `flush` |
| Orchestration (when signature is `session + primitive values` only) | `process`, `dispatch`, `send`, `receive`, `enqueue`, `dequeue`, `schedule`, `cancel`, `retry`, `sync`, `refresh`, `replicate`, `reindex`, `migrate`, `route`, `handle`, `execute`, `run`, `trigger`, `emit`, `subscribe`, `observe` |
| Resource allocation | `allocate`, `issue`, `mint`, `next` |
| DB analytics | `aggregate`, `pivot`, `project` |
| Crypto / auth | `establish`, `rotate` |

### 5.2 Closed orchestrator verb set

| Category | Verbs |
|---|---|
| Lifecycle orchestration | `process`, `dispatch`, `handle`, `route`, `verify`, `sync`, `refresh`, `replicate`, `reindex`, `migrate`, `reconcile`, `bootstrap`, `teardown`, `cleanup`, `coordinate`, `replay`, `deduplicate`, `quarantine`, `finalize`, `rollback`, `reconstruct`, `detect`, `compensate`, `settle` |
| Read-shaping | `list`, `get`, `find`, `count`, `search`, `fetch` |
| Messaging & events | `send`, `receive`, `enqueue`, `dequeue`, `schedule`, `cancel`, `retry`, `emit`, `subscribe`, `observe`, `deliver`, `handoff`, `escalate`, `forward` |
| Authorization | `grant`, `revoke`, `approve`, `reject`, `authorize`, `rotate`, `challenge` |
| Cross-system | `federate`, `import`, `export`, `pull`, `push` |
| State coordination | `backfill`, `repair`, `audit`, `aggregate`, `throttle`, `coalesce` |
| Triggering | `trigger`, `execute`, `run`, `probe` |
| Parallelism | `spawn`, `join`, `fan_out`, `fan_in` |
| Lifecycle state changes | `start`, `stop`, `pause`, `resume` |

### 5.3 DB operation prefixes — closed prefix set for SQL operations

A subset of the closed operations verb set has a fixed prefix + DB-action contract. Whenever an operation in `domains/<aggregate>.py` touches the persistence layer, the leading prefix determines the SQL shape, the failure mode, and the return value. Prefixes outside this table are forbidden for DB-touching operations — use a non-DB verb (`build`, `validate`, `normalize`, `encrypt`, etc.) or move the function to `usecases/`.

| Prefix | DB action | Returns |
|---|---|---|
| `get_*` | SELECT (single) | the row, or raises `NotFoundError` |
| `find_*` | SELECT (single, optional) | the row or `None` |
| `list_*` | SELECT (collection) | list, possibly empty |
| `count_*` | SELECT COUNT | integer |
| `create_*` | INSERT (new aggregate) | the created row(s) |
| `record_*` | INSERT (append-only event on existing aggregate) | the event row |
| `update_*` | UPDATE | the updated row, or raises `NotFoundError` |
| `apply_*` | UPDATE (idempotent state transition on existing row) | the row or `None` |
| `delete_*` | DELETE | raises `NotFoundError` if nothing matched |
| `reset_*` | UPDATE (back-to-initial-state for retry) | the row |

**Failure modes**

- `get_*` and `update_*` are the "must exist" shapes. They raise `NotFoundError` when no row matched. Use them when absence is a domain invariant violation.
- `find_*` and `apply_*` are the "idempotent" shapes. They return `None` when there is nothing to do. Use them when absence is a normal outcome (already-applied transition, missing optional reference).
- `record_*` is reserved for append-only event rows on an existing aggregate (status events, audit events, outbox events). It is the only INSERT prefix that does not create a new aggregate root.
- `reset_*` rewinds an existing row to its initial state for retry. The initial state is the value the row has on first `create_*`. `reset_*` never creates a new row and never deletes one.
- `create_*` returns the created row(s); when the operation creates a root plus contained children atomically, return the root and let the orchestrator re-read children through their own operations if needed.

Bulk forms inherit the contract of their singular prefix: `bulk_create_*`, `bulk_update_*`, `bulk_delete_*`, `bulk_find_*` operate on a list of inputs and follow the same failure mode as the singular form.

**Forbidden**

- A DB-touching operation whose leading prefix is not in this table (e.g. `load_foo`, `save_foo`, `upsert_foo`, `fetch_foo`, `search_foo`, `soft_delete_foo`). Use a non-DB verb or pick the closest prefix from the table.
- A `find_*` that raises `NotFoundError`, or a `get_*` that returns `None` — the prefix encodes the failure mode.
- A `record_*` that creates a new aggregate root — that is `create_*`.
- A `reset_*` that deletes a row — that is `delete_*`.

**Checklist**

- [ ] Every DB-touching operation in `domains/*.py` uses one of the table prefixes.
- [ ] No `find_*` raises `NotFoundError`; no `get_*` returns `None`.
- [ ] No `record_*` inserts a new aggregate root; no `reset_*` deletes a row.

**Audit greps**

```bash
# Leading prefix of every domain operation must be in the closed DB-prefix set.
# This is stricter than §5.1 — §5.1 allows the full verb set; §5.3 restricts
# DB-touching operations to the table above. Non-DB verbs (build_*, validate_*,
# normalize_*, encrypt_*, decrypt_*, compute_*, derive_*, hash_*, sign_*,
# verify_signature_*, etc.) are exempt because they do not touch the DB.
grep -rEn '^def [a-z_]+\(' src/features/*/domains/*.py \
  | awk '{print $2}' | grep -oE '^[a-z_]+' | sort -u \
  | grep -vE '^(get|find|list|count|create|record|update|apply|delete|reset|bulk_create|bulk_update|bulk_delete|bulk_find)_$'
# Any prefix listed in the output is a drift.
```

### 5.4 Layer disambiguation rule

When a verb appears in both sets (`list`, `find`, `aggregate`, `emit`, `observe`, `subscribe`, `grant`, `revoke`, `start`, `stop`, `pause`, `resume`), the signature decides the layer:

```python
# ✅ operations layer — session only, primitive values in/out
def find_by_id(session, *, aggregate_id: str) -> Aggregate: ...

# ✅ orchestrator layer — same verb, signature now takes ctx
def list_aggregates(session, ctx, *, limit, offset) -> tuple[list[Aggregate], int]: ...

# ❌ orchestrator that does real reads (no ctx): rename — it isn't orchestrating
def find_aggregate_by_id(session, *, aggregate_id: str) -> Aggregate: ...  # belongs in domains/
```

### 5.5 Constraints (both layers)

- One verb per name. `apply_status_changes` is fine; `apply_and_record_status` is forbidden — split into two operations.
- Trailing words describe state, never extras. `find_by_id`, `find_for_business_phone`, `list_for_business_phone` are fine; `find_and_return`, `validate_or_raise` are forbidden.
- Orchestrators never raise. Orchestrators return `None` on domain failure, or raise only `Exception` subclasses that `adapters/job.py` translates via `exception_to_handler_result`.

### 5.6 Helpers — noun-phrase

A helper is a public function that takes only primitive values in and returns primitive values out (or a row, when promoted to the operations layer instead). Helpers do not lead with a verb:

```python
# ✅ helpers
def cache_key_for(resource: str, id: str) -> str: ...
def invoice_total_for(items: list[LineItem]) -> Decimal: ...
def default_currency(workspace_id: str) -> str: ...
def retry_delay(attempt_number: int) -> timedelta: ...
def media_url_for(asset_id: str) -> str: ...

# ❌ helpers should not lead with a verb
def make_session_key() -> str: ...    # promote to operations or rename
def build_user_dto(user) -> dict: ... # promote to operations as build()
```

### 5.7 Audit greps

```bash
# Leading verb in operations must be in the closed set
grep -rEn '^def [a-z_]+\(' src/features/*/domains/*.py \
  | awk '{print $2}' | grep -oE '^[a-z_]+' | sort -u

# Leading verb in orchestrators must be in the orchestrator closed set
grep -rEn '^def [a-z_]+\((session|session, ctx|ctx)' src/features/*/usecases/*.py \
  | grep -v '/http.py' | grep -v '/job.py' \
  | awk '{print $2}' | grep -oE '^[a-z_]+' | sort -u

# Orchestrators never raise
grep -rEn 'raise\s+(NotFoundError|ConflictError|ValidationError|ExternalServiceError)\(' \
  src/features/*/usecases/ --include='*.py' \
  | grep -v '/http.py' | grep -v '/job.py'    # must be empty

# No domain-to-domain calls (same feature, peer root, or cross-feature)
# §8 forbids ANY domain function from importing another aggregate submodule
# to call it. The only permitted import from features.<own>.domains is .model.
grep -rEn '^from features\.[a-z_]+\.domains' src/features/*/domains/ --include='*.py' \
  | grep -v '/domains/model\.py'    # must be empty

# Same rule, code-level: domains/<aggregate>.py may not call any public
# function from any other aggregate submodule, including its own peer roots.
grep -rEn 'features\.[a-z_]+\.domains\.[a-z_]+\.' src/features/*/domains/*.py \
  | grep -vE 'features\.[a-z_]+\.domains\.model'    # must be empty
```

---

## 6. Domain classes — anemic, everywhere

Every domain class is anemic — across the codebase, without exception.

**Allowed on a domain class**: column declarations, ForeignKey declarations, ORM relationship declarations, `__tablename__`, `__table_args__`, `__mapper_args__`. Plain `@dataclass` value-object classes (no methods) are also allowed.

**Forbidden on a domain class**: instance methods, `@property`, `@classmethod`, `@staticmethod`, `@validator`, custom descriptors, `__post_init__` that mutates state, `__init_subclass__`.

If a column needs a derived value (e.g. a `conversation_timestamp()` that reads a status row), the derived value is computed by an operation in `domains/<aggregate>.py`, not a method on the row.

If a transition needs to mutate a row (e.g. an outgoing-message status update), the transition is an operation in `domains/<aggregate>.py` that returns a new event row for the caller to `session.add()`.

**Audit grep**

```bash
grep -rEn '^def [a-zA-Z_]+\(' src/features/*/domains/model.py ; \
grep -rEn '@property|@validator|@classmethod|@staticmethod' src/features/*/domains/model.py
```

The above must return zero lines.

---

## 7. Layer contract — domains / usecases / adapters

```text
adapters/http.py
adapters/job.py
        │
        ▼
usecases/<aggregate>.py ──► domains/<aggregate>.py   (same feature, operations only)
                       ──► domains/<aggregate>.py    (other features, operations only)
                       ──► app/clients/*             (external services)
                       ──► app/queue.enqueue_work    (schedule durable async work)
                       ──► app/observability.*       (log context, signing)

domains/<aggregate>.py ──► domains/model.py          (own feature, rows only)
                       ──► app/db/*                 (Base, mixins, errors_translate)
                       ──► app/errors               (NotFoundError, ConflictError, ...)
                       ──► app/security             (encrypt, decrypt, signing)
                       ──► domains/<aggregate>.py   (other features, operations only)

adapters/model.py      ──► pydantic.*                (DTOs only)
                       ──► features.<own>.usecases.<aggregate>
                       ──► features.<own>.domains.model       (types only)
                       ──► features.<other>.domains.model     (types only)
```

Three boundary layers, plus two adapter roles. No fourth layer is ever introduced.

**Checklist**

- [ ] `domains/` raises, never orchestrates.
- [ ] `usecases/` orchestrates, never raises a domain error.
- [ ] `adapters/http.py` and `adapters/job.py` call exactly one usecase each.
- [ ] No `services/`, `use_cases/`, `repositories/`, `controllers/`, `aggregates/`, `handlers/`, `infra/` folders anywhere under `src/features/`.

---

## 8. `domains/<aggregate>.py` — operations

One job per public function. One verb per public name. Raises on invariant violations.

An operation:

- does one DB op / one Redis op / one calculation
- does not call any other public function in the same feature, a peer feature, or another feature — ever
- does not import external clients (`app.clients.*`)
- **does not commit, rollback, or open nested transactions**
- **does not log**
- returns rows, primitive values, the aggregate, a Pydantic model from this feature's `domains/model.py`, or `None`
- raises `NotFoundError`, `ConflictError`, `ValidationError`, etc. when an invariant is violated

An operation may catch `ConflictError(code="repo_*")` from the DB-error translator and re-raise as a domain error. It does not translate errors from external clients.

A `_`-prefixed helper returns only primitive values (`str`, `int`, `bool`, `list[T]`, `dict[str, T]`, `tuple[...]`). If a helper wants to return a row or an entity, promote it to a public function.

> **No domain-to-domain calls, period.** A `domains/<root>.py` function may not import from `domains/<own>.py`, `domains/<peer>.py` (same feature, §3.4), or `domains/<aggregate>` of any other feature. Composition of any kind — same-aggregate sub-steps, peer-root composition, cross-feature reads, cross-feature writes — lives exclusively in `usecases/`. The single permitted escape hatch is calling a `_`-prefixed private helper inside the same file (it is not a public function).

Carveable from a usecase into an operation: anything that takes primitive values in and returns primitive values (or a row) out. Not carveable: anything that needs `RequestContext`, `Settings`, or a client in its signature.

One raise site per error code. Each `app.errors.<X>Error(code="<id>")` raise site lives in exactly one function (file). Repeats inside one file (same code in two INSERT paths) are also drifts — extract a private `_raise_<code>` helper.

**Checklist**

- [ ] No `from app.clients.*` in `domains/*.py`.
- [ ] No `import logging` / `logger.` in `domains/*.py`.
- [ ] No `session.commit()` / `session.rollback()` in `domains/*.py`.
- [ ] Each public function does one SQL/Redis op; **no function calls any other public function** — not same-aggregate, not peer-root, not cross-feature. Only `_`-prefixed private helpers inside the same file are allowed.
- [ ] No `from features.<own>.domains.<peer>` or `from features.<other>.domains.<aggregate>` inside any `domains/*.py` file. All composition goes through `usecases/`.
- [ ] Every duplicate raise code (e.g. `meta_app_id_already_registered` raised in two INSERT paths in the same file) is extracted into a private `_raise_<code>` helper.

---

## 9. `usecases/<aggregate>.py` — orchestrators

Sequences operations + external clients. Owns the transaction (or its adapter does). May call `enqueue_work`. Never raises — not a domain error, not a re-raise after translation, not an assert.

A usecase:

- takes `session: Session` and `ctx: RequestContext` (and possibly other primitive-value args)
- calls `domains/<aggregate>.py` (own feature, operations only)
- calls external clients directly — `app.clients.<capability>.<x>`
- calls `enqueue_work(...)` to schedule durable async work
- returns `None` (for void operations) or a primitive value / domain entity / DTO from `usecases/model.py` or `domains/model.py`
- imports no framework types: no `fastapi`, no `WorkItem`, no `HandlerResult`, no `APIRouter`, no `Request`, no `Response`

Usecases compose across features freely. Usecases do NOT compose within the same feature — same-feature sub-steps live in `domains/<aggregate>.py`. **The single exception** is §3.5 peer-root composition: an orchestrator of root A may call an operation of root B (where B is a peer root in the same feature), provided the operation is a single primitive call (not a chain that itself fans out — see §3.5 and §8).

Logging is sparse: `INFO` at the start of multi-step orchestration; `WARNING`/`ERROR` on failure.

If a usecase grows past ~50 lines, carve sensibly separable sub-steps into `domains/<aggregate>.py`.

**Checklist**

- [ ] `grep -rEn 'raise\s+(NotFoundError|ConflictError|ValidationError)\(' src/features/<feature>/usecases/ --include='*.py'` — empty.
- [ ] No `from fastapi` / `from app.queue.model import (WorkItem|HandlerResult|WorkOutcome)` in `usecases/<aggregate>.py`.
- [ ] No usecase calls another usecase in the same feature for same-root sub-steps. (Peer-root composition is the §3.5 carve-out.)
- [ ] No usecase calls another usecase in a different feature (§11).
- [ ] Every cross-feature primitive call goes through `features.<other>.domains.<aggregate>`, never through `domains.<own>` reaching across.

---

## 10. `adapters/http.py` and `adapters/job.py`

### 10.1 `adapters/http.py`

The only place that imports `fastapi`, `APIRouter`, `Request`, `Body`, etc. Each handler:

1. Builds `ctx = RequestContext.from_http(http_request)`.
2. Opens a tenant-scoped DB session via `with open_db_session(ctx.infra.session_maker, ctx=ctx) as session:` — HTTP commits on exit.
3. Calls exactly one function in `usecases/<aggregate>.py`. Never a function in `domains/` directly.
4. Wraps the return in a `adapters/model.py` response DTO.

Each handler is `def http_<verb>(http_request: Request, body: <DtoRequest>) -> <DtoResponse>:` and ≤15 lines of glue.

**Checklist**

- [ ] Every `def http_<verb>` calls exactly one function from `usecases/<aggregate>.py` — never from `features.<this>.domains import …`.
- [ ] Each handler is ≤15 lines.
- [ ] The transaction is opened via `open_db_session(...)`.

### 10.2 `adapters/job.py`

The only place that imports `WorkItem`, `HandlerResult`, `WorkOutcome`. Each handler:

1. Builds `ctx = RequestContext.from_work_item(work_item, infra=get_infra())`.
2. Parses the payload (DB identifiers + small fields — never full envelopes).
3. Calls exactly one usecase in `usecases/<aggregate>.py`.
4. Translates exceptions via `exception_to_handler_result`.
5. Returns `HandlerResult`. Does NOT commit — the poller owns the transaction.

`register(dispatch: dict) -> None` mutates the passed-in dict with its `(queue, task_kind) -> job_<verb>` mappings.

**Checklist**

- [ ] Every `def job_<verb>` calls exactly one function from `usecases/<aggregate>.py`.
- [ ] Each handler calls `exception_to_handler_result` in its `except` branch.
- [ ] No `session.commit()` / `session.rollback()` in `adapters/job.py`.

### 10.3 Adapter naming

- HTTP adapter → `http_<verb>` — mirrors the usecase public name.
- Job adapter → `job_<verb>` — mirrors the usecase public name.

The `<verb>` slot pulls from the union of the operations and orchestrator closed verb sets (see §5). The prefix changes the layer, not the vocabulary — there is no third verb set.

```python
# ✅ HTTP handlers wrap a usecase verbatim
def http_create_aggregate(http_request: Request, body: CreateAggregateRequest) -> CreateAggregateResponse: ...
def http_list_aggregates(http_request: Request, limit: int, offset: int) -> PaginatedResult: ...

# ✅ Job handlers wrap a usecase verbatim
def job_inbox_message(session: Session, job: Job) -> HandlerResult: ...
def job_outbox_send_text(session: Session, job: Job) -> HandlerResult: ...
```

Recursive split applies to `http.py` and `job.py` exactly as it does to operations and usecases (see §4).

---

## 11. Cross-feature rules

No usecase calls another usecase in any other feature. Cross-feature work goes through `features/<owner_feature>/domains/<aggregate>.py` operations. A usecase that needs another feature's data holds a session and calls the owning feature's SQL operation; the operation enforces invariants and translates `repo_*` errors. The grep check is:

```bash
grep -rEn '^from features\.[a-z_]+\.usecases ' src/features/ ; \
grep -rEn '(dev_cfg|wtm|image_asset|message|media|customer|kb|webhook|business|template)_usecase[.][a-z_]+[(]' src/features/*/usecases/
```

The above must be empty (every feature imports its own `usecases.<aggregate>` from its own `adapters/`).

No operation can reach the `app/` folder beyond the documented exceptions. An operation is a DB-only operation that may import `sqlalchemy`, the owning feature's `domains/model.py`, `app.errors`, `app.security`, or another feature's `domains/model.py` (row classes only, never operations). Anything that needs `app.queue`, `app.clients`, `app.settings`, `app.db` (except `Base`, mixins, `errors_translate`), or `app.api` is a usecase. The grep check is:

```bash
grep -rEn '^from app\.(queue|clients|settings|api)' src/features/*/domains/
```

The above must return zero lines.

A `domains/` function NEVER calls another `domains/` function — same feature, peer feature, or another feature. Composition of any kind (same-aggregate sub-steps, peer-root composition, cross-feature reads, cross-feature writes) lives exclusively in `usecases/`. The second grep catches violations of this rule:

```bash
grep -rEn '^from features\.[a-z_]+\.domains' src/features/*/domains/ --include='*.py' | grep -v '/domains/model\.py'
```

The above must return zero lines. The only `from features.<own>.domains...` allowed inside any `domains/*.py` is the row classes from `<own>.domains.model` (per §3.2 imports-allowed list). Importing any aggregate submodule — own, peer, or cross-feature — to call a function on it is banned.

Usecases reach everything; operations reach DB + errors + their own row classes. Nothing more.

One aggregate, one owner. The owning feature is the one whose `domains/model.py` declares the aggregate root's class. Every SQL / Redis call that reads or writes the aggregate's rows — and every invariant on those rows — lives in that owning feature's `domains/<aggregate>.py`. Other features read or assert the aggregate's data only by calling an operation in that file. They never write their own query.

**Checklist**

- [ ] No `from features.<other>.usecases import` in any `usecases/*.py` (run the cross-feature grep above).
- [ ] No `from features.<own_or_other>.domains.<aggregate> import` in any `domains/*.py` except `features.<own>.domains.model` (run the new domain-to-domain grep above).
- [ ] No `from app.{queue,clients,settings,api} import` in any `domains/*.py` (run the app-folder grep above).
- [ ] `grep -rEn 'select\(\s*(<aggregate_root_table_or_class>)\b' src/features/<feature>/ --include='*.py' | grep -v '/domains/model.py'` — empty (no SELECT against another feature's entity).
- [ ] No child row carries `TenantOwnedMixin`; only aggregate roots do (§12.1).
- [ ] No 1:1 child has its own `id: Mapped[str]` PK column — only the FK doubles as PK (§12.1).
- [ ] No operation filters a child table by `tenant_id` directly — child reads JOIN through the root and filter the root's `tenant_id` (§12.1).

---

## 12. Domain column names

- `snake_case`, unquoted in SQL.
- Internal PKs → `id` for aggregate roots and 1:N children. PK → `<parent_table_singular>_id` for 1:1 children (PK doubles as FK).
- FK columns → `<referenced_table_singular>_id`. Mechanical, no judgment.
- Booleans → `is_<adj>` or `<adj>_<noun>`. Timestamps → `<event>_at` past-tense.
- External IDs → `<vendor>_<noun>_id` (e.g. `whatsapp_message_id`, `meta_app_id`).
- Inside a table, FK-column order: PK first, FK columns second, core attributes, status enums, JSONB metadata, audit timestamps last.
- Internal PKs declare `tenant_id` only on aggregate roots. 1:1 children and 1:N children DO NOT carry a `tenant_id` column — tenancy is reached through the root via JOIN in every operation that touches the child. This applies regardless of which mixins are imported.

### 12.1 Aggregate composition — root vs child vs peer

A row in `domains/model.py` is one of four kinds. Each kind has a fixed inheritance shape, a fixed PK shape, and a fixed tenancy rule. The kind is decided once, by the lifecycle of the row, not by judgment:

| Kind | Base inheritance | PK shape | Tenancy | FK back to root |
|---|---|---|---|---|
| Aggregate root | `Base, TenantOwnedMixin, TimestampMixin` | own `id` | owns `tenant_id` | n/a (it IS the root) |
| 1:1 child | `Base` (`TenantOwnedMixin` absent) | PK = FK to root (`<parent_singular>_id`) | reached via root | PK doubles as FK, `ondelete=CASCADE`, `uselist=False`, `delete-orphan` |
| 1:N child | `Base` (`TenantOwnedMixin` absent) | own `id` + FK to root | reached via root | `<root_singular>_id`, NOT `ondelete=CASCADE` from peer rows on root deletion without explicit migration |
| Peer aggregate (same feature, separate root) | `Base, TenantOwnedMixin, TimestampMixin` | own `id` | owns `tenant_id` | plain FK; **no cascade, no `delete-orphan`** |

**Rules that follow from this table**

- An aggregate root in `domains/model.py` inherits `TenantOwnedMixin` and has its own `id: Mapped[str]` PK.
- A 1:1 child in `domains/model.py` does NOT inherit `TenantOwnedMixin`; it has NO `id: Mapped[str]` column of its own — `media_asset_id` doubles as the PK and the FK (`primary_key=True` on the FK column).
- A 1:N child in `domains/model.py` does NOT inherit `TenantOwnedMixin`; it has its own `id: Mapped[str]` PK and a separate FK column `<root_singular>_id`.
- A peer aggregate in the same feature in `domains/model.py` is a SECOND row that inherits `TenantOwnedMixin` and has its own `id: Mapped[str]` PK. The link between peers is a plain FK; cascades and `delete-orphan` do NOT apply.
- Every operation that reads a child row JOINs through the parent and filters on the parent's `tenant_id`. Operations must NEVER filter a child by `tenant_id` directly (the column does not exist).
- Every operation that mutates a child row takes the parent's id as input — never invents its own.
- Delete-a-1:1-child-alone is not a supported path. The child disappears only when its root disappears, via cascade.

**Heuristic for picking the kind when refactoring a messy codebase**

1. **Cascade dictates ownership.** If deleting A cascades-deletes B, A is the root, B is a contained child.
2. **FK direction.** Rows that are FK'd INTO by other tables are roots; rows that FK INTO other tables are children.
3. **Lifecycle stands alone.** A root has a meaningful identity before any peer exists; a child only becomes meaningful after its parent exists.
4. **Independent create.** A root has a `create_*` operation that doesn't need another root's id; a child does.
5. **Access path.** Other features only ever reference the root's id; they reach children through a `<root>_<child>_<verb>` operation that takes the root's id.
6. **`TenantOwnedMixin` is diagnostic.** Which rows in the cluster currently mix it in reveals the intended root: the row with the mixin is the root; the row without it is a child.

Operations on a 1:1 or 1:N child are operations on the parent aggregate. They live in `domains/<root>.py` — NOT in a separate `domains/<child>.py`. Naming pattern: `<verb>_<child>_<trailing>` (e.g. `apply_meta_status`, `record_meta_upload_for_asset`). This means a feature with one root plus contained children still has exactly one `domains/<root>.py` and one `usecases/<root>.py` — not one per row class.

---

## 13. Table names

- `snake_case`, plural.
- Aggregate-root tables: ≤ 3 words, ≤ 40 chars.
- Child tables (1:1 or 1:N from a parent aggregate): ≤ 4 words, ≤ 40 chars.
- Storage prefixes (`whatsapp_`, `meta_`) dropped from the table name when the aggregate is not platform-specific.
- Platform-prefix only when the entire aggregate is platform-specific (one row per platform → `whatsapp_developer_configs`, `telegram_developer_configs`, etc.).

---

## 14. Class names

- `CamelCase`, mirror the singular form of the table.
- No `Whatsapp`/`Meta` prefix on aggregate roots. Prefix only on platform-specific aggregates.
- Class shape is determined by §12.1: aggregate roots inherit `Base, TenantOwnedMixin, TimestampMixin`; 1:1 children inherit `Base` only and have no `id` column; 1:N children inherit `Base` only and have their own `id`; peer aggregates inherit `Base, TenantOwnedMixin, TimestampMixin`. A row class never invents its own inheritance shape outside this table.
- All classes are anemic — see §6.

---

## 15. Optional subsystems

Some `app/*` subsystems and some cross-cutting concerns are optional. If the project does not need them, the corresponding section does not apply and the audit greps for that section are skipped.

| Subsystem | Required when | Skip when |
|---|---|---|
| `app/queue/` | Project has any async work (webhook fan-out, scheduled jobs, retries) | Project is fully synchronous |
| `app/clients/messenger/` | Project sends messages through an external messenger API | Project has no outbound messaging |
| Inbound webhook patterns (`§adapters/http.py` webhook variants) | Project receives signed webhooks from any vendor | Project has no inbound webhooks |
| Multi-tenancy (`tenant_id`, `TenantOwnedMixin`) | Project is multi-tenant | Project is single-tenant |
| Pydantic models / mirrors in `domains/model.py` | Rows are serialized to JSON often | Rows are never serialized outside the DB |

**Skip semantics.** Optional subsystems follow the same rules when present (they are either there and conform, or absent). The audit report's mechanical-checks table has a row per optional subsystem marked "n/a" when absent.

---

## 16. `app/` — framework and infrastructure

`app/` is the framework boundary. Every file under `app/` is either:

- a framework adapter (FastAPI app, queue poller, scheduler, settings loader), or
- a shared infrastructure component (Base + mixins, error classes, encryption, log context, DB error translator), or
- a client to an external service (`app/clients/<capability>/<vendor>`).

**Imports between `app/*` modules.** Allowed only as:

| Module | May import from |
|---|---|
| `app/api/*` | `app/clients/*`, `app/queue/*`, `app/db/*`, `app/observability/*`, `app/security/*`, `app/errors`, `app/request_context`, `app/settings`, `app/infrastructure` |
| `app/clients/*` | `app/observability/*`, `app/security`, `app/errors`, `app/settings`, `app/infrastructure` |
| `app/db/*` | `app/errors`, `app/security` |
| `app/queue/*` | `app/db/*`, `app/clients/*`, `app/observability/*`, `app/errors`, `app/request_context`, `app/settings`, `app/infrastructure` |
| `app/observability/*` | `app/settings`, `app/infrastructure` |
| `app/security/*` | `app/settings`, `app/infrastructure` |

**Forbidden**

- Any `app/*` module importing from `src/features/`.
- Any `app/*` module importing from another `app/*` not listed above.
- A third top-level package besides `app/` and `features/`.

**Checklist**

- [ ] `grep -rEn '^from features\.' src/app/` — empty.
- [ ] No `app/<x>/` folder imports `app/<y>/` outside the table above.

---

## 17. `app/api/` — HTTP entry

The HTTP entry layer. Owns the FastAPI app, the router registry, error→HTTP mapping, middleware composition, and OpenAPI customization.

```text
app/api/
├── __init__.py
├── main.py                  ← create_app(), lifespan, middleware stack, router include
├── router.py                ← registry of routers; features register their own routers in adapters/__init__.py
├── error_handlers.py        ← maps NotFoundError→404, ConflictError→409, ValidationError→422, ExternalServiceError→502
├── http_params.py           ← common pagination / filtering params (limit, offset, cursor)
├── health.py                ← /healthz, /readyz
├── model.py                 ← shared wire shapes (PaginationEnvelope, ErrorEnvelope)
└── middleware/
    ├── __init__.py
    ├── cors.py
    ├── request_id.py
    ├── request_classification.py
    ├── idempotency.py       ← (optional) dedupes POSTs by Idempotency-Key
    ├── auth/
    │   ├── auth_middleware.py        ← generic JWT/session validator
    │   ├── vendor_webhook_authenticator.py  ← per-vendor webhook signature check
    │   ├── parler_authenticator.py
    │   └── model.py
    └── tenant/
        ├── tenant_middleware.py      ← resolves tenant_id into ctx
        ├── header_resolver.py
        ├── identity_resolver.py
        └── vendor_webhook_resolver.py
```

### 17.1 `main.py`

Defines `def create_app() -> FastAPI`. Inside:

- middleware stack (request_id → request_classification → cors → auth → tenant → idempotency)
- exception handlers (`app/api/error_handlers.py`)
- router includes (loops the registry in `router.py`)
- lifespan hooks for `app/infrastructure.py`

### 17.2 `router.py`

Exposes a single registry that `app/api/main.py` populates at import time:

```python
# app/api/router.py
REGISTRY: list[APIRouter] = []

def register(router: APIRouter, *, prefix: str = "") -> None:
    REGISTRY.append((prefix, router))
```

Because every `features/<feature>/adapters/__init__.py` is empty (§2), the framework reads routers by importing the `adapters.http` submodule directly:

```python
# app/api/router.py
from features.<feature>.adapters.http import <router>
```

Job adapters follow the same pattern via `from features.<feature>.adapters.job import register as <feature>_register` and calling it in `app/queue/dispatch.py` to populate the `(queue, task_kind) → handler` dict.

### 17.3 `error_handlers.py`

One `@app.exception_handler(<DomainError>)` per error class. Each maps to a status code and a wire envelope from `app/api/model.py`:

| Error class | HTTP status |
|---|---|
| `NotFoundError` | 404 |
| `ConflictError` | 409 |
| `ValidationError` | 422 |
| `ExternalServiceError` | 502 |
| `AuthError` | 401 |
| `ForbiddenError` | 403 |
| `RateLimitError` | 429 |

Wire envelopes always include `code` (the error's `.code`) and `message`. Never expose internal exception messages above `WARNING`.

### 17.4 `middleware/`

Each middleware is a single file exporting `def <name>_middleware(...) -> Callable`. Composition order is fixed in `main.py`. Tenant resolution and webhook signature checks are first-class middleware concerns (not done in handlers).

**Checklist**

- [ ] No `from fastapi` outside `app/api/`.
- [ ] `app/api/error_handlers.py` has exactly one handler per error class.
- [ ] Middleware order is declared once, in `main.py`.

---

## 18. `app/clients/` — external services

Clients are grouped by capability, not by feature. A feature may consume a client from any capability; the client does not know which feature is calling it.

```text
app/clients/
├── __init__.py
├── <capability_a>/                ← e.g. messaging, language_models, media_storage, customer_management
│   ├── __init__.py
│   └── <vendor>.py                ← e.g. meta_whatsapp.py, openrouter.py
├── <capability_b>/
└── ...
```

### 18.1 Per-client contract

Each client exposes:

- A request dataclass (or Pydantic model) in `app/clients/<capability>/<vendor>.py` — describes the wire shape.
- A response dataclass — describes the wire shape back.
- A single class `class <Vendor><Capability>Client` with one public method per operation. Methods raise `ExternalServiceError` on failure (translated by `app/db/errors_translate.py` if it bubbles through SQL, or rethrown directly).
- A `def build(settings: Settings) -> <Vendor><Capability>Client` factory.

Clients **must**:

- be sync-by-default; async variants are a separate class.
- never import from `src/features/`.
- never import `logging` directly — they bind log context through `app/observability/logging_context.py`.
- not cache results themselves (cache is a separate operation in `domains/`).

### 18.2 Allowed client capabilities

The set of capability folders is closed. Adding a new capability is an explicit rule change. Examples:

- `messaging/` — outbound messenger APIs
- `language_models/` — LLM providers
- `media_storage/` — object storage
- `customer_management/` — third-party CRM adapters

### 18.3 Forbidden

- One vendor per capability folder (a vendor is a file, never a folder).
- Capability folders named after a vendor (`whatsapp/`, `openai/`, `s3/`).
- Sharing a client between two vendors.

**Checklist**

- [ ] `ls app/clients/` shows only capability folders, never vendor folders.
- [ ] Each client file has `build(settings)`, one class, request/response dataclasses.
- [ ] No client imports from `features/`.

---

## 19. `app/db/` — persistence plumbing

```text
app/db/
├── __init__.py
├── session_manager.py     ← open_db_session, session_maker, transaction policy
├── mixins.py              ← TenantOwnedMixin, TimestampMixin, SoftDeleteMixin, IdMixin
├── errors_translate.py    ← IntegrityError → NotFoundError / ConflictError / ValidationError
└── hooks.py               ← SQLAlchemy event listeners (audit timestamps, encryption-at-rest)
```

### 19.1 `session_manager.py`

`def open_db_session(session_maker, *, ctx: RequestContext) -> ContextManager[Session]`

- HTTP path: commits on context-manager exit.
- Job path: caller does NOT commit; the poller owns the transaction.
- `session_maker` is exposed via `ctx.infra.session_maker`, never imported directly by features.

### 19.2 `mixins.py`

Mixin classes that domain rows `class X(Base, TenantOwnedMixin, TimestampMixin):`. Each mixin is a single class with column declarations only.

### 19.3 `errors_translate.py`

Single function `def translate_sqlalchemy_error(exc: IntegrityError) -> DomainError` that maps SQLAlchemy / psycopg2 `IntegrityError` codes to domain errors. Used by `domains/` operations that rely on DB constraints instead of check-then-act.

**Required mappings**

| SQLAlchemy condition | Domain error |
|---|---|
| `UniqueViolation` | `ConflictError(code="repo_duplicate_value", ...)` (or a more specific code when the constraint is named) |
| `ForeignKeyViolation` | `NotFoundError(code="repo_fk_miss", ...)` |
| `NotNullViolation` | `ValidationError(code="repo_not_null", ...)` |
| `CheckViolation` | `ValidationError(code="repo_check", ...)` |

### 19.4 `hooks.py`

SQLAlchemy `@event.listens_for(...)` for cross-cutting row behavior (audit timestamps, encryption-at-rest). Hooks are pure and may not call into features.

**Checklist**

- [ ] No `from features.` in `app/db/*.py`.
- [ ] Every DB-error code path in `domains/` goes through `errors_translate.translate_sqlalchemy_error`.
- [ ] Mixins are anemic (column declarations only).

---

## 20. `app/queue/` — async workers (optional)

This section applies only when the project has async work. Skip entirely otherwise (§15).

```text
app/queue/
├── model.py              ← WorkItem, Handler, HandlerResult, WorkOutcome
├── dispatch.py           ← enqueue_work, dispatch dict, dedup handling
├── main.py               ← worker layout, infra bootstrap, get_infra()
├── poller.py             ← pulls WorkItems from the table, dispatches to job_<verb>
├── reaper.py             ← periodic cleanup of stuck/old WorkItems
├── schedule_job.py       ← periodic schedule → enqueue_work
└── error_mappings.py     ← exception_to_handler_result
```

### 20.1 Worker layout

`WORKER_LAYOUT` in `app/queue/main.py`:

```python
WORKER_LAYOUT = [
    (["lane_a"], "lane-a-1"),
    (["lane_a"], "lane-a-2"),
    (["lane_b"], "lane-b-1"),
    (["lane_b"], "lane-b-2"),
    (["lane_c"], "lane-c-1"),  # independent cadence
]
```

Each worker handles one lane (queue). Workers use `SKIP LOCKED` so lanes are independent. The lane set is closed — adding a lane is a rule change.

### 20.2 Dispatch contract

`enqueue_work(session, *, queue: str, task_kind: str, payload: dict, dedup_key: str | None = None) -> None` is the only entry point. The dispatcher:

- INSERTs a `WorkItem` row.
- On `IntegrityError` from the partial unique index on `dedup_key`, translates to `ConflictError(code="repo_duplicate_value", ...)` and the caller collapses silently.
- Never `commit()`s — caller owns the transaction (consistent with §8).

`register(dispatch: dict) -> None` is the contract adapters use. The dispatch dict maps `(queue, task_kind) -> job_<verb>`.

### 20.3 Error handling

`error_mappings.exception_to_handler_result(exc, *, attempts, max_attempts) -> HandlerResult` is the single translator. Every `adapters/job.py` handler calls it in its `except` branch. It maps:

- `DomainError` → terminal outcome matching the error class.
- Transient infrastructure errors → retryable outcome with backoff.
- Unknown errors → terminal outcome (no infinite retries).

### 20.4 WorkItem payload

Per the repo-wide rule "queue jobs carry only durable DB work identifiers plus `tenant_id`, not full payload envelopes":

- `dedup_key` is the only idempotency mechanism.
- Payloads are flat dicts of primitive values (`str`, `int`, `datetime`, `bool`).
- Re-fetching state inside the job adapter is mandatory — never trust payload state.

**Checklist**

- [ ] Every `adapters/job.py` handler calls `exception_to_handler_result` exactly once.
- [ ] `enqueue_work` is the only path that INSERTs `WorkItem` rows.
- [ ] No payload envelope carries denormalized state (joins, nested dicts, full ORM rows).

---

## 21. `app/observability/` — logging, metrics, signing

```text
app/observability/
├── __init__.py
├── logging_config.py     ← JSON formatter, root logger config, handler setup
├── logging_context.py    ← bind_log_context, reset_log_context, log context propagation
├── latency_monitor.py    ← request-scoped latency / timing helpers
└── signing_context.py    ← outbound signing (HMAC, JWT) for clients
```

### 21.1 Logging

- One root JSON handler configured in `logging_config.py`.
- `bind_log_context(**kwargs)` adds fields to the current request's log record.
- `reset_log_context()` clears them at the end of the request/job.
- `RequestContext` carries a log context stack so jobs and HTTP share the same fields.

### 21.2 Conventions

- Logs at `INFO`: start of a multi-step orchestrator, end of a handler, queue dispatch decisions.
- Logs at `WARNING`: recoverable failures, retries.
- Logs at `ERROR`: terminal failures (paired with a domain error or `WorkOutcome.FAILED_TERMINAL`).
- No logs in `domains/`. Operation failures are surfaced via raised domain errors.

**Checklist**

- [ ] No `import logging` in `domains/*.py`.
- [ ] Every `usecases/<aggregate>.py` orchestrator emits one `INFO` line at the start.
- [ ] Log fields are bound via `bind_log_context`, not via string formatting.

---

## 22. `app/security/` — encryption and secrets

```text
app/security/
├── __init__.py
├── encryption.py         ← encrypt(plaintext, *, key_id=None) / decrypt(ciphertext, ...)
└── key_provider.py       ← KeyProvider: rotates keys, identifies current vs previous, returns decrypters
```

### 22.1 Encryption envelope

- Envelope format: `<version_byte><nonce><ciphertext><tag>` (single base64 blob).
- Versioning: every encrypted value carries its `key_id` so `decrypt` can pick the right key.
- Key rotation: `KeyProvider.current_key_id` advances on rotation; old keys stay decryptable for the configured grace period.

### 22.2 Where encryption is called

- `domains/<aggregate>.py` operations may call `encrypt`/`decrypt` for at-rest column encryption (e.g. credentials, tokens).
- `usecases/` calls `decrypt` only when it needs the plaintext for an outbound client call.
- `adapters/http.py` never calls `encrypt`/`decrypt` directly.
- `app/clients/*` may call `sign`/`verify_signature` via `signing_context.py` for outbound requests.

**Checklist**

- [ ] Encryption envelope is versioned.
- [ ] Key rotation has a documented grace period.
- [ ] No raw key material in code, tests, or logs.

---

## 23. `app/errors.py`, `app/request_context.py`, `app/settings.py`, `app/infrastructure.py`

### 23.1 `app/errors.py`

A small set of domain error classes. Every class exposes a `code: str` and a `message: str`.

```python
class DomainError(Exception):
    code: str = "internal_error"
    message: str = "internal error"

class NotFoundError(DomainError):
    code = "not_found"

class ConflictError(DomainError):
    code = "conflict"

class ValidationError(DomainError):
    code = "validation"

class AuthError(DomainError):
    code = "unauthorized"

class ForbiddenError(DomainError):
    code = "forbidden"

class RateLimitError(DomainError):
    code = "rate_limited"

class ExternalServiceError(DomainError):
    code = "external_service"
```

Subclassing is allowed for finer HTTP status mapping; each subclass sets `code` once.

One raise site per error code. A specific code (e.g. `parler_credential_not_found`) is raised in exactly one operation. Other features that need the same semantic raise their own code (`parler_credential_missing_in_other_feature`).

### 23.2 `app/request_context.py`

`RequestContext` is the single in-process framework context that flows through every layer below `adapters/`. It carries:

- `tenant_id: str`
- `request_id: str`
- `user_id: str | None`
- `infra: Infrastructure` (DB session maker, redis, http clients)
- `log_context: dict[str, Any]`

Two constructors:

- `RequestContext.from_http(http_request: Request, *, infra: Infrastructure) -> RequestContext`
- `RequestContext.from_work_item(work_item: WorkItem, *, infra: Infrastructure) -> RequestContext`

Neither constructor reads from globals. Both populate `tenant_id` from middleware-resolved values.

### 23.3 `app/settings.py`

Pydantic `BaseSettings`. One file, one class. Environment variables are read once at process start. Subsettings (per-feature) are nested Pydantic models, not separate files.

```python
class Settings(BaseSettings):
    db: DatabaseSettings
    redis: RedisSettings
    queue: QueueSettings
    security: SecuritySettings
    clients: ClientsSettings
```

### 23.4 `app/infrastructure.py`

A class `Infrastructure` that holds engine, `session_maker`, redis pool, http client pools. Built once in `app/api/main.py`'s lifespan.

```python
def get_infra() -> Infrastructure: ...        # job path
```

**Checklist**

- [ ] `RequestContext` is the only framework context type passed below `adapters/`.
- [ ] `Settings` is read once, never mutated.
- [ ] `Infrastructure` is a singleton per process; no global module-level mutable state.

---

## 24. Tests layout

```text
tests/
├── conftest.py                  ← process-wide fixtures (infra, settings)
├── app/                         ← tests for src/app/* — one file per app module
│   └── conftest.py
├── features/                    ← mirror of src/features/
│   ├── _architecture/           ← executable grep checks from this doc
│   │   └── test_no_app_imports_in_domains.py
│   ├── feature_a/
│   │   ├── conftest.py
│   │   ├── test_domains_aggregate.py       ← operations, raises, idempotency
│   │   ├── test_usecases_aggregate.py      ← orchestration, no raises
│   │   └── test_adapters_http.py           ← http_<verb> glue
│   └── feature_b/
└── fixtures/                    ← JSON payloads (webhooks, third-party responses)
```

### 24.1 Naming

- `test_<module_under_test>.py` mirrors the source file.
- `conftest.py` per feature folder carries feature-scoped fixtures.
- `_architecture/` holds executable checks for the rules in this doc.

### 24.2 What to test

- **`domains/`** — every public operation, including each `ConflictError`/`NotFoundError` raise site. Single-write patterns are asserted (no check-then-act).
- **`usecases/`** — orchestration flow, idempotency on retry, log fields bound, no domain errors raised.
- **`adapters/http.py`** — happy path + each error class → expected HTTP status. Use `httpx.AsyncClient` against the FastAPI app.
- **`adapters/job.py`** — call `job_<verb>` directly with a synthetic `Job`, assert `HandlerResult.outcome`.
- **`app/*`** — unit tests per module. No feature imports.

### 24.3 Architecture tests

`_architecture/` contains executable grep checks from §5, §6, §8, §9, §10, §11, §13. Each test:

1. Runs a regex search.
2. Asserts the result is empty (or matches an allowlist).
3. Fails the test suite on violation.

These tests are run in CI alongside the unit / integration tests.

**Checklist**

- [ ] `tests/features/_architecture/` exists and runs in CI.
- [ ] Every feature folder has a `conftest.py`.
- [ ] No test imports from `src/features/<feature>.adapters` (top-level package) — every test imports the exact submodule it needs, e.g. `from features.<feature>.adapters.http import router` or `from features.<feature>.adapters.job import register`.

---

## 25. Migrations layout

```text
alembic/
├── env.py
├── script.py.mako
└── versions/
    ├── 0001_initial_schema.py
    ├── 0002_<rename_or_fk_change>.py
    └── YYYYMMDDHH_<feature>_<change>.py
```

### 25.1 Naming

- Monotonic sequence number `0001`, `0002`, … for the first batch (predates datetime-based naming).
- After the first batch: `YYYYMMDDHH_<short_description>.py`.
- One change set per file (atomic).
- Description in the filename matches `revision` and `down_revision` in the file body.

### 25.2 Discipline

Expand-then-contract for any column rename or type change:

1. Add new column (nullable, no default).
2. Backfill in a separate migration.
3. Switch reads to new column.
4. Drop old column in a final migration.

- Every migration has an explicit `downgrade()` even when destructive.
- Every migration references a domain class from `domains/model.py` — never declares its own row class.

### 25.3 FK references

- FK column names match the column-naming rule (§12).
- Index naming: `ix_<table>_<column>`, `uq_<table>_<column_or_set>`, `fk_<table>_<column>`.

**Checklist**

- [ ] Every `alembic/versions/*.py` imports rows from `features.<owner>.domains.model`.
- [ ] No migration declares its own row class.
- [ ] Expand-then-contract is the default for any rename.

---

## 26. Adding a new feature — worked walkthrough

The agent receives: "Add a billing feature with a subscription aggregate, exposed via `POST /v1/subscriptions`, `GET /v1/subscriptions/{id}`, and a nightly renewal job."

### Step 1 — folder scaffolding

```text
src/features/billing/
├── __init__.py
├── adapters/
│   ├── __init__.py
│   ├── http.py
│   ├── job.py
│   └── model.py
├── domains/
│   ├── __init__.py
│   ├── subscription.py
│   └── model.py
└── usecases/
    ├── __init__.py
    ├── subscription.py
    └── model.py
```

### Step 2 — `domains/model.py`

```python
from app.db import Base
from app.db.mixins import TenantOwnedMixin, TimestampMixin

from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

class Subscription(Base, TenantOwnedMixin, TimestampMixin):
    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    customer_id: Mapped[str] = mapped_column(String, ForeignKey("customers.id"), nullable=False)
    plan: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    renews_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
```

No methods, no `@validator` (§6).

### Step 3 — `domains/subscription.py` (operations)

```python
from sqlalchemy.orm import Session
from app.errors import NotFoundError, ConflictError
from app.db.errors_translate import translate_sqlalchemy_error
from sqlalchemy import insert, select, update as sa_update
from sqlalchemy.exc import IntegrityError

from features.billing.domains.model import Subscription

def create(session: Session, *, customer_id: str, plan: str, renews_at: datetime) -> Subscription:
    row = Subscription(id=str(uuid4()), customer_id=customer_id, plan=plan, status="active", renews_at=renews_at)
    session.add(row)
    try:
        session.flush()
    except IntegrityError as exc:
        raise translate_sqlalchemy_error(exc)
    return row

def find_by_id(session: Session, *, subscription_id: str) -> Subscription:
    sub = session.execute(select(Subscription).where(Subscription.id == subscription_id)).scalar_one_or_none()
    if sub is None:
        raise NotFoundError(code="subscription_not_found", message=f"subscription {subscription_id} not found")
    return sub

def apply_renewal(session: Session, *, subscription_id: str) -> None:
    sub = find_by_id(session, subscription_id=subscription_id)
    sub.renews_at = compute_next_renewal(sub.renews_at)
    session.flush()
```

No framework imports, no logging, no commit (§8).

### Step 4 — `usecases/subscription.py`

```python
from sqlalchemy.orm import Session
from app.request_context import RequestContext
from app.queue.dispatch import enqueue_work
from features.billing.domains import subscription as sub_fn

def create(session: Session, ctx: RequestContext, *, customer_id: str, plan: str) -> Subscription:
    sub_fn.assert_customer_exists(session, customer_id=customer_id)   # cross-feature operation
    sub = sub_fn.create(session, customer_id=customer_id, plan=plan, renews_at=...)
    enqueue_work(session, queue="renewals", task_kind="renew", payload={"subscription_id": sub.id})
    return sub
```

No `raise NotFoundError(...)` — operations raise; usecases do not (§9).

### Step 5 — `adapters/model.py`

```python
from pydantic import BaseModel, Field
from datetime import datetime

class CreateSubscriptionRequest(BaseModel):
    customer_id: str = Field(..., min_length=1)
    plan: str = Field(..., min_length=1)

class SubscriptionResponse(BaseModel):
    id: str
    customer_id: str
    plan: str
    status: str
    renews_at: datetime
```

### Step 6 — `adapters/http.py`

```python
from fastapi import APIRouter, Request
from app.api.router import register
from app.db.session_manager import open_db_session
from app.request_context import RequestContext
from features.billing.usecases import subscription as sub_usecase
from features.billing.adapters.model import CreateSubscriptionRequest, SubscriptionResponse

router = APIRouter()

@router.post("/v1/subscriptions", response_model=SubscriptionResponse)
def http_create_subscription(http_request: Request, body: CreateSubscriptionRequest) -> SubscriptionResponse:
    ctx = RequestContext.from_http(http_request)
    with open_db_session(ctx.infra.session_maker, ctx=ctx) as session:
        sub = sub_usecase.create(session, ctx, customer_id=body.customer_id, plan=body.plan)
        return SubscriptionResponse(id=sub.id, customer_id=sub.customer_id, plan=sub.plan, status=sub.status, renews_at=sub.renews_at)
```

≤15 lines (§10.1). Calls exactly one usecase.

### Step 7 — `adapters/job.py`

```python
from app.queue.error_mappings import exception_to_handler_result
from app.queue.main import get_infra
from app.queue.model import HandlerResult, Job
from app.request_context import RequestContext
from app.db.session_manager import open_db_session
from features.billing.usecases import subscription as sub_usecase

def job_renew_subscription(session, job: Job) -> HandlerResult:
    try:
        ctx = RequestContext.from_work_item(job, infra=get_infra())
        with open_db_session(ctx.infra.session_maker, ctx=ctx) as session:
            sub_usecase.renew(session, ctx, subscription_id=job.payload["subscription_id"])
    except Exception as exc:
        return exception_to_handler_result(exc, attempts=job.attempts, max_attempts=job.max_attempts)
    return HandlerResult.outcome(WorkOutcome.SUCCESS)

def register(dispatch: dict) -> None:
    dispatch[("renewals", "renew")] = job_renew_subscription
```

### Step 8 — migration

`alembic/versions/2026072301_billing_add_subscriptions.py`

Imports `Subscription` from `features.billing.domains.model`. No own row class (§25.3).

### Step 9 — tests

```text
tests/features/billing/
├── conftest.py
├── test_domains_subscription.py
├── test_usecases_subscription.py
└── test_adapters_http.py
```

Plus, if a new verb was introduced to a closed set, update §5 and add an architecture test in `tests/features/_architecture/`.

### Step 10 — Refactoring an over-threshold or non-conforming feature

A refactor is the inverse of Step 1–9. Given a feature that violates §4 (single file over 800 lines) or §12.1 (peer / child mis-shapes) or §6 (non-anemic rows) or §9 (raises in `usecases/`), the agent re-shapes the existing feature to the final state without changing its external behavior.

#### Refactor A — Split an over-threshold `domains/<aggregate>.py`

Given `features/<feature>/domains/foo.py` at 1024 lines, with public functions `find_by_id`, `find_for_tenant`, `list_for_business`, `count_pending`, `create`, `record_event`, `remove`, `apply_state`, `update_label`, `transition_phase`, `validate_payload`, `build_response`, `normalize_input`:

```text
Before                              After
features/<feature>/domains/         features/<feature>/domains/
└── foo.py        (1024 lines)      └── foo/
                                        ├── __init__.py     ← must be empty
                                        ├── find.py         ← find_by_id, find_for_tenant, list_for_business, count_pending
                                        ├── record.py       ← create, record_event, remove
                                        ├── apply.py        ← apply_state, update_label, transition_phase
                                        ├── validate.py     ← validate_payload
                                        └── build.py        ← build_response, normalize_input
```

**Stable surface.** `from features.<feature>.domains.foo import find_by_id` still resolves after the split because `foo` becomes a package and `find_by_id` is importable as `features.<feature>.domains.foo.find` (or via the parent `foo` path through `foo.find`). No `__init__.py` re-export is needed; the leaf modules are importable directly. No downstream code, no test, and no `usecases/foo.py` needs to change their imports — the only thing that changes is which submodule path is canonical (`foo` → `foo.find`), and consumers always import the leaf directly per §2.

**Mechanical rules for the split (per §4)**

- File-name role is verb-led: `find.py` for reads, `record.py` for writes, `apply.py` for transitions, `validate.py` for invariants, `build.py` for normalization.
- One verb role per leaf file; no name duplication inside the folder.
- Every public name from the original file lands in exactly one leaf file.
- The leaf files import what they need from sibling leaves via relative imports only if cross-file private helpers are needed; otherwise each leaf is self-contained.
- The split folder's `__init__.py` is empty.
- After split, every leaf file must be under 800 lines (run the §28 audit grep).

#### Refactor B — Re-shape a peer that's actually a contained child

Given `features/<feature>/domains/model.py` with two `Base, TenantOwnedMixin` rows where one cascades-deletes the other (§12.1 heuristic #1):

```text
Before                              After
class MetaAsset(Base, TenantOwnedMixin):    class MetaAsset(Base, TenantOwnedMixin):
    id: ...                                    id: ...
    ...                                        ...

class MetaAssetStatus(Base, TenantOwnedMixin): class MetaAssetStatus(Base):
    id: ... (its own PK)                        media_asset_id: ..., primary_key=True
    media_asset_id: ... FK to MetaAsset         status: Enum(MetaAssetStatusEnum)
    ...                                         ...
```

**Steps**

1. Per §12.1: confirm with the heuristic (cascade + `delete-orphan` ⇒ child, not peer).
2. In `model.py`: drop `id` from the child; promote the FK column to `primary_key=True`; drop `TenantOwnedMixin` from the child.
3. Move every operation touching the child from its old `domains/<child>.py` into `domains/<root>.py`, renaming per `<verb>_<child>_<trailing>` (e.g. `apply_meta_status_for_asset`, `record_meta_status_event`).
4. Delete the empty `domains/<child>.py`.
5. Update imports: `from features.<feature>.domains.<child>` → `from features.<feature>.domains.<root>` for the renamed names.
6. Add migration (§25 expand-then-contract, or direct shrink if no rows exist): `op.drop_constraint(...); op.create_primary_key(..., [media_asset_id]); op.drop_column(meta_asset_statuses, "id"); op.drop_column(meta_asset_statuses, "tenant_id")`.

#### Refactor C — Promote a child operation that lifted past `usecases/`

If a usecase orchestrator grew past ~50 lines (§9 final paragraph) or if a sub-step is purely SQL with no `ctx`, carve it into `domains/<aggregate>.py` per §9. Conversely, if a `domains/<aggregate>.py` operation grew past 800 lines, split per Refactor A.

#### Refactor D — Two roots in one feature

If a feature needs a second aggregate root, follow §3.4: extract the new root's row to a new `Base, TenantOwnedMixin` class in `domains/model.py`, create `domains/<new_root>.py` and `usecases/<new_root>.py`. The empty `__init__.py` files stay empty (no re-export) — consumers always import `from features.<feature>.domains.<new_root> import ...` and `from features.<feature>.usecases.<new_root> import ...` directly. Existing operations on the previous root do not move. Composition between the two roots happens in `usecases/<root>.py` per §3.5; it must not happen in `domains/`.

**Post-refactor audit gate**

For every refactor above, re-run §28 mechanical checks on the feature. Drift count must reach zero. The audit's `drifts:` list is the only artifact an LLM is expected to produce after a refactor; nothing else.

#### Refactor E — Scaffold from a dict-soup monolith (green-field refactor of a non-conforming codebase)

The legacy codebase is a single ~10 000-line file (or a flat `utils.py`-shaped blob) with no domain classes, no tenancy enforcement, no layer separation, no anemic-row discipline, no bounded contexts. Data flows as `dict[str, Any]` through plain functions. Database access is one wide `psycopg2.execute("...")` helper that takes a SQL string. There are no `Base` subclasses, no `id` columns, no `tenant_id`, no feature folders.

The agent's job in this case is the inverse of everything else in this doc: **the legacy code is the spec; the doc is the target shape.** The agent must (a) discover bounded contexts and aggregate roots inside the legacy blob, (b) build the new folder skeleton, and (c) rewrite the legacy code into the new structure without changing observable behavior. This is the only § of the doc that allows improvisation during discovery, because the discovery itself is open-ended. The rules below constrain the *output*, not the *process*.

**Output contract** — every `Refactor E` must finish with all of these present, in this order:

1. The repo has a `docs/architecture.md` reference to this doc (or its equivalent). Any divergence triggers a doc edit before code commit.
2. The repo has `src/app/` (with `errors.py`, `settings.py`, `infrastructure.py`, `request_context.py`, `db/`, `api/`, `clients/`, `observability/`, `security/`) and `src/features/`. No third top-level source package.
3. Every bounded context discovered in the legacy blob becomes one feature folder with the §2/§3 shape and **a single aggregate root per feature**, with contained children per §12.1.
4. Every legacy function that mutates state moves to `domains/<root>.py` (no `ctx`).
5. Every legacy function that calls an external service (HTTP, SMTP, S3, vendor SDK, queue enqueue, scheduler, payment gateway, etc.) and composes ≥2 operations moves to `usecases/<root>.py`.
6. Every FastAPI / Flask / Django / WSGI / ASGI route in the legacy code moves to `adapters/http.py` and is rewritten as the §10.1 shape (≤15 lines, calls one usecase).
7. Every schedule / cron / queue / background-worker entry moves to `adapters/job.py` and is rewritten per §10.2.
8. Every ORM / SQL / persistence primitive that the legacy blob hand-wrote is replaced by a SQLAlchemy `Base` row in the feature's `domains/model.py` (`tenant_id` is added on every root per §12.1).
9. Every `dict[str, Any]` data shape the legacy code passed around is replaced by a Pydantic model (adapters) or an anemic ORM row (domains) or a typed internal DTO (`usecases/model.py`). No dicts cross layer boundaries.
10. Every `raise SomeError(...)` site that the legacy code wrote is either (a) rewritten as a `domains/<root>.py` operation (raises a domain error), (b) removed and the orchestrator returns `None` (if it's a recoverable domain failure), or (c) re-raised as `ExternalServiceError` (if it's a wrapper around a vendor call).
11. Every log line is bound via `app.observability.bind_log_context` (§21). No bare `print`, no bare `logging.info` in `domains/`.
12. Every cross-feature reference in the legacy code goes through the §11 grep-clean form: `from features.<other>.domains.<root> import <operation>`.
13. `alembic/versions/` has one migration per shape change (root added, child promoted to PK = FK, `tenant_id` column added, etc.), each referencing the row class from `features.<owner>.domains.model` per §25.3.
14. `tests/features/_architecture/` contains executable checks for §5, §6, §8, §9, §10, §11, §12.1, §28 — every one of which passes against the new code.

**Discovery heuristics** the agent uses *during* the refactor (starting points when reading the legacy blob, not final rules):

1. **Find SQL strings.** `grep -rEn 'SELECT|INSERT|UPDATE|DELETE|CREATE TABLE'` against the legacy blob yields the persistence surface. Each distinct table-shaped string is a candidate row.
2. **Find table create statements / migration files.** Anything resembling `CREATE TABLE foo` or `migrations/0xx_add_foo.sql` defines row shape directly.
3. **Find `user_id`, `org_id`, `workspace_id`, `tenant`, `account_id`.** Whatever the legacy code calls the tenancy axis, that string maps to `tenant_id` in the refactored code.
4. **Find `requests.post|get|put|delete`, `httpx.`, `urllib`, vendor SDKs.** Each call site is a client boundary (`app/clients/`).
5. **Find `setInterval`, `schedule.every`, `@app.task`, `cron`, `add_job`, `enqueue`.** Each is a queue / scheduler entry (`adapters/job.py`).
6. **Find FastAPI / Flask / Django route decorators.** Each is an adapter entry.
7. **Find function names that look like orchestrators** (`process_*`, `handle_*`, `dispatch_*`, `run_*`, `sync_*`, `reconcile_*`, `bootstrap_*`, `setup_*`) — these become `usecases/<root>.py` orchestrators.
8. **Find function names that look like operations** (`*_by_id`, `find_*`, `get_*`, `create_*`, `record_*`, `apply_*`, `update_*`, `delete_*`, `bulk_*`, `list_*`, `count_*`, `search_*`) — these become `domains/<root>.py` operations.
9. **Find clusters of operations that share a SQL target.** A cluster of `*_foo` functions that all touch `foo` is the candidate aggregate root. Pick the function that **creates** a `foo` (smallest argument set, inserts a row) — that's the invariant root for the cluster.
10. **Read tests if they exist.** Test names like `test_create_foo`, `test_foo_by_id` reveal the intended root.

**Inline invariants during the refactor**

- Every public function written moves into exactly one layer slot from §7. If it fits more than one, the boundary breaks — pick the lowest layer its signature allows (a `db_op(session)` goes to `domains/`, never to `usecases/`, never to `adapters/`).
- The legacy code's `dict[str, Any]` cross-layer shapes are **forbidden in the new code**. Every dict-crosses-boundary site becomes a typed model first.
- The refactor is a series of mechanical commits: (i) introduce `src/app/{errors,request_context,db,...}` and a single empty feature shell with the §26 folder scaffold; (ii) move one legacy function at a time into the correct layer; (iii) once the legacy blob is empty, delete it.
- After each layer shift, run the §28 audit on the affected feature. Drift count must reach zero before the next shift starts.
- Two legacy functions that share a `tenant_id` (or its legacy equivalent) and that pass the same `dict` shape between them belong to the same feature. When in doubt, follow the file: a legacy module name (e.g. `app/billing.py`, `app/orders.py`) is the strongest signal of an intended feature split.
- The legacy code's helper functions (`make_dict`, `to_response_dict`, `safe_str`, `serialize_X`) become one of four things in the new code: (a) a private helper in `domains/<root>.py` (`_-prefixed` per §8), (b) a public operation (rename to `<verb>_<noun>` per §5.1), (c) a public orchestrator (rename to `<verb>_<noun>` per §5.2), or (d) deletion (if the new typed boundary makes it obsolete).

**Output check (run after the refactor, before declaring done)**

- `ls src/` shows exactly `app/` `features/`. No `src/utils/`, `src/lib/`, `src/common/`.
- `find src/features -type f -name '*.py' | wc -l` matches the per-feature budget (6 files per feature: 3 layers × `__init__.py` + the layer file + `model.py`, per §3 — but note that all four `__init__.py` files per feature are empty, contributing 0 lines). Larger numbers are acceptable when split folders exist per §4.
- The §5.1 / §5.2 verb-set greps pass against the new code.
- `grep -rEn 'raise (NotFoundError|ConflictError|ValidationError)\(' src/features/*/usecases/ --include='*.py' | grep -v '/adapters/'` is empty.
- `grep -rEn '^from features\.[a-z_]+\.usecases ' src/features/` is empty.
- `find src/features -name '*.py' -exec wc -l {} + | awk '$1 > 800 {print}'` is empty.
- `grep -rEn '@(property|validator|classmethod|staticmethod)' src/features/*/domains/model.py` is empty.
- `grep -rEn 'class .*\(Base, ?TenantOwnedMixin\)' src/features/*/domains/model.py` returns one row per feature (or N rows for N peer aggregates per §3.4) — and every other `class.*\(Base\)` in `domains/model.py` is a contained child per §12.1.
- The legacy blob (the 10 000-line file at the start) no longer exists in `src/`. It is deleted; its history lives in git.
- `pytest -q` is green.

The agent reports **PASS** only when every check above is green. The agent reports **PARTIAL** only when a documented exception (a greenfield feature not yet implemented, a vendor client not yet built) is open; PARTIAL reports list the exception and the expected closure plan.

---

## 27. Where does this code go? — decision tree

```
Is this code SQL/SQLAlchemy/Redis/calculation with no framework dependency?
├── yes → Is it a single DB op that may raise?
│   ├── yes → features/<feature>/domains/<aggregate>.py
│   └── no  → features/<feature>/domains/<aggregate>.py  (helper, noun-phrase)
└── no  → Does it compose ≥2 operations or call an external client?
    ├── yes → Does its signature include RequestContext?
    │   ├── yes → features/<feature>/usecases/<aggregate>.py
    │   │         ├── if it composes a peer root in the same feature → also allowed (§3.5)
    │   │         └── if it composes a contained child → operation lives in domains/<root>.py; the orchestrator only calls it
    │   └── no  → Re-check: if it has a session, it might still belong in domains/.
    └── no  → Is it a framework boundary?
        ├── HTTP route        → features/<feature>/adapters/http.py
        ├── Queue handler     → features/<feature>/adapters/job.py
        ├── FastAPI app glue  → app/api/
        ├── External client   → app/clients/<capability>/<vendor>.py
        ├── DB plumbing       → app/db/
        ├── Settings/infra    → app/settings.py, app/infrastructure.py
        ├── Logging/signing   → app/observability/
        ├── Encryption        → app/security/
        ├── Error class       → app/errors.py
        └── Don't know        → re-read §7 and §8.
```

**Refactor branches (re-shape, not initial placement)**

- If a row was a peer but is actually a contained child → §26.10 Refactor B.
- If a peer root needs to be added → §3.4 (new file pair) and §26.10 Refactor D.
- If a file exceeds 800 lines → §4 and §26.10 Refactor A.
- If `usecases/<root>.py` exceeded ~50 lines on a single SQL sub-step with no `ctx` → §26.10 Refactor C.
- If the codebase is a dict-soup monolith (no layers, no domain classes, dict-everywhere) → §26.10 Refactor E (green-field scaffold).

**Final tie-breakers**

- If a helper takes a session, it's an operation, not a helper. Promote it.
- If an orchestrator has no `ctx`, it's probably an operation. Rename and move.
- If an operation calls another operation, split or fold.

---

## 28. Audit — what the validator produces

The validator (an AI agent or a human running through this doc) produces one report per feature in this exact shape. Anything else is noise — delete it.

> **Template — the validator substitutes `<feature>` with the feature folder name and emits the block below at peer-level (same depth as the `## 1.`–`## 27.` sections above).** The block is a *template literal*, not a real section heading.

```text
## Audit — features/<feature>

### Files
- adapters/__init__.py — present and empty (0 bytes)
- adapters/http.py — present
- adapters/job.py — [present | missing] (or "empty stub")
- adapters/model.py — present
- domains/__init__.py — present and empty (0 bytes)
- domains/model.py — present
- domains/<root_1>.py — present
- domains/<root_2>.py — [present | missing]   ← one per root, see §3.4
- ...
- usecases/__init__.py — present and empty (0 bytes)
- usecases/model.py — present
- usecases/<root_1>.py — present
- usecases/<root_2>.py — [present | missing]   ← one per root, see §3.4
- ...

### Mechanical checks
| Check | Result |
|---|---|
| Folders + files match §2 / §3 | ✅ / ❌ |
| Every `__init__.py` under `src/features/<feature>/**` is empty (0 bytes) | ✅ / ❌ |
| Multi-aggregate feature shape: one `domains/model.py`, one file pair per root, no `domains/<root_a>.py` reaching into `<root_b>` (§3.4) | ✅ / ❌ / n/a |
| Cross-root composition only in `usecases/`, never in `domains/`; no `app.clients.*` chained through another orchestrator (§3.5) | ✅ / ❌ / n/a |
| Operations verb-led from §5.1; orchestrators from §5.2 | ✅ / ❌ |
| DB-touching operations use a closed prefix from §5.3 (`get_*`, `find_*`, `list_*`, `count_*`, `create_*`, `record_*`, `update_*`, `apply_*`, `delete_*`, `reset_*`), with the documented failure mode per prefix | ✅ / ❌ |
| Operations signatures: `session + primitive values` only; orchestrators include `ctx` (§7) | ✅ / ❌ |
| Orchestrators never raise a domain error (§9) | ✅ / ❌ |
| Helpers are noun-phrase (§5.6) | ✅ / ❌ |
| HTTP handlers `http_<verb>`, job handlers `job_<verb>`, mirror the usecase (§10.3) | ✅ / ❌ |
| No framework imports (`fastapi` / queue framework) outside `adapters/` (§3) | ✅ / ❌ |
| No file under `domains/`, `usecases/`, or `adapters/{http,job}.py` exceeds 800 lines (§4) | ✅ / ❌ |
| `domains/model.py` exists, is anemic (§6) | ✅ / ❌ |
| `adapters/model.py` has no `@validator` / invariant methods (§3.1) | ✅ / ❌ |
| `domains/` raise, never orchestrate (§8) | ✅ / ❌ |
| **`domains/` NEVER calls another `domains/` function** — no same-aggregate, no peer-root, no cross-feature; only `_`-prefixed private helpers in the same file (§8) | ✅ / ❌ |
| `usecases/` orchestrate, never raise (§9) | ✅ / ❌ |
| `adapters/http.py` / `adapters/job.py` call exactly one usecase each (§10) | ✅ / ❌ |
| No SELECT against another feature's entity (§11) | ✅ / ❌ |
| No `from features.<own_or_other>.domains.<aggregate>` import inside `domains/*.py` except `features.<own>.domains.model` (§11) | ✅ / ❌ |
| One raise site per error code (§11, §23.1) | ✅ / ❌ |
| No third-layer folder (§7) | ✅ / ❌ |
| `domains/` is data + invariants only (§6) | ✅ / ❌ |
| Aggregate composition: only roots inherit `TenantOwnedMixin`; 1:1 children have PK = FK, no own `id`; no child filtered by `tenant_id` directly (§12.1) | ✅ / ❌ |
| Multi-tenancy + observability + encryption hooks in place when optional subsystems are present (§15, §19–§22) | ✅ / ❌ / n/a |

### Drifts (only when a ❌ above)
For each ❌, one bullet, file path + line range + the fix:

- `src/features/<feature>/<file>.py:<line_range>` — what's wrong. Fix: do X.

### Sign-off
- Aggregates owned: <list>
- Aggregates consumed cross-feature: <list>
- HTTP routes: <list of http_*>
- Queue tasks: <list of job_* with (queue, task_kind)>

Status: PASS / FAIL.
```

That's it. No drift-and-fix essays, no discovery checklists, no per-rule narrative — the Files + Mechanical checks tables are the audit. Drifts are only there when something failed. If everything's ✅, the audit is one line: **Status: PASS**.

---

## 29. Appendix — quick checklist for the agent

When scaffolding a new project, the agent must produce, in order:

1. Top-level folders (`src/{app,features}`, `tests/{app,features}`, `alembic/`).
2. `app/` files (`errors`, `settings`, `infrastructure`, `request_context`).
3. `app/db/` (`Base`, mixins, `session_manager`, `errors_translate`, `hooks`).
4. `app/api/` (`main`, `router`, `error_handlers`, `health`, `model`, `middleware/*`).
5. `app/clients/` placeholders for each capability needed.
6. `app/observability/`, `app/security/`.
7. `app/queue/` if async work is needed.
8. First feature: `features/<bounded_context>/` with the three layers, the four empty `__init__.py` files, and `app/api/router.py` importing the routers directly from each feature's `adapters.http` submodule.
9. First migration: an initial schema that the first feature's `domains/model.py` rows would create.
10. `tests/features/_architecture/` with the executable grep checks from §5, §6, §8, §9, §10, §11.