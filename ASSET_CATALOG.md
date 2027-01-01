# KAPTURA by Synkron — Asset and Repository Catalog

## Product/runtime
- `index.html`, `manifest.json`, `sw.js`: browser/PWA entry point and offline runtime metadata.
- `css/`, `fonts/`, `icons/`: visual assets and locally hosted typography.
- `js/`: in-browser capture, transcoding, comparison, compression, vectorization and vault modules.
- `daemon/`: optional local companion/GPU daemon and processing pipeline, including Synkron integration.

## Engineering and quality
- `scripts/`: benchmarks, release packaging and optional local neural-engine setup.
- `tests/`: JavaScript, Python and daemon protocol regression checks.
- `requirements.txt`, `package.json`: Python and Node tooling dependencies/commands.
- `.github/workflows/`: CI, GitHub Pages and tag-triggered release definitions.

## Documentation and evidence
- `README.md`: product overview and operating boundaries.
- `BENCHMARK_PROOF.md`: benchmark methodology/evidence; claims should be checked against source revision and hardware.
- `CHANGELOG.md`: user-facing change record.
- `LAUNCH_KIT.md`: launch and communication material.
- `UPSKALETOR-HANDOFF.md`: documented integration boundary.
- `CONSOLIDATION_AUDIT.md`: append-only local repository audit.
- `PUBLIC_REPOSITORIES_CONSOLIDATION_AUDIT.md`: cross-repository cumulative audit.
- `PUBLIC_REPO_RECOVERY_MANIFEST.json`: exact backup refs and SHA anchors.
- `BACKUP_EXPORT.md` / `BACKUP_EXPORT.ps1`: full ZIP backup/export instructions.

## Licensing and deployment
- `LICENSE` declares MIT for this repository; verify all third-party code and font assets remain compatible before redistributing bundles.
- GitHub Pages is a static browser deployment; the local daemon is not deployed by Pages.
- The GitHub repository slug remains `KAPTURA-by-Ethernium` to preserve existing inbound references pending a dedicated migration review. The public README product title is KAPTURA by Synkron.
