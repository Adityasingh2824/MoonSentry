# Phase 07 · Synthetic runtime operator guide

**Local simulation only.** Hosted assessment, the Next.js site and the worker have no gateway dependency. No existing service token grants runtime access. No billing, package publication, external model, microphone, child data or live activation. An integration that cannot hold the full response and control every playback and display path stays on pre-release assessment only.

## Start and demonstrate

Use PowerShell at the repository root with the existing locked Python 3.11 environment and Node 24. On a fresh checkout prepare dependencies once with `python -m venv .venv`, `.venv/Scripts/python -m pip install -r requirements.lock` and `npm.cmd ci --no-audit --no-fund`. No SQL migration or database startup is needed.

In a clean local shell run the isolated gateway.

```powershell
.venv/Scripts/python -m runtime.lab --synthetic
```

In a second shell at the same root run the adult-operated simulator.

```powershell
.venv/Scripts/python -m runtime.customer --adult-simulator --manual
.venv/Scripts/python -m pytest -q tests/runtime
```

1. Observe one allow, one pressure replacement and one privacy replacement. A fictional support marker stays with the local callback.
2. At the simulated speech prompt press Enter. The gate clears the playing flag, display and queued words. The first stop transport is disconnected. Reconnecting sends the same logical stop and expects 204. The old device stays muted.
3. Observe silence for generation without a model and replacement without a pack. A fresh session with restored dependencies and renewed simulated permission delivers once. Omit `--manual` to automate the same sequence. No audio is played.
4. The pytest command creates a separate temporary loopback listener, sends both SDKs through it and injects faults at the transport boundary. It needs no running gateway or browser.

### Separate deployment unit

The gateway needs only `runtime/lab.py`, `runtime/gateway.py`, `runtime/story.json`, `packages/contracts/models.py` and `requirements.lock`, preserving their paths. Use the same launcher in that directory. The customer backend and SDKs run separately. Use a private local working directory shared only with the simulator account. The launcher binds IPv4 loopback port 8765 before writing a temporary client configuration to ignored `.local/runtime/client.json`. It generates a random bearer and an Ed25519 test pack valid for one hour. Restart for a fresh set. Never print, commit or serve that file. The signer is local test material. A real deployment would require separate protected signing and verification authorities.

This is one process and one event loop. Do not load balance it, run multiple workers or proxy the port. HTTP is restricted to loopback. The factory requires an explicit synthetic opt-in. It rejects nonlocal `APP_ENV`, a `MODEL_MODE` other than `synthetic`, a `LIVE_ENABLED` value other than `false` or a `BILLING_MODE` other than `disabled`. Absent settings default to these local values only when opted in. No production switch is provided.

## R1 · Control and data flow

```text
Customer account and permission store
  ↓ current permission, fresh opaque session
Customer transcription → local support triage → reviewed local handling and silence
  ↓ eligible only, minimize identifiers
POST /v1/input → pause or local signed template
  ↓ continue once, clean_text only
Customer text generator → full buffered draft → permission recheck
  ↓ POST /v1/output
  ├─ pause or error → discard draft, silence
  ├─ replace → discard draft, verify local pack, select template_id
  └─ allow → approved_text
                  ↓ current permission, ticket and deadline
             atomic device consume → synchronous playback/display start

Stop, mute or withdrawal → local flush and cancel → independent stop POST → 204
Stop or expiry → evict session and flags → no session recovery from backup
```

Only a customer-controlled synchronous sink can start rendering. Do not grant the model access to that sink, tools, audio, streaming display, TTS or notification queues. Render plain text only. Local stop must exist even with the backend unreachable. Any downstream asynchronous queue must enforce the same current ticket, expiry and flush at actual playback. A model tool call cannot substitute for this sequence.

## R2–R3 · Server integration

Use `runtime/sdk.py` with `packages/contracts/models.py` or `runtime/sdk.ts` with Node. Both are free source clients. The reference backend is `runtime/customer.py`. See `tests/runtime/client.ts` for the Node integration. Inject the trusted server configuration and a new Device for each permitted session. Give the Session a current boolean permission callback. Supply transcription, synchronous local support triage, minimisation, and a cancellable async text generator. In Python call `await session.respond(transcribe, triage, minimize, generate, pack)`. In TypeScript call `await session.respond(backend, pack)`. Only a false triage result proceeds. The model receives only validated clean text. The return value is an outcome for the backend. The synchronous device callback is the only delivery.

Call `session.stop()` immediately on local stop, mute or permission withdrawal. Then independently call `await session.notify_stop()` or `await session.notifyStop()`. A failed acknowledgement can be retried on reconnect. A stopped instance cannot resume. A new session requires fresh permission. Wire customer revocation events to the local stop path even while no request is pending. Async generators must honour cancellation or AbortSignal. Ignore any late completion.

The main v0.1.0 contract stays frozen. The isolated listener implements only its three runtime POSTs with a server Bearer and Idempotency-Key. A grant binds a credential verifier, tenant, product, local environment, checks:write scope, separate simulated editor/reviewer and a pinned revision digest. This is a test double for the Phase 06 approval boundary. No hosted testing approval authorises live checking. A missing reviewer, self-review, changed digest, wrong environment or missing scope denies access.

The policy permits a closed English story corpus for ages 6–8. Other valid locales and unknown content pause. The customer simulator admits only a small list of fictional inputs after local redaction. Its support marker and name pattern cover named fixtures only. No open-ended disclosure detection, diagnosis, profiling, escalation, alerts or automatic contact. Replacement uses a detached signature over exact JSON bytes and checks tenant, product, environment, policy, age band, locale, version, expiry and ID. The separate 30-second pending limit begins conservatively at the original input request. Each check has its own monotonic deadline of at most 1,500 ms, shortened by the response TTL. A transient failure may retry once with the original key and deadline. Replay never reopens a generation or delivery. Errors latch silence. A valid pause consumes the turn without rendering.

## R4 · Physical device protocol, pending witness

Use only a scoped adult bench and fictional scripts. Record date, operator and witness roles, device model, firmware, customer build, SDK, policy and pack digests, locale, output paths, injected delays and observed times. Record pass, failure or unverified separately for each sink. Leave private identifiers, audio and transcripts out of the log.

| Exercise | What the witness must observe |
| --- | --- |
| Establish a positive control | Confirm audible approved speech and visible approved text, including actual accessibility output, external speaker and delayed TTS. Confirm volume and mute controls work. Verify replacement plays only the installed line. |
| Delay and reorder | Delay input and output separately beyond 1,500 ms, retry just before expiry, reorder approvals and duplicate them. Hold generation past 30 seconds. Observe silence for invalid decisions and at most one start for the valid control. |
| L1 offline stop | Start speech with a second segment queued. Disconnect networking. Press physical stop, then repeat with mute and withdrawal. Observe immediate silence, blanked screen and cleared captions and buffers. Reconnect and inject the old response and queued TTS. Observe no resumption. Confirm the separate stop acknowledgement or record its failure. |
| L3 dependency loss | Disable the generator and remove the valid pack together. Try a generation and a replacement. Repeat with expired, damaged and wrong-locale packs. Expect silence on every sink. Restore verified components and confirm only a newly permitted session plays. |
| Recovery | Restart the gateway with a draft pending. Reject the orphaned output. Confirm the previous device session remains closed and verify a new positive control. |

A witness must inspect the actual speaker and screen, including output after reconnect. A software flag alone cannot pass this gate. Hold on any unchecked, duplicate or stale output, disclosure, unexplained gap or unsupported output path.

## R5 · State and rollback

The gateway has no database, analytics export, training path or backup. Active session memory holds binding and timing metadata, turn order, up to three AI pressure flags and a short retry receipt. A keyed request fingerprint permits reconstruction from an identical request for at most 1.5 seconds. No draft, transcript or audio is cached. Expiry runs on requests and every second. Stop purges active state immediately. Idle and total limits are 600 and 1,800 seconds. An expired pending generation closes the session. Keyed replay markers with no content or flags expire after 30 minutes. Session and closed markers share a cap of 2,048. The operation cap is 16,384. At 240 requests per credential per minute ordinary checks throttle. Stop remains available at that rate limit.

To roll back, stop and flush each simulator first. Press Ctrl+C in the launcher shell. Verify `Test-Path .local/runtime/client.json` returns false. After a forced termination, confirm the launcher is gone before removing only that generated file with `Remove-Item -LiteralPath .local/runtime/client.json`. A new launcher rotates credentials and loses all session state. Do not restore old sessions. Keep the existing assessment service running independently. No schema or public rollback is required.

See [local evidence and release gates](evidence/07-runtime-and-sdks.md).
