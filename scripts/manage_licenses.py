"""Admin CLI for generating and managing Binance Square Bot license keys ($0 cost)."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.license_manager import LicenseManager, DEFAULT_LICENSE_DB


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


if __name__ == "__main__":
    main()
