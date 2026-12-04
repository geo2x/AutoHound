# AutoHound Installer

Desktop installer for AutoHound, built with Electron. It checks for Python, runs
`pip install -e .` against the bundled app, and verifies the `autohound` command.

Copyright (c) 2026 Gordon Prescott. MIT License.

## Prerequisites

- Node.js 18 or newer, and npm.
- Python 3.11 or newer on the machine where the installer runs (the installer
  detects `py`, `python`, or `python3`).

## Setup

```bash
cd installer
npm install
```

## Development

```bash
npm start
```

## Build an installer

`npm run build` builds for the platform you run it on. To target a specific one:

```bash
npm run build:win     # Windows NSIS .exe  (run on Windows, or Linux with wine)
npm run build:linux   # Linux AppImage
npm run build:mac     # macOS dmg
```

The artifact lands in `dist/`. The Windows build produces `AutoHound_Setup.exe`.

## What the installer does

1. Detects an available Python (`py`, `python`, or `python3`) and its version.
2. Installs the bundled AutoHound package with `pip install -e .`.
3. Verifies the install by running `autohound --version` through the detected
   Python command.

## Assets

The build expects `assets/autohound.ico` (Windows icon) and the bundled font in
`assets/fonts/`. Both are present in the repo.
