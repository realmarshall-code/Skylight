# SkyLight • first run and adaptation

SkyLight operates two Govee H805A outdoor light controllers together from a local web page. Python serves the UI, polls the controllers and evaluates the calendar. There is no cloud account, build framework or database. Test using the simulator before pointing the software at hardware.

## Run locally

Use Python 3.12 (the container baseline), a modern browser and a fresh directory. The application uses the standard library. Extract the sharing archive and enter its version folder. A repository clone can also run the simulator from the directory containing release.py.

```powershell
python --version
python -B -m unittest
python -B release.py local
```

On platforms where the interpreter is named python3, substitute that command. Open [the loopback dashboard](http://127.0.0.1:8088). Use the numeric IP and port exactly. Keep the terminal open. Exit with Ctrl+C. No NAS or controller is needed.

Start in a clean shell without BIND, DATA or CONTROL overrides. The local launcher sets SIM_ONLY=1 and creates control/settings.json only if absent. An existing standby configuration leaves the server idle. A mode retained from a prior installation or a different data directory can change the starting display. Use a fresh extraction for repeatable experiments.

## Five-minute walkthrough

1. Check the Simulation badge and two sample devices. A mixed initial power state exercises the house display.
2. Choose Light designer → New scheme. Enter Porch, choose White temperature, 4200 K and 75%, then Save. Home should show a six-by-twelve preview. Apply it and inspect both samples under Settings.
3. Select Porch again. Change the effect to Static, paint segments and choose Save as with another name. The original remains white. Motion previews run in the browser. The Test pattern button sends the draft pattern separately from the saved brightness.
4. Choose Porch under Default routine. Set fixed times of 18:00 and 23:30. Save. In Calendar select a date, add a single evening using the second scheme, then compare that day and the following day.
5. Resume schedule evaluates the clock immediately and enables automation. Outside the interval it requests power off. Pause again. Delete is disabled while any routine or event references a scheme.

## Installation settings

The public example uses documentation-only addresses and synthetic identities. The private working tree can contain actual values. Change settings in a private copy. No automatic discovery or .env loader is provided.

| File | Change | Check alongside |
| --- | --- | --- |
| probe.py | DEVICES maps two stable aliases to reserved IPv4 addresses and exact scan device IDs. Retain alias names for the sample logic. | app.sample, tests, order of house runs |
| controls.py | NETWORK defines the trusted client subnet | test_app.py network cases and firewall |
| compose.yaml | BIND is an IP owned by the host | release.URL, port 8088 and app.valid_host |
| release.py | NAS is the Windows SMB folder above version directories. URL is the dashboard origin. | Share access, project path and predecessor version |
| routine.py | Latitude in radians via radians(degrees), longitude in degrees east divided by 15, timezone and DST fallback | index.html labels, test_routine.py summer sunset and clock tests |
| index.html, studio.js, style.css | House outline, roofRuns, lamps, effects, paint tools and layout | patterns.validate, migration, preview strips and tests |

Keep device IDs as strings including punctuation. Use your own device inventory and enabled LAN control. The probe needs a known target and expected identity. Its local output can include identifiers. Keep it private. Only the two-device H805A setup is covered.

### Moving the sunset calculation

The reference clock is America/New_York. Check that ZoneInfo loads the intended zone. The fallback implements Eastern US rules since 2007. A change to zone name alone leaves that fallback incorrect. Review midnight conversion in sunset(), the 21:00 bound, DST exclusions and polar dates before supporting distant locations. Compare summer and winter evenings to known local times and check both clock changes. Changing the browser timezone has no effect on the scheduler.

### Drawing another house

The SVG uses a 740 × 362 viewBox with the origin at top left. Edit the outline separately from the #bulbs group. Each roofRuns entry is [startX, startY, endX, endY, count]. Bulbs sit at cell midpoints. Reverse endpoints to reverse a run. Split at unlit gaps. Each controller's ordered list must total 72. Match the order returned by /api/status. Changing wire direction in the drawing leaves the physical command unchanged.

For a different strand length audit the 72, 12 and 6 assumptions in patterns.py, studio.js, ui.js, CSS, tests and existing plans. Validate frame sizes and controller support before raising limits. Changing controller count also requires removing hard-coded group counts, sample states and assumptions about two roof groups.
