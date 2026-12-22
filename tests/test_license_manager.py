"""Unit tests for the $0 SQLite LicenseManager and optional bot enforcement."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from src.license_manager import LicenseManager


def test_create_activate_account_lock_and_reset(tmp_path: Path):
    db_file = tmp_path / "licenses.db"
    lm = LicenseManager(db_path=db_file)

    created = lm.create_key(days=7, buyer_name="Ali", plan="weekly")
    key = created["license_key"]
    assert key.startswith("TS-7D-")

    # Unused before first activation
    pre = lm.verify_and_activate(key, api_key="api_key_one", activate=False)
    assert pre.valid is True
    assert pre.status == "UNUSED"

    # First activation binds to api_key_one and starts timer
    act = lm.verify_and_activate(key, api_key="api_key_one", activate=True)
    assert act.valid is True
    assert act.status == "ACTIVE"
    assert act.expires_at is not None

    # Same key on a DIFFERENT Binance Square API key is blocked (anti-resell)
    mismatch = lm.verify_and_activate(key, api_key="api_key_two", activate=True)
    assert mismatch.valid is False
    assert mismatch.status == "ACCOUNT_MISMATCH"

    # Admin reset allows binding a new API key
    assert lm.reset_binding(key) is True
    rebound = lm.verify_and_activate(key, api_key="api_key_two", activate=True)
    assert rebound.valid is True
    assert rebound.status == "ACTIVE"


def test_expiry_extend_and_revoke(tmp_path: Path):
    db_file = tmp_path / "licenses.db"
    lm = LicenseManager(db_path=db_file)

    created = lm.create_key(days=1, buyer_name="Sara", plan="trial")
    key = created["license_key"]
    assert key.startswith("TS-1D-")

    lm.verify_and_activate(key, api_key="sara_api", activate=True)

    # Simulate key expired 1 hour ago
    past_iso = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with lm._connection() as conn:
        conn.execute("UPDATE licenses SET expires_at = ? WHERE license_key = ?", (past_iso, key))
        conn.commit()

    exp = lm.verify_and_activate(key, api_key="sara_api", activate=True)
    assert exp.valid is False
    assert exp.status == "EXPIRED"

    # Extend by 30 days restores key
    new_exp = lm.extend_key(key, days=30)
    assert new_exp is not None
    restored = lm.verify_and_activate(key, api_key="sara_api", activate=True)
    assert restored.valid is True
    assert restored.status == "ACTIVE"

    # Revoke blocks immediately
    assert lm.revoke_key(key, True) is True
    revoked = lm.verify_and_activate(key, api_key="sara_api", activate=True)
    assert revoked.valid is False
    assert revoked.status == "REVOKED"

    # Unrevoke restores
    assert lm.revoke_key(key, False) is True
    ok = lm.verify_and_activate(key, api_key="sara_api", activate=True)
    assert ok.valid is True


def test_signed_offline_license_key_security():
    from src.license_manager import create_signed_key, verify_signed_key

    secret = "my_super_private_admin_secret_2026"
    created = create_signed_key(
        signing_secret=secret,
        days=7,
        buyer_name="Usman",
        plan="weekly",
        bind_api_key="usman_binance_api_123",
    )
    key = created["license_key"]
    assert key.startswith("TS1.")

    # Valid with matching secret & API key
    res = verify_signed_key(key, signing_secret=secret, api_key="usman_binance_api_123", use_network_time=False)
    assert res.valid is True
    assert res.status == "ACTIVE"
    assert res.plan == "weekly"

    # Blocked on different Binance account
    wrong_acc = verify_signed_key(key, signing_secret=secret, api_key="friend_api_999", use_network_time=False)
    assert wrong_acc.valid is False
    assert wrong_acc.status == "ACCOUNT_MISMATCH"

    # Blocked if tampered by even 1 character
    tampered = key[:-1] + ("A" if key[-1] != "A" else "B")
    bad_sig = verify_signed_key(tampered, signing_secret=secret, api_key="usman_binance_api_123", use_network_time=False)
    assert bad_sig.valid is False
    assert bad_sig.status == "INVALID"

    # Blocked with wrong signing secret
    bad_sec = verify_signed_key(key, signing_secret="wrong_secret_1234", api_key="usman_binance_api_123", use_network_time=False)
    assert bad_sec.valid is False
    assert bad_sec.status == "INVALID"

    # Lifetime key works cleanly
    life = create_signed_key(signing_secret=secret, lifetime=True, buyer_name="VIP", plan="lifetime")
    life_res = verify_signed_key(life["license_key"], signing_secret=secret, use_network_time=False)
    assert life_res.valid is True
    assert life_res.remaining_human == "Lifetime"
