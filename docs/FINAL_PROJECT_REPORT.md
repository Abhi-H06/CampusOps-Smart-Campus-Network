# Smart Campus Network — Final Academic Project Report (CampusOps 7.0)

**Project domain:** Computer Networks, Data Analytics, Cybersecurity Diagnostics, Full-Stack Development

**Project type:** Educational proof of concept with real local computer telemetry and simulated campus infrastructure.

> Update student names, USNs, institution, project guide, screenshots and real laptop test results before academic submission. Do not claim that physical college routers were monitored without permission and evidence.

## 1. Abstract

CampusOps is a local web-based network operations platform that combines a simulated college campus topology with actual network-interface measurements from the host computer. It offers device inventory, topology exploration, simulated failure scenarios, real laptop bandwidth/packet-rate charts, user-configurable anomaly rules, and a local unsupervised machine-learning detector. A separate opt-in module can check the reachability of individual authorized private-network devices using ICMP and read-only SNMPv3. Administrator/Analyst/Viewer access control, an audit log, encrypted backups, offline recovery, deployment diagnostics and automated tests support a more complete engineering workflow. Simulated campus measurements are always differentiated from real host measurements.

## 2. Problem statement

In teaching labs, understanding how failures affect network segments and how telemetry can support incident investigation is difficult without dedicated monitoring infrastructure. Student demonstrations often use static dashboards and fabricated datasets. This project combines interactive simulated topology and real local telemetry to make performance monitoring, anomaly detection and operational resilience demonstrable on a typical Windows laptop, while restricting real device checks to explicitly approved targets.

## 3. Objectives

1. Present virtual campus network status and dependency-aware failure propagation.
2. Collect and visualize actual host interface traffic without packet content capture.
3. Detect unusual performance patterns via configurable statistical rules and local unsupervised ML.
4. Support cautious, individually authorized infrastructure reachability checks.
5. Enforce user roles, local sessions and audit events.
6. Demonstrate repeatable testing, encrypted backups, recovery and documented deployment limitations.

## 4. Literature / technology background

- **SNMPv3** supports authentication and privacy for network management reads. CampusOps uses optional, fixed read-only GET requests; it does not configure switches.
- **ICMP** echo reply can indicate reachability, but lack of reply may also mean a firewall or filtering policy.
- **Isolation Forest** is an unsupervised outlier detection algorithm; its scores have no intrinsic interpretation as security incidents.
- **SQLite online backup** captures consistent committed data from an individual database, even when WAL journaling is active.
- **AES-GCM** provides confidentiality and authentication for backup content, assuming a strong passphrase and uncompromised client system.

## 5. Proposed system

### Modules

| Module | Input | Processing | Output |
| --- | --- | --- | --- |
| Virtual campus | Pre-seeded logical devices and events | Propagate status along dependencies | Interactive topology, simulated incidents |
| PC telemetry | psutil adapter counters | Sample, calculate deltas/rates | Actual RX/TX rates, historical graphs |
| Statistical monitoring | Real counter history | Thresholds + sustained deviation rules | Warnings, acknowledgments, exports |
| ML analytics | Real measured training samples | Isolation Forest (in-memory model) | Unsupervised anomaly score and events |
| Authorized infrastructure | Manually supplied private IP, explicit permission | Bounded ICMP / optional SNMPv3 | Reachability/latency and diagnostic alerts |
| Security & access | Local accounts and operator requests | Session, role, CSRF and audit checks | Protected APIs and audit timeline |
| Operations & recovery | SQLite data, local environment | Diagnostics, AES-GCM backup/verify/restore | Local recovery file and health report |

### Logical architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for a Mermaid diagram and full database boundaries.

## 6. System requirements

**Software:** Windows 10/11, Python 3.12 recommended, VS Code, standard browser. FastAPI, Uvicorn, psutil, NumPy, scikit-learn and cryptography are installed in an isolated virtual environment. Docker Desktop is optional for a container-only demo.

**Hardware:** A conventional laptop (8 GB RAM adequate for normal local experiments); no sensors or dedicated routers required for simulation and host telemetry. External network infrastructure monitoring requires approval and target access.

## 7. Methodology

1. Create a dependency graph of campus devices; seed simulated traffic and incidents for deterministic topology scenarios.
2. Sample local OS counters periodically. Use differences between consecutive valid samples to calculate observed throughput and packet rates.
3. Persist measurements to SQLite. Detect spikes with rolling median/MAD rules and threshold conditions, with confirmation windows/cooldown to reduce noise.
4. Train local Isolation Forest on sufficient measured samples; score new data. Display interpretation caveats and events clearly.
5. Guard data and API actions with local authentication, role-based checks and audit logging.
6. Add controlled real device monitoring only for individually approved addresses. Store reachability results separately from simulation.
7. Perform continuous unit/API tests and introduce encrypted, integrity-checked backup/recovery for local data continuity.

## 8. Algorithms

**Rate estimation:** for a counter delta `delta_bytes` over elapsed time `delta_seconds`, observed Mbps = `max(delta_bytes,0) * 8 / (delta_seconds * 1,000,000)`. Ignore negative resets/invalid measurements.

**Statistical anomaly:** compare measured traffic to a sliding historical baseline (median and median absolute deviation) and configurable minimum excess/ratio; confirm sustained deviations before recording alerts.

**Isolation Forest:** train an unsupervised model on local traffic-rate features. A low decision score means an outlier relative to historical data, **not evidence of an attack**. The included benchmark injects synthetic spikes in memory; it is not labeled real-world intrusion testing.

**Recovery:** call SQLite online backup for each of four stores, validate integrity, compress and encrypt with AES-256-GCM, verify hashes before an offline restore, and revoke restored sessions.

## 9. Evaluation criteria

| Evaluation item | Test | Required evidence |
| --- | --- | --- |
| Simulated topology | Cause switch outage and observe dependent nodes | Screenshot showing impacted nodes |
| Real counters | Select adapter and observe rates during browsing | Windows adapter and live telemetry screenshot |
| Alert lifecycle | Create TEST alert, acknowledge, resolve | Audit/incident screenshots |
| Access control | Viewer denied admin endpoint | Browser/HTTP result showing 403 |
| ML pipeline | Train on at least 40 local samples | Sample count, model status screenshot |
| Backup/recovery | Backup → verify → restore | CLI output and rebuilt dashboard; no leaked passphrase |
| Automated tests | Run complete suite | Test summary with date/environment |

**Known evidence:** The Python suite has been executed in the development environment; run the packaged copy on the target Windows laptop to record local verification. Do not invent precision, recall, packet-loss accuracy or performance benchmarks.

## 10. Strengths and limitations

**Strengths:** end-to-end codebase, real host telemetry, coherent simulated campus, explanatory anomaly scores, safe opt-in probes, explicit authorization, role-enforced APIs, encrypted recovery, cross-platform code and repeatable tests.

**Limitations:** campus operations remain simulated; permission-based infrastructure probes are not automatic discovery; SNMPv3 requires real configured devices and credentials; ML scores are unsupervised with no real intrusion ground truth; persistent SQLite is not a horizontally scalable production database; local HTTP is not TLS; Docker Desktop does not expose Windows adapter counters.

## 11. Future work

After explicit institutional approval and an independent security review: standardized read-only campus SNMPv3 collection, labeled incident datasets for rigorous ML evaluation, alert routing to permitted channels, time-series database migration, central identity, TLS reverse proxy, managed secrets, capacity planning, secure deployment monitoring, and load testing.

## 12. Conclusion

CampusOps 7.0 demonstrates how simulated network topology, real on-device telemetry, anomaly analysis and operational controls can be combined into a reproducible local learning system. It distinguishes observations from simulations and diagnostic outliers from confirmed attacks, providing a credible foundation for subsequent research or a supervised campus pilot.
