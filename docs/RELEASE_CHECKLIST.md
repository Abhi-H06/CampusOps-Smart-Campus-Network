# CampusOps 7 — final handoff checklist

- [ ] Extract the ZIP and confirm `START_HERE_WINDOWS.bat`, `backend/`, `frontend/`, `tests/`, `ops/` are visible.
- [ ] Start via VS Code terminal and verify the localhost URL.
- [ ] Create an administrator account (no default credentials), or opt-in to Phase 6 import before first run.
- [ ] Confirm Overview, Local telemetry, Detection & alerts, ML analytics, Infrastructure, Topology, Devices, Incidents, Traffic, Security, Configuration, Operations screens.
- [ ] Confirm campus sections are marked SIMULATION; real PC sections are marked REAL LOCAL DATA.
- [ ] Run `TEST_PROJECT_WINDOWS.bat` and record successful test count/version.
- [ ] Run `DIAGNOSTICS_WINDOWS.bat` and verify database quick checks are OK.
- [ ] Create an encrypted backup; verify it with the correct passphrase; store the passphrase securely and separately.
- [ ] Test restore using a **nonessential copy** of the project folder. Stop the server first.
- [ ] Check that a Viewer cannot open the Operations API or perform admin actions.
- [ ] Take your OWN screenshots and include the tested device/adapter and environment in the final report.
- [ ] Do not submit credentials, `.co7bak`, SQLite DB files or personally identifying network records in GitHub/public submissions.
- [ ] Explain measured vs simulated data and the lack of real attack ground-truth in the demonstration.

Ready for submission **only after completing the Windows acceptance steps**. Passing container tests alone is not sufficient evidence of testing on the target laptop.
