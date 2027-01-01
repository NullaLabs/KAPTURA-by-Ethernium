# KAPTURA — Getting Started

KAPTURA can be used in two ways: as a browser studio, or with its optional local GPU daemon. Start with the browser mode; add the daemon only when you need its local processing features.

## 1. Try the hosted studio

Open the [KAPTURA live studio](https://nullalabs.github.io/KAPTURA-by-Ethernium/) in a modern desktop browser.

1. Choose **Record Screen / Window** and grant the browser's capture permission, or open a local video.
2. Select a tool from the studio navigation.
3. Preview the result before exporting it.

The hosted studio does not require an account or a local installation. Browser capabilities vary by browser and operating system.

## 2. Run the browser studio locally

Requirements: Python 3.9+ (for the simple static server) and a modern browser.

From the repository root:

```bash
npm run serve
```

Then open [http://localhost:8000](http://localhost:8000).

Alternatively, use Python directly:

```bash
python -m http.server 8000
```

## 3. Enable the optional local daemon

Requirements: Node.js compatible with the project's ES-module runtime. Install FFmpeg separately if you want the daemon's media-processing features; supported encoders depend on the host.

From the repository root:

```bash
npm run daemon
```

Open [http://127.0.0.1:3370](http://127.0.0.1:3370).

The daemon binds to loopback by default. Keep it on the local machine; do not expose its port to an untrusted network.

## 4. Optional neural engines

Neural upscaling and frame interpolation require compatible local executables and hardware. They are optional and are not prerequisites for the browser studio.

On supported Windows systems, the repository provides:

```powershell
npm run setup:neural
```

If a required engine is unavailable, KAPTURA should report that limitation rather than imply that neural processing ran.

## 5. Developer checks

```bash
npm test
npm run validate
```

For the reproducible media benchmark:

```bash
npm run benchmark
```

See [BENCHMARK_PROOF.md](../BENCHMARK_PROOF.md) for the recorded benchmark methodology and results.

## Troubleshooting

- **Screen capture is unavailable:** use HTTPS or localhost, then grant the browser's screen-sharing permission.
- **Port 8000 is busy:** stop the other local server or run the Python server on another port.
- **Port 3370 is busy:** stop the process using it before starting the daemon.
- **GPU features are unavailable:** check FFmpeg, driver and encoder availability. Browser-only tools remain available without the daemon.
- **A neural feature is unavailable:** install and verify its optional local engine; do not interpret a fallback as a neural result.

## Further documentation

- [Main README](../README.md)
- [Benchmark evidence](../BENCHMARK_PROOF.md)
- [Launch and media kit](../LAUNCH_KIT.md)
- [Changelog](../CHANGELOG.md)
