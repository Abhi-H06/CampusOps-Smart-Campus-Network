# Phase 6 — Manual and Automated Tests

## A. Start and register your administrator

1. Extract the new ZIP into its own folder. Open the extracted folder in VS Code.
2. Run `.\START_HERE_WINDOWS.bat` in PowerShell.
3. Open the local address printed by the launcher.
4. The first screen asks for a **new administrator account**. Choose a unique password (minimum 12 characters). **No default password is included.**
5. After signing in, check that Overview, Local telemetry, Detection & alerts, Infrastructure, Network topology, Device inventory and Incident center still open.

## B. Test ML anomaly scoring

1. Open **Local telemetry** and select your active Wi-Fi/Ethernet adapter.
2. Browse a few normal websites while the app collects measurements. The collector polls every 2 seconds.
3. Open **ML anomaly analytics** and inspect the required sample count; at least **40 valid real measurements** are needed to train.
4. As an administrator, click **Train / retrain**. The model will train on locally stored OS counters, using the earlier 80% of samples for training and newer 20% for a holdout.
5. View anomaly-score history and the 0-score decision threshold. Results are **unsupervised outliers**, not evidence of cyberattacks.
6. Click **Run synthetic evaluation**. Review the explicitly marked artificial-spike benchmark. The test must not create real alerts.
7. If the detector observes 3 consecutive genuine outlier measurements, an event is saved in the ML event list. Use acknowledge/resolve to test workflow. You do not need to intentionally generate unusual traffic for verification.
8. Restarting the server clears the in-memory model. Your historical OS counter samples and alert records remain stored; click Train again.

## C. Test security and role separation

1. Open **Security & access**. Confirm the admin identity and operator audit timeline.
2. Create a separate **Viewer** or **Analyst** with its own temporary password. Do not reuse your administrator password.
3. Sign out and sign in as Viewer. Confirm dashboards are visible but changes, exports and monitoring-rule edits are not permitted.
4. An Analyst can view security events, export reports, and acknowledge events, but cannot create accounts or train ML.
5. Return to Admin. Verify your sign-ins and operator actions appear in the audit timeline.
6. Change password: the current user's active sessions will be revoked; sign in again with the new password.

## D. Automated tests

From your project folder:

```powershell
.\TEST_PROJECT_WINDOWS.bat
```

Or manually:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The automated suite covers existing monitoring and infrastructure tests as well as the Phase 6 authentication flow, session expiry/revocation, CSRF, role permissions, login rate limiting, training, event confirmations and synthetic evaluation labeling. Tests use isolated temporary databases and fake traffic fixtures; they do not scan remote addresses.

## Important security notes

- Run on your **own computer** only; the launcher binds to `127.0.0.1`. Do not expose this prototype directly on a public IP.
- Password hashes and session records are stored in `backend/data/security.sqlite3` (a local file; the database is not encrypted at rest).
- Other real network monitoring is limited to devices you own or are explicitly permitted to check. No automatic network sweep.
- The API includes guards but has **not** been independently security audited; it is not a production authorization solution.
