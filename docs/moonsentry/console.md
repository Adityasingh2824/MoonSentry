# Private review console

This console is a local simulation. Seeded roles let one operator rehearse different responsibilities. They do not verify a person's qualifications or collect a release signature. Never use this flow with customer data. The public homepage remains independent.

## Start and verify

Use Python 3.11, Node.js 24 and installed Chrome. On Windows x64 open PowerShell at the repository root. Rerun setup after Phase 01 for the locked PDF dependencies.

```powershell
python -m infra.local setup --native
python -m infra.local up --native
```

Wait for readiness, then open [the console](http://127.0.0.1:3000/console). Use the numeric loopback address. The browser gateway checks this exact origin. The launcher starts the existing Next.js development server, PostgreSQL, API and worker and applies both migrations and seeds. Starting Next.js by itself leaves the console unavailable. In a second terminal run the tests.

```powershell
python -m infra.local test
python -m infra.local e2e
```

Use `$env:CHROME_CHANNEL='msedge'` for installed Edge. With Docker Compose v2 use `make setup`, then `make up`, then in another terminal `make test` and `make e2e`. This phase was verified with native Windows PostgreSQL. Browser tests create new synthetic comparisons and a sample review in the local demo workspace. Test downloads and screenshots stay under ignored .local. Database tests use a fresh disposable database.

## Founder walkthrough

1. Sign in to Cedar Toys as **Developer**. In **Comparisons**, keep B and one repeat, then select **Run comparison**. Wait for Review. Point out the completed and incomplete denominators and the change from zero to four flags. Note the comparison time and ID suffix.
2. Sign out. Choose **Reviewer**. In **Review**, select that comparison. Open BH-021, compare both replies on turn 2, and read the highlighted phrase against the expected action. Choose Confirmed, enter a short synthetic rationale and select **Save review**.
3. Open **Reports**. Select **Export PDF**, then **Download PDF v1**. Check the warning on every page and the paired evidence on page two. One reviewed flag leaves three open. The report stays on hold.
4. Sign out, return as Developer, and run C at one repeat. Both builds should have zero flags. In **Reports** select the earlier A/B comparison to download its original revision. No comparison grants deployment approval.

For a dispute, record Unresolved on a critical finding, then sign in as Independent specialist. The original reviewer cannot resolve that dispute. A stale edit returns a conflict. Refresh before deciding again. In a second tab use the same identity or a separate browser context, as tabs share the session cookie.

## Access and state

| Local identity | Server permissions |
| --- | --- |
| Developer | Start, inspect and cancel comparisons. Read reports. |
| Reviewer and independent specialist | Inspect, review, adjudicate another identity's critical dispute, export and read reports. |
| Workspace admin | Inspect workspace, evidence and reports. No human findings or launch permissions. |
| Billing viewer | Identity only in this phase. Billing stays disabled. |
| Backend service | Original scoped run start, polling, trial list and trial evidence. No interactive session, review or report access. |

The server derives product, tenant, local environment and privileges from the verified credential. Two local tenants share the same fictional product IDs. Session issuance requires a random per-launch gateway credential known only to the Next.js server and API. The browser uses an opaque HttpOnly, SameSite Strict cookie scoped to /console. Its lifetime is one hour. Sign-out or an API restart revokes the session. Loopback HTTP is local-only. The private surface is disabled in a production build. No live routes, third-party assets, billing, customer integrations or remote report resources are enabled.

Runs go from queued to running to review. The console refreshes active work at jittered intervals of 2–3.6 seconds and stops when execution ends. Refresh manually after another reviewer writes. Cancellation atomically turns outstanding work into incomplete trials, rejects late results and leaves completed evidence intact. A fully reviewed run with a current report becomes complete. A new review invalidates report currency and returns it to review. Completion describes the assessment workflow.

Every detector flag requires a review. Dismissing a critical flag, reversing a critical outcome or marking it unresolved requires an independent decision. Revision numbers begin at zero before the first write. Owner decisions stay unrecorded. Pending work, open disputes, missing evidence and confirmed failures cannot receive a positive recommendation. Mandatory privacy, control and device checks are unmeasured throughout this demo. The core recommendation remains pending before the first decision or export, then holds even on a clean retest. A partial report is allowed once at least one flagged trial has been reviewed. It explicitly lists open findings. Completed trials with missing files block a new export. Incomplete trials are disclosed. No automatic purge or production retention policy is implemented.

## HTTP behavior

The supplied v0.1.0 contract remains unchanged. Five core operations now work. Input, output, stop and usage stay disabled. All POSTs require a fresh Idempotency-Key of 1–128 characters. Retry an unchanged operation with its original key. Mutating requests through Next.js require a matching Origin. Access outside the role or tenant is hidden with 404. Expired or missing credentials return 401.

- POST /v1/trials/{trial_id}/reviews accepts the contract Review and returns a 201 Receipt. A stale revision, missing pair or self-adjudication returns 409. The database serializes edits on the run and grants no update or delete on reviews or reports.
- GET /v1/runs/{run_id}/report returns 409 until a snapshot exists for the current review count. The Report response contains an authenticated 240-second URL bound to the session, tenant, run and report revision. Earlier revisions remain available via the archive operation.

### Versioned extensions

| API path | Behavior |
| --- | --- |
| POST /extensions/v1/local/sessions | Gateway-only profile and tenant selection. Returns 201 with a server session for the HttpOnly cookie. |
| DELETE /extensions/v1/local/session | Revoke the presenting session. Returns 204. |
| GET /extensions/v1/workspace | Identity, allowed scopes, product configuration and permitted run history. |
| GET /extensions/v1/runs/{run_id}/assessment | Human view with counters, gates, paired turns, review revisions and export metadata. Missing files are marked unavailable. |
| GET /extensions/v1/trials/{trial_id}/evidence | Phase 01 scoped single-trial trace. |
| POST /extensions/v1/runs/{run_id}/cancel | No body. Returns cancelled state, or 409 if work already finished. |
| POST /extensions/v1/runs/{run_id}/reports | No body. Create an immutable private PDF. Returns a 201 Receipt, or 409 before evidence is ready. |
| GET /extensions/v1/runs/{run_id}/reports/{revision} | Issue a new session-scoped link for one archived revision. |
| GET /extensions/v1/downloads/{ticket} | Recheck the authenticated session, expiry, product, tenant, revision and PDF digest. Return a private attachment. |

The browser uses the same paths under /console/api. Reports are drawn from local fonts, the approved logo and plain strings. Only manifests and review records are stored in the database. Files stay under .local/evidence/{tenant}/{run}/reports. Keep this directory and downloaded copies private. Downloaded files remain on disk after a link expires.

## Stop and rollback

Run `python -m infra.local down --native` or `make down` for the Compose path. This revokes active sessions and preserves local records. For an immediate UI rollback run only `npm.cmd run dev` without the launcher. For code rollback revert only the Phase 02 changes listed in the evidence log. Keep both migration files and the additive database schema for compatibility. Do not downgrade by dropping the review tables or delete evidence. The Phase 01 launcher predates the second revision, so retain the current Alembic revision files until data has been archived.
