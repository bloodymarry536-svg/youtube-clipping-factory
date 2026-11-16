import pytest

from app.config import settings
from app.credits import (
    IdempotencyConflict,
    InsufficientCredits,
    get_credit_balance,
    list_resource_entries,
    record_resource_entry,
)


def use_temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "credits.sqlite3"))


def test_grant_and_debit_update_balance(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    grant, created = record_resource_entry("customer-1", "grant", 100, "Starter package", "grant-1")
    assert created is True
    debit, created = record_resource_entry("customer-1", "debit", 35, "Clip processing", "debit-1")
    assert created is True
    assert grant["entry_type"] == "grant"
    assert debit["amount"] == 35
    assert get_credit_balance("customer-1") == 65


def test_debit_cannot_overdraw_balance(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    with pytest.raises(InsufficientCredits):
        record_resource_entry("customer-1", "debit", 1, "Processing", "debit-empty")
    assert get_credit_balance("customer-1") == 0


def test_idempotent_retry_does_not_double_grant(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    first, created_first = record_resource_entry("customer-1", "grant", 100, "Package", "payment-123")
    second, created_second = record_resource_entry("customer-1", "grant", 100, "Package", "payment-123")
    assert created_first is True
    assert created_second is False
    assert first["id"] == second["id"]
    assert get_credit_balance("customer-1") == 100


def test_reusing_idempotency_key_for_different_entry_is_rejected(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    record_resource_entry("customer-1", "grant", 100, "Package", "same-key")
    with pytest.raises(IdempotencyConflict):
        record_resource_entry("customer-1", "grant", 200, "Different package", "same-key")


def test_ledger_isolated_by_customer_reference(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    record_resource_entry("customer-1", "grant", 100, "Package", "grant-1")
    assert get_credit_balance("customer-2") == 0
    assert list_resource_entries("customer-1")[0]["customer_ref"] == "customer-1"
