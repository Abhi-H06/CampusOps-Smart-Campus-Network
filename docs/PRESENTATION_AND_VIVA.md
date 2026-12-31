# Presentation and viva guide

## 10-minute live demo script

1. **0:00–1:00 — Introduction:** Explain the network visibility problem and the three data sources: simulated campus, real PC counters, and authorized device probes.
2. **1:00–2:30 — Overview/topology:** Point out the virtual labels. Simulate switch failure and observe dependent access points; restore afterward.
3. **2:30–4:00 — Local telemetry:** Select active Wi-Fi/Ethernet. Demonstrate actual RX/TX rates while browsing. Explain that 0 Mbps can be normal when idle.
4. **4:00–5:30 — Detection & alerts:** Explain median/MAD rule engine, trigger only the clearly labeled test alert, acknowledge and resolve.
5. **5:30–6:30 — ML analytics:** Explain 40+ valid sample training. Scores describe statistical outliers; no claims of detecting real malware.
6. **6:30–7:30 — Infrastructure:** Show one approved private target; explain why no-reply is not proof of outage and why authorization matters.
7. **7:30–8:30 — Security:** Show Admin/Analyst/Viewer, audit events and a denied Viewer action.
8. **8:30–9:30 — Operations:** Explain encrypted backups, verification, offline restore, local-only deployment and test suite.
9. **9:30–10:00 — Conclusion:** Summarize engineering choices and future institution-approved monitoring work.

## Frequent viva questions

**Q: Is the entire campus really monitored?** No. The campus topology and its bandwidth are simulated. Our Windows PC interface rates are real; specific authorized devices may be checked individually.

**Q: What is SNMP?** Simple Network Management Protocol. This project optionally uses authenticated SNMPv3 read-only queries for fixed system management objects. It never writes device settings.

**Q: What is the difference between ICMP and SNMPv3?** ICMP echo is a reachability signal. SNMPv3 can report managed device information with authentication and privacy. Both can be filtered or unavailable.

**Q: Why use FastAPI?** It provides typed Python HTTP endpoints, an async-capable web server and straightforward integration with data and ML modules.

**Q: Why SQLite?** A simple embedded DB for a single-machine learning prototype; it avoids needing a separate DB server. It is not intended to scale horizontally.

**Q: What is Isolation Forest?** An unsupervised ensemble method that isolates unusual examples efficiently. Low scores are deviations, not proof of cyberattacks.

**Q: How do you measure Mbps?** Divide positive byte-counter differences by elapsed seconds and multiply by 8/1,000,000.

**Q: Can zero upload speed be correct?** Yes. These are observed usage measurements, not a bandwidth capacity test.

**Q: How is a session secured?** Server-generated random token, stored as a hash; HttpOnly SameSite cookie; CSRF marker and role checks on API routes.

**Q: Why are backups CLI-only?** Exposing a database backup through the browser risks leaking password hashes and stored network information. Offline recovery is safer for this local prototype.

**Q: Does Phase 7 count as production?** It improves operational reliability and documented safeguards but is not independently audited or safe to expose publicly. It is a final academic prototype.
