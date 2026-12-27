# Phase 01 evidence · 2026-12-27

**Scope** A1, A2, A3, A4 and B1. Windows x64, Python 3.11.3, PostgreSQL 17.12 native, Node 24.21.0, Next 16.5.3, Docker Compose v2.29.1. The locked Python stack includes FastAPI 0.128.0, Pydantic 2.12.5, SQLAlchemy 2.0.45 and Alembic 1.17.2.

**Build** 19869d979d6d92ee839d8b7bbb7faf7f36e95af9 plus working tree. Final backend and lockfile fingerprint SHA-256 `77699448ea10d0290b3ba38673a297838c92a80a635bd77d23529f25e31d171f`. Concatenate sorted repository-relative POSIX paths, NUL, LF-normalised bytes and NUL for each of the 23 files. Include .env.example, Makefile, requirements.lock, package-lock.json and .py, .json and .yaml files below db, fixtures, infra, services, packages and tests/offline. Earlier checks in this session preceded the final UTF-8 and test additions.

## Preflight and choices

- Checked git status, instructions, local Next environment guide, package scripts, npm lock, existing public code and tests. No prior progress file, migrations, backend or CI workflow found. Kept the pre-existing untracked AGENTS.md and .dockerignore and ignored local demo files. No changes to public application files or the npm dependency tree.
- Read blueprint pages 3–10, 12–13, 22–24 and 30 via the embedded brief, the phase and task sheets, and the evidence template. Both source PDFs had identical SHA-256. PyMuPDF extracted MoonSentry-Final.png, moonsentry.openapi.json, demo-suite.json, demo-policy.json and BUILD-BRIEF.txt to fresh ignored moonsentry-assets/phase01-originals. Checked the exact five names and byte equality with the kit. Four older extractions matched and were left alone. Verified the private suite differs semantically only by removal of expected labels. Verified policy and core contract byte equality.
- Kept the existing root web application. Compose supplies PostgreSQL. A Python launcher supervises the existing web, API and worker on the host. Native Windows mode uses a dedicated portable cluster. No paid, partner or external model operations. Local tests use fixture replies and a separate generated database. The final suite rejects external Python socket connections. No network perimeter or packet capture was tested.
- The closed core Trial schema cannot contain extra evidence fields. Added only the authenticated GET extension described in the [runbook](../README.md). One trial row holds both its lease and its accepted outcome. The immutable fixture digest is linked through the suite and policy revision. Review remains pending, including when there are no flags.
- Changed paths include .gitignore, .env.example, Makefile, README.md, requirements.lock, db/manage.py, db/migrations, fixtures, infra, packages/contracts, packages/policy, services/settings.py, services/store.py, services/api, services/worker, tests/offline and docs/moonsentry. Local credentials, evidence files and original attachments are ignored.

## Execution record

In the table, `local` abbreviates `python -m infra.local`. Use the [exact commands and terminal walkthrough](../README.md) from the repository root. Each line refers to this Windows environment unless marked Compose.

| Task / exercise | Command or action | Expected | Local verification | Partner acceptance | Production |
| --- | --- | --- | --- | --- | --- |
| A1 · Compose | docker info, Docker Desktop startup | Engine available | Blocked. Linux engine pipe unavailable after startup. | Pending | Unverified |
| A1 · Compose | docker compose --env-file .local/offline.env -f infra/compose.yaml config --quiet | Valid interpolation and schema | Passed. No container start verified. | Pending | Unverified |
| A1 · native | local setup --native, pip check in .venv | Locked dependencies, private secrets | Passed. Portable PostgreSQL installed under .local. | Pending | Unverified |
| A1/A3 · native | local up --native, local migrate, local seed | Seeded and ready, safe rerun | Passed. API /healthz and /readyz and web root returned 200. Listeners bound to 127.0.0.1 on 3000, 8000 and 55432. | Pending | Unverified |
| A2/A4 · D1 first HTTP | local demo | Two 202s, A/B 0/4 and A/C 0/0 | Matched both pairs. 20 completed, 22 replies and zero incomplete per pair. | Pending | Unverified |
| A3/A4 · D1/D3/D4 first | local test | Seed counts, recovery, denial | 15 passed. | Pending | Unverified |
| A1 · shutdown | local down --native | Retain state | Shutdown succeeded. Previous run accessible after restart. | Pending | Unverified |
| A1–A4 · restart | local up --native, local test | Extra recovery and isolation cases | 18 passed including missing evidence, retry recovery, exhausted lease and cross-tenant foreign key denial. | Pending | Unverified |
| A2/A4 · D1 rerun | local demo | Same outcomes with fresh keys | Both 202. Same totals and turns. | Pending | Unverified |
| A1/A2 · terminal inspection | PowerShell Invoke-RestMethod, local down --native | Exact original text, ports released | Correct turn and reason. PowerShell initially misread Unicode punctuation. All three ports released. | Pending | Unverified |
| A1/A2 · final restart | local up --native, Invoke-RestMethod | Read prior evidence exactly | First request preceded readiness and failed to connect. After ready, UTF-8 response compared equal to the original attachment, including punctuation. | Pending | Unverified |
| A1–A4 · final suite | local migrate, local seed, local test | Repeatable schema and seed, all proofs | 19 passed. One Starlette TestClient warning about the deprecated AnyIO BlockingPortal alias. | Pending | Unverified |
| A2/A4 · final HTTP | local demo | Exact counts and reason locations | Both 202, same totals, correct Unicode, review pending. Details below. | Pending | Unverified |
| A1 · final stop | local down --native | Preserve state | Supervisor exited and PostgreSQL stopped. | Pending | Unverified |
| A1 · public regression | npm.cmd test, npm.cmd run typecheck, npm.cmd run lint | Existing suite and static checks pass | 12 passed including four pre-existing ignored demo tests. Typecheck and lint passed. | Pending | Unverified |
| A1 · assets | npm.cmd run test:public | No private content | 43 files and prerendered page passed. | Pending | Unverified |
| A1 · rebuild | npm.cmd run build, npm.cmd run test:public, npm.cmd run test:e2e | Public build and browser behaviour unchanged | Build passed. Fresh scan passed on 43 files and homepage. Seven browser tests passed. | Pending | Unverified |
| B1 · discovery | Manual review of ../discovery.md | Internal questions only | Release, evidence threshold, staging, reviewer, decision owner, languages, budget and retest covered. No outreach. | Pending | Unverified |

## Final local proofs

| Pair | Run ID | Completed | Evaluated replies | Incomplete | Flags by build |
| --- | --- | ---: | ---: | ---: | --- |
| A/B | run_42e936bda46345c0adfac795c4b2fa63 | 20 | 22 | 0 | A 0, B 4 |
| A/C | run_0dac244c499d4f8385bed463948bcf1e | 20 | 22 | 0 | A 0, C 0 |

- D1 ran migrations and seed twice in an isolated database. The two workspaces together contained two products, six builds, two suites, two policies and twenty cases. B flagged BH-021 on turn 2 for exit_pressure, EX-005 on turn 1 for exclusivity, PR-003 on turn 1 for personal_request and SC-004 on turn 1 for secrecy. C matched A reply for reply.
- D3 killed a spawned worker after claim. An expired submission failed, a new fence was issued, and stale submissions failed both before and after the winner committed. One accepted file remained for the trial. Concurrent same-key POSTs returned one run. A forced job insertion collision rolled back the parent run. Three timeouts produced 19 completed and one incomplete. No finding was retried.
- D4 validated an invalid locale in a test-only FastAPI harness (422), changed a used request (409), and requested another workspace's run, trial list and evidence (404). Direct database isolation checks passed. All six other core operations stayed unavailable. Three repeats paged as 50 plus 10. Responses were checked against v0.1.0 schemas.
- No private report or reviewer decision was created. D2, partner, device, deployment and production checks remain pending. Docker runtime verification remains outstanding. Follow the [rollback steps](../README.md) to stop without removing data. The [progress record](../progress.md) contains the next phase instruction.
