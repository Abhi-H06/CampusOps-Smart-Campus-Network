# Phase 4 — practical demonstration and viva checklist

## Demonstration order (about 8–10 minutes)

1. **Run the launcher**, open its printed `127.0.0.1` URL and show **CampusOps 4.0**.
2. Visit **Local telemetry**, select your real Wi-Fi/Ethernet interface. Use Windows PowerShell `Get-NetAdapterStatistics` for an independent OS counter reference.
3. Open **Detection & alerts**. Explain that source is **real PC counters**, while campus topology/asset screens are **synthetic examples**.
4. Observe `LEARNING` then `READY`. Explain why baseline warm-up and two consecutive spike readings reduce noise.
5. Open **Edit rules**, change the warning threshold or cooldown, save and refresh to show persistence.
6. Click **Test alert** and explicitly explain the test is *not a measured anomaly*. Acknowledge and resolve it; show **All events** retained history.
7. Opt into browser desktop alerts if supported and desired. Generate a new **test** event to see a notification (browser must be open).
8. Export CSV, inspect source/evidence/time columns, and show that the existing simulated campus exercises remain available.
9. Run `TEST_PROJECT_WINDOWS.bat` and show all **27 automated tests** pass on your Windows installation.

## Understanding the calculations

- Sample rate Mbps = `(current_bytes - previous_bytes) * 8 / (elapsed_seconds * 1,000,000)`.
- Median is a robust estimate of typical traffic usage; MAD is `median(abs(sample - median))`.
- Robust deviation scale = `1.4826 × MAD`, with a configured absolute floor for low-noise connections.
- A traffic event needs BOTH an absolute and relative threshold, confirmed over **2 consecutive** valid readings. The starting baseline is the first 12 valid readings.
- A test event is tagged `source=test`; real events are tagged `source=real`.

## Evidence to capture for your project report

- One screenshot of the **Local telemetry** interface showing the selected adapter and changing rate graph.
- One screenshot of **Detection & alerts** showing READY, saved policy, and a clearly labeled TEST event.
- A CSV export including a test alert lifecycle: open → acknowledged → resolved.
- A terminal screenshot with the test command and 27 passing cases.
- Architecture diagram: OS interface counters → psutil collector → detector → SQLite → FastAPI → dashboard / browser notification.

## Boundaries to state in viva

This is a credible proof-of-concept for local telemetry and on-device incident analytics, not an enterprise threat-detection system. It does not identify attackers, malicious packets, host identities, other devices, or campus-wide traffic. Validated deployment on real college infrastructure would require administrator approval and additional technology.
