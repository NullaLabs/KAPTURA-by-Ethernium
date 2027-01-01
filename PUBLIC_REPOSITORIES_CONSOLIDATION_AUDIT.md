# NullaLabs Public Repositories — Consolidation Audit

Append-only cross-repository operational audit. This preserves decisions, reasons, recovery references, validation evidence and remaining limitations. It is not a release/version history. New events must be appended chronologically; never rewrite prior entries.

## Governance and execution rules

- Scope: the four public repositories listed in `PUBLIC_REPO_RECOVERY_MANIFEST.json`, owned by `NullaLabs`.
- Default branch remains `main`; changes use normal fast-forward commits with expected-head checks.
- Before first consolidation changes, a recovery branch `backup/pre-consolidation-2027-01-01/main` was created from the exact pre-change main SHA in each repository.
- No force push, branch deletion, tag deletion, repository rename, release publication, workflow dispatch or runner execution was performed.
- Files and binary assets are not discarded merely because they look duplicated. Exact blob identity, path use and runtime references determine whether an item is a duplicate, alias, source, deployed copy or historical artifact.
- Any content removed from an active root remains recoverable from an exact recovery branch and/or a documented archive path.
- License and authorship terms must be explicit. Public visibility does not automatically make a repository Open Source.
- Each repository carries this full cross-repository audit, a recovery manifest, and a local `CONSOLIDATION_AUDIT.md`. Each backup ZIP is designed to include these files plus a complete Git mirror.

## Initial recovery anchors and consolidation checkpoints

| Repository | Recovery branch | Exact pre-change SHA | Consolidation checkpoint before shared backup metadata |
|---|---|---|---|
| `KAPTURA-by-Ethernium` | `backup/pre-consolidation-2027-01-01/main` | `0eb5bbc6ea9006f4bd2109e8383fb887a7502e2b` | `4077860931e2401e899cd6d27f55923970d17352` |
| `FONTS-FORGE-by-Ethernium` | `backup/pre-consolidation-2027-01-01/main` | `396fd58d545a5fbc0848bf2973ed33aa0240b48e` | `74ba9b7e010542205cd587321efc05ec8dae4330` |
| `NullaLabs` | `backup/pre-consolidation-2027-01-01/main` | `c013c7909111e406259357eb73dd026a8d8aaec6` | `5fc6572466755830d97900ca933b59d55fdaa166` |
| `RYODAN-ART-CONTEST` | `backup/pre-consolidation-2027-01-01/main` | `424f133be3624d94196fa53f166f40a2df048ea6` | `96f23dbdb18d61c8ab41f588ddc2f472ff7c8e72` |

The recovery branches were queried after creation and their commit SHAs matched the corresponding exact source SHAs above.

## Repository findings and actions

### KAPTURA by Synkron
- Repository identity in README was updated from “KAPTURA by Ethernium” to “KAPTURA by Synkron”.
- GitHub repository slug remains `KAPTURA-by-Ethernium` to preserve existing URLs, Pages references, package metadata and integrations until a separate migration review.
- Added a local consolidation audit. Existing application structure (CSS, fonts, icons, JS, daemon, docs, scripts and tests) was already comparatively organized; no application source or assets were changed.
- Baseline CI and Pages workflows were inspected; CI and Pages on the baseline commit had succeeded.
- The README-only change did not fall within the inspected Pages workflow path filter. CI on the consolidation commit succeeded.

### Fonts Forge by Ethernium
- Baseline root contained two historical backup trees (approximately 47.8 MB combined) and an orphan Git submodule pointer `_clean_deploy` without a `.gitmodules` file.
- Those two backup trees and the orphan gitlink were removed from active `main` only after the complete baseline was anchored in the recovery branch.
- The README incorrectly displayed an MIT badge and claimed an MIT license while `LICENSE.txt` and `pyproject.toml` used custom restrictive Ethernium Sym terms. The README now explicitly says the repository is not MIT and not an OSI-approved Open Source project.
- A later cleanup moved the legacy creator/distribution directories out of the active root. Nineteen non-identical or unique legacy files were retained under `archive/legacy-font-creator/` and `archive/legacy-font-distribution/` using their existing Git blob SHAs. Files with identical blob SHAs remain at canonical active paths; all original layout/content is recoverable from the recovery branch.
- Added `ASSET_CATALOG.md` and replaced the placeholder roadmap with an explicit, non-committal backlog.
- Quality CI on both consolidation checkpoints succeeded. The complete clean-checkout package test/build should still be repeated locally before a public release is claimed.

### NullaLabs public profile
- The profile README's KAPTURA heading now identifies KAPTURA by Synkron.
- Added `ASSET_CATALOG.md` to classify public identity assets, project visuals, scientific demo, maintenance scripts and known byte-identical aliases.
- Duplicate public paths were not removed because they may be stable README or external links.
- `update_companion.py` remains at its current root path because the scheduled companion telemetry workflow calls that exact path.
- Profile-contract CI and the automatically triggered companion telemetry workflow completed successfully on the consolidation checkpoint. The telemetry workflow was not manually dispatched.

### RYODAN // SPACE MAVE
- The repository contained machine-specific local paths and relied on an external Puppeteer installation outside the repository. The local server also bound to all interfaces and enabled wildcard CORS although the studio serves same-origin assets.
- Capture/render helpers were refactored to use `puppeteer-core`, browser/FFmpeg environment variables, project-relative paths and a local export directory. A root `package.json` pins the development dependency and defines tool commands.
- `audio/ffmpeg_path.json` no longer reveals the local machine path. The local web server now resolves its web root relative to the repository, binds to loopback by default and does not emit wildcard CORS headers.
- Added `LOCAL_TOOLING.md`, `ASSET_CATALOG.md`, `RIGHTS_AND_ATTRIBUTION.md` and local/cross-repository audit files. Creative layers, audio, variants, previews and exports were not deleted or renamed.
- No repository license was present. The repository remains `UNLICENSED` in package metadata and must not be advertised as Open Source until rights for artwork, audio, contest terms and vendored third-party code are resolved.
- Node syntax checks passed for the three refactored CommonJS helpers. Python syntax parsing and a loopback bind/close smoke test passed for the local server implementation.
- GitHub Pages deployment was automatically triggered by the push and a run on the tooling commit succeeded. This was a GitHub push-triggered workflow, not a manual dispatch.
- Browser capture, full GPU rendering, FFmpeg/NVENC output verification and clean-machine reproducibility remain unverified.

## Automated validation evidence observed

| Repository | Workflow / check | Run | Commit checked | Result |
|---|---|---:|---|---|
| KAPTURA | CI | `53140108424` | `4077860931e2401e899cd6d27f55923970d17352` | SUCCESS |
| Fonts Forge | quality | `53140724458` | `74ba9b7e010542205cd587321efc05ec8dae4330` | SUCCESS |
| NullaLabs profile | profile-contract | `53140168732` | `5fc6572466755830d97900ca933b59d55fdaa166` | SUCCESS |
| NullaLabs profile | companion telemetry (push-triggered) | `53140168759` | `5fc6572466755830d97900ca933b59d55fdaa166` | SUCCESS |
| RYODAN | Pages build and deployment (push-triggered) | `53140420993` | `0f356c423d95f9c44b26f5b77fd4e8149afc10da` | SUCCESS |

Workflow status refers to the exact commits shown, not automatically to later documentation-only commits. No manual workflow or runner dispatch was performed.

## ZIP and recovery policy

- The intended ZIP is a full checkpoint package, not a reduced source-only export.
- Each ZIP must contain: the `main` source snapshot; a bare Git mirror with all branches/tags/history (including the recovery branch); `PUBLIC_REPOSITORIES_CONSOLIDATION_AUDIT.md`; `PUBLIC_REPO_RECOVERY_MANIFEST.json`; the repository-specific `CONSOLIDATION_AUDIT.md`; `ASSET_CATALOG.md`; and `BACKUP_EXPORT.md`.
- A SHA-256 sidecar must be created for every ZIP.
- `BACKUP_EXPORT.ps1` performs read-only clone/archive operations and creates one timestamped ZIP per public repository. It does not push, delete, dispatch workflows or deploy.
- Actual full ZIP files were not generated in this session: the connected GitHub file/tree interface did not provide a complete binary repository archive download, and direct container network access to GitHub was unavailable. Do not label branch snapshots as ZIP files. Run the committed export script from a machine with Git, PowerShell and network access to produce verifiable ZIPs.

## Remaining work

- Re-run/verify CI for commits created after the checkpoints above when their corresponding workflows trigger.
- Validate KAPTURA full product claims against evidence, review installation/security/community documents and assess whether the GitHub slug can be migrated safely.
- For Fonts Forge, perform a clean checkout package build, font QA and verify source-distribution contents; preserve the custom license until a deliberate legal decision is made.
- For RYODAN, install dependencies on a clean machine, run capture helpers, validate FFmpeg/NVENC, compare produced media hashes and complete artwork/audio/vendor rights review before any OS license is considered.
- Perform a cross-repository secret/license/reference scan and continue appending findings here and to each local audit.


## 2027-01-01 — ZIP exporter integrity hardening

- Hardened `BACKUP_EXPORT.ps1` to write each archive to a `.partial` path first, verify that the file exists, then move it into its final timestamped name.
- The exporter now refuses to overwrite existing ZIPs, SHA-256 sidecars or stale partial files. A compression failure removes only the newly created partial output; it does not alter an earlier backup.
- This is a source-level hardening change. The PowerShell export script has not yet been executed in this session, and no repository ZIP has been generated.


## 2027-01-01 — Cross-repository manifest consistency correction

- A cross-repository SHA comparison found that two initial copies of `PUBLIC_REPO_RECOVERY_MANIFEST.json` listed only three repositories, while two copies listed all four.
- Replaced the incomplete manifest and mismatched export instructions with the canonical copies from the complete four-repository package.
- No application source, binary assets, recovery refs or local audit history were changed by this correction.


## 2027-01-01 — PowerShell backup export: archive extension compatibility fix

- User-executed export reached the KAPTURA mirror clone and exported the exact `main` tree at `ecfe36b974028f2eec9bd1972ecb216b70802555`, then stopped at compression.
- The failure was caused by the temporary destination name ending in `.partial`. Windows PowerShell `Compress-Archive` requires the destination filename to use the `.zip` extension; the command rejected the path before a valid archive was created.
- The export process aborted on KAPTURA. It did not proceed to FONTS-FORGE, the NullaLabs profile repository, or RYODAN. No ZIP or SHA-256 sidecar was produced by this failed attempt.
- Corrected the shared exporter to use a temporary filename ending in `.partial.zip`, preserving the existing safety sequence: refuse collisions, compress to a temporary file, check that the file exists, then move it to the final timestamped `.zip` name. Failure cleanup remains limited to that temporary file.
- The same corrected exporter is replicated across all four repositories. This is a source/documentation correction only; it does not alter source snapshots, Git history, recovery refs, or prior backups.
- The corrected PowerShell script has not yet been executed on the Windows workstation. The four full ZIPs remain pending until the user reruns the refreshed script and verifies each SHA-256 sidecar.
- No workflow was manually dispatched, no runner was started, and no deployment or release was initiated.

## 2027-01-01 — Full ZIP export completed — four repository packages

- The user executed the corrected `BACKUP_EXPORT.ps1` on the Windows workstation. The console transcript reached the `Verified ZIP` message for all four repositories and the final `All four timestamped full backups were created` message.
- The exporter cloned each repository as a bare mirror, exported the stated exact `main` commit, and passed the script's pre-package recovery-branch SHA comparison for each repository.
- ZIP filenames, captured commits, recovery anchors and SHA-256 values reported by the local PowerShell execution:
  - `KAPTURA-by-Ethernium_PUBLIC_FULL_BACKUP_20270101T133132Z.zip` — main `a90c5646dc7e2d263177acc1d2529893110a3cd0`; recovery `0eb5bbc6ea9006f4bd2109e8383fb887a7502e2b`; SHA-256 `cb34a023e73b5e2875bd08e47ea8dec0e376372e62323673dbfa64e57bd88105`.
  - `FONTS-FORGE-by-Ethernium_PUBLIC_FULL_BACKUP_20270101T133132Z.zip` — main `d27de7a83c7cd6db9d4c6215596312e55514d3cf`; recovery `396fd58d545a5fbc0848bf2973ed33aa0240b48e`; SHA-256 `0e10de7c3bbc8e39492894ca74a067b0d52c73bfb94bf38ebf2e0be3bb225239`.
  - `NullaLabs_PUBLIC_FULL_BACKUP_20270101T133132Z.zip` — main `a77a97b23b7d485546cd1ab092a7f4ec4c2b8fa6`; recovery `c013c7909111e406259357eb73dd026a8d8aaec6`; SHA-256 `c72bc0304bb8e3698e76804d5e905009dc457bcd03ebda8db5a5f01843090d64`.
  - `RYODAN-ART-CONTEST_PUBLIC_FULL_BACKUP_20270101T133132Z.zip` — main `3c061e1f52ad4539ae00e03c85acacbac34611a0`; recovery `424f133be3624d94196fa53f166f40a2df048ea6`; SHA-256 `912400af7119625a7e876a0ec58450bd8653940ce9c6642ec0452282f3d6cf0d`.
- The command output is execution evidence supplied by the user. ZIP open/extraction, sidecar comparison, and independent Git mirror/tree inspection remain a separate verification stage and are not yet claimed complete.
- The ZIPs were created locally; this audit records their names and hashes but does not claim that the ZIP binaries were uploaded to GitHub. No prior ZIP was overwritten.

## 2027-01-01 — Independent ZIP verification tooling added

- Added a read-only `BACKUP_VERIFY.ps1` utility to the `NullaLabs/NullaLabs` repository for the four ZIP packages reported generated at `20270101T133132Z`.
- The utility verifies each expected ZIP hash against its sidecar and recomputed SHA-256, checks required ZIP entries and package manifests, checks captured `main` and recovery refs, runs `git fsck --full`, and compares every extracted source-snapshot file's Git blob SHA against the captured main tree.
- Immutable verifier source commit: `6ecd0faec2a4cbddb0130bbe55c3b00744a4a873`. Instructions are in `BACKUP_EXPORT.md` in the `NullaLabs/NullaLabs` repository.
- The verifier is specific to this export run. It creates a temporary extraction workspace and removes only that workspace; it does not modify ZIPs or sidecars.
- The verifier has not yet been executed. Independent ZIP integrity and content validation therefore remains pending.

## 2027-01-01 — Independent verifier source corrected before execution

- A source review caught a duplicated/incomplete block in an intermediate `BACKUP_VERIFY.ps1` edit. That intermediate verifier was not executed.
- Replaced the verifier in full with a clean Windows PowerShell 5.1-compatible implementation. The final source is in `NullaLabs/NullaLabs` at immutable commit `e3606a3882039a705700d58d69cbda14ce8bb120`; the central `BACKUP_EXPORT.md` download instruction points to that commit.
- The final script checks SHA-256, ZIP structure, manifest, mirror refs, `git fsck`, and compares the Git blob hash of every source-snapshot file with the captured `main` tree.
- The final verifier is not yet executed. Do not treat the ZIPs as independently validated until it completes successfully.

## 2027-01-01 — ASCII Windows PowerShell verifier correction

- User execution showed that the preceding verifier version failed PowerShell parsing before it could touch any ZIP. No ZIP or sidecar was modified by that failed verifier attempt.
- Replaced the verifier with a fully ASCII Windows PowerShell 5.1 implementation and corrected its pinned package records. Final commit in `NullaLabs/NullaLabs`: `7851661e54f2fd307333d0db7fd61d57b23ef131`; file blob: `5dbf021faa5c1c3a78693884f107ac43eddcb329`.
- `BACKUP_EXPORT.md` now points to the immutable final script URL and provides a PowerShell parser preflight command.
- This final verifier has not yet been executed. The generated ZIPs remain awaiting independent validation.