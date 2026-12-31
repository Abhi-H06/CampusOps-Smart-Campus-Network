# Encrypted backup, recovery and Phase 6 data import

**Security rule:** Backup files include password hashes, device inventory and history. Do not email, upload to a public repository, or share them with other students. Use a unique, long passphrase and store it separately. **There is no recovery for a forgotten passphrase.**

## Create a backup (can run while server is active)

```powershell
.\BACKUP_WINDOWS.bat
```

Enter and confirm a passphrase of at least 12 characters. The file is placed under `backups/` with extension `.co7bak`. It is not a normal ZIP; its payload is an authenticated AES-256-GCM encrypted archive.

Internally the command uses SQLite's **online backup API** to capture the four committed DB snapshots, validates each SQLite database, generates a SHA-256 manifest, compresses the payload and encrypts it using AES-256-GCM with a randomly generated salt and nonce. The passphrase is processed through scrypt (N=16384, r=8, p=1). Each database may be captured at a slightly different time. The tool imposes a 256 MiB educational snapshot limit.

## Verify the saved backup (recommended every time)

```powershell
.\.venv\Scripts\python.exe -m ops.manage verify "backups\FILENAME.co7bak"
```

The verifier checks the AES authentication tag, every manifest hash and all four SQLite integrity checks, without changing current application data. A wrong password or modified file is rejected.

## Restore (server MUST be stopped)

1. Stop CampusOps with `Ctrl+C`; close any additional instance that uses the same Phase 7 data folder.
2. Open a PowerShell terminal inside Phase 7's folder.
3. Run:

   ```powershell
   .\RESTORE_WINDOWS.bat "backups\FILENAME.co7bak"
   ```

4. Type `RESTORE` when prompted, and enter the original backup passphrase.
5. The restore verifies the full archive **before** changing data, obtains the OS-exclusive data lock, creates an **encrypted pre-restore safety backup** of existing databases, then restores each DB from validated copies. Old sessions and login-attempt history are deleted.
6. Restart the normal launcher and sign in with the username/password **from the restored backup**.

Restoration across four databases is not fully power-failure-atomic; if a power failure interrupts the process, use the preserved encrypted pre-restore backup or the original backup to recover after restarting. Do not run the command while a process still uses the database. It will refuse a normally running CampusOps process via the exclusive lock.

## Migrate existing Phase 6 accounts/history (optional)

This is **not automatic**. Import is allowed only into a fresh Phase 7 database folder because overwriting new administrator credentials would be dangerous.

1. Stop your **Phase 6** server. **Do not launch Phase 7 yet.**
2. Open PowerShell in Phase 7's extracted project folder.
3. Install Phase 7 requirements **without starting its server**, so no new databases are created:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   If Phase 7 was already launched and its databases exist, the importer intentionally refuses to overwrite them. Do not manually delete accounts/history you need to retain.
4. Run:

   ```powershell
   .\IMPORT_PHASE6_WINDOWS.bat "C:\Users\YOURNAME\Downloads\SmartCampus-Network-Phase6"
   ```

5. Confirm `IMPORT`, restart Phase 7 and sign in with your **existing Phase 6 username/password**. The imported sessions are invalidated for safety.

Import snapshots the four original SQLite files. It does not modify or delete the Phase 6 originals. It refuses to run if any Phase 7 database file already exists, preventing accidental data loss.

### Backup security assumptions and limits

- The passphrase is typed interactively; it is not supplied by the web API, URL, environment variable or command-line argument.
- Plain SQLite snapshots are transient local temp files during encryption/decryption. Filesystem security (your Windows account/drive permissions) matters; backups are not a replacement for disk encryption.
- The encrypted backup format is specific to CampusOps Phase 7, not an interchangeable ZIP standard.
- Backups cannot be downloaded from the Operations page. Recovery intentionally requires local operator access.
- The SQLite storage files themselves are not encrypted at rest. Enable Windows device encryption/BitLocker when appropriate.
