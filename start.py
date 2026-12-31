"""Launch CampusOps 7.0 on the first available localhost port (8001-8010)."""
from __future__ import annotations

import os
import socket
import threading
import time
import urllib.request
import webbrowser


def choose_port():
    for port in range(8001, 8011):
        with socket.socket() as check:
            try:
                check.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise SystemExit("Ports 8001-8010 are in use. Close other local servers and retry.")


def open_when_ready(port):
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except Exception:
            time.sleep(0.5)
    print("Open the browser manually:", url)


if __name__ == "__main__":
    try:
        import uvicorn
    except ImportError:
        print("Missing packages. Use START_HERE_WINDOWS.bat or pip install -r requirements.txt")
        raise SystemExit(1)
    port = choose_port()
    if os.environ.get("SMARTCAMPUS_NO_BROWSER") != "1":
        threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()
    print("\n CAMPUSOPS 7.0 | SMART CAMPUS NETWORK ")
    print(" Real PC telemetry + trained local anomaly scoring + local accounts + approved device checks + simulator")
    print(f" Dashboard:  http://127.0.0.1:{port}")
    print(f" API docs:   http://127.0.0.1:{port}/docs")
    print(" Press Ctrl+C to stop.\n")
    uvicorn.run("backend.app:app", host="127.0.0.1", port=port, log_level="warning")
