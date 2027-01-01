# Full Repository Backup Export

This is a local, read-only export procedure for the four public repositories under the `NullaLabs` owner.

## What every ZIP contains

- Exact source tree from the captured `main` commit.
- A full bare Git mirror with every branch, tag and reachable commit, including `backup/pre-consolidation-2027-01-01/main`.
- Repository-local `CONSOLIDATION_AUDIT.md`.
- Cross-repository `PUBLIC_REPOSITORIES_CONSOLIDATION_AUDIT.md`.
- `PUBLIC_REPO_RECOVERY_MANIFEST.json`.
- `ASSET_CATALOG.md`.
- `BACKUP_PACKAGE_MANIFEST.json`, `BACKUP_README.txt` and a SHA-256 sidecar beside the ZIP.

## Requirements

- Windows 10/11 with PowerShell 5.1 or PowerShell 7.
- Git for Windows on PATH.
- Network access to clone public GitHub repositories.
- Enough free disk space for a full mirror and four ZIP files. RYODAN contains large media assets and may require substantially more space.

## Run

From a PowerShell terminal in a writable directory:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\BACKUP_EXPORT.ps1 -OutputRoot .\PUBLIC_REPO_BACKUPS
```

The script creates one timestamped ZIP per repository and a separate `.sha256` file. It refuses to overwrite existing ZIPs and checks each recovery branch against its recorded SHA before packaging.

## Restore

Inside a ZIP, `source-snapshot/` is the browsable `main` tree. The `_git-mirror/<repo>.git/` directory contains full Git history and refs. Clone from the mirror to restore a working repository:

```powershell
git clone .\_git-mirror\KAPTURA-by-Ethernium.git .\KAPTURA-by-Ethernium
git -C .\KAPTURA-by-Ethernium checkout main
```

The recovery branch can be checked out from that mirror after cloning.

## Safety boundary

The script only clones public repositories and packages local files. It does not push, change GitHub refs, run workflows, start runners, publish releases or deploy Pages. It does not overwrite previous backups.

**ZIP status:** the current chat session has not produced the full repository ZIPs. The committed script is the reproducible local route to create them; do not treat GitHub recovery branches as ZIP files.
