# MoonSentry progress

2026-12-27 · Phase 01 · Base 19869d9 plus local changes. [Evidence and reruns](evidence/01-offline.md) · [Startup, inspection and rollback](README.md)

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| A1 · Local stack | Windows native startup, readiness and shutdown verified. Compose configuration valid, daemon unavailable. | Pending | Unverified |
| A2 · Reply comparison | D1 matched both pairs, exact BH-021 turn and four reasons. | Pending | Unverified |
| A3 · Isolated workspaces | D1 and D4 migrations, repeat seed, non-owner RLS and cross-tenant denials passed. | Pending | Unverified |
| A4 · Runs and recovery | D1, D3 and D4 API, pagination, fencing and retry checks passed. | Pending | Unverified |
| B1 · Discovery | [Internal guide](discovery.md) written. No contacts or interviews. | Pending | Unverified |

## Phase 02 · 2026-12-27

[Evidence and reruns](evidence/02-console.md) · [Console startup, founder walkthrough and rollback](console.md)

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| A5 · Private review | Role and tenant checks, paired evidence, competing decisions, critical disputes, cancellation and keyboard navigation passed on Windows. | Pending | Unverified |
| A6 · Export and retest | D1–D4 passed locally. Verified the downloaded five-page demo PDF and byte-identical A/B archive after A/C. | Pending | Unverified |

The sample review uses a seeded local identity. No partner, device, billing, live or release approval is implied. The public site stays separate.

## Phase 03 · 2026-12-30

[Public workspace evidence, startup and rollback](evidence/03-public.md)

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| W1 · Public surface | Rebuilt the homepage, navigation, supporting states and social preview. Verified the demo before the graphics loaded. | Pending | Unverified |
| W2 · Permission boundary | Checked the reversible scroll, measured table handoff, drag, keyboard movement, reset and mobile disclosure. | Pending | Unverified |
| W3 · Browser examples | Four proposed outputs flagged, four explicit corrections cleared the selected rules. Reports and risk-specific test brief downloaded offline. | Pending | Unverified |
| W4 · Public QA | Lint, types, build, 12 unit tests, 13 browser tests, bundle check and local console access checks passed. | Pending | Unverified |

No deployment, partner testing, outreach or paid services. Public results illustrate only the fictional rule shown.

## Phase 04 · Partner staging and evaluation

2026-12-30 · Base 12c7c19 plus local changes. [Evidence](evidence/04-staging.md) · [Walkthrough](staging/README.md) · [Readiness checklist](staging/readiness.md)

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| B2 · Pilot scope | [Unsigned scope](staging/scope.md) and paired exit demonstration prepared | Written scope pending | No order |
| B3 · Economics | Editable worksheet verified. The example exceeds its cost ceiling by ₹24,000. | Revised economics and approval pending | No spend |
| T0 · Access and P2 | Separate cluster, encrypted evidence, tenant denials, canary search, rotation and deletion exercised | Intended-environment P2 pending | Unverified |
| T1 · Connector | 42 sessions closed, failure handling and fresh-session recovery verified | Verified customer sandbox and window pending | External transport disabled |
| T2 · Cases | [Coverage](staging/coverage.md) shows 21 provisional and 0 approved out of 300 | Native and specialist review pending | Unverified |
| T3 · Evaluation | Local rules, two substitutes, label binding and human review queue exercised | Approved models and independent labels pending | No deployment |

## Phase 05 · Local pilot assessment and retest

2027-01-02 · Base 98408f9. [Evidence and verification](evidence/05-partner-pilot.md) · [Startup, walkthrough and closeout offer](staging/pilot.md)

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| T4 · Matched comparison | 300 provisional cases in three languages. 1,800 completed trials and 2,286 replies reconciled. Cancellation and one turn timeout recovered without duplicating evidence. | Written scope, approved scenarios and target pending | Unverified |
| T5 · Review and retest | Blinded fictional adjudication and P1/P2 passed. A/C completed 1,872 trials across 312 scenarios. All 450 C replay trials changed from B, with zero flags and zero incomplete trials. | Native and specialist review, independent labels and intended-environment P2 pending | Release on hold |
| T6 · Closeout | Private PDF and machine-readable findings, owner roles, linked retest, estimated versus actual local costs and draft recurring offer. | Acceptance, price, named owner and retest date pending | No release decision or order |

## Phase 06 · Hosted testing release candidate

2027-01-02 · Base 899e57a. [Evidence](evidence/06-hosted-testing.md) · [Deployment and recovery guide](hosted.md) · [Release manifest](hosted-release-0.6.0.json)

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| S1 · Recurring tests | Onboarding and product creation, synthetic playground, A/B and A/C runs, timed schedule, CI event deduplication, cancellation and a review PDF | Partner product, schedule and staging connector pending | Hold |
| S2 · Accounts and policies | Configured signed assertions, MFA gate, CSRF, scoped keys, rotation and revocation, role and tenant denials, separate policy approver | Real issuer, MFA claims, membership and provider access pending | Hold |
| S3 · Recovery and deletion | Separate CI/staging clusters, encrypted objects, deletion across restore, session/key invalidation and additive schema compatibility | Intended-environment restore and retention proof pending | Hold |
| S4 · Candidate release | Native HTTPS smoke, browser and regression checks, worker recovery, prior-version read on upgraded schema and core-only containment | Support owner, approved target and acceptance pending | OCI image and deployment pending |

## Phase 07 · Optional runtime gateway and SDKs

2027-01-02 · Base 7ecef7d. [Evidence and limitations](evidence/07-runtime-and-sdks.md) · [Startup, demo, rollback and physical-device protocol](runtime.md)

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| R1 · Delivery boundary | Customer permission, local support, minimisation, buffering and device flush demonstrated | Permission owner and exclusive playback control pending | Hold |
| R2 · Checks | Separate synthetic gateway, scoped checks, pinned policy double and three frozen runtime operations | Approved product policy and local scripts pending | Disabled |
| R3 · Server SDKs | 49 matching HTTP scenarios per SDK, 68 runtime pytest tests overall | Customer integration pending | Unpublished |
| R4 · Device | L1 and L3 simulator checks passed with zero unexpected deliveries and no playback resumption | Physical output and reconnect witnesses pending | Hold |
| R5 · Memory | Stop and clock expiry verified, bounded AI flags and no raw marker in inspected state or logs | Review of permissible context pending | Disabled |

## Next instruction

> Read docs/moonsentry/progress.md and docs/moonsentry/evidence/07-runtime-and-sdks.md. Apply the working agreement and implement only MoonSentry-Kit-v2/phases/08-billing-and-launch.md (M1–M3 and G1–G4). Use the local synthetic gateway, both SDKs and a local payment test double. Preserve the v0.1.0 contract and hosted assessment. Keep live traffic, external collection, package publication and deployment disabled. Report unmet device, partner and production gates separately.
