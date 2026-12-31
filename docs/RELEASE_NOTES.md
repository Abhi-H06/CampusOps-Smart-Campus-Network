# CampusOps 7.0 — Release notes (31 December 2026)

## Phase 7 delivered

- Preserved all Phase 6 modules: synthetic campus, live local host counters, rules/alerts, individual approved-device checks, Isolation Forest, local accounts, user roles and audit.
- New administrator-only **Operations & recovery** UI; source labels and privacy caveats remain visible.
- Added CSP, anti-framing, permission restrictions, MIME protections and API declared-body-length guard.
- Added exclusive OS data-directory locking to prevent unsafe restore while FastAPI is active.
- Added encrypted AES-256-GCM `.co7bak` archives with scrypt passphrase derivation, SHA-256 manifest, per-database SQLite integrity checks, verification, offline restore, pre-restore encrypted safety archive and session invalidation.
- Added explicit optional Phase 6 database import into a brand-new Phase 7 data directory; no automatic account overwrite.
- Added Windows diagnostics, backup, restore and migration scripts; minimal nonroot localhost-only Docker demo.
- Added architecture, deployment, security, recovery, testing, academic report, handoff checklist and viva documentation.

## Test evidence at build time

- **58 automated Python tests passed** (49 existing Phase 6 cases and nine Phase 7 additions) in a Linux test environment with Python 3.13.
- Tested live FastAPI health and admin-only Operations API.
- Tested an encrypted backup from databases while the local server was running, successful verification and safe rejection of an offline restore attempt while the server held the lock.
- Visual QA used Chromium with genuine FastAPI JSON response fixtures because this environment blocks direct Chromium browsing to localhost. No browser JavaScript errors or mobile horizontal overflow in that fixture-based QA.
- A Windows installation, physical SNMPv3 router exchange and Docker Desktop execution were **not** performed in this environment. Run the Windows acceptance checklist yourself.

## Known limitations

This remains a local CSE project prototype and must not be exposed to public networks. Docker samples container interfaces, not the Windows host. Backup files contain private account hashes and measurements and must not be published. The ML engine is not a validated intrusion detection system and is retrained after restart. Four separate DB snapshots are not a globally atomic transaction.
