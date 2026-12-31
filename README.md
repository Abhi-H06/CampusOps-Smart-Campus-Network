# CampusOps 6.0 — Smart Campus Network

**Phase 6 · ML anomaly analytics + authenticated network operations**

A Windows-first local FastAPI and JavaScript network operations dashboard. This ZIP contains the entire project from Phases 1–6, including the existing virtual campus, real PC telemetry, statistical alerts, opt-in private-device monitoring, ML scoring, and an account-controlled operations console. No Node.js or npm required.

![Real ML score screen](docs/phase6-ml-desktop.png)

## Start in VS Code on Windows

1. Download and **Extract All** from `SmartCampus-Network-Phase6.zip`.
2. In VS Code open the extracted **folder containing `START_HERE_WINDOWS.bat`**, then open Terminal → New Terminal (PowerShell).
3. Run:

   ```powershell
   .\START_HERE_WINDOWS.bat
   ```

4. The launcher prefers **Python 3.12**, creates a virtual environment and installs dependencies (including scikit-learn and NumPy) when necessary. Internet access is required for the initial dependency install.
5. The application selects a free localhost port from **8001–8010**; open the exact URL shown in the terminal. Chrome normally opens automatically.
6. **First run:** create your own administrator login and a strong password. No default credentials are supplied.

If the launcher is not found because of an extra extraction folder:

```powershell
$bat = Get-ChildItem -Recurse -File -Filter START_HERE_WINDOWS.bat | Select-Object -First 1
if ($bat) { Set-Location $bat.DirectoryName; & $bat.FullName }
```

If you previously ran an older CampusOps project on port 8001, that is okay; this launcher chooses another free port. Keep the terminal open while using the dashboard.

## New in Phase 6

| Module | What it does | Real vs synthetic |
| --- | --- | --- |
| **First-run administrator setup** | Unique password, local session, sign-in/out | Real local security records |
| **Role-based access** | Admin / Analyst / Viewer permissions on backend routes | Real access enforcement |
| **Security & access** | User accounts, account deactivation, password changes, audit timeline | Real local actions |
| **ML anomaly analytics** | Train IsolationForest on OS network counter rates; inspect scores and alerts | Real local adapter data; unsupervised |
| **Synthetic benchmark** | Tests extreme in-memory injected traffic against a held-out set | Synthetic perturbations, NOT real attack accuracy |
| Existing local telemetry | Adapter statistics, byte/packet rates, persistent history | Real OS counters |
| Existing detection | Median/MAD rules, link-down/error monitoring, alert lifecycle | Real OS counter measurements |
| Existing Infrastructure | Approved private IPv4 ICMP checks and optional read-only SNMPv3 | Real opt-in target checks |
| Existing campus dashboard | Topology, simulation incidents, training data | Synthetic campus |

### ML train/test flow

- Select the active adapter under **Local telemetry**.
- Collect at least **40 valid measurements** (2-second collector interval).
- Open **ML anomaly analytics** → **Train / retrain** (admin only).
- See score history: **scores below zero** are outliers relative to your local model.
- The system records an ML event after **three successive outlier samples**, with cooldown and acknowledgment workflow.
- **Run synthetic evaluation** reports only simulated-spike sensitivity on a chronological holdout. These metrics are **not** proof of detecting actual cyberattacks.
- The model is **in-memory only**, so retrain after server restart. Local OS counter history and alert records remain in SQLite.

### Security permissions

| Ability | Viewer | Analyst | Admin |
| --- | :---: | :---: | :---: |
| Read virtual campus and local telemetry | Yes | Yes | Yes |
| Acknowledge/resolve diagnostic alerts | No | Yes | Yes |
| Download CSV, view audit timeline, run synthetic ML evaluation | No | Yes | Yes |
| Add monitoring targets, change rules, trigger simulations | No | No | Yes |
| Train model, create/deactivate accounts, update settings | No | No | Yes |

Passwords are salted and hashed with PBKDF2-HMAC-SHA256. Authenticated actions use server-enforced role checks, HttpOnly SameSite=Strict cookies, a CSRF header, and local-only origin/Host restrictions. Authentication state and event history live in a separate SQLite database. **This is local prototype security, not a production Internet-facing service or security-audited identity system.**

## File layout

```text
SmartCampus-Network-Phase6/
├── START_HERE_WINDOWS.bat         # Recommended Windows startup
├── TEST_PROJECT_WINDOWS.bat       # Runs automated tests
├── start.py                       # Browser launcher and port chooser
├── requirements.txt               # Python dependencies, including ML
├── backend/
│   ├── app.py                     # API routing + session/role guards
│   ├── security.py                # Local accounts, audit and sessions
│   ├── ml_security.py             # IsolationForest and anomaly events
│   ├── local_telemetry.py         # Real OS counters
│   ├── monitoring.py              # Phase 4 threshold alerts
│   ├── infrastructure.py          # Phase 5 approved private device checks
│   ├── store.py                   # Separate virtual campus data
│   └── data/README.txt            # Databases are created here after launch
├── frontend/
│   ├── index.html
│   └── assets/                   # CSS, images and dashboard JS
├── tests/                         # Automated module/API tests
├── docs/                          # Screenshots
├── PHASE6_TESTING.md
└── PROJECT_OVERVIEW.md
```

## Data and scope

- **On-device only:** the launcher runs on `127.0.0.1`, not `0.0.0.0`.
- **No network scanning by default.** Any Phase 5 infrastructure checks require adding an authorized private-IP target.
- **Real local counters are not packet capture, a speed test, or a security incident classification.**
- **Campus telemetry is simulated.** It is never presented as a real college network connection.
- This ZIP **does not import previous version databases**. Your old Phase 5 folder remains unchanged; this Phase 6 folder initializes its own accounts and data history.
- Protect local SQLite files using your Windows login; they are not encrypted at rest.

## Test and troubleshoot

```powershell
.\TEST_PROJECT_WINDOWS.bat
```

For full test cases, see [PHASE6_TESTING.md](PHASE6_TESTING.md). If the browser does not open, copy the exact localhost address from PowerShell. If Python packages fail to install, use Python 3.12 and retry with internet access.

**Phase 7 next:** security hardening and deployment review, reproducibility, data lifecycle, full testing and final project documentation.
