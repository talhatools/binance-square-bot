"""
1-Click Free Buyer Package Builder (Standalone Windows .EXE — No Python Needed, No License Key).

Builds a compiled Windows executable folder (`dist/BinanceSquareBot/`) where:
- Buyer does NOT need to install Python (just double-click START_BOT.bat)
- Source code (`.py` files) is completely hidden inside the compiled `.exe`
- Bot is locked directly to ONE buyer's Binance Square OpenAPI Key (SHA-256 hash embedded)
  so it cannot be shared or resold to any other account.

Usage:
  python -m pip install pyinstaller
  python scripts/build_buyer_exe.py --bind-api-key "BUYER_BINANCE_SQUARE_API_KEY" --buyer "Ali"
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LOCK_MODULE_PATH = BASE_DIR / "config" / "_account_lock.py"
DIST_APP_DIR = BASE_DIR / "dist" / "BinanceSquareBot"


def _build_buyer_env(buyer_api_key: str) -> str:
    return f"""# ====================================================================
# Binance Square Auto-Posting Bot — Ready-to-Run Buyer Configuration
# Python install karne ki zaroorat nahi — bas START_BOT.bat chalayein!
# ====================================================================

# 1. Authorized Binance Square OpenAPI Key (Account-Locked)
BINANCE_SQUARE_OPENAPI_KEY={buyer_api_key}

# 2. Posting Settings
DRY_RUN=false
POST_INTERVAL_MINUTES=30
MIN_24H_QUOTE_VOLUME=15000000
COOLDOWN_HOURS=3
DAILY_POST_LIMIT=100
DISABLE_CLAUDE_API=true
ENFORCE_LICENSE=false

# 3. Style Settings (cryptonexus | ai_researcher | custom | custom_image | technical | clean)
CHART_STYLE=cryptonexus
CHART_TIMEFRAME=auto
POST_STYLE=cryptonexus
WATERMARK_TEXT=
"""


def main():
    parser = argparse.ArgumentParser(
        description="Build standalone account-locked Windows .EXE package for a single buyer ($0 PyInstaller)"
    )
    parser.add_argument(
        "--bind-api-key",
        type=str,
        required=True,
        help="Buyer's Binance Square OpenAPI Key to permanently lock this .EXE build to one account.",
    )
    parser.add_argument(
        "--buyer",
        type=str,
        default="Buyer",
        help="Optional buyer name for display/summary.",
    )
    parser.add_argument(
        "--include-api-in-env",
        action="store_true",
        help="Pre-fill buyer's API key inside dist .env (default leaves placeholder so buyer pastes it themselves).",
    )
    args = parser.parse_args()

    api_key = args.bind_api_key.strip()
    if len(api_key) < 8:
        print("Error: Please provide a valid --bind-api-key (at least 8 characters).")
        sys.exit(1)

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller is not installed. Run once:\n  python -m pip install pyinstaller")
        sys.exit(1)

    locked_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()

    # Temporarily write embedded SHA-256 lock module (deleted immediately after build)
    LOCK_MODULE_PATH.write_text(
        '"""Auto-generated build-time account lock. Never commit to git."""\n'
        f"LOCKED_API_HASH = {locked_hash!r}\n",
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
            "config._account_lock",
            "--hidden-import",
            "mplfinance",
            "main.py",
        ]
        print(f"Building account-locked standalone .EXE for {args.buyer}...")
        subprocess.run(cmd, cwd=str(BASE_DIR), check=True)
    finally:
        if LOCK_MODULE_PATH.exists():
            LOCK_MODULE_PATH.unlink()

    if DIST_APP_DIR.exists():
        env_key_val = api_key if args.include_api_in_env else "PASTE_YOUR_BINANCE_SQUARE_API_KEY_HERE"
        (DIST_APP_DIR / ".env").write_text(_build_buyer_env(env_key_val), encoding="utf-8")
        (DIST_APP_DIR / "START_BOT.bat").write_text(
            '@echo off\r\ntitle Binance Square Bot\r\n"%~dp0BinanceSquareBot.exe"\r\npause\r\n',
            encoding="utf-8",
        )
        for folder in ("custom_styles", "custom_charts"):
            src = BASE_DIR / folder
            dst = DIST_APP_DIR / folder
            if src.exists() and not dst.exists():
                shutil.copytree(src, dst)
        buyer_pdf = BASE_DIR / "docs" / "03_Buyer_User_Manual.pdf"
        if buyer_pdf.exists():
            shutil.copy2(buyer_pdf, DIST_APP_DIR / "BUYER_USER_MANUAL.pdf")

        print("\n✅ ACCOUNT-LOCKED BUYER PACKAGE READY (NO PYTHON NEEDED, NO LICENSE KEY)!")
        print(f"Buyer  : {args.buyer}")
        print(f"Folder : {DIST_APP_DIR}")
        print(f"Lock   : SHA-256 {locked_hash[:12]}... (ONLY this Binance account can run this .EXE)")
        print("Is folder ko .zip bana kar buyer ko bhej dein — koi .py source file nahi hai!")


if __name__ == "__main__":
    main()
