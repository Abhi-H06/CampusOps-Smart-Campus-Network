# Deployment guide — local and isolated only

## Recommended: native Windows / VS Code

**Prerequisites:** Windows 10/11, Python 3.12 recommended, PowerShell, sufficient free space, internet access for first pip install. This project does not require Node/npm or dedicated network hardware.

```powershell
cd "$HOME\Downloads\SmartCampus-Network-Phase7"
.\START_HERE_WINDOWS.bat
```

If a nested extracted folder exists, open the one containing `START_HERE_WINDOWS.bat`. The launcher creates `.venv`, checks dependencies, selects a free port in 8001–8010, binds `127.0.0.1` only and attempts to launch Chrome. Keep the terminal open. Press `Ctrl+C` to exit.

**First run:** create a unique administrator username and strong password. There are no preset credentials. If importing Phase 6 data, perform the import **before** first launch.

## Manual Python startup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe start.py
```

Do not use `uvicorn --host 0.0.0.0` for normal Windows operation; this is a localhost-focused classroom application.

## Optional: Docker Desktop local demo

```powershell
docker compose up --build
```

Open `http://127.0.0.1:8001`. The Compose file maps **host 127.0.0.1** to the container's port 8001 and runs the service as nonroot with reduced capabilities, read-only root filesystem and writable data mounts.

Docker creates `docker-data/` and `docker-backups/` alongside the project; treat them as private and never upload them publicly. On Linux, adjust writable-folder ownership for UID 10001 if needed.

**Critical:** Docker/WSL networking is not your real Windows Wi-Fi network. The container sees its **own** network interface counters; Windows-specific host monitoring is unavailable through this container configuration. This is a UI/API teaching/demo deployment only. ICMP behavior may differ because the container doesn't have elevated network capabilities; don't enable extra capabilities unless there is a justified and authorized need.

Stop with `Ctrl+C` then `docker compose down` (volumes on the host remain). Never map the container port to a public interface or host at a domain name.

## Operational checks

```powershell
.\DIAGNOSTICS_WINDOWS.bat
.\TEST_PROJECT_WINDOWS.bat
```

The dashboard also has an **Operations & recovery** page visible only to administrators. It shows database inventory, encrypted backup count, disk space and configured safeguards. Deep SQLite checks run via the terminal diagnostics command.

## First-run troubleshooting

| Issue | Resolution |
| --- | --- |
| Launcher missing | Open extracted inner folder or locate with `Get-ChildItem -Recurse -Filter START_HERE_WINDOWS.bat` |
| Port 8001 occupied | The launcher checks ports 8001–8010. Open the printed URL. Stop older releases if necessary |
| Python venv error | Install Python 3.12 with pip, reopen terminal, retry |
| Packages fail | Reconnect internet and use `python -m pip install -r requirements.txt` inside `.venv` |
| No upload/download changes | Select active adapter; generate normal browser traffic; zero is valid during idle |
| ML is not ready | Collect 40 valid local samples; train. Model must be retrained after restart |
| Docker no Windows Wi-Fi | Expected: use Windows launcher for host counters |
| Restore refuses due to running server | Close the app/server with `Ctrl+C`; retry from a new PowerShell window |
| First-run setup unavailable | The local security database may already contain an account; use the credentials previously created or import from Phase 6 into a fresh destination |

## Distribution / non-goals

This is a secure-by-default **local educational prototype**, not an audited production SOC, enterprise authentication server, or cloud SaaS product. Do not expose it to the internet, and do not install on college equipment or monitor campus targets without administrator approval. To build an actually production-grade service, a separate security review, TLS, reverse proxy, infrastructure permissions, centralized identity, external monitoring, retention controls, secret management and deployment-specific testing are necessary.
