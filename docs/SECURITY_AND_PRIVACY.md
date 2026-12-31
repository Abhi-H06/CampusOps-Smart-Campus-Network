# Security and privacy review — Phase 7

## Assets in scope

- Local administrator, Analyst and Viewer credentials, password hashes and sessions.
- Network-adapter interface counters, manually approved target IPs and diagnostics.
- Locally generated alerts and simulation history.
- Encrypted backups and their passphrases.

## Security improvements verified in Phase 7

| Risk | Mitigation | Remaining boundary |
| --- | --- | --- |
| Remote network access | Windows launcher binds 127.0.0.1; Host filter permits localhost only | Users must not open external ports or install an unrestricted proxy |
| Unauthenticated API reads | Cookie session verified at API middleware | `/api/health` and initial setup endpoints intentionally public on localhost |
| Privilege bypass | Server-side Admin/Analyst/Viewer enforcement | Local application, not corporate IAM |
| Cross-site POST | Same-origin request marker, Origin checks, CSRF token | No external service / OAuth integration |
| Session theft | Unpredictable tokens, hash stored, HttpOnly SameSite Strict | Local HTTP cookie cannot use Secure on plain HTTP |
| Bad passwords / brute force | Salted PBKDF2-HMAC-SHA256, length checks, per-username temporary lock | Does not guarantee resistance to attacks from the local Windows account |
| Clickjacking / content injection | X-Frame-Options DENY, CSP script-src self, no object-src, base-uri none | CSP permits inline CSS for existing chart rendering; no formal penetration test |
| Unexpected large JSON | Rejects API writes declaring Content-Length over 64 KiB | This does not replace a reverse-proxy/global payload policy |
| Backup disclosure | AES-256-GCM encryption with scrypt passphrase derivation; file manifest hashes | A weak or lost passphrase remains dangerous |
| Unsafe live database replacement | OS-wide lock held during FastAPI lifespan; offline restore validates first | Four-file replacement cannot be guaranteed atomic after power failure |
| External IP scanning | Only individually authorized private IPv4 targets; max 8 | Consent is recorded locally, not independently verified |

## Data minimization

No web history, passwords, packet contents, Wi-Fi SSID collection or indiscriminate LAN scans are performed by CampusOps. ICMP is a single echo check for manually supplied targets. Optional SNMPv3 performs fixed, authenticated, read-only OID GET requests. The collector reads OS network counters only; ML works on rate-derived features.

## Threat-model exclusions

Not a defended multi-tenant SaaS, not an enterprise SOC, not a real campus deployment. A user with filesystem/administrator access to the local computer can read SQLite databases (including hashed passwords) and manipulate data; this project does not protect against a compromised OS. Secure credential recovery and centralized IAM are intentionally out of scope. There is no professional security certification, no real-world labeled intrusion dataset or external pen-test report.

## If deploying for a supervised demonstration

1. Use a dedicated laptop and Windows login; keep Windows updated.
2. Use the native localhost launcher. Set strong unique admin credentials.
3. Grant Viewer accounts for demonstration rather than sharing admin login.
4. Add only network endpoints you own or have explicit IT approval to monitor.
5. Run tests and diagnostics, make and verify an encrypted backup before the demo.
6. After the demo, stop the process with `Ctrl+C`; keep backups and database folders private.
