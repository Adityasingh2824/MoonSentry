# Phase 03 · Public AI safety workspace · 2026-12-30

Base `bb7b9609626541b7109c39429924aeeacaf7ff25`, working tree build `xOFRcYemfczOvck_thYDE`. Windows x64, Node 24.21.0, Next 16.5.3, Playwright 1.66.1 and installed Chrome 159.0.8154.113 with software WebGL. The private login smoke check used the existing Python environment and native loopback database.

## Scope and decisions

- The existing public homepage already used the approved crescent, Inter, IBM Plex Mono and v2 dataset. The kit and working copies of the brief and four examples matched by SHA-256. Studied the reference site at desktop and phone widths with forward and reverse scrolling and menu clicks. No reference assets ship.
- The only public page is `/`. Preserved its anchors and added `/#pressure`. The adult and child perspectives use the public learning example. No verified business contact was present, so the local test brief is the only conversion flow.
- The original dataset and deterministic evaluator remain unchanged. Only explicit user actions update results. The guide is a scripted walkthrough. Mobile uses a shorter inline scene. The 320 px headline uses 34 px to keep both requested lines. Reduced motion and missing WebGL use SVG.
- Changed `app/Brand.tsx`, `app/Navigation`, `app/Stage`, `app/Workspace` and `app/Workflow` components and their CSS modules, `app/useStage.ts`, `app/globals.css`, `app/page.tsx`, `app/layout.tsx`, `app/loading.tsx`, `app/error.tsx`, `app/not-found.tsx`, `app/opengraph-image.png` and its alt text, `scene/field.ts`, `scene/mesh.ts`, `scripts/check-public.mjs`, `tests/site.spec.ts`, progress and this log. Changed only the import boundary in `app/console/[[...view]]/page.tsx` to exclude its development UI from public builds. The access checks, service contracts, private tests, database schema and dependencies are unchanged.
- Replaced the old social image in place. No unused presentation files or legacy public assets remained to delete. Pre-existing untracked AGENTS.md and .dockerignore were left intact. No other public route, legal or contact destination was removed.

## Verification

| Task and exercise | Expected | Local verification | Partner acceptance | Production status |
| --- | --- | --- | --- | --- |
| W1–W2 · Initial browser inspection | Unobstructed text and one landing rule | Found a clipped replay, then overlapping rules. Reworked the request transition and measured line handoff. | Pending | Unverified |
| W1–W3 · npm.cmd test | Preserve all existing unit proofs | Sandbox user-directory lookup failed. Rerun outside the sandbox passed 12/12 including four existing local regression tests. | Pending | Unverified |
| W2–W3 · First production Playwright run | Existing paths and new motion / touch coverage | 11/11 passed. | Pending | Unverified |
| W4 · Initial npm.cmd run test:public | No private console content | New check found a sample tenant label in an emitted console chunk. Moving just the import below the guard still emitted it. | Pending | Unverified |
| W4 · Positive development branch and rebuild | Eliminate the chunk | Build and public scan passed. Local private sign-in and sign-out rechecked successfully. | Pending | Unverified |
| W4 · Expanded browser run | No requests during a check, touch targets at least 44 px | 11/13 passed. One same-page Next prefetch and four tab content boxes under 44 px. Disabled brand prefetch and increased minimum heights. | Pending | Unverified |
| W1–W4 · npm.cmd run build, npm.cmd run test:public | Build public output and compare it to private markers | Final build passed. Scanned 44 served / prerendered files and homepage against 36 private strings plus asset, credential and reference patterns. | Pending | Unverified |
| W4 · npm.cmd run lint, npm.cmd run typecheck, git diff --check | No errors | Passed. | Pending | Unverified |
| W1–W4 · npm.cmd run test:e2e -- --reporter=list | Pass the full expanded matrix | 13/13 passed in 38 seconds against port 3100. | Pending | Unverified |
| W3 · Chrome offline after initial load | All actions and local downloads work | Four cases, four retests, four reports, resets and test brief completed with zero HTTP requests. | Pending | Unverified |
| W4 · Private smoke check | Anonymous access denied and local sign-in functional | Initial login succeeded. An early logout click raced hydration. Waited for authenticated workspace data and repeated successfully before and after the import change. | Pending | Unverified |

The unit suite covers exact membership including changed permissions, normalized private phrases, explicit exit, missing and inconsistent source fields, malformed or multiple times, missing replies and mismatched reports. The browser suite checks exact underlines, report contents before and after retest, history after switching and reversing, anchor navigation, theme persistence, guide, brief, menu and modal focus return. Measured the crossing and table join within one CSS pixel, including resized viewports. Tested mid-scroll refresh, drag then reverse, keyboard movement, reset, phone disclosure, rotation, keyboard-only completion, delayed graphics, disabled WebGL and reduced motion. Light and dark signal text measured 5.44 and 7.05 to 1. The line measured 3.88 and 6.03 to 1.

Private checks used `python -m infra.local up --native` and `python -m infra.local down --native`. The sandbox blocked native PostgreSQL startup, so the smoke check used the approved local launcher outside the sandbox. The overview, comparisons, reports and review routes redirected anonymous visitors to local sign-in. The unauthenticated gateway returned 401. In production preview the console pages streamed a Next not-found shell with HTTP 200 and no private data. The gateway and tested private file and obsolete asset URLs returned 404. No changes to billing, release controls, API permissions or assessment data were requested.

## Preview and local proof

From the repository root with installed dependencies, use PowerShell.

```powershell
$env:SITE_ORIGIN='http://127.0.0.1:3100'
npm.cmd run build
npm.cmd start -- -p 3100
```

Open http://127.0.0.1:3100/ and scroll to the boundary or choose Run the safety demo. Select Try the correction, then Run the retest. Download the report. Under AI manipulation, choose Children and open the learning assistant to inspect the same example. Create a local test brief at the end of the page.

Local, ignored evidence lives under `screenshots/phase-03/`. Files prefixed 1440, 1024, 390 and 320 cover hero, crossing, dock, retest, dark theme, diagram, pressure and brief at 1440×900, 1024×768, 390×844 and 320×710 respectively. The phone crossing is inline. Also inspected the menu, dark crossing, not-found page, reduced motion, disabled WebGL and 720×450 at 2× device scale for a 200% equivalent layout. The 1280×800 MP4 contains 329 sampled browser frames at 24 fps, including reverse scroll. Its timing is illustrative and does not measure device performance.

Touch, orientation and zoom were emulated. Physical devices, exact browser zoom controls, other browser engines, assistive technology sessions, GPU frame rates, injected error/loading states, partner acceptance and public deployment remain unverified. The scan is a regression check against known material and credential patterns. It cannot prove the absence of every possible secret.

## Undo

Stop the preview. Revert just this phase’s patch on a clean branch, preserving unrelated edits, local evidence, the private environment and database. Keep the production import guard and public scan together if retaining the isolation fix. Rebuild, rerun the checks and restart the local preview. No migration or data reset is needed. See [progress](../progress.md) for the next phase prompt.
