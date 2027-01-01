# Contributing to KAPTURA

Thank you for taking an interest in KAPTURA. Contributions should improve a real user workflow, preserve the local-first boundary and keep technical claims reproducible.

## Before changing code

1. Read the [Getting Started guide](docs/GETTING_STARTED.md).
2. Identify whether the change affects the browser studio, optional daemon, media pipeline or release packaging.
3. Keep browser-only functionality usable without the local daemon wherever the feature permits.
4. Do not expose the local daemon beyond loopback without an explicit security design and review.
5. Do not describe a fallback as GPU or neural processing unless that engine actually ran.

## Development setup

- A modern desktop browser.
- Node.js for the daemon and JavaScript tests.
- Python 3 for validation and packaging helpers.
- FFmpeg and compatible GPU tooling only when working on those optional paths.

Install no additional packages unless the change requires them. The current project scripts are documented in `package.json`.

## Checks

Run the relevant checks before submitting a change:

```bash
npm test
npm run validate
python -m unittest discover -s tests -p "test_*.py"
python scripts/build_release.py --output /tmp/kaptura-dist
```

For benchmark-related changes:

```bash
npm run benchmark
```

Record the hardware, driver, FFmpeg and engine versions when reporting performance results. Do not generalize a benchmark beyond its recorded environment and input.

## Pull requests and review

Keep changes focused. Include:

- The user problem and expected behavior.
- The affected modes (browser, daemon, optional GPU/neural).
- Tests run and their results.
- Screenshots or short recordings for visible UI changes.
- Any compatibility or security implications.

Do not include private media, credentials, personal data or generated outputs unless they are essential test fixtures and safe to publish.

## Project boundaries

KAPTURA is distributed under the MIT license in this repository. Third-party components and optional neural engines may have separate licenses; verify those before bundling or redistributing them.
