# Hosted synthetic testing

The release candidate runs synthetic comparisons only. The native staging profile and container definitions reuse the existing FastAPI routes, PostgreSQL queue, reviewer decisions and PDF renderer. The hosted operator page lives at `/operator` on the same HTTPS origin as the API. The existing public site and local fixture console remain on their existing paths.

## Environment inventory

| Profile | Identity | Database | Object and key authority | Service ingress |
| --- | --- | --- | --- | --- |
| Local legacy | Local fixture credentials | `moonsentry` on port 55432 | Existing local evidence | Existing loopback tools |
| CI rehearsal | CI-specific signed test assertions, cookies and key namespace | `moon_ci` cluster on port 55434 with its own owner and application secrets | `ci` namespace with separate keys | `https://127.0.0.1:8444` |
| Staging rehearsal | Staging-specific signed test assertions and separate secrets | `moon_staging` cluster on port 55435 with an environment marker and tenant RLS | `staging` ciphertext, per-run keys and deletion markers | `https://127.0.0.1:8445` |
| Intended production | Separate trusted issuer/JWKS, `moonsentry-production` audience, privileged MFA claims and named operator | Private `moon_production` database, verified TLS and dedicated credentials | Separate restricted encrypted evidence volume and non-rollback key/deletion authority | Named account, region, endpoint, gateway and TLS pending |

For configured sign-in, the trusted identity provider or gateway supplies a signed assertion with issuer, environment-specific audience, issued-at and expiry, stable subject, and a signed `moon_tenant` claim. Assertions expire within five minutes and can be exchanged once. Map verified MFA to `amr: ["mfa"]` for admins and reviewers. The database supplies the role. Persisted login sessions are HttpOnly and Secure, and mutations require the configured HTTPS Origin and a CSRF header. Scoped service keys only read run status, submit synthetic comparisons and trigger a schedule for their own product. Rate limits are per authenticated credential and per enrolled sign-in identity. Gateway-level abuse limits and real federation testing remain deployment prerequisites.

## Native staging walkthrough

From the repository root, install the locked dependencies and use the PostgreSQL 17 client tools. On Windows the earlier portable server distribution supplies `pg_ctl` and `initdb` but omits `pg_dump` and `pg_restore`. Put a complete PostgreSQL 17 `bin` directory on `PATH` or set `PG_BIN` to it. [PostgreSQL Windows distribution](https://www.postgresql.org/download/windows/)

```powershell
$py = '.venv\Scripts\python.exe'
& $py -m pip install -r requirements.lock
& $py -X utf8 -m infra.hosted init --profile ci
& $py -X utf8 -m infra.hosted init --profile staging
& $py -X utf8 -m infra.hosted migrate --profile staging
$env:HOSTED_BROWSER = '1'
$env:CHROME_CHANNEL = 'msedge'
& $py -X utf8 -m infra.hosted prove --profile staging
```

`prove` creates a fresh isolated database, enrols fictional roles, starts the HTTPS API and checks an A/B comparison with one flag. It interrupts the worker after a lease is claimed and recovers the same job. It rotates then revokes a service key, denies cross-tenant and cross-environment requests, approves a policy with a second identity, and runs A/C via a deduplicated CI event. The clock-driven schedule submits another A/C run. It also tests cancellation, the browser, a downloadable review, incident ownership, backup, restore and restricted rollback. The proof emits aggregate results under `.local/hosted/staging/proof-*/result.json`. Keep the surrounding dump, ciphertext and credentials private.

For an interactive staging run using the default local database, enrol fictional users and start the existing service on the operator path in separate terminals.

```powershell
& $py -X utf8 -c "from infra.hosted import configure; from infra.hosted_proof import onboard; onboard(*configure('staging'))"
& $py -X utf8 -m infra.hosted serve --profile staging
```

In another terminal, create a short-lived assertion in a private file, then paste it into the sign-in form at `https://127.0.0.1:8445/operator` using the local TLS certificate. The test harness trusts the local certificate explicitly. A general browser requires local certificate trust for this development site.

```powershell
& $py -X utf8 -m infra.hosted assertion --profile staging --tenant orchard --subject test-developer --file .local/hosted/staging/operator-once.txt
```

Start a comparison from the playground, refresh history, and open the flagged scenario. Sign in as `test-reviewer` with a fresh assertion to review the changed reply and export its PDF. `test-admin` can create products, revoke keys, propose policies and assign incident ownership. Issue or rotate credentials through the authenticated API and deliver the response through an approved secret channel. The browser UI displays key metadata and never embeds service credentials. Administrative onboarding for an intended environment runs `python -m services.hosted_provision enrol <tenant> <name> <role> --subject-file <private-subject-file>` with the operator's separate database identity. The first enrolment requires an admin.

## Versioned API extensions

These are under `/extensions/v1/hosted` unless shown otherwise. The v0.1.0 contract and existing review/report routes remain intact.

| Operation | Permission and behavior |
| --- | --- |
| `POST /session` | Signed assertion exchange with the exact Origin and `X-Moon-Login: assertion`. No fixture profile or password selection. |
| `DELETE /session`, `GET /workspace` | Authenticated human session. Mutations require `X-Moon-CSRF`. |
| `POST /products` | Admin creates a product with the dedicated synthetic suite, A/B/C builds and initial approved fixture policy. |
| `POST /playground` | Developer checks up to six explicitly fictional replies against an approved version. The endpoint returns matching turns and keeps no dialogue history. |
| `GET /keys`, `POST /keys`, `POST /keys/{id}/rotate`, `DELETE /keys/{id}` | Admin only. Token returned once at issue or rotation. Only its verifier is stored. Rotation revokes the old token in the same transaction. |
| `GET /policies`, `POST /policies`, `POST /policies/{version}/approve` | Scoped read, admin proposal, separate reviewer approval. An approved version is immutable. |
| `GET /runs`, `GET /schedules`, `POST /schedules`, `DELETE /schedules/{id}`, `POST /schedules/{id}/trigger` | History is product scoped. Developers manage schedules and service credentials trigger with an event ID. Duplicate events return the existing run. The worker scans due schedules and skips elapsed intervals rather than backfilling them. |
| `GET /incidents`, `POST /incidents`, `DELETE /incidents/{id}`, `GET /metrics` | Role-scoped incident ownership and aggregate operations. Closing an incident retains its record. Billing receives cost aggregates only. |
| `DELETE /runs/{id}/evidence` | Admin erases private objects and their per-run key after the run is terminal. The ciphertext and keys are bound to tenant, environment, run and object name. |

Human requests can select a product with `X-Moon-Product`. A service key's bound product takes precedence. Hosted PDF tickets are session-bound, single-use and expire after four minutes. Evidence objects expire after 30 days by default. `python -m services.hosted_provision sweep` applies the run retention cutoff and destroys expired keys. Keep the deletion authority available when restoring configuration or ciphertext, and never restore an older authority snapshot over the active one.

## Portable staging and promotion dry run

Prepare a private Compose environment file with `HOSTED_PROFILE=staging`, `HOSTED_IMAGE`, `HOSTED_OWNER_PASSWORD`, `HOSTED_APP_PASSWORD`, `HOSTED_IDP_ISSUER`, `HOSTED_IDP_ALGORITHM`, `HOSTED_ORIGIN`, `HOSTED_TLS_CERT`, `HOSTED_TLS_KEY`, `HOSTED_JWKS_FILE` and optional `HOSTED_PORT`. Make mounted TLS material readable to UID 10001. Use distinct Compose project, volumes, and secrets for CI and staging. Set `HOSTED_IMAGE` to the tested `repository@sha256:…` when a registry reference exists. For a local build, this sequence uses the local immutable image identifier with the build tag retained for inspection.

```powershell
docker build --file infra/hosted.Dockerfile --tag moonsentry-testing:0.6.0 .
docker image inspect moonsentry-testing:0.6.0 --format '{{.Id}}'
docker compose --env-file .local/hosted/staging.compose.env -f infra/hosted.compose.yaml config --quiet
docker compose --env-file .local/hosted/staging.compose.env -f infra/hosted.compose.yaml up -d --wait db
docker compose --env-file .local/hosted/staging.compose.env -f infra/hosted.compose.yaml run --rm migrate
docker compose --env-file .local/hosted/staging.compose.env -f infra/hosted.compose.yaml up -d --wait api worker
```

To reproduce the local content-addressed release, run `& $py -m infra.hosted_release --archive .local/hosted/testing-0.6.0.zip --manifest docs/moonsentry/hosted-release-0.6.0.json --proof <local-result.json>`. The manifest producer accepts `--metadata <buildx-image.json>` after an actual OCI build and records that digest.

The stage image and payload identity must match across migration, readiness, smoke and promotion. Require an observed OCI manifest digest, prior rollback digest, partner acceptance, on-call ownership, tenant and storage controls, hosted identity configuration and an authorised target before using the separate operator prompt. Configure protected environment `approved-testing-staging` and its service key before dispatching the CI comparison. The workflow verifies and builds artifacts without publishing or deploying them.

## Recovery and responders

- **Queue age and incomplete work.** Engineering checks database readiness, the oldest pending job, leases, retries and incomplete status. Stop new submissions if queue age exceeds 60 seconds and keeps rising. Recover the same run after a lease expires and reconcile counts before reopening it.
- **API errors, latency and reports.** Support assesses a proposed five-minute error-rate alert over 1% with at least 20 authenticated requests. Engineering checks export failures, the private store, and API p95. The proposed monthly availability objective is 99.9%. The current authenticated-request aggregates are in-process and reset on restart. Wire alerts to the intended monitoring sink and establish traffic baselines before applying these objectives.
- **Key or evidence incident.** Security revokes the affected key immediately, replaces it through the secret channel, and verifies the old key returns 401. Privacy owns evidence access and deletion, while support records the incident owner. Pause delivery and preserve only authorised evidence. Do not copy transcripts into logs or incident tickets.
- **Backup and recovery.** Stop writes to the restored target. `& $py -m infra.hosted backup --profile staging --file .local/hosted/staging/backup.dump` creates a PostgreSQL archive. `& $py -m infra.hosted restore --profile staging --file .local/hosted/staging/backup.dump` restores into a new database, invalidates all restored service keys and sessions, clears tickets, and disables schedules. Verify identity enrolment against the current directory before serving. Ciphertext may be recovered from a separate encrypted backup, but the non-rollback deletion authority must remain authoritative. Exercise deletion of previously erased and restored live evidence before reopening. Target RTO is one hour and target configuration RPO is 15 minutes. The local drill measures only its own snapshot and recovery interval.
- **Rollback.** Pause new runs and stop workers. Keep compatible schema `0003_hosted`. For a local containment test restart the candidate with `HOSTED_ADMIN_ENABLED=false` to disable hosted administration and scheduled claims while preserving core access. For a previously deployed compatible image set `HOSTED_IMAGE` to its approved digest and recreate only `api worker` with `docker compose --env-file .local/hosted/staging.compose.env -f infra/hosted.compose.yaml up -d --wait --no-deps api worker`. Recheck readiness, account boundaries, and a seeded synthetic comparison. Then reopen only after the incident owner approves. `& $py -m infra.hosted down --profile staging` and `--profile ci` stop the native clusters while preserving data.

Cost planning assumes one small API process, one worker, one separate private PostgreSQL instance, 30-day encrypted object retention, backup storage and alerts. Provider quotes, storage growth, support coverage, egress and restore throughput remain pending. Local testing uses zero paid model calls and costs INR 0 in external services. Customer delivery costs and the recurring offer remain as separate Phase 05 planning records.
