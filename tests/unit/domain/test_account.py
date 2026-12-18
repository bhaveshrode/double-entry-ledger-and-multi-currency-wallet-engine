
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from ledger.domain.entities.account import Account
from ledger.domain.enums.account_status import AccountStatus
from ledger.domain.enums.account_type import AccountType
from ledger.domain.exceptions import (
    AccountFrozenError,
    InvalidAccountOperationError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.money import Money


@pytest.fixture
def inr() -> Currency:
    return Currency.from_code("INR")


@pytest.fixture
def usd() -> Currency:
    return Currency.from_code("USD")


@pytest.fixture
def account(inr: Currency) -> Account:
    return Account(
        account_type=AccountType.LIABILITY,
        currency=inr,
    )


# ---------------------------------------------------------
# Account creation
# ---------------------------------------------------------

def test_account_creation(
    account: Account,
    inr: Currency,
) -> None:
    assert account.account_type == AccountType.LIABILITY
    assert account.currency == inr
    assert account.status == AccountStatus.ACTIVE
    assert isinstance(account.id, type(uuid4()))
    assert account.owner_id is None
    assert account.created_at.tzinfo == timezone.utc


def test_account_creation_with_owner(inr: Currency) -> None:
    owner_id = uuid4()

    account = Account(
        account_type=AccountType.ASSET,
        currency=inr,
        owner_id=owner_id,
    )

    assert account.owner_id == owner_id


def test_account_creation_generates_unique_ids(
    inr: Currency,
) -> None:
    first = Account(
        account_type=AccountType.ASSET,
        currency=inr,
    )

    second = Account(
        account_type=AccountType.ASSET,
        currency=inr,
    )

    assert first.id != second.id


# ---------------------------------------------------------
# Overdraft validation
# ---------------------------------------------------------

def test_default_overdraft_limit_is_none(
    account: Account
) -> None:
    assert account.overdraft_limit is None


def test_account_creation_with_overdraft_limit(
    inr: Currency,
) -> None:
    account = Account(
        account_type=AccountType.LIABILITY,
        currency=inr,
        overdraft_limit=Money(500000, inr),
    )

    assert account.overdraft_limit == Money(500000, inr)


def test_zero_overdraft_limit_is_valid(
    inr: Currency,
) -> None:
    account = Account(
        account_type=AccountType.LIABILITY,
        currency=inr,
        overdraft_limit=Money.zero(inr),
    )

    assert account.overdraft_limit.is_zero


def test_negative_overdraft_limit_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.LIABILITY,
            currency=inr,
            overdraft_limit=Money(-100, inr),
        )


def test_overdraft_currency_must_match_account_currency(
    inr: Currency,
    usd: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.LIABILITY,
            currency=inr,
            overdraft_limit=Money(1000, usd),
        )


def test_invalid_overdraft_type_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.LIABILITY,
            currency=inr,
            overdraft_limit=1000,  # type: ignore[arg-type]
        )


# ---------------------------------------------------------
# Account identity and immutability
# ---------------------------------------------------------

def test_account_id_is_immutable(account: Account) -> None:
    with pytest.raises(AttributeError):
        account.id = uuid4()


def test_account_type_is_immutable(account: Account) -> None:
    with pytest.raises(AttributeError):
        account.account_type = AccountType.ASSET


def test_account_currency_is_immutable(
    account: Account,
    usd: Currency,
) -> None:
    with pytest.raises(AttributeError):
        account.currency = usd


# ---------------------------------------------------------
# Account construction validation
# ---------------------------------------------------------

def test_invalid_account_id_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.ASSET,
            currency=inr,
            id="invalid-id",  # type: ignore[arg-type]
        )


def test_invalid_owner_id_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.ASSET,
            currency=inr,
            owner_id="invalid-owner",  # type: ignore[arg-type]
        )


def test_invalid_account_type_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type="INVALID",  # type: ignore[arg-type]
            currency=inr,
        )


def test_invalid_currency_is_rejected() -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.ASSET,
            currency="INR",  # type: ignore[arg-type]
        )


def test_invalid_account_status_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.ASSET,
            currency=inr,
            status="INVALID",  # type: ignore[arg-type]
        )


# ---------------------------------------------------------
# Account lifecycle
# ---------------------------------------------------------

def test_account_freeze(account: Account) -> None:
    account.freeze()

    assert account.status == AccountStatus.FROZEN


def test_account_activation(account: Account) -> None:
    account.freeze()
    account.activate()

    assert account.status == AccountStatus.ACTIVE


def test_account_closure(account: Account) -> None:
    account.close()

    assert account.status == AccountStatus.CLOSED


def test_frozen_account_can_be_closed(account: Account) -> None:
    account.freeze()
    account.close()

    assert account.status == AccountStatus.CLOSED


def test_active_account_cannot_be_frozen_twice(
    account: Account,
) -> None:
    account.freeze()

    with pytest.raises(InvalidAccountOperationError):
        account.freeze()


def test_active_account_cannot_be_activated(
    account: Account,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        account.activate()


def test_frozen_account_cannot_be_activated_twice(
    account: Account,
) -> None:
    account.freeze()
    account.activate()

    with pytest.raises(InvalidAccountOperationError):
        account.activate()


def test_closed_account_cannot_be_activated(
    account: Account,
) -> None:
    account.close()

    with pytest.raises(InvalidAccountOperationError):
        account.activate()


def test_closed_account_cannot_be_frozen(
    account: Account,
) -> None:
    account.close()

    with pytest.raises(InvalidAccountOperationError):
        account.freeze()


def test_closed_account_cannot_be_closed_again(
    account: Account,
) -> None:
    account.close()

    with pytest.raises(InvalidAccountOperationError):
        account.close()


# ---------------------------------------------------------
# Posting restrictions
# ---------------------------------------------------------

def test_frozen_account_rejects_postings(
    account: Account,
) -> None:
    account.freeze()

    with pytest.raises(AccountFrozenError):
        account.ensure_posting_allowed()


def test_closed_account_rejects_postings(
    account: Account,
) -> None:
    account.close()

    with pytest.raises(InvalidAccountOperationError):
        account.ensure_posting_allowed()


def test_active_account_allows_postings(
    account: Account,
) -> None:
    account.ensure_posting_allowed()


def test_reactivated_account_allows_postings(
    account: Account,
) -> None:
    account.freeze()
    account.activate()

    account.ensure_posting_allowed()


# ---------------------------------------------------------
# Timestamp validation
# ---------------------------------------------------------

def test_creation_timestamp_must_be_timezone_aware(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.ASSET,
            currency=inr,
            created_at=datetime(2026, 12, 17),
        )


def test_creation_timestamp_is_normalized_to_utc(
    inr: Currency,
) -> None:
    ist = timezone(timedelta(hours=5, minutes=30))

    local_timestamp = datetime(
        2026,
        12,
        17,
        12,
        0,
        tzinfo=ist,
    )

    account = Account(
        account_type=AccountType.ASSET,
        currency=inr,
        created_at=local_timestamp,
    )

    assert account.created_at.tzinfo == timezone.utc
    assert account.created_at.hour == 6
    assert account.created_at.minute == 30


def test_default_creation_timestamp_is_utc(
    account: Account,
) -> None:
    assert account.created_at.tzinfo == timezone.utc


def test_account_timestamp_must_be_datetime(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Account(
            account_type=AccountType.ASSET,
            currency=inr,
            created_at="2026-12-17",  # type: ignore[arg-type]
        )

# ---------------------------------------------------------
# Account identity and hashing
# ---------------------------------------------------------

def test_accounts_with_same_ids_are_equal(
    inr: Currency,
) -> None:
    account_id = uuid4()

    first = Account(
        account_type = AccountType.ASSET,
        currency = inr,
        id = account_id,
    )

    second = Account(
        account_type = AccountType.ASSET,
        currency = inr,
        id = account_id,
    )

    assert first == second

def test_accounts_with_different_ids_are_not_equal(
    inr: Currency,
) -> None:
    first = Account(
        account_type = AccountType.ASSET,
        currency = inr,
    )

    second = Account(
        account_type = AccountType.ASSET,
        currency = inr,
    )

    assert first != second

def test_account_hash_remains_stable_after_status_change(
    account: Account,
) -> None:
    original_hash = hash(account)

    account.freeze()

    assert hash(account) == original_hash

    account.activate()

    assert hash(account) == original_hash

def test_account_remains_retrievable_from_set_after_status_change(
    account: Account,
) -> None:
    accounts = {account}

    account.freeze()

    assert account in accounts

    account.activate()

    assert account in accounts