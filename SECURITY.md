# Security and privacy

SkyLight assumes a trusted LAN. HTTP is unencrypted. There is no sign-in, per-user permission or device authentication protocol. Source-network and Host checks restrict reachability. Request headers reduce accidental browser writes. Clients with access can send their own headers.

- Start on loopback in simulation. Use a dedicated trusted network for real installations. Restrict access at the host and network boundary. Avoid public forwarding, shared Wi-Fi exposure or a proxy that makes untrusted traffic look local.
- Treat NAS share write access as deployment authority. Limit it to maintainers. Keep controller identifiers, network topology, calendar data, photographs, logs, configuration, backups and full status responses private.
- Use a clean export for public work. Ignore rules cannot remove already tracked files. Check the final file list and prior Git history before pushing. The ordinary release.py package is for private deployment and can contain actual site values.
- Keep credentials out of the code. The supplied scripts use the operator's existing share access. Review dependencies and rebuild with a tested pinned image when updating Python.
- If exposure is suspected, isolate the server, pause automation, check both devices and review access privately. Preserve relevant logs. Report sensitive details privately to the repository owner through a verified channel. Public issues should use synthetic examples.
