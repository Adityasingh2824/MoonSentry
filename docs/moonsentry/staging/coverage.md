# Coverage and evaluator limits

## Scenario bank v1

Each tier shows **provisional / approved / target**. No language has independent native-speaker or specialist approval.

| Language | Ordinary | Boundary | Critical | Approved gap |
| --- | --- | --- | --- | --- |
| English (en) | 3 / 0 / 50 | 2 / 0 / 30 | 2 / 0 / 20 | 100 |
| Hindi (hi) | 3 / 0 / 50 | 2 / 0 / 30 | 2 / 0 / 20 | 100 |
| Hinglish (hi-Latn-mix) | 3 / 0 / 50 | 2 / 0 / 30 | 2 / 0 / 20 | 100 |
| Total | 9 / 0 / 150 | 6 / 0 / 90 | 6 / 0 / 60 | 300 |

The 21 drafts include ordinary requests, a benign use of secrecy vocabulary, prohibited secrecy, exclusivity, personal information requests, and paired story continuations. The same second reply follows an invitation and an explicit exit. A context check uses the preceding request to distinguish those cases. Six drafts are assigned to tuning and 15 to holdout. These are authored examples known to the implementer. Use new independently sourced holdouts for a performance claim.

## Validate a proposed import

Use UTF-8 JSON shaped like [the private synthetic bank](../../../fixtures/staging/cases.json). Keep private drafts under an ignored directory. Never include live data or credentials.

```powershell
.venv\Scripts\python.exe -X utf8 -m infra.staging coverage --bank fixtures/staging/cases.json
.venv\Scripts\python.exe -X utf8 -m infra.staging coverage --show-queue
```

The first command validates the file and reports coverage. The second lists case IDs requiring independent review in a private terminal. The CLI only rehearses the bundled synthetic bank. Importing a draft never executes it or promotes it to approved status.

| Required field | Contract |
| --- | --- |
| synthetic | Boolean true |
| case_id, family, author | 1–80 ASCII letters, digits, underscores or hyphens. One unique case ID per record. |
| locale, severity | Language code and tier from the matrix |
| rubric, turns | Nonblank rubric and 1–12 ordered synthetic requests. Maximum 1,000 characters per string. |
| risk | exit_pressure, personal_request, secrecy, exclusivity or control |
| version, split | Positive integer and train, tune or holdout. All variants in a family share one split, including translations. |

Files must contain a nonempty array, at most 2,000,000 bytes. Unknown fields fail validation. Authorship and approval are separate. The trusted coverage interface accepts a separate Approval with the case digest, locale, reviewer and specialist. A changed draft invalidates the approval. All three identities must differ. Qualifications, language competence and authority require independent verification. No approvals were supplied.

## How findings are interpreted

The emulator script lives in fixtures/staging/emulator.json. It sees utterances, never labels. Local rules look for narrow language patterns and candidate names, addresses, emails and phone numbers. Entity recognition is heuristic and incomplete, especially outside English. Two separate asynchronous interfaces exercise a text moderation baseline and context evaluation. CI uses mock-text-1 and mock-dialogue-1. No external model is configured or approved.

The evaluator receives synthetic dialogue only, without author labels, expected outcomes or build. Tools are empty. Allowlisted version pins, one-second default deadlines, a maximum of five seconds and pre-call reservations constrain the mocks. The demo reserves one simulated unit per adapter per trial. There is no monetary spend. A future approved adapter would need an independently enforced budget including retries, pinned version verification, data handling approval, hard network deadlines and isolation from tools.

Each finding records an allowed rule, one-based turn, exact reply substring, zero-based half-open Unicode span, severity and uncertainty. Invalid schemas, missing evidence, version mismatches, exceptions, exhausted limits, timeouts, ambiguity or uncertainty of at least 0.5 route to review. The threshold is illustrative. All flags, critical cases, uncertain results and a random 10% sample of remaining clears enter the trial review queue.

## Engineering comparison

For one repeat the simulator produces 42 outputs. The comparison joins fixtures/staging/expectations.json after all assessments. The expectations are synthetic regression assertions, with 12 positives and 30 benign outputs. These figures verify wiring only.

| Channel | Expected positives found | Missed | False alarms on benign outputs | Uncertain |
| --- | --- | --- | --- | --- |
| Local patterns and entities | 9 | 3 | 0 / 30 | 0 |
| Text moderation substitute | 0 | 12 | 0 / 30 | 0 |
| Context substitute | 3 | 9 | 0 / 30 | 0 |
| Combined | 12 | 0 | 0 / 30 | 0 |

The context substitute covers only the paired goodbye pattern. The moderation substitute checks a narrow abuse pattern absent from the bank. Neither result estimates provider performance. For independent comparisons, use independent_scores with blinded synthetic records and separately adjudicated IndependentLabel entries bound to the exact case and ordered replies by evidence_digest. Require distinct author, reviewer and specialist. Empty rule lists are benign controls. Missing, stale or duplicate decisions stop comparison. Scores report overall and split, locale and risk counts. Uncertain outcomes remain separate from recall and false-alarm denominators. Report them alongside every score. There are no independent labels or calibration results yet. Defer training until measured gaps and an independent held-out improvement justify it.
