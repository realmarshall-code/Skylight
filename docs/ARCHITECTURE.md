# Architecture and extension guide

## Control flow

```mermaid
flowchart TD
  UI["index.html + ui.js + studio.js"] -->|HTTP| H["app.Handler"]
  H --> M["app.Monitor"]
  F["control/settings.json"] --> S["app.main / serve"]
  S --> M
  M <--> P["data/routine.json"]
  M --> R["routine.py • time and scheme resolution"]
  M --> C["controls.py • validation and writes"]
  C --> E["patterns.py • RGB drawing and scene frames"]
  C --> Q["probe.py • identity and status"]
  M --> Q
  Q --> D["Two LAN controllers"]
  C --> D
```

## Where to start reading

| Change | Entry points | Regression focus |
| --- | --- | --- |
| Dashboard status | app.Monitor.snapshot, ui.render, studio.renderHouse | stale, unavailable, mixed, simulated and off |
| Scheme editor | studio.openScheme, persistScheme, schemeUsage, ui.save | references, unsaved changes and concurrent tabs |
| Calendar | ui.editor, saveEvent, drawPicker, routine.validate, active, night | inclusive dates, overlaps, annual wrap and leap day |
| Clock | routine.now, sunset, timeline, current, Monitor.scheduled and resume | midnight, skipped boundaries, exact end |
| Hardware | probe.check, controls.apply_one, patterns.encode | identity failure, independent results and packet fixtures |
| Release | release.prepare, stage, switch, verify, app.main | revision changes, standby, partial failure and rollback |

## Process and state

app.main supervises one active configuration. Standby releases the HTTP listener and polling socket. A control file change causes serve to stop its worker and close the server before restarting. The standard-library ThreadingHTTPServer handles requests. A background thread polls, evaluates schedules and advances trials. The UI fetches status about every five seconds, independently of the hardware interval.

Monitor.lock protects shared snapshots and row updates. Monitor.io serializes controller work and mutations. A writer waits briefly for this lock and can receive 423. Keep long socket operations outside the snapshot lock. Scheduled changes and manual requests use the same group command path. Individual controller requests are sequential. A partial result can leave the strands different. No transaction reverts a successful strand.

There are two revisions. The deployment revision comes from control/settings.json and appears in /health. A settings edit generates an application revision returned by /api/status. Use that revision for writes. Ordinary Apply can leave the revision unchanged. Persisted settings include the deployment token. A matching deployment can restore mode and enabled state after restart. A new deployment pauses scheduling. Temporary files are replaced atomically on the same filesystem. Keep a single process per data volume.

The browser loads deferred classic scripts in HTML order. ui.js owns the shared current snapshot, busy state, forms and calendar. studio.js supplies scheme controls and the SVG renderer. Event handlers depend on both files. The status fetch sequence suppresses late responses. Keep text from users in textContent or Option. Assets are served from an explicit allowlist in app.py. New assets must also reach release.FILES, .dockerignore and Dockerfile.

## Time and output

The scheduler compares local minute strings. Each active evening uses an inclusive start and exclusive end. current() considers yesterday for a post-midnight stop. A matching event replaces the default for that evening. The current minute is recorded before a scheduled send. There is no replay of missed boundaries or startup reconciliation. Enable waits for a boundary. Resume applies the current result and enables future boundaries. A manual tile leaves scheduling as it was. An unconfirmed live drawing can be skipped at execution. Check the outcome even when enabled.

Colour schemes request power, colour, then brightness. Drawing schemes request power, brightness, then pattern. The raw pattern has its own protocol parameters. Verify physical brightness separately. Power off is a single group request. Timed tests and the most recent pattern overlay are in memory. A service restart can interrupt recovery.

Reported colour is whole-controller telemetry. roofPatterns records the last sent drawing per successful target. Power, white, RGB and mode changes clear the overlay. Changes from another app can leave an outdated drawing. The SVG approximation and the factory colours are illustrative. Never turn these into a claim of optical confirmation.

## Extension recipes

**Add an effect.** Define its value and evidence in patterns.py. Decide whether it needs a separate payload schema. Update routine validation and resolution, effect options, preview animation, roof renderer and confirmation policy. Cover encoding, status, migration and invalid input. Keep untested effects behind the visual check. A confirmation currently applies to an effect family, across drawings.

**Add a saved field.** Update defaults, migrate, validate and the selected render/save path together. Load the old example, round-trip through restore and save, then compare scheduled commands. Older releases may reject the new shape. Preserve their volumes.

**Add a route.** Extend the handler allowlist and exact input validation. Enforce group scope, revision, busy and trial checks. Add HTTP tests for wrong origin, stale input and simulation with zero controller sends. Document the response and timeout behavior.

**Add deployment options.** Keep deployment settings separate from plan data. Test the journal with a simulated interrupted switch. Retain exact image tags and check port ownership before enabling a second instance.
