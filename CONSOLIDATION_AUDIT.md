# Consolidation Audit Log

Append-only operational record. New findings and actions are appended chronologically; this file is not a release/version history.

## 2027-01-01 — Public repository baseline and branding alignment

### Scope and baseline
- Repository: `NullaLabs/KAPTURA-by-Ethernium`
- Default branch: `main`
- Baseline commit before changes: `0eb5bbc6ea9006f4bd2109e8383fb887a7502e2b`
- Recovery branch: `backup/pre-consolidation-2027-01-01/main`
- Recovery branch was created from and verified against the exact baseline commit SHA.
- The repository tree was inspected recursively: 86 entries; no duplicate Git blobs were found in the baseline tree.
- CI and Pages deployment workflows were inspected. The latest observed CI and Pages runs on the baseline commit both completed successfully.

### Findings
- KAPTURA already has a coherent application structure: `css/`, `daemon/`, `docs/`, `fonts/`, `icons/`, `js/`, `scripts/`, and `tests/`.
- Documentation, changelog, license, package metadata, and reproducible test/benchmark scripts are present.
- CI uses GitHub-hosted `ubuntu-latest`; no self-hosted runner is configured in the inspected workflow.
- The public README identified the product as “KAPTURA by Ethernium”. The requested public product identity is “KAPTURA by Synkron”.
- The GitHub repository slug remains `KAPTURA-by-Ethernium` to avoid breaking existing links, integrations, Pages configuration, and references until a separate URL-migration assessment is complete.

### Applied changes
- Updated the README title to “KAPTURA by Synkron”.
- No application source, daemon protocol, package name, manifest, deployment workflow, or binary assets were changed.
- No repository rename, deployment, workflow dispatch, or runner execution was performed.

### Validation
- The README update was committed to `main`; commit: `9d2d8d9bba1fdb9fd8b20c3b33e5fd207320474e`.
- A post-change tree and README verification is pending in this consolidation operation.
- The existing CI workflow should run automatically for the new `main` commit. Its result must be inspected before describing this change as fully CI-validated.
- The Pages workflow filters pushes by application/runtime paths; a README-only update is not expected to trigger a Pages deployment.

### Open follow-ups
- Review the full public README claims against benchmark artifacts and actual runtime capability boundaries.
- Add/verify contribution and security policies where appropriate.
- Decide whether the repository slug should be renamed only after all inbound links and deployment settings are inventoried.


## 2027-01-01 — PowerShell backup export correction

- The user ran the committed full-backup exporter on Windows. KAPTURA mirror cloning and exact `main` tree export completed, but `Compress-Archive` rejected the temporary destination because its filename ended in `.partial` rather than `.zip`.
- The run stopped at the first repository (KAPTURA); the other three exports were not started. No ZIP or SHA-256 sidecar was produced by this attempt.
- Corrected the shared exporter to use `.partial.zip` for the temporary archive while retaining collision refusal, post-compression file-existence checking, final rename, and cleanup limited to the temporary artifact.
- The correction is source-committed but still requires a fresh execution on the user's Windows workstation. No ZIP is claimed as generated or verified.

## 2027-01-01 — Full ZIP backup generated

- The user executed the corrected exporter on Windows. The console reported `Verified ZIP` and a SHA-256 sidecar for this repository.
- Filename: `KAPTURA-by-Ethernium_PUBLIC_FULL_BACKUP_20270101T133132Z.zip`.
- Captured `main` commit: `a90c5646dc7e2d263177acc1d2529893110a3cd0`.
- Recovery branch `backup/pre-consolidation-2027-01-01/main` passed the exporter's expected-SHA check at `0eb5bbc6ea9006f4bd2109e8383fb887a7502e2b`.
- Reported SHA-256: `cb34a023e73b5e2875bd08e47ea8dec0e376372e62323673dbfa64e57bd88105`.
- Local creation is recorded from the user's PowerShell transcript. Independent archive opening, sidecar comparison and mirror/tree inspection remain pending.

## 2027-01-01 — Independent ZIP verification utility added

- A read-only verifier for the four full ZIP packages was added to `NullaLabs/NullaLabs` as `BACKUP_VERIFY.ps1`.
- It checks expected SHA-256 values against sidecars and recomputed hashes, validates package manifests and archive entries, checks captured `main` and recovery refs, runs `git fsck --full`, and compares extracted source snapshot files with the Git blob SHAs from the captured main tree.
- Verifier source is pinned to commit `6ecd0faec2a4cbddb0130bbe55c3b00744a4a873`; usage instructions are recorded in `NullaLabs/NullaLabs/BACKUP_EXPORT.md`.
- The verifier is specific to the `20270101T133132Z` package set and has not yet been executed. Independent ZIP validation remains pending.

## 2027-01-01 — Verification script compatibility correction

- A source review found that an intermediate edit to `BACKUP_VERIFY.ps1` had left duplicated/incomplete text. That intermediate script was not executed.
- Replaced the verifier in full with a clean Windows PowerShell 5.1-compatible implementation, pinned to immutable source commit `e3606a3882039a705700d58d69cbda14ce8bb120` in `NullaLabs/NullaLabs`.
- The final verifier checks archive SHA-256, package structure and manifest, mirror refs, `git fsck`, and each source file's Git blob SHA against the captured `main` tree.
- The final verifier has not yet been executed; independent validation of the four ZIPs remains pending.

## 2027-01-01 — Verifier replaced after Windows PowerShell parse failure

- The user reported that the preceding verifier failed Windows PowerShell parsing before any ZIP verification began. No ZIP or sidecar was modified by that failed invocation.
- Replaced the verifier with a fully ASCII Windows PowerShell 5.1 implementation in `NullaLabs/NullaLabs`.
- Final verifier commit: `7851661e54f2fd307333d0db7fd61d57b23ef131`; file blob: `5dbf021faa5c1c3a78693884f107ac43eddcb329`.
- Updated central `BACKUP_EXPORT.md` with the immutable URL and a parser preflight command.
- The replacement verifier has not yet been executed. Independent ZIP validation remains pending.