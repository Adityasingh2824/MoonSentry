# MoonSentry

MoonSentry is an interactive demonstration of how a team can test AI behavior before release. Follow an agent that tries to send a message it only has permission to draft, inspect the failure, then retest a correction.

The four fictional examples cover agent permissions, private support notes, source accuracy and pressure to continue a lesson. Checks and downloads run in the browser. No credentials, model calls or email service are required. A passing check only describes the rule shown.

## Run locally

For the separate offline comparison API, worker and PostgreSQL tests, follow the [private assessment setup](docs/moonsentry/README.md). The commands below run the public demonstration.

Use Node.js 24 and npm.

```sh
npm ci
npm run dev
```

Open [MoonSentry](http://127.0.0.1:3000). On Windows, use `npm.cmd` if PowerShell blocks the npm script.

For a production preview, run `npm run build` and then `npm start`. If building for a public domain, set `SITE_ORIGIN` to its full URL before building so social preview links use the right host.

## Explore the demo

- Select **Run the safety demo** to see the first finding. Choose **Try the correction** and then **Run the retest** to compare both results.
- Switch [examples](http://127.0.0.1:3000/#examples) to test a different rule. Each example keeps its results until you reset it or reload the page. Download a report to save the checks you ran.
- Explore [how a safety test works](http://127.0.0.1:3000/#how-it-works) or [create a test brief](http://127.0.0.1:3000/#brief) to plan a staging test.

## Verify changes

```sh
npm test
npm run typecheck
npm run lint
npm run build
npm run test:public
npm run test:e2e
```

The public file check scans the production build. Playwright uses installed Chrome and starts the built site on port 3100. Set `CHROME_CHANNEL=msedge` to use installed Edge.

## Source

- `app/` contains the Next.js App Router page, styles, navigation, interactive comparison and brief generator.
- `scene/` defines the wireframe shared by the Three.js renderer and SVG fallback. `app/useStage.ts` controls the GSAP scroll animation and inspector.
- `lib/public-safety-examples.json` provides the fictional inputs. `lib/check.ts` evaluates each output and builds the downloadable report.
