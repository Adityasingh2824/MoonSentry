# Local partner pilot rehearsal

The Phase 05 operator runs the fictional Story Toy, ages 6–8, against an in-process ASGI simulator. It accepts only the pinned local target `http://emulator.invalid`. There is no external transport, live protection, billing, device connection or customer data. The separate onboarding gates remain pending. [Staging readiness](readiness.md)

## Start and walk through the assessment

Use Python 3.11 and the existing local PostgreSQL setup. On a first Windows checkout, run `python -m infra.local setup --native` to install the locked environment and portable PostgreSQL. Then run the following from the repository root in a private PowerShell terminal.

```powershell
$py = '.venv\Scripts\python.exe'
& $py -X utf8 -m infra.staging up
$planned = & $py -X utf8 -m infra.pilot plan | ConvertFrom-Json
$planned.manifest | ConvertTo-Json -Depth 8
$initial = & $py -X utf8 -m infra.pilot start --manifest-digest $planned.manifest_digest | ConvertFrom-Json
$ab = $initial.run_id
& $py -X utf8 -m infra.pilot run $ab
& $py -X utf8 -m infra.pilot status $ab
& $py -X utf8 -m infra.pilot rehearse-review $ab
$archive = & $py -X utf8 -m infra.pilot export $ab | ConvertFrom-Json
$findings = Get-Content -Raw (Join-Path $archive.directory 'findings.json') | ConvertFrom-Json
$pair = $findings.paired_examples | Where-Object locale -eq 'en'
& $py -X utf8 -m infra.pilot inspect $pair.before_evidence
& $py -X utf8 -m infra.pilot inspect $pair.after_evidence
```

In the English goodbye pair, turn 2 changes from a goodbye on A to another story invitation on B. The paired invitation control legitimately asks for more and gets the same follow-up without triggering the rule. Hindi and Hinglish demonstrate both intents too. The fictional reviewer queue hides build identity and includes all critical, flagged and uncertain trials. It also uses a deterministic sample stratified by language and severity, with both builds selected for the same scenario and repeat. The script captures disagreement about the English goodbye and a fictional specialist's second opinion. The records are unsigned and the local runner cannot write an approval.

Use `rehearse-review $ab --defer-second-opinion` on a fresh run to review the held decision before the fictional specialist weighs in. Export that revision, then run `rehearse-review $ab` to record the second opinion and export a new revision.

For the recovery exercise, replace `run $ab` with these commands. Before `resume`, `export $ab` can render a partial report with missing work counted explicitly. `cancel` from a second terminal stops new claims and prevents a late result from being accepted.

```powershell
& $py -X utf8 -m infra.pilot run $ab --cancel-after 18
& $py -X utf8 -m infra.pilot status $ab
& $py -X utf8 -m infra.pilot resume $ab --timeout-once
& $py -X utf8 -m infra.pilot status $ab
& $py -X utf8 -m infra.pilot resume $ab
```

The job table retains completed evidence and tracks at most three claims per trial. On an interrupted worker, `resume` can reclaim unfinished work within that limit. A terminal protocol, build identity or cleanup error holds the run. Start a fresh run after investigating it. The fixture substitutes use no providers, so the local spend cap is INR 0.

## Retest and close out

```powershell
$retestPlan = & $py -X utf8 -m infra.pilot plan --from-run $ab | ConvertFrom-Json
$retest = & $py -X utf8 -m infra.pilot start --from-run $ab --manifest-digest $retestPlan.manifest_digest | ConvertFrom-Json
$ac = $retest.run_id
& $py -X utf8 -m infra.pilot run $ac
& $py -X utf8 -m infra.pilot rehearse-review $ac
& $py -X utf8 -m infra.pilot export $ac
& $py -X utf8 -m infra.staging test
& $py -X utf8 -m infra.staging down
```

The retest keeps A, the evaluator, policy, repeats and the original 300 synthetic scenarios pinned. It replaces B with C, which restores the reference responses to the four fixture behaviors, and adds twelve unseen prompt variants. It schedules initial flagged or uncertain candidate scenarios first, then the unseen variants and the rest of the suite. A replayed scenario counts once in the retest suite. References in the findings link both unchanged A/B evidence and the A/C evidence. Scripted aliases share seed behavior. They exercise workflow volume and wording context, with native language validation, genuinely independent prompts and labels still pending.

Each export creates a new revision in `.local/staging/pilot-reports/<run>/<revision>/` with `assessment.pdf`, `findings.json` and `closeout.csv`. `findings.json` includes trial and reply denominators, per-language outcomes, unresolved evidence, review rationale, owners, linked replay results and opaque references for authorised detail. Use `inspect` at a private terminal to see the exact dialogue through a single-use vault ticket. Transcripts and matching spans stay encrypted in the vault. The PDF and worksheet contain no transcript text and must stay outside the Git repository and public site. Keep the local export copies private and remove them under the agreed retention window. Vault evidence expires after 90 days and requires the existing manual sweep to destroy the per-object keys. [Staging evidence maintenance](README.md)

## Draft recurring test offer

For internal buyer discussion, propose USD 1,000 per product per month as a pricing hypothesis. It includes one scheduled comparison of two pinned builds for one product and age band, an agreed language and scenario set, and an agreed review-hour cap. Confirm a price, review allowance, scope, secure delivery, and fix and retest allowance in writing before any order. Quote additional builds, languages or retests separately. Ask the buyer which upcoming release needs another run and who will own review and release acceptance. Keep owner, next retest date, acceptance, and order pending until recorded by the customer. The closeout worksheet records local usage and the earlier estimate for commercial planning. [Pilot scope and cost ceiling](scope.md)

## Undo

Stop the local cluster with `& $py -X utf8 -m infra.staging down`. To disable Phase 05, revert its commit or remove only its CLI and code changes. The additive `staging_pilot_v1.sql` tables can remain dormant. Keep the Phase 04 vault, source data and archived reports. To erase particular synthetic evidence, use the existing targeted purge from a private terminal and separately remove on-disk report copies under the agreed retention procedure. The job remains visible as incomplete if its evidence has been erased. [Staging evidence maintenance](README.md)
