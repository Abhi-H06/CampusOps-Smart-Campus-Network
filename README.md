# CampusOps 7.0 â€” Smart Campus Network

**Final academic release | Windows-first local network operations lab**

CampusOps combines **three clearly separate data sources**: a *simulated college network*, *real counters from this PC*, and *opt-in monitoring of individual authorized private-IP devices*. Statistical alerts and Isolation Forest ML analyze real PC traffic as **unverified anomalies, not confirmed attacks**.

**Phase 7 adds:** security response headers and input limits, an admin-only Operations & recovery page, encrypted SQLite backups, integrity-checked offline restore, clean migration from Phase 6, Docker/Compose demo configuration, deployment diagnostics, test automation, and delivery documentation.

This release preserves the Phase 6 web UI, local measurements, detection engine, device probes, ML training, accounts and role-based access. It remains a **local educational system**, not a security-audited public service.

## Start on Windows (recommended)

1. **Extract All** from `SmartCampus-Network-Phase7.zip`. Open the extracted folder containing `START_HERE_WINDOWS.bat` in VS Code.
2. Open a PowerShell terminal (Terminal -> New Terminal).
3. Run:

   ```powershell
   .\START_HERE_WINDOWS.bat
   ```

4. Python 3.12 is recommended. The launcher creates `.venv` and installs required packages on first run. An internet connection is needed for installation.
5. Open the **localhost URL printed by the launcher** (normally `http://127.0.0.1:8001`; ports 8001â€“8010 are considered). It may open automatically. **Keep the terminal running.**
6. First run: create **your own** administrator username, display name and 12+ character password. There is **no preset password**.
7. Select your Wi-Fi adapter under **Local telemetry**, then open **Operations & recovery** for operational status.

If the launcher is not found in PowerShell, you are probably outside the extracted inner folder:

```powershell
$bat = Get-ChildItem -Path . -Recurse -File -Filter START_HERE_WINDOWS.bat | Select-Object -First 1
if ($bat) { Set-Location $bat.DirectoryName; & $bat.FullName }
```

## Continue from your existing Phase 6 data (optional)

This new ZIP intentionally starts with empty databases so it **does not silently overwrite an existing account**. If you want your Phase 6 accounts, configuration, alerts and history, perform a one-time import **before opening Phase 7 for the first time**. Stop the Phase 6 server (`Ctrl+C`) and follow [BACKUP_AND_RECOVERY.md](docs/BACKUP_AND_RECOVERY.md). Imported sessions are invalidated; login with your existing credentials. If you've already created a Phase 7 account, don't run the import over it.

## What's included

| Capability | Data provenance |
| --- | --- |
| Network map, inventory, incident simulations | Simulated campus |
| Wi-Fi/Ethernet upload/download, interface state, graphs, CSV | Real Windows OS counters |
| Median/MAD alert rules and acknowledgments | Real local counter measurements |
| Isolation Forest training, anomaly scores, event history | Real local measurements; no labeled attacks |
| Synthetic ML spike benchmark | Synthetic in-memory perturbations only |
| Individual ICMP checks and optional SNMPv3 GET | Real, only with target-specific authorization |
| Admin / Analyst / Viewer access, password change, audit | Local role-enforced FastAPI / SQLite |
| Operations diagnostics, security headers, offline recovery | Real local operational checks |

## Phase 7 commands

| Action | In PowerShell / File Explorer |
| --- | --- |
| Start dashboard | `.\START_HERE_WINDOWS.bat` |
| Run full tests | `.\TEST_PROJECT_WINDOWS.bat` |
| Check databases | `.\DIAGNOSTICS_WINDOWS.bat` |
| Create encrypted backup | `.\BACKUP_WINDOWS.bat` |
| Verify a saved backup | `.\.venv\Scripts\python.exe -m ops.manage verify "backups\FILENAME.co7bak"` |
| Restore (server must be stopped) | `.\RESTORE_WINDOWS.bat "backups\FILENAME.co7bak"` |
| Optional Docker demo | `docker compose up --build` |

The backup password is typed interactively; never put it in a script, a URL, or command-line arguments. The encrypted `.co7bak` files contain account database records and should not be published. The encryption passphrase **cannot** be recovered if forgotten.

## Operational scope and security

- Windows launcher binds **127.0.0.1 only**; remote access and internet exposure are unsupported.
- User passwords: salted PBKDF2-HMAC-SHA256. Sessions: HttpOnly SameSite=Strict cookies + CSRF header. API authorization is enforced server-side by role.
- Phase 7 adds CSP, anti-framing, permissions restrictions, MIME-sniffing protections, 64 KiB declared API request-size guard, and an **exclusive data lock while the app is running**.
- Backup format: **AES-256-GCM** with scrypt-derived key. It uses SQLite's online backup API and checks every embedded database, with a manifest hash. Restore requires stopping the server, invalidates sessions, and creates a pre-restore encrypted recovery copy when previous data exists.
- Backups can be created while server runs, though the four SQLite databases are captured one at a time; they are not a globally atomic point-in-time transaction.
- The app does **not** capture packets, browser history, or passwords, and does not scan the LAN for devices. Real device polling is opt-in only for authorized private IP addresses.
- The ML model is in-memory; **retrain after each server restart**. Historical samples and diagnostic events persist.

## Documentation index

- [ARCHITECTURE.md](docs/ARCHITECTURE.md) â€” components, data flow and explicit provenance
- [DEPLOYMENT.md](docs/DEPLOYMENT.md) â€” Windows, Python CLI, Docker demonstration and troubleshooting
- [BACKUP_AND_RECOVERY.md](docs/BACKUP_AND_RECOVERY.md) â€” encrypted backup, validation, restore, Phase 6 import
- [SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md) â€” safeguards, threat assumptions, and known limitations
- [PHASE7_TESTING.md](docs/PHASE7_TESTING.md) â€” automated checks and manual release acceptance
- [FINAL_PROJECT_REPORT.md](docs/FINAL_PROJECT_REPORT.md) â€” academic report outline, objectives, methodology and evaluation boundaries
- [PRESENTATION_AND_VIVA.md](docs/PRESENTATION_AND_VIVA.md) â€” demo script and common viva questions
- [RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) â€” step-by-step final handoff

**Do not deploy this sample on a public domain.** The optional Docker setup publishes the service on host **127.0.0.1 only**. On Docker Desktop, psutil observes the **container**, not your Windows host's network adapter. Use the Windows launcher for real host telemetry.

