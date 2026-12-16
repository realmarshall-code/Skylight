# Operator handbook

## Deployment choices

Use [local simulation](START.md) to evaluate the software. For a standalone installation use the Compose file on a Linux host with host networking or import it into DSM Container Manager. The release helper targets Windows and a writable SMB share. The app itself uses the Python standard library. Keep site-specific changes in private storage. See [Security](../SECURITY.md).

### Preflight

- Verify host time, timezone rules, the two device reservations and the trusted client network. Check host TCP 8088 and UDP 4002 availability. The service binds to the exact BIND IP. Host networking provides no automatic port isolation.
- Give the application a dedicated writable data volume and read-only control directory. The Dockerfile runs as UID and GID 65534 with a read-only root filesystem. Verify file access if replacing the volume with a bind mount.
- Use a versioned folder matching probe.VERSION. Update release.NAS, release.URL, compose.yaml, controls.NETWORK, probe.DEVICES and the related tests together. The original library has no account system. Anyone admitted to the service can change modes.
- Use a standalone project name for each version. Never use a production data volume for a test run. Keep the prior project and its volume until recovery has been verified.

### Build and start on DSM

Run inside the configured private version folder. The stage action runs tests and produces a private source ZIP. It writes the explicit release.FILES list to the NAS, verifies bytes and refuses to replace different files. The documentation bundle travels separately. A changed file needs a new version directory.

```powershell
python -B release.py stage
```

1. In Container Manager, create a Project, choose the staged version folder and use its existing compose.yaml. Leave Web Station disabled. Build and start. A fresh staged control file requests standby.
2. Check the project build and container logs. Standby has no dashboard. The initial image build needs the pinned Python base image available.
3. When ready to switch, run the following. This can park the configured predecessor. Back up the active version before an upgrade.
   
```powershell
python -B release.py simulation
python -B release.py status
python -B release.py open
```

4. Verify the version, two simulated rows, house preview, scheme library and paused schedule. Complete an entire mock evening. Only an operator with permission should change to live. Changing mode pauses the schedule. Check the physical installation before authorizing automation.

### Standalone Compose alternative

Configure the same site files and use an isolated project. In a fresh version directory use the following commands on the host with Compose available. This bypasses the Windows NAS helper and starts in simulation.

```sh
python3 -B -c "import release; print(release.prepare(release.ROOT, 'simulation'))"
docker compose up --build -d
docker compose logs --tail 60
```

prepare preserves existing settings. Inspect them before starting. The minimal control object contains mode (standby, simulation or live), interval (integer 15–300 seconds) and revision (a new opaque string on each deployment switch). The monitor watches the file. Changing it can restart the listener. Use separate projects and one active instance. To park a standalone version stop its project without removing volumes.

## Upgrade and rollback

1. Finish trials. Record mode, enabled state, verified effects and version. Pause scheduling. Export from the **active release folder** using the configured URL. Choose a fresh file path in private storage.
   
```powershell
python -B release.py backup --file ../private-plan-backup.json
```

2. Stage the next release and build its project. Activate simulation from the **new folder**. The helper only knows its direct predecessor. If skipping versions, explicitly park the actual active project and verify ports are free.
3. Restore while paused. This replaces the target plan. Retain independent backups of both versions.
   
```powershell
python -B release.py restore --file ../private-plan-backup.json
python -B release.py status
```

4. Compare names, dates, recurrence, brightness, temperature, offsets and preview dates. Export again and compare JSON objects after migration. The backup contains only the plan. Confirmations, logs, mode, sample states and in-progress tests are separate. Recheck required effects on the new project before enabling scheduled operation.
5. Refresh browser tabs. Verify device identity and power in live mode when authorized. Choose Enable to wait or Resume to apply the current state immediately.

**Rollback warning.** The rollback action on the newer release explicitly selects **live** for the predecessor. It uses the older project's own volume. It does not copy recent plans. For a simulation recovery, request standby from the newer folder, wait for it to stop serving, then run simulation from the predecessor folder. Verify the version and schedule again. Avoid importing newer plan formats into old code without testing compatibility.

The switch journal restores unchanged control files after a failed switch. It does not undo hardware state or application data changes. Confirm only one instance owns the listener. If unavailable, inspect DSM project logs and control files. Preserve volumes.

## Troubleshooting

| Symptom | First checks |
| --- | --- |
| Container runs but no page | Standby, host IP, firewall, control permissions, duplicate listener, correct numeric URL |
| HTTP 403 | Exact Host with port, client subnet, origin, JSON content type and required header |
| 409 or 423 | Refresh status, check mode, current due, polling, active trial and other writers |
| Health passes but no devices | Check VLAN routes, LAN control, UDP 4002 contention, exact SKU, IDs and IPs |
| Mixed power or stale status | Inspect both diagnostics. A row ages out after interval plus 35 seconds. Check each physical strand before another action. |
| Wrong time or missed event | Check date, annual start year, local NAS clock, offset, enabled state, effective scheme and outcome. Use Resume only when ready for immediate output. |
| Wrong effect | Confirm correct drawing, firmware, physical direction and speed. A sent pattern is a request. Check other automations. |
| Missing state | Check project and named volume. Inspect data/routine.json, events.log and rotation files privately. Preserve a copy before repairs. |

The CLI status output can contain the entire plan. Redact it before reporting issues.
