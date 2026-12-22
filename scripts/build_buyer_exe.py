"""
1-Click Free Buyer Package Builder (PyInstaller .EXE — $0 cost).

Compiles the bot into a standalone Windows executable folder (`dist/BinanceSquareBot/`)
so buyers run it on their own PC with their `LICENSE_KEY` and `BINANCE_SQUARE_OPENAPI_KEY`
WITHOUT receiving any readable `.py` source code.

Usage:
  pip install pyinstaller
  python scripts/build_buyer_exe.py --secret YOUR_PRIVATE_SIGNING_SECRET
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_MODULE_PATH = BASE_DIR / "config" / "_license_secret.py"
DIST_APP_DIR = BASE_DIR / "dist" / "BinanceSquareBot"


BUYER_ENV_TEMPLATE = """# ====================================================================
# Binance Square Auto-Posting Bot — Buyer Configuration
# Sirf neeche wali 2 values fill karein aur BinanceSquareBot.exe chalayein!
# ====================================================================

# 1. Seller se mila hua License Key (1 Day / 1 Week / 1 Month)
ENFORCE_LICENSE=true
LICENSE_KEY=PASTE_YOUR_LICENSE_KEY_HERE

# 2. Apni Binance Square OpenAPI Key (Sirf POSTING permission!)
BINANCE_SQUARE_OPENAPI_KEY=PASTE_YOUR_BINANCE_SQUARE_API_KEY_HERE

# 3. Posting Settings (Apni marzi se change kar sakte hain)
DRY_RUN=false
POST_INTERVAL_MINUTES=30
MIN_24H_QUOTE_VOLUME=15000000
COOLDOWN_HOURS=3
DAILY_POST_LIMIT=100
DISABLE_CLAUDE_API=true

# 4. Style Settings (cryptonexus | ai_researcher | custom | custom_image | technical | clean)
CHART_STYLE=cryptonexus
CHART_TIMEFRAME=auto
POST_STYLE=cryptonexus
WATERMARK_TEXT=
"""


def main():
    parser = argparse.ArgumentParser(description="Build standalone buyer Windows .EXE package ($0 PyInstaller)")
    parser.add_argument(
        "--secret",
        type=str,
        default=os.getenv("LICENSE_SIGNING_SECRET", ""),
        help="Your private signing secret used to mint buyer TS1.... keys.",
    )
    args = parser.parse_args()
    secret = args.secret.strip()
    if len(secret) < 8:
        print("Error: Provide --secret (at least 8 chars) or set LICENSE_SIGNING_SECRET.")
        sys.exit(1)

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller is not installed. Run:\n  python -m pip install pyinstaller")
        sys.exit(1)

    # Temporarily write signing secret module (removed immediately in finally block)
    SECRET_MODULE_PATH.write_text(
        f'"""Auto-generated build-time secret. Never commit to git."""\nSIGNING_SECRET = {secret!r}\n',
        encoding="utf-8",
    )

    try:
        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onedir",
            "--name",
            "BinanceSquareBot",
            "--add-data",
            f"custom_styles{os.pathsep}custom_styles",
            "--add-data",
            f"custom_charts{os.pathsep}custom_charts",
            "--hidden-import",
            "config._license_secret",
            "--hidden-import",
            "mplfinance",
            "main.py",
        ]
        print("Running PyInstaller build...")
        subprocess.run(cmd, cwd=str(BASE_DIR), check=True)
    finally:
        if SECRET_MODULE_PATH.exists():
            SECRET_MODULE_PATH.unlink()

    # Copy buyer-friendly config template & folders (NO .py source files!)
    if DIST_APP_DIR.exists():
        (DIST_APP_DIR / ".env").write_text(BUYER_ENV_TEMPLATE, encoding="utf-8")
        (DIST_APP_DIR / "START_BOT.bat").write_text(
            '@echo off\r\ntitle Binance Square Bot\r\n"%~dp0BinanceSquareBot.exe"\r\npause\r\n',
            encoding="utf-8",
        )
        for folder in ("custom_styles", "custom_charts"):
            src = BASE_DIR / folder
            dst = DIST_APP_DIR / folder
            if src.exists() and not dst.exists():
                shutil.copytree(src, dst)

        print("\n✅ BUYER PACKAGE READY!")
        print(f"Folder: {DIST_APP_DIR}")
        print("Is folder ko .zip bana kar buyer ko dein (bina kisi .py source code ke!).")
        print("Har buyer ko apni alag TS1.... key banane ke liye:")
        print("  python scripts/manage_licenses.py create-signed --days 30 --buyer \"Name\" --bind-api-key \"BUYER_API\" --secret \"YOUR_SECRET\"")


if __name__ == "__main__":
    main()
