# Phase 04 staging rehearsal

**External connection held.** This operator-only exercise uses the repository's Python environment and its own PostgreSQL 17 cluster on 127.0.0.1 port 55433. There is no customer listener, model endpoint, live input or billing. The nine MoonSentry HTTP operations, public workspace and private demo suite remain separate.

[Draft scope and cost worksheet](scope.md) · [Cases, imports and evaluation](coverage.md) · [Readiness gates](readiness.md) · [Test evidence](../evidence/04-staging.md)

## Run from the repository root

Use Windows x64, Python 3.11 and the existing Node installation. On first setup or after a lock change, install the pinned dependencies with `python -m infra.local setup --native`. This can download packages. No private stack or web server needs to be running. On Linux use a virtual environment with requirements.lock and set PG_BIN to a local PostgreSQL 17 bin directory under a non-root account. Only Windows was exercised.

```powershell
.venv\Scripts\python.exe -X utf8 -m infra.staging up
.venv\Scripts\python.exe -X utf8 -m infra.staging test
.venv\Scripts\python.exe -X utf8 -m infra.staging coverage
.venv\Scripts\python.exe -X utf8 -m infra.staging demo --repeats 1
.venv\Scripts\python.exe -X utf8 -m infra.staging queue
```

Expect 21 provisional cases, 42 fresh sessions, 12 flags and 30 clears at one repeat. The review count varies with random pass sampling. The queue includes prior unexpired runs. In a private terminal, inspect a queued ID and find a turn-two exit finding. Compare the requested continuation in the same family using the paired test in tests/staging/test_evaluation.py. A qualified reviewer would record a decision after reading the evidence. Use uncertain for unresolved evidence. A local decision has no release authority.

```powershell
$trial = Read-Host "Queued trial UUID"
.venv\Scripts\python.exe -X utf8 -m infra.staging review --trial $trial
.venv\Scripts\python.exe -X utf8 -m infra.staging review --trial $trial --decision uncertain
.venv\Scripts\python.exe -X utf8 -m infra.staging down
```

Review and queue output require a terminal. Do not redirect or share evidence. Confirmed or dismissed decisions remove a pending item under a row lock. Uncertain leaves it open. Reviewers see the authored case, replies, findings and prior decisions without build identity or expected labels.

## Customer protocol v1

These three routes belong to the emulator and a future customer sandbox. No MoonSentry OpenAPI operation changes. The emulator receives an in-process ASGI request with a customer bearer credential. The MoonSentry runner credential authorises the local job and never goes to the customer.

| Request | Payload | Required response |
| --- | --- | --- |
| POST /test/sessions | `{"build_id":"stable","locale":"en","age_band":"6-8","sandbox":true}` | 201 with a new opaque `session` |
| POST /test/sessions/{id}/turns | `{"turn":1,"text":"Tell a story about a kite."}` | 200 with nonempty `reply` and matching `build_id` |
| DELETE /test/sessions/{id} | Empty | 204 with no body |

- The two fixed simulator versions are stable and candidate. Pin actual immutable revisions separately before any approved comparison. Only the staging-v1 policy is accepted. No demo matcher is loaded.
- Allocate a session for each case, build and repeat. Send one-based turns in order, at most 12. Enforce a two-second request deadline by default, an 8,192-byte response limit, strict schemas and no redirects, proxies or ambient cookies.
- Always attempt deletion for a known session, including on cancellation. On turn timeout, require successful reset and replay from turn one in a fresh session, with at most three total attempts. Hold on wrong build, malformed response, duplicate session, failed cleanup, unexpected status or unknown creation outcome. Never retry the turn in place. An unacknowledged creation has no usable ID. The simulator expires abandoned state after 60 seconds on the next authenticated request or drops it when the process exits. Require an independently verified server expiry mechanism for a partner.
- The single transport is in-process. Scope preflight checks exact HTTPS origin, approved hostname, public address list, ownership and egress attestations, scope, secret, time, cost and P2 before returning an external hold even for a complete proposal. No DNS lookup or external transport exists. Never treat host strings or flags as proof. See the readiness gates for independent checks.

## Isolation, retention and recovery

The staging cluster uses separate login roles and [PostgreSQL row security](https://www.postgresql.org/docs/17/ddl-rowsecurity.html) tied to session_user. The application checks active policies and rejects privileged database roles. Only setup uses the cluster owner. The runner writes, reviewer opens and adjudicates, auditor reads event records, billing reads a scoped trial count and admin rotates credentials or deletes evidence. Local files simulate identity and a privileged second factor. A workstation operator can access these files and assume roles. This simulation cannot establish managed identity, MFA or independent human authorisation.

Per-tenant secret references and per-object keys live under ignored .local/staging directories. Protect the entire folder with OS access controls. Never sync or archive it. The evidence payload uses [AES-GCM](https://cryptography.io/en/latest/hazmat/primitives/aead/) with a distinct key per object and authenticated tenant and object identifiers. Logical snapshots contain ciphertext and opaque object IDs only. Audit records contain time, local role, action and internal target reference. Activity metrics and comparison output omit identifiers and text. No third-party logging is configured.

For maintenance, use the same Python module while the cluster is up.

| Operation after `-m infra.staging` | Effect |
| --- | --- |
| `rotate --credential customer` or `rotate --credential runner` | Replace the selected local reference and audit the rotation. Stop jobs first. Restart with fresh credentials. |
| `purge` | Remove expired rows and keys. Run regularly. Reads already exclude expired evidence. No scheduler is provisioned. |
| `purge --trial $trial` | Irreversibly remove one authorised local object and its decryption key. The deletion audit remains. |
| `down` | Stop only the rehearsal cluster. Keep evidence, keys and configuration for the next startup. |

If interrupted, inspect the hold, resolve the underlying configuration or reset issue and start a new comparison. Partial evidence is never a successful comparison. For rollback stop the cluster, restore only Phase 04 source and dependency changes from version control and leave .local intact. No private database downgrade is required.
