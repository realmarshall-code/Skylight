# HTTP contract and plan format

The dashboard uses plain HTTP on TCP 8088. Use the exact bound numeric host and port. No authentication or TLS is provided. Every admitted client can control both strands and change the plan. See [Operations](OPERATIONS.md) before connecting a network.

## Read and preview

Run the simulator first. This PowerShell example reads the current status and previews a date without writing to controllers or changing a plan.

```powershell
$origin = 'http://127.0.0.1:8088'
$status = Invoke-RestMethod -Uri "$origin/api/status"
$headers = @{Origin=$origin; 'X-SkyLight'='apply'}
$preview = @{revision=$status.revision; day='2027-07-04'} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$origin/api/preview" -Headers $headers -ContentType 'application/json' -Body $preview
```

GET /health returns ok, version and the deployment revision. A stalled worker can return 503. A healthy server can still have offline lights. GET /api/status returns an application snapshot.

| Snapshot fields | Meaning |
| --- | --- |
| version, revision, mode, interval | Release, opaque settings revision, simulation or live, polling seconds |
| devices, available, group | Alias-keyed telemetry, usable count and group power summary. Inspect state before using power, brightness, color and checked (Unix seconds). Missing values are possible. |
| plan, enabled, today, upcoming | Saved plan, scheduler switch, tonight's resolved display and next planned boundary |
| due, canResume | Scheme name or JSON null for off, and current effect eligibility. An active trial or busy device can still block a request. |
| outcome, requested, roofPatterns | Latest saved outcome, pattern message and transient per-controller drawing requests |
| trial, pending, verified | Test phase and remaining seconds, effect awaiting human confirmation and previously confirmed effect names |

## POST routes

Every body is a JSON object including revision from /api/status. Send Origin matching the HTTP origin, Content-Type exactly application/json, X-SkyLight set to apply, and a positive Content-Length up to 196608 bytes. Chunked transfer is rejected. A browser sends Origin and Content-Length itself. Request bodies use the exact fields below in addition to revision.

| Path | Additional fields | Successful response and effect |
| --- | --- | --- |
| /api/preview | day as YYYY-MM-DD | Resolved night. Read-only. Requires the revision field but currently returns before comparing it. |
| /api/settings | Exactly one of mode, enabled or plan | Snapshot. Mode change pauses automation. Replace a whole plan, never a partial patch. |
| /api/apply | target equal to all, action, value | Map of controller aliases to result strings. Sends a single group command. |
| /api/scheme | name | Snapshot after applying a saved scheme. Retains scheduler setting. |
| /api/resume | due copied from status, including null | Snapshot after enabling and applying the current interval. Rejected if due changed. |
| /api/trial | value as raw pattern or the string cancel | Snapshot. Requires scheduling paused and, in live mode, both lights on to start. |
| /api/confirm | effect matching pending | Snapshot after recording visual confirmation in live mode. Requires a real observer. |

Apply values are integer 0 or 1 for power, integer 1–100 for brightness, integer 2700–6500 for white, an array of three integers 0–255 for rgb, or a raw design for pattern. Raw designs omit brightness. Only the group target is accepted. HTTP 200 can include skipped or failed controller operations. Check each reply.

Errors may be HTML. 400 covers invalid input or unavailable effects, 403 host/header/route checks, 404 unknown GET, 409 stale revision or incompatible state, 423 busy or trial. Read status again before retrying. After a timeout assume the outcome is unknown. Never replay a live write blindly.

## Persistent plan

[Complete synthetic example](../examples/plan.json) includes all required fields. It can be checked offline with the command below from the project root.

```powershell
python -B -c "import json,routine; p=json.load(open('examples/plan.json')); routine.validate(p); print(routine.night(p,routine.date(2027,7,4)))"
```

Expected selection is Summer weekend → Blue at 65%. The disabled rehearsal remains in the calendar data. The offset advances sunset by ten minutes. To try the example in a disposable simulator, use the same headers above, fresh status and the following guarded request. This replaces the local plan.

```powershell
$origin = 'http://127.0.0.1:8088'
$status = Invoke-RestMethod -Uri "$origin/api/status"
if ($status.mode -ne 'simulation' -or $status.enabled) { throw 'Use a paused simulation' }
$plan = Get-Content -Raw examples/plan.json | ConvertFrom-Json
$body = @{revision=$status.revision; plan=$plan} | ConvertTo-Json -Depth 12
Invoke-RestMethod -Method Post -Uri "$origin/api/settings" -Headers @{Origin=$origin; 'X-SkyLight'='apply'} -ContentType 'application/json' -Body $body
```

- library maps up to 180 unique scheme names to designs including brightness. Names should be trimmed to 1–48 characters. defaultScheme and every event scheme must exist. A disabled event still owns a reference.
- White uses effect white and kelvin. Solid RGB uses effect solid and color in #RRGGBB. The factory design uses effect christmas alone plus saved brightness. Drawings use effect static, forward, reverse, cycle, twinkle or breathe, integer speed 1–100 and exactly 72 hex pixels. Static still requires speed in storage.
- Top-level kelvin and brightness remain for migration and fallback test recovery. The selected scheme governs scheduled output.
- start is sunset or HH:MM from 03:00. offset is an integer from −120 to 120 minutes. off is later than a fixed start, later than 21:00 plus offset for sunset, or 00:00–00:59 next morning.
- events holds up to 100 entries with name, first, last, annual, enabled and scheme. Dates span 2007–2099 and include both endpoints, at most 365 evenings. Annual events start in their first year and repeat by month and day, including year wrap. Enabled events cannot overlap.
- routine.migrate converts older defaults, palettes and embedded drawings into named schemes. Validate before and after conversion. Back up the original first. Plan exports exclude deployment state, confirmations and logs.
