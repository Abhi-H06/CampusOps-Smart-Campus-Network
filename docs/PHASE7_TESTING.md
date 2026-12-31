# Phase 7 test plan and reproducibility

## Automated test execution

From the extracted Phase 7 project root:

```powershell
.\TEST_PROJECT_WINDOWS.bat
```

Equivalent CLI:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The test suite preserves the Phase 1–6 tests and adds Phase 7 tests covering:

- AES-256-GCM backup creation, decryption and SHA-256/SQLite verification.
- Backup passphrase minimum length, wrong-passphrase rejection, ciphertext corruption rejection.
- Recovery of all four databases, pre-restore encrypted safety copy, session and lockout-state revocation.
- Restore refusal when the running process holds the exclusive data lock.
- Phase 6 data import into a fresh folder; overwrite refusal for existing Phase 7 records.
- Integrity diagnostics without exposing session material.
- CSP / X-Frame-Options / no-sniff / permissions headers on success and authentication failures.
- Administrator-only Operations API, Viewer role rejection and existing dashboard permissions.
- Declared request-size rejection, HttpOnly SameSite session cookie and loopback Host restriction.
- Previously included network simulation, local telemetry, alert rules, authorized-device checks, authentication, and ML unit tests.

A passing test suite demonstrates the code's expected local behavior in the testing environment. It does **not** independently certify enterprise security, Windows hardware compatibility, ML accuracy, SNMPv3 device interoperability or Docker Desktop networking behavior.

## Manual acceptance checklist

| Check | Expected outcome |
| --- | --- |
| Extract ZIP; double-click `START_HERE_WINDOWS.bat` or run it in terminal | Venv created; local server starts; URL shown |
| Open URL | First-run admin registration or known existing account login |
| Sign in as Admin | All existing Phase 6 screens and new Operations & recovery page visible |
| Select active Wi-Fi/Ethernet adapter | Rates are real (may be 0 when idle) and history builds |
| Trigger a **TEST ONLY** alert | Diagnostic record appears and can be acknowledged/resolved |
| Train ML model after 40 valid samples | Unsupervised model trained; output is diagnostic, not attack proof |
| Add `127.0.0.1` under Infrastructure with permission check | One real ICMP check; no-reply is possible when ping blocked |
| Log in as Viewer in another browser profile | Operations & recovery and administrative actions are denied server-side |
| Run `DIAGNOSTICS_WINDOWS.bat` | DB integrity checks succeed after first launch |
| Run `BACKUP_WINDOWS.bat` | Encrypted `.co7bak` created with chosen passphrase |
| Run `python -m ops.manage verify` | Integrity and password authenticated |
| Stop server, restore from backup | Older records restored and sessions revoked; sign in again |
| Optional Docker demo | API/UI available on 127.0.0.1:8001, container telemetry labeled appropriately |

## Release caveats

1. Background interface-sampling tests use injected or isolated synthetic counter fixtures for determinism; they do not substitute for physical-router validation.
2. The Phase 6 ML synthetic spike benchmark is **not** real cybersecurity classification accuracy.
3. SQLite backup is consistent per database, but four databases are backed up successively.
4. Real Windows tests must be performed by the user on their laptop; CI/container tests do not prove compatibility with their network driver.
5. Changing from Phase 6 to Phase 7 does not automatically carry accounts/history; explicit import is optional.
