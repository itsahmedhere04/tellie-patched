#!/usr/bin/env python3
"""Tellie 1.8 (build 83) Pro/trial bypass patcher.

Patches four Swift functions in the arm64 Mach-O binary so Tellie behaves as if
a permanent Pro license is active:

  Tellie.Pro.isUnlocked                 -> return true
  Tellie.Pro.unlockedWithoutTrial       -> return true
  Tellie.Pro.trialHasExpired            -> return false
  Tellie.LicenseManager.hasActiveLicense -> return true

Each function's prologue is replaced with a constant-return stub
(`mov w0, #1; ret` or `mov w0, #0; ret`).

Usage:
    python3 tellie-patch.py [/Applications/Tellie.app]

Options:
    --no-resign   Patch the binary/Info.plist only (app will not launch until re-signed)
    --dry-run     Report what would change without writing anything
"""
from __future__ import annotations

import argparse
import os
import plistlib
import subprocess
import sys
import tempfile

MOV_W0_1_RET = bytes.fromhex("20008052c0035fd6")  # mov w0, #1 ; ret
MOV_W0_0_RET = bytes.fromhex("00008052c0035fd6")  # mov w0, #0 ; ret

# file offset, original prefix, replacement, description
PATCHES = [
    (0x94780,  bytes.fromhex("fc6fbaa9"), MOV_W0_1_RET, "Pro.isUnlocked -> true"),
    (0x93e9c,  bytes.fromhex("fc6fbaa9"), MOV_W0_1_RET, "Pro.unlockedWithoutTrial -> true"),
    (0x19ed7c, bytes.fromhex("fc6fbaa9"), MOV_W0_0_RET, "Pro.trialHasExpired -> false"),
    (0x636a0,  bytes.fromhex("fa67bba9"), MOV_W0_1_RET, "LicenseManager.hasActiveLicense -> true"),
]

EXPECTED_VERSION = ("1.8", "83")


def die(msg: str) -> "NoReturn":
    sys.exit(f"error: {msg}")


def resign(app: str) -> None:
    """Re-sign Sparkle and the app ad-hoc, preserving the app's entitlements."""
    ents = subprocess.run(
        ["codesign", "-d", "--entitlements", ":-", app],
        capture_output=True,
    ).stdout

    framework = os.path.join(app, "Contents/Frameworks/Sparkle.framework")
    bundle = os.path.join(framework, "Versions/B")

    nested = [
        os.path.join(bundle, "XPCServices/Installer.xpc"),
        os.path.join(bundle, "XPCServices/Downloader.xpc"),
        os.path.join(bundle, "Updater.app"),
        os.path.join(bundle, "Autoupdate"),
        bundle,
        framework,
    ]
    for item in nested:
        if os.path.exists(item):
            subprocess.run(["codesign", "--force", "--sign", "-", item], check=True)

    cmd = ["codesign", "--force", "--sign", "-"]
    if ents.strip():
        fd, path = tempfile.mkstemp(suffix=".plist")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(ents)
            cmd += ["--entitlements", path]
            subprocess.run(cmd + [app], check=True)
        finally:
            os.unlink(path)
    else:
        subprocess.run(cmd + [app], check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("app", nargs="?", default="/Applications/Tellie.app", help="path to Tellie.app")
    ap.add_argument("--no-resign", action="store_true", help="skip ad-hoc re-signing")
    ap.add_argument("--dry-run", action="store_true", help="do not write anything")
    args = ap.parse_args()

    app = os.path.abspath(args.app)
    binary = os.path.join(app, "Contents/MacOS/Tellie")
    plist_path = os.path.join(app, "Contents/Info.plist")
    if not os.path.isfile(binary) or not os.path.isfile(plist_path):
        die(f"{app} does not look like a Tellie.app bundle")

    with open(plist_path, "rb") as f:
        info = plistlib.load(f)
    ver = (info.get("CFBundleShortVersionString"), str(info.get("CFBundleVersion")))
    if ver != EXPECTED_VERSION:
        die(f"unsupported Tellie version {ver} (expected {EXPECTED_VERSION[0]} / {EXPECTED_VERSION[1]})")

    data = bytearray(open(binary, "rb").read())
    changed = 0
    for off, orig, stub, desc in PATCHES:
        cur = bytes(data[off:off + 8])
        if cur == stub:
            print(f"  already patched: {desc} @ 0x{off:x}")
        elif cur[:4] == orig:
            print(f"  patching: {desc} @ 0x{off:x}")
            data[off:off + 8] = stub
            changed += 1
        else:
            die(f"unexpected bytes at 0x{off:x}: {cur.hex()} (expected prefix {orig.hex()})")

    if args.dry_run:
        print("dry run: nothing written")
        return

    if changed:
        with open(binary, "wb") as f:
            f.write(data)
        print(f"wrote {changed} patch(es) to {binary}")

    # Keep Sparkle from installing an update over the patch.
    if info.get("SUAutomaticallyUpdate") is not False or info.get("SUEnableAutomaticChecks") is not False:
        info["SUAutomaticallyUpdate"] = False
        info["SUEnableAutomaticChecks"] = False
        with open(plist_path, "wb") as f:
            plistlib.dump(info, f)
        print("disabled automatic Sparkle updates in Info.plist")
        changed += 1

    if not args.no_resign:
        print("re-signing Sparkle + Tellie ad-hoc with original entitlements...")
        resign(app)
        subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
        print("signature valid")

    print("done")


if __name__ == "__main__":
    main()
