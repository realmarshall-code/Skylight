# Contributing and releasing

Start with [the simulator](docs/START.md) and [the module map](docs/ARCHITECTURE.md). Describe the behavior you want to change, current evidence, expected result and test method. Identify what was simulated, mocked, measured on a controller or seen outdoors.

## Local checks

Run from the directory containing release.py. Node is optional for syntax checks. The application has no npm dependency.

```powershell
python -B maintain.py check
node --check ui.js
node --check studio.js
python -B release.py local
```

The Python check validates required documents, relative links, sample selection, version alignment and the unittest suite. test_app covers HTTP, controls and release switching. test_probe covers LAN reply handling with mocks. test_patterns covers packet fixtures and safety gates. test_routine covers scheduling and persistence. Tests can open loopback sockets. They do not establish physical compatibility.

### Manual acceptance checklist

- Check desktop and narrow screens. Verify six rows of twelve lights for white, RGB and drawings. Check both off, one on, unknown and changing brightness. Inspect reduced motion.
- Create a scheme, copy it, edit and cancel. Try a duplicate name, a disabled event reference and a reference from the default routine. Confirm that deleting an unreferenced test copy leaves its original intact.
- Use the example plan. Compare the first and final evenings with the following date. Check an overnight stop, an overlap rejection, leap day and the next schedule boundary. Verify Resume during daytime powers off in simulation.
- Try two tabs with different revisions. Expect a stale update to be rejected. Check temporary outages, a busy poll and a cancelled trial. Leave test sessions in paused simulation.
- Follow [hardware acceptance](docs/HARDWARE.md) only with an authorized operator. Record any missing observations.

## Carry documentation forward

The repository may contain one release at its root. The maintainer's working installation uses sibling folders named vMAJOR.MINOR.PATCH. In a version folder run the command below to create the next patch folder when development starts.

```powershell
python -B maintain.py next
```

This makes a fresh sibling from an explicit list, carries the guides, examples and maintenance scripts forward, advances version references and the rollback target, then tests the copy. It refuses an existing destination. It never deploys. If a check fails the draft remains available for inspection. Starting a release does not imply its features are finished.

Before tagging, replace the draft changelog entry. Compare the API table with app.Handler, check schema examples and migrations, review diagrams and confirmation rules, verify docs for any new files and update maintain.py and release.FILES as appropriate. Run checks on a fresh extraction. Keep older releases intact.

### Sharing

Use the source tree from a reviewed public export for GitHub. The private maintainer copy also has a site-specific export helper. Treat bare release.py ZIPs as private. Do not include personal settings, operational backups or the private exporter. For forks, keep deployment customizations outside the public branch. See [Security](SECURITY.md).

Before publication decide the intended license, review rights to fixtures and reference materials, and add an appropriate LICENSE if desired. This package does not choose licensing terms on the owner's behalf. Include relevant notices in all distribution manifests. Submit small, reviewable changes with tests, known limitations and updated documentation.
