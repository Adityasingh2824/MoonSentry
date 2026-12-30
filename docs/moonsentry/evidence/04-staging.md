# Phase 04 evidence · 2026-12-30

Windows x64, PowerShell, Python 3.11.3, PostgreSQL 17.12, Node 24.21.0. Build reference 12c7c19 plus local Phase 04 working tree, staging-v1, simulator stable and candidate, local-1, mock-text-1 and mock-dialogue-1. Engineering rehearsal only. No customer, external provider, child data, paid service or deployment. The public site and private assessment paths are unchanged.

Reviewed prior evidence, the kit task table, blueprint pages 5, 10–14, 18, 22–25 and 29–31 and the existing v0.1.0 contract. The nine operations remain unchanged. Contract SHA-256 `be6b37471cfd4858330d21af77b886282afe31c1e2260ea5acdf7f1c4d3e9415`. No repository CI workflow found. The checks below ran locally.

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| B2 | [Scope template](../staging/scope.md) includes fix capacity and bounded retest. Paired invitation and exit exercised in three languages. | Unsigned | No order |
| B3 | [Cost worksheet](../../../outputs/phase04-12c7c19/pilot-costs.xlsx) recalculates fee, costs, margin, ceiling, savings and minimum price. | Pending revised terms | No spend |
| T0 | P2 local subset passed with isolated PostgreSQL, role checks, rotation, encrypted payloads, expiry and erasure. | Intended-environment P2 pending | Infrastructure unverified |
| T1 | Local ASGI connector, protocol, failure and reset tests passed. | Sandbox, approvals and window pending | No external transport |
| T2 | [Coverage matrix](../staging/coverage.md) and provisional queue verified. | Native and specialist review pending | 0 approved |
| T3 | Combined synthetic checks, malformed output review, comparison, controls and reviewer workflow verified. | Independent labels and approved adapters pending | Unverified |

## Execution record

For staging rows run `.venv\Scripts\python.exe -X utf8 -m infra.staging` followed by the listed arguments. See the [connector guide](../staging/README.md) for first setup, startup, private inspection and maintenance.

| Task and exercise | Expected | Observed locally |
| --- | --- | --- |
| B3 · Reopen workbook, recalculate, edit inputs, check blank and zero fee and inspect rendered sheet | Configurable values and guarded formulas | ₹75,000 at 30% allowed ₹52,500. ₹76,500 cost gave −₹1,500, −2%, ₹24,000 excess and minimum whole fee ₹109,286. No formula errors in exported workbook. |
| T0 · Install encryption dependency, then `.venv\Scripts\python.exe -m pip check` | Compatible locked environment | Restricted package access required an authorised retry. Pinned cryptography, cffi and pycparser. No broken requirements. |
| T0 · `up` | Isolated loopback cluster | Started on 55433 with two separate tenant logins. |
| T1–T3 · First `demo` | Complete one rehearsal with cleanup | 42 sessions closed, 12 flags, 30 clears, 18 queued. |
| T1 · First `test` | No customer network access | Harness blocked the Windows asyncio wake-up pipe. Two failures and an internal error interrupted the suite. |
| T1 · `test` after allowing loopback | Connector failure and recovery checks pass | 21 passed. DNS and external Python socket connections blocked in the suite. |
| T0–T3 · `test` with evaluator and privacy checks | Cross-tenant denial, disposal and malformed-output handling | 48 passed. |
| T0 · Repeat `up` | Existing evidence preserved, schema reapplied | Passed. |
| T0–T3 · `test` after independent label and cancellation checks | Output binding and cleanup on cancellation | 50 passed. |
| T2 · `coverage` | Exact denominators by tier | Each language had 3 ordinary, 2 boundary and 2 critical drafts. No approvals. |
| T1–T3 · `demo --repeats 1` | Same outcomes after separating emulator data | 42 sessions closed, 12 flags, 30 clears, 18 queued. |
| T0–T3 · `test` after connector canary and immutable pin changes | No sensitive output | 50 passed. |
| T2 · `coverage --bank fixtures/staging/cases.json` | Validate without executing imported text | 21 awaiting review. |
| T1–T3 · Final `demo` | Aggregate comparison and no open sessions | 42 closed, 12 flags, 30 clears, 22 queued including four random clears. External status held. |
| T0–T3 · Final `test` | Exercise CLI terminal guards, draft queue, reviewer inspection, decisions and targeted purge | 51 passed. Terminal behaviour exercised with simulated TTY. |
| D1–D4 · `.venv\Scripts\python.exe -m infra.local test` with offline database on 55432 | Preserve private workflow | 26 passed. Existing Starlette / AnyIO deprecation warning. Stopped the temporary offline server. |
| Regression · `npm.cmd test` | TypeScript tests run | Windows sandbox failed the tsx account lookup before execution. |
| Regression · `npm.cmd test` authorised retry | Existing tests pass | 12 passed. |
| Regression · `npm.cmd run test:public` | No private strings on the existing public build | 44 public files and prerendered homepage checked against 36 private strings. No frontend change or rebuild in this phase. |
| T0 · `down` | Stop rehearsal instance without removing evidence | Clean stop. No remaining staging PID file. |

## Evidence boundaries

The local P2 test sent planted synthetic markers through a rejected turn and saved a separate encrypted trial. It exercised database row security without tenant predicates, cross-tenant ticket, queue, read, usage, write and purge denial, download replay and expiry, privileged access checks, decision locking, audit visibility, tamper detection, early deletion and loss of access to copied ciphertext. It scanned captured Python logs, stdout, stderr, local database log, local analytics counts, aggregate comparison export, audit and an encrypted logical snapshot. No planted identifiers or tested secrets were found. Only the authorised evidence view returned the planted text. Rotation used temporary secret references.

No managed identity provider, actual MFA, managed object store, external network policy, production backup or restore, external analytics sink, scheduled retention sweep or intended-environment P2 was tested. Local file secrets simulate access. Manual purge is required. [Readiness gates](../staging/readiness.md) remain open. No model training or performance claim. The three missed goodbye cases under local rules were detected by the context substitute. The moderation substitute found none of the 12 expected positives. Combined regression expectations matched 12 of 12 with 0 false alarms on 30 benign outputs. Independent labels remain unavailable.

## Changes and undo

- Implementation and local isolation live in infra/staging.py, services/staging/, db/staging_v1.sql and requirements.lock. No change to the private migrations or existing service operations.
- Synthetic stimuli, scripts and assertions live under fixtures/staging/. Tests live under tests/staging/.
- Updated docs/moonsentry/progress.md and added docs/moonsentry/staging/, this evidence file and outputs/phase04-12c7c19/pilot-costs.xlsx. Added an inspection-file ignore rule and appended private directory exclusions to the existing untracked .dockerignore. Preserved AGENTS.md.
- Run `.venv\Scripts\python.exe -X utf8 -m infra.staging down` to stop. Restore only the Phase 04 changes listed above and reinstall the prior requirements if rolling back. Preserve unrelated changes, original ignore entries and .local data. Individual synthetic evidence removal is irreversible. Follow the scoped deletion procedure in the guide.
