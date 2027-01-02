# Phase 06 evidence · 2027-01-02

Windows x64, PowerShell, Python 3.11.3, PostgreSQL 17.12, Node 24.21.0 and Next.js 16.5.3. Base `899e57a`. Reviewed the Phase 05 record, existing migrations, dependency locks, kit pages 6–9, 22–24 and 27–31, and installed Next.js project and route documentation. The v0.1.0 contract still matches the supplied file byte-for-byte at SHA-256 `be6b37471cfd4858330d21af77b886282afe31c1e2260ea5acdf7f1c4d3e9415`.

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| S1 | Real HTTPS calls through the existing API and worker, separate hosted smoke suite, two builds compared and retested without SQL, timed schedule and event deduplication, cancellation, signed-in review and PDF download | Target, scope and customer acceptance pending | Hold |
| S2 | Isolated configured test identities, MFA and CSRF denials, scope checks, two tenants, DB RLS, distinct storage namespaces and separate policy reviewer | Real issuer configuration, privileged MFA and intended-environment isolation pending | Hold |
| S3 | PostgreSQL backup restored into a new database, recorded configuration window, deletion proof with replayed ciphertext, and invalidation of restored credentials and schedules | Restore scale, key authority and operational deletion proof pending | Hold |
| S4 | Candidate ran on native PostgreSQL over loopback HTTPS. Container and CI definitions added. Previous Phase 05 binary read persisted comparison through the upgraded schema. Core-only rollback rehearsed locally. | Named support owner and approved deployment target pending | OCI build, immutable image digest and image-based promotion and rollback pending |

## Execution and results

Exact native, Compose, smoke, backup and rollback commands are in the [operator guide](../hosted.md). Token, session, review-text, dump and key material remained in ignored local storage. The [release manifest](../hosted-release-0.6.0.json) identifies the deterministic source archive and each packaged input by hash. It records image identity as pending.

| Check | Expected | Observed |
| --- | --- | --- |
| `infra.hosted init --profile ci` and `--profile staging` | Isolated clusters, schema and configuration | Succeeded on loopback ports 55434 and 55435. Migrated the disposable hosted database twice. |
| `infra.hosted prove --profile staging` with Edge | Configured HTTPS sign-in, synthetic playground, dedicated suite and repeated trigger | A/B completed 6 trials with one turn-2 flag. A/C completed 6 clean trials. The timed schedule produced one additional six-trial run. Repeating the CI trigger returned the existing A/C ID. Cancellation preserved six incomplete trials. |
| Key, account and storage checks | Convincing denials without exposing evidence | Missing MFA and CSRF were denied. Rotated and revoked keys failed. Cross-tenant run, evidence, review and report access was denied. CI and staging rejected each other's identity material. Encrypted objects rejected ciphertext from another namespace. |
| Interruption and review | Retry with exactly one accepted result, protect exports | A worker was terminated after a claim. A new worker took over the expired lease and the run finished with one recorded retry. Fictional review enabled one private export. Its download ticket was issued to the reviewer session and worked once. |
| Backup, restore, erasure and rollback | Restore within one hour and configuration loss within 15 minutes in the controlled drill | Recovered to a ready and usable HTTPS service in 6.563 seconds. The snapshot-to-loss window was 0.687 seconds. One deliberately post-snapshot product change was absent and the earlier product remained. Copied ciphertext for an erased run stayed unreadable and evidence erased after restore also became inaccessible. Restored keys and sessions were invalidated. Core-only restart preserved comparison reads and disabled the hosted operator surface. |
| Production-shaped smoke | Deny the local fixture login, the contract's input, output and stop routes and usage | All returned 404. The production profile was loaded for this route check. No production database or identity provider was exercised. |
| `infra.hosted_compat` | Preserve Phase 05 behavior after the additive migration | The archived `899e57a` binary completed a 20-trial comparison then read the same persisted run after moving from `0002_review` to `0003_hosted`. The candidate read it too. |
| Phase 04/05 staging suite and offline contract suite | Preserve existing privacy, simulator, comparison and review behavior | 57 staging tests and 26 offline tests passed. Existing Starlette deprecation warning. The hosted object-adapter test passed. |
| `npm test`, lint, typecheck, build, public scan and browser suite | Existing public and console behavior preserved | 12 TypeScript unit tests, public scan against 36 private strings and 13 public browser tests passed. Production build, lint and typecheck passed. |
| `infra.local e2e` | Preserve delegated review and private report download | Both private console browser tests passed. The downloaded D2 PDF verifier passed. |
| Legacy development log check | Keep private request paths out of development access logs | An unauthenticated console API request returned 401 and its synthetic run reference was absent from the log. Lint and type checking passed with the route filter. |
| Gitleaks 8.28.0 | No tracked secrets or secrets in packaged source | Seven commits and the unpacked candidate source scanned with redaction. No leaks found. |
| Portable Compose validation | Resolve the staging definition without disclosing credentials | `docker compose … config --quiet` passed. Docker Desktop never exposed a usable engine and WSL's Ubuntu disk was missing, so local container build and execution remain pending. |

The native PostgreSQL distribution initially lacked `pg_dump` and `pg_restore`. The final exercise used the official 17.12 Windows client archive after verifying its published SHA-256. [PostgreSQL Windows client source](https://www.enterprisedb.com/download-postgresql-binaries)

The final aggregate record is `.local/hosted/staging/proof-729fde7bbe0f/result.json`. Its authenticated request sample was 55 requests, API p95 of 141.0 ms, 0 server errors, 0 report failures and 0 pending queue age at the recorded check. It includes one fenced retry and six incomplete trials from the deliberate cancellation. Model calls and external spend were zero. These are small rehearsal measurements. Monthly availability, tenant load, paging, provider costs and production restore performance are unmeasured.

The implementation adds `0003_hosted`, the hosted auth/administration/operator and evidence adapter, a separate smoke suite, extensions to the existing worker/API, a legacy development-log filter, an isolated native launcher, recovery and compatibility checks, OCI build inputs, and verification and opt-in comparison workflows under `.github/workflows/`. The v0.1.0 contract and public UI were preserved. The local CI, staging, legacy and pilot clusters were stopped after the checks.

**Testing-service decision: hold for hosted promotion.** Local proof covers fictional data. A named production target, real identity integration, partner acceptance, operational ownership, an OCI image digest, image-based smoke and rollback, and intended-environment alerts, backup and erasure checks are pending. No live protection or billing permission follows from these results.

See the [next-phase instruction](../progress.md#next-instruction).
