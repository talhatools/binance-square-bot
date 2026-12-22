"""License Key Manager: $0 SQLite & cryptographically signed offline license keys."""
from __future__ import annotations
import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import logging
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional, Dict, Any, List, Generator
import requests

logger = logging.getLogger(__name__)

BASE_PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LICENSE_DB = BASE_PROJECT_DIR / "data" / "licenses.db"
KEY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # Excludes ambiguous 0/O/1/I
SIGNED_KEY_PREFIX = "TS1"
DEFAULT_EMBEDDED_SECRET_ENV = "LICENSE_SIGNING_SECRET"


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _get_trusted_utc_now(use_network_time: bool = True) -> datetime:
    """
    Returns current UTC datetime. When use_network_time=True, queries Binance public
    server time so buyers cannot bypass expiration by rolling back their PC clock.
    """
    if use_network_time:
        try:
            resp = requests.get("https://api.binance.com/api/v3/time", timeout=5)
            if resp.status_code == 200:
                server_ms = resp.json().get("serverTime")
                if server_ms:
                    return datetime.fromtimestamp(float(server_ms) / 1000.0, tz=timezone.utc)
        except Exception:
            pass
    return _now_utc()


def create_signed_key(
    signing_secret: str,
    days: Optional[float] = None,
    hours: Optional[float] = None,
    lifetime: bool = False,
    buyer_name: str = "",
    plan: str = "standard",
    bind_api_key: str = "",
) -> Dict[str, Any]:
    """
    Creates a tamper-proof HMAC-SHA256 signed offline license key (format: TS1.<payload>.<sig>).
    Only holders of `signing_secret` can mint valid keys. Works with zero database or server.
    """
    if not signing_secret or len(signing_secret.strip()) < 8:
        raise ValueError("signing_secret must be at least 8 characters.")

    now = _now_utc()
    if lifetime:
        exp_ts: Optional[int] = None
        tag = "LIFE"
    elif hours is not None:
        if hours <= 0:
            raise ValueError("hours must be positive.")
        exp_ts = int((now + timedelta(hours=float(hours))).timestamp())
        tag = _duration_tag(float(hours))
    else:
        d = 30.0 if days is None else float(days)
        if d <= 0:
            raise ValueError("days must be positive.")
        exp_ts = int((now + timedelta(days=d)).timestamp())
        tag = _duration_tag(d * 24.0)

    payload: Dict[str, Any] = {
        "p": (plan or "standard").strip(),
        "b": (buyer_name or "").strip(),
        "iat": int(now.timestamp()),
        "exp": exp_ts,
        "ah": _hash_api_key(bind_api_key)[:16] if bind_api_key.strip() else "",
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    sig_bytes = hmac.new(
        signing_secret.strip().encode("utf-8"),
        f"{SIGNED_KEY_PREFIX}.{payload_b64}".encode("ascii"),
        hashlib.sha256,
    ).digest()
    sig_b64 = _b64url_encode(sig_bytes[:18])
    full_key = f"{SIGNED_KEY_PREFIX}.{payload_b64}.{sig_b64}"

    return {
        "license_key": full_key,
        "plan": payload["p"],
        "buyer_name": payload["b"],
        "duration_tag": tag,
        "account_locked": bool(payload["ah"]),
        "expires_at": datetime.fromtimestamp(exp_ts, tz=timezone.utc).isoformat() if exp_ts else None,
    }


def verify_signed_key(
    license_key: str,
    signing_secret: str,
    api_key: str = "",
    use_network_time: bool = True,
) -> LicenseCheckResult:
    """
    Verifies an offline TS1.<payload>.<sig> license key:
    - Validates HMAC-SHA256 signature (rejects any tampered key)
    - Validates optional single-account SHA-256 lock against buyer's Binance API key
    - Validates expiration against Binance server UTC time (prevents clock rollback cheating)
    """
    clean_key = (license_key or "").strip()
    if not clean_key:
        return LicenseCheckResult(False, "MISSING", "", reason="LICENSE_KEY is missing.")
    if not signing_secret:
        return LicenseCheckResult(False, "INVALID", clean_key, reason="License verification secret not configured.")

    parts = clean_key.split(".")
    if len(parts) != 3 or parts[0] != SIGNED_KEY_PREFIX:
        return LicenseCheckResult(False, "INVALID", clean_key, reason="Malformed signed license key.")

    prefix, payload_b64, sig_b64 = parts
    expected_sig = _b64url_encode(
        hmac.new(
            signing_secret.strip().encode("utf-8"),
            f"{prefix}.{payload_b64}".encode("ascii"),
            hashlib.sha256,
        ).digest()[:18]
    )
    if not hmac.compare_digest(sig_b64, expected_sig):
        return LicenseCheckResult(False, "INVALID", clean_key, reason="Invalid or tampered license key signature.")

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception:
        return LicenseCheckResult(False, "INVALID", clean_key, reason="Corrupted license payload.")

    plan = str(payload.get("p", "standard"))
    buyer = str(payload.get("b", ""))
    bound_prefix = str(payload.get("ah", ""))
    exp_ts = payload.get("exp")

    # Single-account lock check
    if bound_prefix:
        if not api_key.strip():
            return LicenseCheckResult(
                False, "ACCOUNT_MISMATCH", clean_key, plan=plan, buyer_name=buyer,
                reason="Binance Square API key required for this account-locked license.",
            )
        actual_prefix = _hash_api_key(api_key)[:16]
        if not hmac.compare_digest(actual_prefix, bound_prefix):
            return LicenseCheckResult(
                False, "ACCOUNT_MISMATCH", clean_key, plan=plan, buyer_name=buyer,
                reason="This license key is locked to a different Binance Square account.",
            )

    if exp_ts is not None:
        now = _get_trusted_utc_now(use_network_time=use_network_time)
        exp_dt = datetime.fromtimestamp(float(exp_ts), tz=timezone.utc)
        rem_sec = (exp_dt - now).total_seconds()
        if rem_sec <= 0:
            return LicenseCheckResult(
                False, "EXPIRED", clean_key, plan=plan, buyer_name=buyer,
                expires_at=exp_dt.isoformat(), remaining_seconds=0.0, remaining_human="Expired",
                reason=f"License key expired at {exp_dt.isoformat()}. Contact seller to renew.",
            )
        return LicenseCheckResult(
            True, "ACTIVE", clean_key, plan=plan, buyer_name=buyer,
            expires_at=exp_dt.isoformat(), remaining_seconds=rem_sec, remaining_human=_format_remaining(rem_sec),
        )

    return LicenseCheckResult(
        True, "ACTIVE", clean_key, plan=plan, buyer_name=buyer,
        expires_at=None, remaining_seconds=None, remaining_human="Lifetime",
    )


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _hash_api_key(api_key: str) -> str:
    clean = (api_key or "").strip()
    return hashlib.sha256(clean.encode("utf-8")).hexdigest() if clean else ""


def _duration_tag(duration_hours: Optional[float]) -> str:
    if duration_hours is None or duration_hours <= 0:
        return "LIFE"
    if duration_hours % 24 == 0:
        days = int(duration_hours // 24)
        return f"{days}D"
    return f"{int(round(duration_hours))}H"


def _format_remaining(seconds: Optional[float]) -> str:
    if seconds is None:
        return "Lifetime"
    if seconds <= 0:
        return "Expired"
    total = int(seconds)
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes or not parts:
        parts.append(f"{minutes}m")
    return " ".join(parts)


@dataclass
class LicenseCheckResult:
    valid: bool
    status: str  # ACTIVE, EXPIRED, REVOKED, INVALID, ACCOUNT_MISMATCH, MISSING
    license_key: str
    plan: str = ""
    buyer_name: str = ""
    expires_at: Optional[str] = None
    remaining_seconds: Optional[float] = None
    remaining_human: str = ""
    reason: str = ""


class LicenseManager:
    """
    Manages commercial license keys for the Binance Square Bot at $0 cost:
    - First-activation countdown (1 day, 7 days, 30 days, custom hours/days, or Lifetime)
    - Single-account lock via SHA-256 hash of buyer's Binance Square OpenAPI Key (prevents sharing/reselling)
    - Instant revoke, extend, and account-binding reset
    """

    def __init__(self, db_path: Optional[Path | str] = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_LICENSE_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS licenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    license_key TEXT UNIQUE NOT NULL,
                    plan TEXT NOT NULL DEFAULT 'standard',
                    buyer_name TEXT NOT NULL DEFAULT '',
                    duration_hours REAL,          -- NULL means Lifetime
                    created_at TEXT NOT NULL,
                    activated_at TEXT,            -- Set on first use
                    expires_at TEXT,              -- Set on first use (NULL for Lifetime)
                    bound_api_hash TEXT,          -- SHA-256 of bound Binance Square API key
                    revoked INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    last_checked_at TEXT
                )
                """
            )
            conn.commit()

    def _generate_key_string(self, duration_hours: Optional[float], prefix: str = "TS") -> str:
        tag = _duration_tag(duration_hours)
        part1 = "".join(secrets.choice(KEY_ALPHABET) for _ in range(4))
        part2 = "".join(secrets.choice(KEY_ALPHABET) for _ in range(4))
        return f"{prefix}-{tag}-{part1}-{part2}"

    def create_key(
        self,
        days: Optional[float] = None,
        hours: Optional[float] = None,
        lifetime: bool = False,
        buyer_name: str = "",
        plan: str = "standard",
        notes: str = "",
        prefix: str = "TS",
    ) -> Dict[str, Any]:
        """Creates and stores a new license key. Timer starts on first activation."""
        if lifetime:
            duration_hours: Optional[float] = None
        elif hours is not None:
            if hours <= 0:
                raise ValueError("hours must be positive.")
            duration_hours = float(hours)
        elif days is not None:
            if days <= 0:
                raise ValueError("days must be positive.")
            duration_hours = float(days) * 24.0
        else:
            duration_hours = 30.0 * 24.0  # default 30 days

        now_iso = _now_utc().isoformat()
        for _ in range(10):
            key = self._generate_key_string(duration_hours, prefix=prefix)
            try:
                with self._connection() as conn:
                    conn.execute(
                        """
                        INSERT INTO licenses (license_key, plan, buyer_name, duration_hours, created_at, notes)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (key, plan.strip() or "standard", buyer_name.strip(), duration_hours, now_iso, notes.strip()),
                    )
                    conn.commit()
                return {
                    "license_key": key,
                    "plan": plan.strip() or "standard",
                    "buyer_name": buyer_name.strip(),
                    "duration_hours": duration_hours,
                    "duration_tag": _duration_tag(duration_hours),
                    "created_at": now_iso,
                }
            except sqlite3.IntegrityError:
                continue
        raise RuntimeError("Could not generate a unique license key after multiple attempts.")

    def get_key(self, license_key: str) -> Optional[Dict[str, Any]]:
        clean = (license_key or "").strip().upper()
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM licenses WHERE license_key = ?", (clean,)).fetchone()
            return dict(row) if row else None

    def list_keys(self) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute("SELECT * FROM licenses ORDER BY id DESC").fetchall()
            result = []
            now = _now_utc()
            for r in rows:
                d = dict(r)
                if d["revoked"]:
                    d["computed_status"] = "REVOKED"
                    d["remaining_human"] = "Revoked"
                elif not d["activated_at"]:
                    d["computed_status"] = "UNUSED"
                    d["remaining_human"] = _duration_tag(d["duration_hours"])
                elif not d["expires_at"]:
                    d["computed_status"] = "ACTIVE"
                    d["remaining_human"] = "Lifetime"
                else:
                    exp_dt = datetime.fromisoformat(d["expires_at"])
                    if exp_dt.tzinfo is None:
                        exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                    rem = (exp_dt - now).total_seconds()
                    d["computed_status"] = "ACTIVE" if rem > 0 else "EXPIRED"
                    d["remaining_human"] = _format_remaining(rem)
                result.append(d)
            return result

    def verify_and_activate(
        self,
        license_key: str,
        api_key: str = "",
        activate: bool = True,
    ) -> LicenseCheckResult:
        """
        Verifies a license key:
        - Activates it on first valid use and binds it to SHA-256(api_key)
        - Rejects revoked, expired, unknown, or account-mismatched keys
        """
        clean_key = (license_key or "").strip().upper()
        if not clean_key:
            return LicenseCheckResult(
                valid=False,
                status="MISSING",
                license_key="",
                reason="LICENSE_KEY is missing. Contact seller to obtain a valid key.",
            )

        with self._connection() as conn:
            row = conn.execute("SELECT * FROM licenses WHERE license_key = ?", (clean_key,)).fetchone()
            if not row:
                return LicenseCheckResult(
                    valid=False,
                    status="INVALID",
                    license_key=clean_key,
                    reason="License key not found.",
                )

            now = _now_utc()
            now_iso = now.isoformat()
            api_hash = _hash_api_key(api_key)

            if row["revoked"]:
                return LicenseCheckResult(
                    valid=False,
                    status="REVOKED",
                    license_key=clean_key,
                    plan=row["plan"],
                    buyer_name=row["buyer_name"],
                    reason="License key has been revoked by the administrator.",
                )

            # Single-account lock check
            bound_hash = row["bound_api_hash"]
            if bound_hash and api_hash and bound_hash != api_hash:
                return LicenseCheckResult(
                    valid=False,
                    status="ACCOUNT_MISMATCH",
                    license_key=clean_key,
                    plan=row["plan"],
                    buyer_name=row["buyer_name"],
                    expires_at=row["expires_at"],
                    reason="This license key is already locked to a different Binance Square account.",
                )

            activated_at = row["activated_at"]
            expires_at = row["expires_at"]
            duration_hours = row["duration_hours"]

            # First activation starts the countdown timer
            if activate and not activated_at:
                activated_at = now_iso
                if duration_hours is not None and duration_hours > 0:
                    expires_at = (now + timedelta(hours=float(duration_hours))).isoformat()
                else:
                    expires_at = None
                new_bound = api_hash if api_hash else bound_hash
                conn.execute(
                    """
                    UPDATE licenses
                    SET activated_at = ?, expires_at = ?, bound_api_hash = ?, last_checked_at = ?
                    WHERE license_key = ?
                    """,
                    (activated_at, expires_at, new_bound, now_iso, clean_key),
                )
                conn.commit()
            elif activate:
                new_bound = bound_hash or (api_hash if api_hash else None)
                conn.execute(
                    "UPDATE licenses SET bound_api_hash = ?, last_checked_at = ? WHERE license_key = ?",
                    (new_bound, now_iso, clean_key),
                )
                conn.commit()

            # Check expiration
            if expires_at:
                exp_dt = datetime.fromisoformat(expires_at)
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                rem_sec = (exp_dt - now).total_seconds()
                if rem_sec <= 0:
                    return LicenseCheckResult(
                        valid=False,
                        status="EXPIRED",
                        license_key=clean_key,
                        plan=row["plan"],
                        buyer_name=row["buyer_name"],
                        expires_at=expires_at,
                        remaining_seconds=0.0,
                        remaining_human="Expired",
                        reason=f"License key expired at {expires_at}. Please renew to continue posting.",
                    )
                return LicenseCheckResult(
                    valid=True,
                    status="ACTIVE",
                    license_key=clean_key,
                    plan=row["plan"],
                    buyer_name=row["buyer_name"],
                    expires_at=expires_at,
                    remaining_seconds=rem_sec,
                    remaining_human=_format_remaining(rem_sec),
                )

            return LicenseCheckResult(
                valid=True,
                status="ACTIVE" if activated_at else "UNUSED",
                license_key=clean_key,
                plan=row["plan"],
                buyer_name=row["buyer_name"],
                expires_at=None,
                remaining_seconds=None,
                remaining_human="Lifetime" if duration_hours is None else _duration_tag(duration_hours),
            )

    def revoke_key(self, license_key: str, revoke: bool = True) -> bool:
        clean = (license_key or "").strip().upper()
        with self._connection() as conn:
            cur = conn.execute(
                "UPDATE licenses SET revoked = ? WHERE license_key = ?",
                (1 if revoke else 0, clean),
            )
            conn.commit()
            return cur.rowcount > 0

    def extend_key(self, license_key: str, days: float) -> Optional[str]:
        """Extends an existing license key by N days (from current expiry or now if expired)."""
        if days <= 0:
            raise ValueError("days must be positive.")
        clean = (license_key or "").strip().upper()
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM licenses WHERE license_key = ?", (clean,)).fetchone()
            if not row:
                return None
            if not row["activated_at"]:
                new_hours = float(row["duration_hours"] or 0) + float(days) * 24.0
                conn.execute(
                    "UPDATE licenses SET duration_hours = ? WHERE license_key = ?",
                    (new_hours, clean),
                )
                conn.commit()
                return f"UNUSED (+{days}d added -> {new_hours/24.0:.1f}d total)"
            now = _now_utc()
            base_dt = now
            if row["expires_at"]:
                exp_dt = datetime.fromisoformat(row["expires_at"])
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                if exp_dt > now:
                    base_dt = exp_dt
            new_exp = (base_dt + timedelta(days=float(days))).isoformat()
            conn.execute(
                "UPDATE licenses SET expires_at = ?, revoked = 0 WHERE license_key = ?",
                (new_exp, clean),
            )
            conn.commit()
            return new_exp

    def reset_binding(self, license_key: str) -> bool:
        """Clears the bound Binance Square API hash so a buyer can re-bind after rotating keys."""
        clean = (license_key or "").strip().upper()
        with self._connection() as conn:
            cur = conn.execute("UPDATE licenses SET bound_api_hash = NULL WHERE license_key = ?", (clean,))
            conn.commit()
            return cur.rowcount > 0
