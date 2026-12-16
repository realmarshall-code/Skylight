# Hardware and evidence

## Read-only checks

Use a private installation configured for your own H805A controllers. Reserve addresses and enable LAN control. Stop other users of UDP 4002 on the same host. Run the following only when ready to contact the configured equipment.

```powershell
python -B probe.py
```

The probe sends scan and devStatus to the two configured targets. Exit 0 means both passed identity and status checks. Exit 1 means at least one check failed. Exit 2 indicates a socket setup error. Check LAN routing and local port ownership before retrying. Never publish raw results.

| Direction | Purpose |
| --- | --- |
| Browser → server TCP 8088 | Dashboard, status and commands |
| Server → controller UDP 4001 | Unicast scan with account_topic reserve |
| Server → controller UDP 4003 | devStatus and controller commands |
| Controller → server UDP 4002 | Replies. Source ports can vary. |

probe.query matches source IP and command, with up to three 2.5-second attempts per query. probe.check compares SKU, exact ID and reported IP. It checks onOff and brightness ranges. controls.apply_one performs an identity check before each physical write. Stopping or changing the deployment can skip a write. Whole-strand writes wait briefly before reading status again. A reported match is device telemetry. Someone must observe the lights to confirm appearance.

## Encoding and confidence

- Power uses turn. Brightness uses brightness. Native white uses colorwc with zero RGB and a positive colorTemInKelvin. Solid RGB sets kelvin to zero. Native temperature is a group setting. White within a coloured drawing is RGB #ffffff and may look different.
- patterns.py holds a recorded Christmas scene fixture for scene 11271. test_patterns.py compares the encoded frames with a captured sequence. That verifies reproduction of the message. Hardware and firmware can differ.
- Pixel drawings are experimental on H805A. patterns.encode groups zero-based indices by colour, writes the effect and speed, splits the drawing into an initial 14-byte payload and 17-byte continuation payloads, adds zero padding and an XOR check byte per frame, then appends a play frame. The ptReal command contains Base64 frames. Static uses speed zero on the wire. UI motion is an approximation.
- Both strands receive the same logical drawing. Controller order, physical direction, useful length, colour reproduction and actual movement require observation. No individual pixel telemetry is available through this implementation.

## Manual acceptance

1. Check both units in Settings and turn off competing automations. Keep a working recovery method available. Pause scheduling and wait until no trial is active.
2. With permission to change the lights, verify power, a native white setting and a solid colour. Compare both status cards with the installation. Check white temperature and brightness separately.
3. With both on, create a distinctive static layout with different first and last segments. Use Timed test only when someone can watch both strands. It waits 45 seconds and displays for about 90 seconds. Network delays may extend this.
4. Recovery requests on, 6500 K, then the selected white default or fallback temperature and brightness. It does not reconstruct the prior scene. Cancelling during the countdown stops the trial. Cancelling during display requests recovery. A restart or network outage can prevent it.
5. Confirm an effect only after visible success on both strands. Record firmware, orientation, observed count, effect, speed and results in a redacted report. Repeat separately for each movement type. Do not automate the confirmation endpoint.
6. Check the intended mode and scheduling state afterward. Resume can turn lights off immediately.

Keep observations, protocol hypotheses and reproducible byte fixtures separate in pull requests. See the original reference links in the [README](../README.md).
