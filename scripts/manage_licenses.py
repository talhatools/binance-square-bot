"""Admin CLI for generating and managing Binance Square Bot license keys ($0 cost)."""
import argparse
import sys
from pathlib import Path

import os
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.license_manager import (
    LicenseManager,
    DEFAULT_LICENSE_DB,
    create_signed_key,
    verify_signed_key,
)


def main():
    parser = argparse.ArgumentParser(description="Binance Square Bot — License Key Admin CLI")
    parser.add_argument("--db", type=str, default=str(DEFAULT_LICENSE_DB), help="Path to licenses SQLite DB.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # create
    p_create = sub.add_parser("create", help="Generate a new license key (1D / 7D / 30D / custom / lifetime).")
    p_create.add_argument("--days", type=float, default=None, help="Duration in days (e.g. 1, 7, 30).")
    p_create.add_argument("--hours", type=float, default=None, help="Duration in hours (e.g. 24).")
    p_create.add_argument("--lifetime", action="store_true", help="Create a lifetime license key.")
    p_create.add_argument("--buyer", type=str, default="", help="Buyer name / Telegram handle.")
    p_create.add_argument("--plan", type=str, default="standard", help="Plan name (trial, weekly, monthly, pro).")
    p_create.add_argument("--notes", type=str, default="", help="Optional admin note.")

    # list
    sub.add_parser("list", help="List all license keys and their status.")

    # check
    p_check = sub.add_parser("check", help="Check status of a specific license key.")
    p_check.add_argument("--key", required=True, help="License key to check.")
    p_check.add_argument("--api-key", default="", help="Optional Binance Square API key to test binding.")

    # extend
    p_ext = sub.add_parser("extend", help="Extend an existing license key by N days.")
    p_ext.add_argument("--key", required=True, help="License key to extend.")
    p_ext.add_argument("--days", type=float, required=True, help="Days to add.")

    # revoke / unrevoke / reset-account
    p_rev = sub.add_parser("revoke", help="Revoke/ban a license key immediately.")
    p_rev.add_argument("--key", required=True, help="License key to revoke.")

    p_unrev = sub.add_parser("unrevoke", help="Restore a revoked license key.")
    p_unrev.add_argument("--key", required=True, help="License key to restore.")

    p_rst = sub.add_parser("reset-account", help="Clear Binance account lock so buyer can bind a new API key.")
    p_rst.add_argument("--key", required=True, help="License key to unbind.")

    # Signed offline keys (for standalone buyer .exe — no server/DB needed!)
    p_sc = sub.add_parser("create-signed", help="Generate a tamper-proof signed offline key (TS1....) for buyer .exe.")
    p_sc.add_argument("--days", type=float, default=None, help="Duration in days (e.g. 1, 7, 30).")
    p_sc.add_argument("--hours", type=float, default=None, help="Duration in hours (e.g. 24).")
    p_sc.add_argument("--lifetime", action="store_true", help="Create a lifetime signed key.")
    p_sc.add_argument("--buyer", type=str, default="", help="Buyer name / handle.")
    p_sc.add_argument("--plan", type=str, default="standard", help="Plan name (trial, weekly, monthly, pro).")
    p_sc.add_argument("--bind-api-key", type=str, default="", help="Lock key to buyer's Binance Square OpenAPI Key.")
    p_sc.add_argument("--secret", type=str, default="", help="Signing secret (or set LICENSE_SIGNING_SECRET env var).")

    p_sv = sub.add_parser("verify-signed", help="Verify a signed offline key (TS1....).")
    p_sv.add_argument("--key", required=True, help="Signed TS1.... license key.")
    p_sv.add_argument("--api-key", type=str, default="", help="Buyer's Binance Square OpenAPI Key.")
    p_sv.add_argument("--secret", type=str, default="", help="Signing secret (or set LICENSE_SIGNING_SECRET env var).")

    args = parser.parse_args()
    lm = LicenseManager(db_path=args.db)

    if args.cmd == "create":
        info = lm.create_key(
            days=args.days,
            hours=args.hours,
            lifetime=args.lifetime,
            buyer_name=args.buyer,
            plan=args.plan,
            notes=args.notes,
        )
        print("\n✅ NEW LICENSE KEY CREATED")
        print("=" * 45)
        print(f"Key      : {info['license_key']}")
        print(f"Duration : {info['duration_tag']} (timer starts on first activation)")
        print(f"Plan     : {info['plan']}")
        print(f"Buyer    : {info['buyer_name'] or '-'}")
        print("=" * 45 + "\n")

    elif args.cmd == "list":
        rows = lm.list_keys()
        if not rows:
            print("No license keys found.")
            return
        print(f"\n{'KEY':<22} | {'STATUS':<9} | {'REMAINING':<12} | {'PLAN':<10} | {'BUYER'}")
        print("-" * 80)
        for r in rows:
            print(
                f"{r['license_key']:<22} | {r['computed_status']:<9} | "
                f"{r['remaining_human']:<12} | {r['plan']:<10} | {r['buyer_name'] or '-'}"
            )
        print("")

    elif args.cmd == "check":
        res = lm.verify_and_activate(args.key, api_key=args.api_key, activate=False)
        print(f"Key: {res.license_key} | Valid: {res.valid} | Status: {res.status} | Remaining: {res.remaining_human}")
        if res.reason:
            print(f"Reason: {res.reason}")

    elif args.cmd == "extend":
        new_exp = lm.extend_key(args.key, args.days)
        if not new_exp:
            print(f"License key not found: {args.key}")
            sys.exit(1)
        print(f"✅ Extended {args.key} by {args.days} day(s). New expiry: {new_exp}")

    elif args.cmd == "revoke":
        if not lm.revoke_key(args.key, True):
            print(f"License key not found: {args.key}")
            sys.exit(1)
        print(f"⛔ Revoked license key: {args.key}")

    elif args.cmd == "unrevoke":
        if not lm.revoke_key(args.key, False):
            print(f"License key not found: {args.key}")
            sys.exit(1)
        print(f"✅ Restored license key: {args.key}")

    elif args.cmd == "reset-account":
        if not lm.reset_binding(args.key):
            print(f"License key not found: {args.key}")
            sys.exit(1)
        print(f"🔄 Account binding cleared for: {args.key}")

    elif args.cmd == "create-signed":
        secret = (args.secret or os.getenv("LICENSE_SIGNING_SECRET", "")).strip()
        if not secret:
            print("Error: Provide --secret or set LICENSE_SIGNING_SECRET environment variable.")
            sys.exit(1)
        info = create_signed_key(
            signing_secret=secret,
            days=args.days,
            hours=args.hours,
            lifetime=args.lifetime,
            buyer_name=args.buyer,
            plan=args.plan,
            bind_api_key=args.bind_api_key,
        )
        print("\n✅ SIGNED OFFLINE LICENSE KEY CREATED (For Buyer .EXE)")
        print("=" * 55)
        print(f"Key            : {info['license_key']}")
        print(f"Duration       : {info['duration_tag']}")
        print(f"Expires (UTC)  : {info['expires_at'] or 'Lifetime'}")
        print(f"Account Locked : {'YES' if info['account_locked'] else 'NO'}")
        print(f"Plan / Buyer   : {info['plan']} / {info['buyer_name'] or '-'}")
        print("=" * 55 + "\n")

    elif args.cmd == "verify-signed":
        secret = (args.secret or os.getenv("LICENSE_SIGNING_SECRET", "")).strip()
        res = verify_signed_key(args.key, signing_secret=secret, api_key=args.api_key)
        print(f"Valid: {res.valid} | Status: {res.status} | Remaining: {res.remaining_human}")
        if res.expires_at:
            print(f"Expires (UTC): {res.expires_at}")
        if res.reason:
            print(f"Reason: {res.reason}")


if __name__ == "__main__":
    main()
