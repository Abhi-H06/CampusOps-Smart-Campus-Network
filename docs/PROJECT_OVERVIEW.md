# CampusOps 7.0 — Project overview

Final stage of a seven-phase CSE Data Science capstone prototype. Features preserved: enterprise simulated campus network UI, device inventory, topology, incidents, real local Windows adapter telemetry, statistical alerts, permission-based ICMP / optional SNMPv3 checks, unsupervised Isolation Forest on real PC measurements, and Admin/Analyst/Viewer authentication.

New in this Phase 7 release:

1. Admin-only Operations & recovery interface with storage and backup diagnostics.
2. Security response headers: CSP, Permissions-Policy, anti-framing, nosniff and same-origin resource policy.
3. Bounded API request payloads and protected API documentation.
4. Exclusive OS data-directory lock while server runs to prevent unsafe offline restore.
5. AES-256-GCM encrypted backups using scrypt, SHA-256 manifest and SQLite online backup.
6. Verify, offline restore, pre-restore safety copy, and session invalidation.
7. Optional non-destructive import of Phase 6 data into fresh Phase 7 installation.
8. Windows scripts for start, tests, diagnostics, backup, restore and import.
9. Docker Compose local demo (loopback host port, nonroot, reduced privileges).
10. Documentation package, reproducible tests and submission/viva guide.

Release scope: local educational software. Not designed for public network exposure, security certification or unapproved campus scanning. See README.md for getting started.
