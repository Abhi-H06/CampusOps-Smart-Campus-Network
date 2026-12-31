# Phase 5 operator test checklist

This test uses **your own laptop**; no router SNMP account is needed.

1. Start `START_HERE_WINDOWS.bat`; verify sidebar shows **Infrastructure**.
2. Open Infrastructure and verify **Configured targets = 0**. It must never auto-scan.
3. Click Add device, enter `My laptop` / `127.0.0.1` / `Server` / `ICMP`, check the ownership confirmation and save.
4. Click **Check**. Observe a real reply or a truthful **No reply** depending on your Windows ICMP policy. It should never show a made-up speed or health score.
5. Inspect the device, wait for a few scheduled checks, and check that its history records timestamps and response status.
6. Pause the target; confirm monitoring stops. Resume to reactivate it.
7. Export the CSV and verify device IP, method, timestamps and results are present.
8. Remove the target; confirm it disappears and its history is deleted.
9. Confirm **Local telemetry** (your PC) and the simulation Overview still work separately.
10. Run `TEST_PROJECT_WINDOWS.bat`. Expected: `Ran 38 tests` and `OK`.

Optional tests if authorized SNMPv3 infrastructure is available:

- Install `requirements-snmp.txt`; configure environment secrets outside code; run the launcher in the same PowerShell session.
- Add a private IP with SNMPv3 option; confirm the device returns sysName/sysUpTime over fixed read-only GET.
- Revoke/alter account in the lab; confirm the app reports **No reply** instead of claiming the device is offline.

Real SNMPv3 devices and Windows integration need user-side validation. No network scanning is included.
