# SkyLight v1.0.8

SkyLight is a self-hosted dashboard for two Govee H805A outdoor light controllers. Create white or RGB schemes, preview a roofline and schedule sunset lighting with calendar overrides. The simulator runs without hardware. Individual LED drawings and motion effects need physical verification.

## Start here

Use Python 3.12 in a fresh extraction with no deployment overrides. Run these commands from the folder containing release.py.

```powershell
python -B maintain.py check
python -B release.py local
```

Open [the local simulator](http://127.0.0.1:8088). Stop it with Ctrl+C. The public distribution uses synthetic controller identities and example addresses. Configure a private copy before connecting real devices. The dashboard has no login.

| Goal | Guide |
| --- | --- |
| Run, configure or adapt the roofline | [Getting started](docs/START.md) |
| Follow a command through the code | [Architecture](docs/ARCHITECTURE.md) |
| Integrate another client | [HTTP API and plan format](docs/API.md) · [Example plan](examples/plan.json) |
| Understand device behavior | [Hardware and test evidence](docs/HARDWARE.md) |
| Deploy, back up or recover | [Operations](docs/OPERATIONS.md) · [Security](SECURITY.md) |
| Extend or maintain SkyLight | [Contributing](CONTRIBUTING.md) · [AI handoff](AGENTS.md) · [Release notes](CHANGELOG.md) |

## Example installation (replace before use)

The sample NAS is 198.51.100.50 and the sample LAN is 198.51.100.0/24. Both are placeholders.
All clients on the subnet can operate the lights and edit the schedule. HTTP
is unencrypted. Do not expose the service to the internet or forward untrusted
traffic through a LAN proxy. Both H805A controllers always operate as one group.

## Daily use

Home lists saved schemes. Apply requests power on, the scheme and brightness
for both strands while preserving the schedule setting. Resume schedule
enables automation and applies the current evening's scheme immediately,
including a previous night's event after midnight, or powers off outside
the window. Live execution skips unconfirmed drawings. Settings holds
individual commands and diagnostics. Importing a v1.0.6 backup creates
schemes for its white default, saved designs and event displays.


The top button changes mode for everyone. Simulation makes no controller
requests. Live reads status and enables manual Apply. Changing mode pauses the
scheduler, discards sample output and never applies a scene. The stored routine
and events are shared across modes. Use Enable schedule separately. Coordinate
existing Govee automations first. SkyLight never changes the Govee schedule.

The editable default is 4200 K white at 100%, New York City sunset to 11:30 PM
Eastern. Local sunset uses an astronomical approximation at 40.7128 N, 74.0060 W.
The clock uses America/New_York, with current US rules as a fallback where
zoneinfo is unavailable. Ensure NAS time is correct. Sunset offsets are in
minutes. Fixed starts are from 03:00 onwards. Stop later the same evening or
between midnight and 00:59 next morning. Sunset stops must be later than
21:00 plus offset or in that midnight window to avoid seasonal overlaps.

Manual Apply sends only the selected setting and stays in effect until the
next scheduled boundary. At start SkyLight requests power on, colour and
brightness. At end it requests power off. Each device must pass an identity
check before each command. Requests are sequential, with reported status
checked per device. Check visible output if uncertain. No periodic reapplication,
startup writes or catch-up after missed actions. Schedule actions are recorded
before sending, so interruptions may require a manual correction.

## Calendar

Select a day, Add event, set inclusive first and last evenings and choose
whether it repeats annually. Events inherit nightly hours and override the
default colour and brightness. Enabled events cannot overlap. Edit, disable or
delete them on Scheduled events. That page lists saved events in start-date
order and can also create events. The Calendar tab focuses on monthly previews.
Use the First evening and Last evening buttons to select dates in a weekday
grid. Both endpoints count. A one-night event moves both dates together when
its start changes. Select Same as first evening to return to one night. Disabled entries have no effect. For July 1–4
save the Red / White / Blue lights preset in Light designer and select that scheme. Preview shows the repeating sequence,
not a surveyed roofline. July 5 automatically uses the default.

## House display

The header follows the three gables in the supplied photo. Controller placement
and order are provisional. LowerRun represents the lower left gable and connecting
eaves, UpperRun the higher peaks and right side. Each run has 72 dots. Power,
brightness and whole-strand colour come from the controller status in Live.
Grey means unknown and dark dots mean off. Patterns show the last SkyLight
request per controller, with approximate motion. External app changes to
individual lights cannot be verified. A power, white, RGB or mode change
in SkyLight clears the pattern overlay. Simulation uses sample state.

## Light designer

Select a scheme to edit it. New scheme resets the form. Save creates a
unique name or updates the selected scheme. Save as copies edits to a new
name. Cancel returns to a fresh scheme. Delete requires removing all links
from the default routine and events first, including disabled events.

One drawing is mirrored from each controller end. The assumed layout is six
segments of twelve lights per strand. Select a colour and click a light or
a numbered segment. Use the segment preset for white, blue and red repeated
twice. Individual white is RGB #ffffff. The colour temperature control acts on
the entire installation and does not provide a mixed native white channel.

Save a design by name to reuse it in the event editor. Default routine and events reference schemes by name. Replacing a scheme
updates all linked schedules. Save under a new name for a separate version. Motion previews approximate appearance. The factory Christmas effect
uses scene 11271, reproduced from the example LowerRun log. Offline tests
compare its eight encoded frames to the log. Historical source catalog
https://github.com/robisonjoel/govee-local-api/tree/feat/parameter-scenes

The RGB drawing encoder is experimental. Protocol references
https://github.com/damient/govee-toolkit/blob/main/docs/protocol/ble.md
and https://github.com/rnodern/govee-h617a-ble/blob/main/custom_components/govee_h617a_ble/diy.py
describe drawing formats on other models. Static uses forward motion at zero
speed as a hypothesis. Do not infer H805A playback, indexing, motion, white
quality or appearance from the simulator, a send result or global status.

Test pattern sends one design to both controllers after identity checks. Start
with both on. For a hands-free test, pause scheduling and choose Timed test.
There is a 45-second lead and a 90-second display. The NAS then requests power
on, 6500 K, the saved default temperature and brightness. This is a visible
recovery, not a restoration of an arbitrary scene. The NAS must stay running.
If recovery fails, use Govee Home to cycle power and change white temperature.
Do not stop or upgrade the NAS project during an active test.

Confirm an experimental effect only after both strands visibly match the
requested effect. Confirmation enables scheduling for that effect, including
other drawings using it. An ordinary repeating palette uses Static. The
Christmas factory effect can be scheduled directly. Backups include the
library and calendar, but visual confirmations stay on the NAS volume.

## Release operations

Run python -B release.py ACTION from C:\Skylight\v1.0.8.

- local starts loopback-only simulation. package runs offline tests and zips source.
- stage also verifies files on \\198.51.100.50\Docker\SkyLight\v1.0.8.
- Create skylight-108 in DSM Container Manager using the existing compose.yaml.
  Skip Web Station and start. New projects start in standby. Use new tags for new builds.
- simulation or live parks v1.0.7, activates this project with scheduling paused
  and checks readiness. status reads the active UI mode. open launches the browser.
- backup exports the default and calendar as a timestamped JSON file.
  restore --file PATH imports and checks a saved plan while scheduling is paused.
- rollback parks v1.0.8 and reactivates v1.0.7 **in live mode**. See the operations guide for simulation recovery. Refresh browser
  tabs after switches. The two versions keep independent plan volumes. Back up the active plan before
switching versions and restore it on the new dashboard while scheduling is paused.
- standby releases the listener and polling port. Keep both DSM projects available.
  If a supervisor fails, stop the affected project in DSM before starting the other.

Keep the named volume containing /data/routine.json and rotating events.log.
The read-only control folder holds deployment mode and revision. A dashboard
mode change persists in the volume until the next deployment switch.
Do not start other probes on UDP 4002 while active.
