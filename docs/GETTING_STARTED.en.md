# KAPTURA — Getting Started (English)

KAPTURA is a browser-based media studio with an optional local GPU daemon. You can start with the hosted browser experience; local installation is only needed for the daemon and its host-side processing features.

## 1. Try the hosted studio

Open the [KAPTURA live studio](https://nullalabs.github.io/KAPTURA-by-Ethernium/) in a modern desktop browser.

1. Select **Record Screen / Window** and grant the browser's capture permission, or open a local video.
2. Choose a tool from the studio navigation.
3. Preview your work before exporting it.

The hosted browser studio does not require an account or a local installation. Available capture formats, resolution and frame rate depend on the browser, operating system and source.

## 2. Run the browser studio locally

Requirements: Python 3 and a modern browser.

From the repository root, run:

```bash
npm run serve
```

Then open [http://localhost:8000](http://localhost:8000).

Alternatively:

```bash
python -m http.server 8000
```

## 3. Enable the optional local daemon

Requirements: Node.js and the dependencies needed by the media features you intend to use. Install FFmpeg separately for FFmpeg-backed processing; available hardware encoders depend on your operating system, GPU and drivers.

From the repository root:

```bash
npm run daemon
```

Open [http://127.0.0.1:3370](http://127.0.0.1:3370).

The daemon binds to the loopback interface by default. Keep it local and do not expose this port to an untrusted network.

## 4. Optional neural engines

Neural upscaling and frame interpolation require compatible local executables and hardware. They are optional and are not prerequisites for the browser studio.

On supported Windows systems, the repository provides:

```powershell
npm run setup:neural
```

If a required engine is unavailable, KAPTURA should report the limitation rather than imply that neural processing ran.

## 5. Developer checks

```bash
npm test
npm run validate
```

To reproduce the media benchmark:

```bash
npm run benchmark
```

See [BENCHMARK_PROOF.md](../BENCHMARK_PROOF.md) for the recorded test setup, metrics and limitations.

## Troubleshooting

- **Screen capture is unavailable:** use the hosted HTTPS site or localhost, then grant the browser's screen-sharing permission.
- **Port 8000 is busy:** stop the other local server or choose another port for the Python server.
- **Port 3370 is busy:** stop the process using it before starting the daemon.
- **GPU features are unavailable:** check FFmpeg, driver and encoder availability. Browser-only tools remain available without the daemon.
- **A neural feature is unavailable:** verify the optional local engine. A mathematical fallback is not a neural result.

## Further documentation

- [Main README](../README.md)
- [Getting Started (Spanish)](GETTING_STARTED.md)
- [Benchmark evidence](../BENCHMARK_PROOF.md)
- [Launch and media kit](../LAUNCH_KIT.md)
- [Changelog](../CHANGELOG.md)
