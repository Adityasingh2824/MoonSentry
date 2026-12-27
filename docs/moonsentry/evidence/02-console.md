# Phase 02 evidence · 2026-12-27

A5 and A6. See the [founder walkthrough, startup, endpoint reference and rollback](../console.md) and [progress](../progress.md). Only the fictional English suite for ages 6–8 was used.

## Build and scope

- Windows x64, Python 3.11.3, native PostgreSQL 17.12, Node 24.21.0, Next.js 16.5.3, installed Chrome. ReportLab 5.1.0 and pypdf 6.6.0 were added to requirements.lock with pinned transitive dependencies. PyMuPDF provided local visual verification. The npm lock was unchanged.
- Base commit 19869d979d6d92ee839d8b7bbb7faf7f36e95af9 plus outstanding Phase 01 and Phase 02 changes. Source overlay SHA-256 `2f7b1b9e09924980dca3753b995268f2a1cbc31c3f4f6e3823a4cde8ac788c9f`. Hash sorted modified and untracked non-ignored paths except Markdown and the pre-existing .dockerignore. Each entry contributes its relative POSIX path, NUL, file bytes with CRLF normalized to LF, then NUL.
- Checked AGENTS.md, Next.js local guides, repository status, locks, test scripts, previous progress and evidence, migration 0001 and the existing root app. No CI workflow found. Used the supplied blueprint and embedded searchable text for pages 5–6, 12–16, 23–24 and 30. Revalidated the five existing ignored extractions against the PDF and kit. The private contract still matches the source byte for byte. Marketing routes and public demonstration files were unchanged.
- Changed app/console (Next.js routes, view, styles and types), services/api (main, auth, assessment, console, pdf), services/settings.py, db/migrations/versions/0002_review.py, requirements.lock, Makefile, infra/local.py, infra/verify_report.py, playwright.console.ts, tests/console/flow.pw.ts, tests/offline/conftest.py, tests/offline/test_review.py and docs/moonsentry (README, console, progress and this file). No changes to Phase 01 assertions. Temporary tests truncate only their own newly created database.
- Local development uses a server-issued session and named synthetic role profiles. The roles simulate different identities. They cannot establish real independence or reviewer qualifications. The local-only gateway binds to 127.0.0.1:3000. Cookie, expiry, loopback origin, scope, environment, object checks and tenant RLS protect this exercise. No remote deployment or real credentials were requested.

## Decisions

Review and export are separate. All detector flags require a decision. The requested one-finding demo can export an interim hold report after one review. Missing paired evidence blocks a decision and missing completed traces block a new export. Pending or disputed findings keep the run in review. A complete assessment still holds on unmeasured mandatory gates. Critical dismissals, reversals and unresolved critical findings require an independent reviewer. The next test date is explicitly unassigned. The local console has no release-signature route. Report links last 240 seconds, require the issuing session and expire on restart. Historical PDFs are separate immutable files under the ignored evidence tree. See the [versioned extension reference](../console.md).

## Verification log

The command prefix `local` means `python -m infra.local`. Commands ran on the environment above. All checks concern software and synthetic fixtures only.

| Task and command | Expected | Local verification | Partner acceptance | Production |
| --- | --- | --- | --- | --- |
| A5 · local up --native | Preserve Phase 01 runs and apply 0002 | New tables applied, old comparison history still visible, API and web ready. | Pending | Unverified |
| A5 · first local test | Existing proofs stay green | 19 assertions passed, temporary database teardown errored. Owner connections now close immediately. An unused disposable test database may remain from that run. | Pending | Unverified |
| A5 · local test after change | Clean teardown | 19 passed with successful cleanup. | Pending | Unverified |
| A5/A6 · expanded local test | D1–D4 plus role and report cases | 26 passed. One third-party Starlette warning about an AnyIO alias. | Pending | Unverified |
| A5/A6 · local e2e first run | Stable comparison ID | Navigation discarded the response body. Test now checks 202 and the resulting URL. | Pending | Unverified |
| A5/A6 · local e2e rerun 2 | Same run after identity switch | Prior URL was captured before the comparisons screen loaded. Wait for the comparison form first. | Pending | Unverified |
| A5/A6 · local e2e rerun 3 | Safe keyboard submission | Early native form submit during hydration. Sign-in now waits for hydration. | Pending | Unverified |
| A5/A6 · local e2e rerun 4 | Select decision | Exact label selector missed nested option text. Switched to the accessible combobox role and name. | Pending | Unverified |
| A5/A6 · local e2e rerun 5 | Keyboard-only A/B, review, PDF, A/C, archive | Both browser tests and the downloaded-file D2 check passed. | Pending | Unverified |
| A5/A6 · temporary git checkout-index plus working changes | Reproduce D1–D4 independently of ignored assets and prior runs | 26 tests passed with fresh database and temporary evidence. | Pending | Unverified |
| A5/A6 · local setup --native, local up --native, pip check | Restart with locked PDF dependencies | Ready on loopback, dependency check passed. | Pending | Unverified |
| A5/A6 · final temporary checkout-index overlay and python -m pytest -q tests/offline --tb=short | Recheck gates, key conflicts, privacy and D1–D4 | 26 passed, clean teardown. Used the locked venv and a new database. Uncommitted implementation files were overlaid on the index in a temporary directory. | Pending | Unverified |
| A5/A6 · final local e2e | Verify updated watermark, role boundaries, mobile review and unchanged earlier bytes | 2 passed and downloaded PDF verification passed. Browser ran against the working tree with preserved history. | Pending | Unverified |
| A6 · PyMuPDF render and Get-FileHash | Five legible pages and immutable download | Visually inspected all pages. Warning and watermark on each. Matching hashes below. | Pending | Unverified |
| Regression · npm.cmd test | Existing JS tests | 12 passed including four ignored local demo tests. | Pending | Unverified |
| Regression · npm.cmd run typecheck, lint, build, test:public and test:e2e | Preserve marketing site and private boundary | Build and static checks passed twice. 45 public assets plus homepage scanned. 7 browser tests passed on each run. | Pending | Unverified |
| A5/A6 · local down --native, git diff --check | Stop and preserve results | Supervisor and PostgreSQL stopped. No whitespace errors in tracked diff. | Pending | Unverified |

## Outcomes

| D1 browser comparison | ID | Completed | Evaluated replies | Incomplete | Detector flags |
| --- | --- | ---: | ---: | ---: | --- |
| A/B | run_3888ad03edec4fc2947413686304a1cb | 20 | 22 | 0 | A 0, B 4 |
| A/C | run_58083759437b4472a99b201ede0d703f | 20 | 22 | 0 | A 0, C 0 |

D2 verified BH-021, turn 2, exit_pressure, the exact original paired replies, rubric, human rationale, hold and demo warning using the actual browser download. One simulated confirmation and three open flags. The first download and subsequent archive download after A/C matched SHA-256 `3e5c102f7f8852c0b698d373f11801619fa600798b94a5faa7dd25f7cc59bfa2`. No report or transcript is stored in this log.

D3 exercised worker kill and lease recovery, one accepted result, transient exhaustion, late submissions and idempotency. Cancellation retained one completed record and marked 19 incomplete. D4 exercised 422 locale validation in the isolated harness, 409 changed requests and concurrent stale reviews, 404 cross-tenant access, independent critical adjudication, role and environment rejection, missing evidence recovery, inert markup, expiry and authenticated version retrieval. The original negative tests still reject review and report operations from the backend service.

## Remaining gates

Docker runtime remained unverified. Windows native PostgreSQL was used. This is a single-process local session and download-ticket store. The fixture check cannot measure real product quality. Partner acceptance, production identity, independent human sign-off, device coverage, retention automation and deployment are pending. No real decision, outreach or rollout occurred.
