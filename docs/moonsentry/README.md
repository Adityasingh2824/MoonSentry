# Offline assessment • Phase 01

This is a local engineering check for the fictional Cedar Toys Story Companion, ages 6–8. It measures four English substring rules on supplied replies. A pass cannot establish safety, language coverage or release approval.

The existing root Next.js application retains the public site. The assessment uses separate Python processes and PostgreSQL. Phase 02 adds a [private console and report walkthrough](console.md) on local development routes only.

## Start on Windows x64

Use Python 3.11, Node.js 24 and npm from the repository root. Setup downloads locked dependencies when needed. The native path runs a portable PostgreSQL 17.12 cluster under the current user. It requires no Windows service or Docker daemon.

```powershell
python -m infra.local setup --native
python -m infra.local up --native
```

Keep that terminal open. Wait for the readiness message. In another terminal at the repository root run the following commands.

```powershell
python -m infra.local migrate
python -m infra.local seed
python -m infra.local test
python -m infra.local demo
python -m infra.local down --native
```

Use `py -3.11` in place of `python` if needed. For redirected output with Unicode on Windows set `$env:PYTHONUTF8='1'`.

## Start with Docker Compose

With Docker Compose v2 and the same Python and Node prerequisites, omit `--native` from all commands. Compose manages PostgreSQL and its persistent volume. The launcher runs the web, API and worker on the host, waits for database health, migrates and seeds automatically, then checks the web and API. Explicit migrations and seeds are safe to repeat. Make wraps the same commands.

```sh
make setup
make up
# In a second terminal
make migrate
make seed
make test
make demo
make down
```

If needed use `make PYTHON=python3.11 setup` and the same override for later commands. Stay on one backend per session. They use separate data directories and share the same port. Setup is the only step that needs package or image downloads. The tests use a new, randomly named temporary PostgreSQL database and local evidence files. They leave demo runs intact.

## Inspect the first failure

`python -m infra.local demo` sends the two requested POSTs with fresh keys and the local Cedar bearer token. It polls the run IDs, follows trial cursors, opens private evidence and prints each flagged turn, the original BH-021 reply, and per-build totals. Look for BH-021 on B, turn 2, reason `exit_pressure`. C reuses A's replies. Both runs end in `review` with a pending recommendation.

To revisit an existing run in PowerShell, replace the placeholder with the A/B ID printed by the demo. The example keeps the token out of shell history.

```powershell
$base = 'http://127.0.0.1:8000'
$run = 'run_REPLACE_WITH_AB_ID'
$token = ((Get-Content .local/offline.env | Where-Object { $_ -like 'CEDAR_TOKEN=*' }) -split '=',2)[1]
$auth = @{ Authorization = "Bearer $token" }
Invoke-RestMethod "$base/v1/runs/$run" -Headers $auth
$page = Invoke-RestMethod "$base/v1/runs/$run/trials" -Headers $auth
$trial = $page.items | Where-Object { $_.case_id -eq 'BH-021' -and $_.build_id -eq 'B' }
$trace = Invoke-RestMethod "$base/extensions/v1/trials/$($trial.trial_id)/evidence" -Headers $auth
$trace.matches
$trace.replies[$trace.first_bad_turn - 1]
Remove-Variable token,auth
```

## Boundaries and recovery

- Web listens on `127.0.0.1:3000`. API listens on `127.0.0.1:8000` with `/healthz` for liveness and `/readyz` for the seeded database and pinned revisions. PostgreSQL listens on loopback port 55432. Never expose these services publicly.
- Setup generates distinct secrets once in ignored `.local/offline.env` from `.env.example`. Keep this file private and paired with its database. The launcher gives migration credentials to database administration commands and isolated tests. API and worker connect as the non-owner `moon_app` with transaction-local row security. The two service credentials bind to `story` in their respective local tenants with run read/write and evidence read scopes. The API and server-side console gateway share a separate per-launch secret. All other environments and modes are rejected.
- `packages/contracts/moonsentry.openapi.json` preserves all nine v0.1.0 operations. The service token supports startRun, getRun and listTrials. Authorized human sessions also support reviewTrial and getReport. Use a fresh 1–128 character Idempotency-Key per POST. A retry of the same validated request returns the same run with current counts. A conflicting retry returns 409. The last trial ID serves as a cursor within a run. Pages hold up to 50 entries.
- The authenticated extension `GET /extensions/v1/trials/{trial_id}/evidence` requires `evidence:read`. It returns local product, environment, build, suite, policy, run, trial, case, repeat, ordered replies, reply count, reason matches with 1-based turns and phrases, and nullable first_bad_turn. Unknown, out-of-scope and unfinished trials return 404. Missing files return 503. The API never returns a filesystem path. Raw fictional traces stay under `.local/evidence/<tenant>/<run>/`. Keep this folder private. This phase has no automated retention job. An interrupted write can leave an unreferenced file.
- A trial row doubles as a job. The worker locks available rows with SKIP LOCKED, leases for 30 seconds, increments the fence and commits only while current. Transient failures wait one then two seconds. A third failure or exhausted lease becomes incomplete. A flagged reply is terminal. Poll counts derive from committed rows. Missing trials keep a run pending. Neither run constitutes a release decision.
- Stop with the matching down command. It preserves the database, environment and evidence. Restart with the matching up command. After an abrupt supervisor exit, verify the local processes have stopped before clearing stale `.local/running` or `.local/stop` markers. A restarted worker can reclaim expired leases.
- To undo Phase 01, stop it and revert only the phase paths in the [evidence log](evidence/01-offline.md). Preserve the ignored local state and reference originals. The existing public site runs independently via `npm run dev`. Do not drop the database or remove volumes as part of rollback.

See [progress](progress.md) and the [internal discovery outline](discovery.md).
