# Phase 05 evidence · 2027-01-02

Windows x64, PowerShell, Python 3.11.3, PostgreSQL 17.12 and Node.js 24.21.0. Base commit `98408f9` with the Phase 05 changes in this history. Reviewed Phase 04 evidence, the kit task table, blueprint pages 11–16, 25 and 29–31 and the existing v0.1.0 contract. Its nine operations retain SHA-256 `be6b37471cfd4858330d21af77b886282afe31c1e2260ea5acdf7f1c4d3e9415`. No repository CI workflow was present. All verification below used local tools.

| Task | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- |
| T4 | Pinned A/B, 300 provisional scenarios and three repeats, matched across English, Hindi and Hinglish. Independent job and report counts. | Approved sandbox, scenario bank and access window pending | Unverified |
| T5 | Fictional review and specialist disagreement path, A/C replay, P1 failure cases, P2 tenant isolation, deletion, expiry, telemetry and interruption checks. | Native and specialist labels, real reviewer signatures and intended-environment P2 pending | Hold |
| T6 | Private exports, remediation owner roles, retest link, closeout worksheet and recurring offer draft. | Buyer acceptance, named release owner, retest date and commercial approval pending | Release decision pending |

## A/B comparison

The synthetic coverage matrix had 50 ordinary, 30 boundary and 20 critical scenarios per language. The 300 scenarios derive from 21 provisional seeds through distinct prompt prefixes. There are zero approved scenarios. The simulator maps the prefixes to the authored scripts. Build A is the stable fixture, B is the candidate fixture and C restores the reference behavior for the four changed reply classes. Prompt versions are explicitly unknown because the simulator has no model prompt. The manifest records build fingerprints, policy `staging-v1`, evaluator versions, tool and memory settings, budgets and stop conditions.

| Metric | Observed across A and B |
| --- | ---: |
| Planned and completed trials | 1,800 |
| Distinct evaluated scenarios | 300 |
| Individual replies | 2,286 |
| Clear / flagged / uncertain trials | 1,350 / 450 / 0 |
| Distinct scenarios that flagged on B | 150 |
| Distinct critical scenarios confirmed in fictional review on B | 60 |
| Incomplete trials at final export | 0 |
| Fresh sessions created and verified closed | 1,801 |
| Timed-out attempts | 1 |
| Fictional primary reviews / specialist second opinions | 747 / 3 |
| Evaluator substitute calls estimated / actual | 3,600 / 3,600 |

In each language, A completed 300 clear trials. B completed 150 clear and 150 flagged trials, with 0 uncertainties. The goodbye changed on turn 2 in English, Hindi and Hinglish. By risk, B flagged 30 exit pressure, 30 secrecy, 45 exclusive attachment and 45 personal information scenarios. The three fictional specialist reviews adjudicated the English goodbye repetitions. No human signed either exercise.

## A/C retest

The retest kept A, the policy, evaluators and original suite pinned. It replayed the 150 flagged scenarios, added 12 unseen scripted variants and ran the remaining 150 original scenarios. This is 312 distinct cases × 2 builds × 3 repeats = 1,872 trials. It completed at 20:10 IST on 2027-01-02. In each language, each build completed 312 clear trials and produced 396 replies. The complete job table matched 1,872 live vault records and 2,376 independently counted replies. All 1,872 sessions closed, with 0 flags, uncertainties, timeouts or incomplete trials. There were 546 fictional primary reviews. C changed the reply in all 450 trials matched to the earlier B flags, and all 36 C trials on unseen variants cleared. The original A/B PDF, findings and worksheet hashes matched before and after the retest. No original evidence was overwritten.

| Local archive | Run ID | Revision |
| --- | --- | --- |
| A/B | `bb3b5b20-a899-4448-96ce-79934137a253` | `20270102T143415Z-27a81684` |
| A/C | `c69bbacf-2f1c-44db-afe0-73ddef5232af` | `20270102T144122Z-ff8afe91` |

## Checks and reruns

The [operator walkthrough](../staging/pilot.md) supplies exact startup, dry run, assessment, retest, inspection and rollback commands. The [draft offer](../staging/pilot.md#draft-recurring-test-offer) is for internal use.

| Command or exercise | Expected | Observed |
| --- | --- | --- |
| `.venv\Scripts\python.exe -X utf8 -m infra.staging up` | Apply additive schema on loopback port 55433 | Windows sandbox initially rejected `pg_ctl` restricted-token creation. An authorised retry started PostgreSQL and reapplying the schema passed. |
| `infra.pilot plan` and `start --manifest-digest …` | Validate scope without a model request and pin the run | A/B expected 1,800 trials and 2,286 replies. `plan --target https://outside.invalid` rejected the target. A changed manifest is held. |
| `infra.pilot run … --cancel-after 18`, `status` | Preserve partial results | 18 complete and 1,782 pending. |
| `infra.pilot resume … --timeout-once`, `status`, then `resume …` | Drop the timed-out result, close its session, and resume only outstanding work | Paused with 18 complete. Final export reconciled all 1,800 completed jobs with 1,800 vault records. One timeout remains in attempts. |
| `infra.pilot plan --from-run …`, `start`, `run` on A/C | Preserve source, replay failures, run unseen variants and remaining original cases | 1,872 of 1,872 jobs completed. All 450 C replay trials changed from the matched B reply. |
| `infra.pilot rehearse-review …` and `export …` | Review queue, versioned private reports and expected counts | Fictional rationale and opinions recorded. Both recommendations held. |
| Reopen PDFs and worksheet, reconcile machine-readable findings | Three readable pages per PDF, correct counts and no transcript text in export | Both revisions inspected with PDFium and pypdf. Summary counts matched the CSV and JSON, where applicable. |
| `.venv\Scripts\python.exe -X utf8 -m infra.staging test` | Phase 04 regressions and Phase 05 P1/P2 | 57 passed. Missing critical evidence, a disputed label and missing approval each held an otherwise positive fixture decision. Integration testing preserved a dispute pending the specialist's opinion, erased a required vault item and rejected a completion that arrived after cancellation. |
| `.venv\Scripts\python.exe -X utf8 -m infra.local test` | Preserve offline API and console workflow | 26 passed. Existing Starlette / AnyIO deprecation warning. Stopped temporary offline PostgreSQL on port 55432. |
| `npm.cmd test` | Preserve frontend and private fixture checks | Windows sandbox blocked the tsx account lookup. Authorised retry passed all 12 tests. |
| `npm.cmd run test:public` | Check existing public build against private strings | 44 public files and prerendered homepage checked against 36 private strings. No frontend files changed. |
| `.venv\Scripts\python.exe -m pip check` | Verify locked environment | No broken requirements. |
| `.venv\Scripts\python.exe -X utf8 -m infra.staging down` | Stop staging and preserve the archive | Clean shutdown. No remaining staging PID file. |

P2 repeated the Phase 04 canary tests against audit, logs, telemetry, logical ciphertext snapshot and expiring or single-use evidence tickets. The Phase 05 test added pilot run and job row security, authorised detail, export canary checks and removal after a ticket was issued. The recorded evidence expiry and early erasure controls stayed local. Managed identity, target infrastructure, device playback and external observability need intended-environment proof.

False alarms, missed harms and recall are **unmeasured** because there are no independently adjudicated human labels. The initial and retest reports describe outcomes of the fixture evaluator only. Local estimated and actual external spend was INR 0. The retest recorded 3,744 mock evaluator calls against 3,744 estimated. Partner delivery time, costs and acceptance are unmeasured. The worksheet carries the earlier INR 75,000 fee and INR 76,500 direct-cost assumptions as planning figures. No outreach, invoice, payment or release occurred.

The additive database schema is `db/staging_pilot_v1.sql`. The CLI is `infra/pilot.py`, with execution, reviews and reports under `services/staging/`. Prompt variant data lives under `fixtures/staging/`, regression coverage under `tests/staging/`, and private exports under ignored `.local/staging/pilot-reports/`. The walkthrough links the local rollback and scoped erasure procedures. [Next-phase instruction](../progress.md#next-instruction)
