"""Unit tests for the embedded single-account lock (no license key required)."""
import hashlib
import sys
import types
from config.settings import Settings
from src.bot import PostingBot


def test_account_lock_passes_without_lock_module(monkeypatch, tmp_path):
    monkeypatch.delitem(sys.modules, "config._account_lock", raising=False)
    settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        logs_dir=tmp_path / "logs",
        charts_dir=tmp_path / "charts",
        db_path=tmp_path / "data" / "test.db",
        square_openapi_key="owner_api_key_123",
    )
    bot = PostingBot(settings)
    assert bot._check_account_lock() is True


def test_account_lock_allows_only_bound_api_key(monkeypatch, tmp_path):
    authorized_key = "buyer_real_binance_api_key_999"
    fake_mod = types.ModuleType("config._account_lock")
    fake_mod.LOCKED_API_HASH = hashlib.sha256(authorized_key.encode("utf-8")).hexdigest()
    monkeypatch.setitem(sys.modules, "config._account_lock", fake_mod)

    # Matching key -> ALLOWED
    ok_settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        logs_dir=tmp_path / "logs",
        charts_dir=tmp_path / "charts",
        db_path=tmp_path / "data" / "test.db",
        square_openapi_key=authorized_key,
    )
    assert PostingBot(ok_settings)._check_account_lock() is True

    # Different buyer / resold key -> BLOCKED
    bad_settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        logs_dir=tmp_path / "logs",
        charts_dir=tmp_path / "charts",
        db_path=tmp_path / "data" / "test.db",
        square_openapi_key="friend_different_api_key_111",
    )
    assert PostingBot(bad_settings)._check_account_lock() is False

    # Missing key -> BLOCKED
    empty_settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        logs_dir=tmp_path / "logs",
        charts_dir=tmp_path / "charts",
        db_path=tmp_path / "data" / "test.db",
        square_openapi_key="",
    )
    assert PostingBot(empty_settings)._check_account_lock() is False
