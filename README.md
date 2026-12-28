# tellie-patched

Unofficial **patched build of Tellie 1.8 (build 83)** for Mac — ready to run, with the Pro / trial license gate removed.

Tellie is a voice-controlled teleprompter for macOS that follows your speech, checks off talking points as you hit them, and shows a clean view for your audience. This repo ships a patched `Tellie.app` (Apple silicon) plus the installer and the exact patch script used to build it.

> **Not affiliated with Tellie.** Tellie is a paid app by Skytech — [tellieapp.com](https://tellieapp.com). If you get value from it, please buy Pro ($29) to support the developer.

## Install

**Requirements:** macOS 14 or later, Apple silicon (arm64).

### Option A — clone and install (recommended)

```bash
git clone https://github.com/pathwayresearch16-hub/tellie-patched.git
cd tellie-patched
./scripts/install.sh
```

The installer copies the patched app to `/Applications/Tellie.app`, clears quarantine, verifies its signature, and disables Sparkle auto-updates so an update cannot replace the patched build.

### Option B — download the release

1. Download `Tellie-1.8-patched.zip` from the [Releases](../../releases) page and unzip it.
2. Drag `Tellie.app` into `/Applications`.
3. Clear the quarantine flag (otherwise Gatekeeper blocks the ad-hoc signed app):

```bash
xattr -dr com.apple.quarantine /Applications/Tellie.app
```

Or right-click `Tellie.app` → **Open** the first time.

> Because the original Developer ID signature is replaced by an ad-hoc signature, macOS may ask once more for Microphone, Speech Recognition, and Automation permissions.

## What is patched

Tellie's license state is decided entirely by client-side Swift functions. Each function's prologue is replaced with a constant-return stub in the arm64 Mach-O binary:

| File offset | Swift symbol | Original stub | Effect |
|---|---|---|---|
| `0x94780` | `Tellie.Pro.isUnlocked` | `mov w0, #1; ret` | Every Pro gate (71 call sites) is unlocked |
| `0x93e9c` | `Tellie.Pro.unlockedWithoutTrial` | `mov w0, #1; ret` | Treated as licensed / grandfathered |
| `0x19ed7c` | `Tellie.Pro.trialHasExpired` | `mov w0, #0; ret` | Trial-ended cards and nudges never fire |
| `0x636a0` | `Tellie.LicenseManager.hasActiveLicense` | `mov w0, #1; ret` | License is always considered active |

Stub bytes:

- `mov w0, #1; ret` → `20008052c0035fd6`
- `mov w0, #0; ret` → `00008052c0035fd6`

`Info.plist` also gets `SUAutomaticallyUpdate = false` and `SUEnableAutomaticChecks = false`. The app is then re-signed ad-hoc: Sparkle's nested components are signed inside-out, then the framework, then `Tellie.app` with its original entitlements (`com.apple.security.automation.apple-events`, `com.apple.security.device.audio-input`) preserved.

> The license card in Settings is cosmetic and driven by stored trial dates, so it may still show trial wording. Every Pro feature stays unlocked regardless.

## Re-apply the patch

The bundled `Tellie.app` is already patched and signed. To rebuild the patch from a fresh, unpatched **Tellie 1.8 (build 83)** install:

```bash
python3 scripts/tellie-patch.py /Applications/Tellie.app
```

The script verifies the version, checks the expected original bytes, applies the four patches (idempotent), disables auto-updates, re-signs Sparkle and the app ad-hoc, and verifies the signature.

Options: `--dry-run` to preview, `--no-resign` to skip signing.

## Uninstall

```bash
rm -rf /Applications/Tellie.app
```

## Repository layout

```
tellie-patched/
├── Tellie.app/               # patched + ad-hoc-signed app bundle (ready to run)
├── scripts/
│   ├── install.sh            # copies the app to /Applications
│   └── tellie-patch.py       # reproducible patcher for Tellie 1.8 (build 83)
├── LICENSE
└── README.md
```

## Credits & license

- Tellie © Skytech — [tellieapp.com](https://tellieapp.com). This repository is unofficial and not affiliated with or endorsed by Skytech.
- Patch scripts and documentation in this repo are released under the [MIT License](LICENSE).
