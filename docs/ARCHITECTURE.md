# System architecture and data provenance

## Design goals

1. A useful operational console for learning campus networking and incident management.
2. Honest separation between **synthetic campus data**, **measured local computer traffic**, and **permission-based device checks**.
3. Least-privilege operator access with an auditable local administrative trail.
4. Local-only startup and reproducible Windows installation, plus non-network-exposed Docker demonstration.
5. Consistent SQLite storage, encrypted recovery and deterministic automated testing.

## Block diagram (Mermaid)

```mermaid
flowchart TD
    Browser[Browser UI - CampusOps 7.0] --> API[FastAPI + session / role / CSRF middleware]
    API --> Campus[Virtual campus simulation]
    API --> Telemetry[Real PC adapter counter collector]
    API --> Infra[Manually authorized ICMP / optional SNMPv3 targets]
    Telemetry --> Stats[Rolling median / MAD threshold rules]
    Telemetry --> ML[Local Isolation Forest model]
    Campus --> DB1[(Campus SQLite)]
    Telemetry --> DB2[(Local measurements + alerts SQLite)]
    Stats --> DB2
    ML --> DB2
    Infra --> DB3[(Infrastructure SQLite)]
    API --> Auth[(Accounts + sessions + audit SQLite)]
    Ops[Offline backup / verify / restore CLI] --> DB1
    Ops --> DB2
    Ops --> DB3
    Ops --> Auth
    Ops --> Encrypted[.co7bak AES-256-GCM archive]
```

## Tech stack

- **Frontend:** HTML, CSS and vanilla JavaScript, served from the same origin as the API; no Node/npm required.
- **Backend:** Python 3.12 recommended, FastAPI + Uvicorn.
- **Local telemetry:** psutil network-interface counters, sampled every ~2 seconds.
- **Anomaly engines:** independent rolling statistical thresholds and scikit-learn Isolation Forest (unsupervised).
- **Infrastructure monitoring:** individual approved private-IPv4 ICMP echo checks; optional SNMPv3 authenticated read-only GET for `sysName.0` and `sysUpTime.0`.
- **Persistence:** four local SQLite databases.
- **Maintenance:** Python standard library `sqlite3.backup`, `cryptography` AESGCM/scrypt, OS file locking, Docker Compose demo mode.

## Four database boundaries

| File | Data | Backup |
| --- | --- | --- |
| `backend/data/smartcampus.sqlite3` | Virtual devices, incidents, demo settings | Yes |
| `backend/data/local_telemetry.sqlite3` | Actual adapter measurements, rules, ML events | Yes |
| `backend/data/infrastructure.sqlite3` | Approved targets, checks and diagnostic incidents | Yes |
| `backend/data/security.sqlite3` | Accounts, password hashes, session hashes, security audit | Yes; sessions removed on restore |

The ML model parameters **do not persist**, even though training examples and event history do. Train again after restart.

## Authorization boundaries

- **Viewer:** read dashboards and metadata.
- **Analyst:** inspect audit feed and acknowledge diagnostic incidents.
- **Administrator:** configure targets, train ML, manage accounts, inspect operational diagnostics.
- Backup and restore are **terminal-only** and require the Windows account's local filesystem access. There is deliberately no web API that sends account backups to a browser.

## Data lifecycle

1. Sample real OS counters (bytes/packets/link status). Convert differences over sample interval to rates; reject invalid deltas.
2. Store valid measurements in the local SQLite database with a bounded retention policy.
3. Rule engine confirms sustained deviations; ML uses an unsupervised local model after adequate warm-up.
4. Display labeled diagnostics, not attack classifications.
5. Operator uses acknowledge/resolve actions. Events are stored separately from virtual campus incidents.
6. Backups snapshot committed SQLite state using the online backup API, encrypt and verify it. Offline restore revokes old sessions.

## Reliability notes

- No cross-database transactions: backup captures four valid SQLite snapshots successively, not one globally atomic instant.
- OS interface data are **traffic usage**, not ISP throughput capacity or packet contents.
- ICMP failure is recorded as *no reply*, not proof of a complete outage.
- Docker Desktop cannot expose Windows adapter counters to a regular Linux container. Use native Windows for local measurements.
- There are no claims of validated intrusion-detection accuracy without labeled real security events.
