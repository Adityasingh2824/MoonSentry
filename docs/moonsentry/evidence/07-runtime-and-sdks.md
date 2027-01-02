# Phase 07 evidence · 2027-01-02

Windows x64, PowerShell, Python 3.11.3, Node 24.21.0. Base `7ecef7de3b70dc0da59028f854365a7e79eb4aa3`. Local source and tests SHA-256 `5d8ff029d60527bf5775585475ada5eba160592964e74dd040dadc23542197e4` over the sorted direct files of runtime/ and tests/runtime/ using slash-separated relative path, NUL, LF-normalised UTF-8 text, NUL per file.

Read the Phase 06 evidence and progress first. Checked the agreement, repository instructions, installed Next.js data security guide, locks, migrations through 0003_hosted, workflows, task list, blueprint pages 3, 17–24 and 27–31 and public brief. Verified all five preserved attachment names and bytes against the PDF. The original nine-operation contract and reference still match at SHA-256 `be6b37471cfd4858330d21af77b886282afe31c1e2260ea5acdf7f1c4d3e9415`. No changes to public content, database, assessment permissions or dependency locks.

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| R1 | [Delivery diagram and demo](../runtime.md), customer permission before transcription, support before minimisation, text-only generation, synchronous clear | Customer permission, support ownership and exclusive output control pending | Hold |
| R2 | Standalone loopback listener, pinned synthetic two-role policy double, checks:write, input/output schema, stop 204, scope and expiry tests | Customer revision, scripts and real approval pending | Disabled |
| R3 | Python and TypeScript completed the same 49 vectors per SDK over HTTP, including concurrent starts and retry failures | Backend integration and revocation events pending | Unpublished, disabled |
| R4 | L1 simulator produced zero unexpected deliveries and no resumption after stop. L3 paused without model and pack and recovered in a new session. | Actual speaker, screen, accessibility, mute and reconnect witnesses pending | Hold |
| R5 | In-memory limits, idle and absolute expiry, lost cache, stop purge, capped AI flags and synthetic marker checks passed | Permitted context and retention scope pending | No live storage enabled |

### Changed paths

- `runtime/gateway.py`, `runtime/story.json`, `runtime/lab.py` implement the isolated service and synthetic provisioning.
- `runtime/sdk.py`, `runtime/sdk.ts`, `runtime/customer.py` implement server clients, local playback gate, reference backend and simulator.
- `tests/runtime/vectors.json`, `tests/runtime/client.ts`, `tests/runtime/test_clients.py`, `tests/runtime/test_gateway.py` cover both SDKs and the frozen contract. `.github/workflows/verify.yml` runs the suite with locked dependencies.
- `docs/moonsentry/runtime.md`, this record and `docs/moonsentry/progress.md` provide the handoff.

### Execution

[Exact launch commands, demo, physical protocol and undo](../runtime.md)

| Command or check | Expected | Observed |
| --- | --- | --- |
| `.venv/Scripts/python -m runtime.lab --synthetic` and `.venv/Scripts/python -m runtime.customer --adult-simulator --manual` | Separate launcher and backend, local mute before remote stop, no stale playback | Allow and both replacement paths, support callback, simulated Enter via stdin, failed offline notification, reconnect 204, two silent L3 outcomes and fresh recovery. Client file absent after graceful shutdown. Repeated automatically from an isolated five-file gateway directory. |
| `.venv/Scripts/python -m pytest -q tests/runtime` | No unchecked output, current permits only, no resurrection on retries | 68 pytest tests passed. Count includes 49 Python vectors, one Node runner asserting 49 identical vectors, one customer walkthrough and 17 direct tests. No difference from expected delivered lines or generation counts. Starlette emitted the existing AnyIO deprecation warning. |
| Gateway denial and privacy assertions within that suite | Bounded opaque state only, fail closed | Four concurrent requests produced one 200 and three 409 per check. Denied other tenant, product, key, scope, environment, self-review and changed digest. Production, staging, live and billing configurations rejected. Accepted 1,000 Unicode code points, rejected 1,001. Marker absent from inspected memory, error and captured logs. |
| Timing and recovery vectors | Retries keep original deadlines. No invented fallback. | Synthetic clocks verified 1,500 ms decisions, 30 s pending including in-flight expiry, 600 s idle and 1,800 s total. Reordered and replayed decisions, malformed payloads, withdrawn permission, bad signatures and stale packs failed closed. Stop required 204. No hardware timing measured. |
| `.venv/Scripts/python -m pytest -q tests/hosted` and `.venv/Scripts/python -m infra.local test --native` | Prior storage and assessment behaviour preserved | Hosted object test and 26 offline tests passed. Used the existing local PostgreSQL launcher with a disposable test database. Stopped the cluster afterwards. |
| `npm.cmd test`, `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd run test:public`, `.venv/Scripts/python -m pip check` | Static checks, locked environment and public gates pass | 12 existing TypeScript tests passed. Lint, types and dependency consistency passed. Existing 44 public files and prerendered homepage checked against 36 private strings. |
| `gitleaks dir runtime --redact --no-banner` and same command on `tests/runtime` | No credentials in new source | Local Gitleaks 8.28.0 reported no leaks in either directory. |

The initial walkthrough exposed an output request inheriting the stop type. Separated the schemas and verified both 200 decisions and 204 stops. The combined run initially exhausted one test credential's rate limit. Assigned separate synthetic credentials to the two clients, retained the limit and verified 429, stop access and recovery. Windows sandbox restrictions on tsx account lookup and PostgreSQL startup required the local tests to run with the user profile available. No remote CI, browser suite, burst or zone test was run for this phase.

### Decisions and gaps

The supplied contract contains no separate permit, tenant or pack fields. Trusted credentials pin the gateway context. Each SDK owns fresh session and turn tickets, one generation callback and one synchronous delivery. Only an identical retry can reconstruct an active decision. English has a tiny synthetic allowlist. Other valid locales pause. The approval and support adapters are explicit simulations. No customer approval, broad safety detection, multilingual validation or legal decision is implied.

**Live decision remains hold.** Physical L1/L3, real policy sign-off, permission and withdrawal wiring, provider and privacy review, production identity and key custody, regional TLS and operational ownership remain pending. No partner access, model traffic, public deployment, billing or publication. L2 and resilience work belong to Phase 08.

### Next instruction

> Read docs/moonsentry/progress.md and docs/moonsentry/evidence/07-runtime-and-sdks.md. Apply the working agreement and implement only MoonSentry-Kit-v2/phases/08-billing-and-launch.md (M1–M3 and G1–G4). Use the local synthetic gateway, both SDKs and a local payment test double. Preserve the v0.1.0 contract and hosted assessment. Keep live traffic, external collection, package publication and deployment disabled. Report unmet device, partner and production gates separately.
