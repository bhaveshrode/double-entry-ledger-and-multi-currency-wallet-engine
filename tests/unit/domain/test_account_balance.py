from uuid import uuid4

import pytest

from ledger.domain.entities.account_balance import AccountBalance
from ledger.domain.enums.entry_direction import EntryDirection
from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAccountOperationError,
    InvalidAmountError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.money import MAX_AMOUNT, Money


@pytest.fixture
def inr() -> Currency:
    return Currency.from_code("INR")


@pytest.fixture
def usd() -> Currency:
    return Currency.from_code("USD")


@pytest.fixture
def balance(inr: Currency) -> AccountBalance:
    return AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money.zero(inr),
    )


def assert_balance_unchanged(
    balance: AccountBalance,
    posted_balance: Money,
    pending_outgoing: Money,
    version: int,
) -> None:
    assert balance.posted_balance == posted_balance
    assert balance.pending_outgoing == pending_outgoing
    assert balance.version == version


# ---------------------------------------------------------
# AccountBalance construction
# ---------------------------------------------------------


def test_account_balance_creation(inr: Currency) -> None:
    account_id = uuid4()

    balance = AccountBalance(
        account_id=account_id,
        currency=inr,
        posted_balance=Money(-50000, inr),
        pending_outgoing=Money(10000, inr),
    )

    assert balance.account_id == account_id
    assert balance.currency == inr
    assert balance.posted_balance == Money(-50000, inr)
    assert balance.pending_outgoing == Money(10000, inr)
    assert balance.version == 0


def test_account_balance_allows_zero_values(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money.zero(inr),
    )

    assert balance.posted_balance.is_zero
    assert balance.pending_outgoing.is_zero


def test_account_balance_allows_negative_posted_balance(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money.zero(inr),
    )

    assert balance.posted_balance == Money(-10000, inr)


def test_account_balance_rejects_invalid_account_id(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        AccountBalance(
            account_id="invalid-id",  # type: ignore[arg-type]
            currency=inr,
            posted_balance=Money.zero(inr),
            pending_outgoing=Money.zero(inr),
        )


def test_account_balance_rejects_invalid_currency() -> None:
    with pytest.raises(InvalidAccountOperationError):
        AccountBalance(
            account_id=uuid4(),
            currency="INR",  # type: ignore[arg-type]
            posted_balance=Money.zero(Currency.from_code("INR")),
            pending_outgoing=Money.zero(Currency.from_code("INR")),
        )


def test_account_balance_rejects_invalid_posted_balance(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        AccountBalance(
            account_id=uuid4(),
            currency=inr,
            posted_balance=1000,  # type: ignore[arg-type]
            pending_outgoing=Money.zero(inr),
        )


def test_account_balance_rejects_invalid_pending_outgoing(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        AccountBalance(
            account_id=uuid4(),
            currency=inr,
            posted_balance=Money.zero(inr),
            pending_outgoing=1000,  # type: ignore[arg-type]
        )


def test_posted_balance_currency_must_match(
    inr: Currency,
    usd: Currency,
) -> None:
    with pytest.raises(CurrencyMismatchError):
        AccountBalance(
            account_id=uuid4(),
            currency=inr,
            posted_balance=Money(1000, usd),
            pending_outgoing=Money.zero(inr),
        )


def test_pending_outgoing_currency_must_match(
    inr: Currency,
    usd: Currency,
) -> None:
    with pytest.raises(CurrencyMismatchError):
        AccountBalance(
            account_id=uuid4(),
            currency=inr,
            posted_balance=Money.zero(inr),
            pending_outgoing=Money(1000, usd),
        )


def test_negative_pending_outgoing_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        AccountBalance(
            account_id=uuid4(),
            currency=inr,
            posted_balance=Money.zero(inr),
            pending_outgoing=Money(-100, inr),
        )


@pytest.mark.parametrize("version", [-1, True, 1.5, "1"])
def test_invalid_version_is_rejected(
    inr: Currency,
    version: object,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        AccountBalance(
            account_id=uuid4(),
            currency=inr,
            posted_balance=Money.zero(inr),
            pending_outgoing=Money.zero(inr),
            version=version,  # type: ignore[arg-type]
        )


def test_initial_version_defaults_to_zero(
    balance: AccountBalance,
) -> None:
    assert balance.version == 0


# ---------------------------------------------------------
# Immutability and identity
# ---------------------------------------------------------


def test_account_balance_fields_cannot_be_assigned_directly(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    with pytest.raises(AttributeError):
        balance.posted_balance = Money(100, inr)  # type: ignore[misc]

    with pytest.raises(AttributeError):
        balance.pending_outgoing = Money(100, inr)  # type: ignore[misc]

    with pytest.raises(AttributeError):
        balance.version = 10  # type: ignore[misc]


def test_balances_with_same_account_ids_are_equal(
    inr: Currency,
) -> None:
    account_id = uuid4()

    first = AccountBalance(
        account_id=account_id,
        currency=inr,
        posted_balance=Money(1000, inr),
        pending_outgoing=Money.zero(inr),
    )

    second = AccountBalance(
        account_id=account_id,
        currency=inr,
        posted_balance=Money(5000, inr),
        pending_outgoing=Money(1000, inr),
        version=5,
    )

    assert first == second
    assert hash(first) == hash(second)


def test_balances_with_different_account_ids_are_not_equal(
    inr: Currency,
) -> None:
    first = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money.zero(inr),
    )

    second = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money.zero(inr),
    )

    assert first != second


# ---------------------------------------------------------
# Posting operations
# ---------------------------------------------------------


def test_debit_increases_posted_balance(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    balance.apply_posting(
        EntryDirection.DEBIT,
        Money(5000, inr),
    )

    assert balance.posted_balance == Money(5000, inr)
    assert balance.version == 1


def test_credit_decreases_posted_balance(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    balance.apply_posting(
        EntryDirection.CREDIT,
        Money(5000, inr),
    )

    assert balance.posted_balance == Money(-5000, inr)
    assert balance.version == 1


def test_posting_works_with_existing_signed_balance(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money.zero(inr),
    )

    balance.apply_posting(
        EntryDirection.DEBIT,
        Money(3000, inr),
    )

    assert balance.posted_balance == Money(-7000, inr)


@pytest.mark.parametrize("amount", [0, -100])
def test_posting_rejects_non_positive_amount(
    balance: AccountBalance,
    inr: Currency,
    amount: int,
) -> None:
    with pytest.raises(InvalidAmountError):
        balance.apply_posting(
            EntryDirection.DEBIT,
            Money(amount, inr),
        )

    assert balance.version == 0
    assert balance.posted_balance == Money.zero(inr)


def test_posting_rejects_currency_mismatch(
    balance: AccountBalance,
    usd: Currency,
) -> None:
    with pytest.raises(CurrencyMismatchError):
        balance.apply_posting(
            EntryDirection.DEBIT,
            Money(1000, usd),
        )

    assert balance.version == 0


def test_posting_rejects_invalid_direction(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        balance.apply_posting(
            "INVALID",  # type: ignore[arg-type]
            Money(1000, inr),
        )

    assert balance.version == 0


def test_posting_increments_version_once(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    balance.apply_posting(
        EntryDirection.DEBIT,
        Money(1000, inr),
    )

    assert balance.version == 1


def test_posting_overflow_leaves_state_unchanged(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(MAX_AMOUNT, inr),
        pending_outgoing=Money.zero(inr),
    )

    with pytest.raises(InvalidAmountError):
        balance.apply_posting(
            EntryDirection.DEBIT,
            Money(1, inr),
        )

    assert balance.posted_balance == Money(MAX_AMOUNT, inr)
    assert balance.pending_outgoing == Money.zero(inr)
    assert balance.version == 0


# ---------------------------------------------------------
# Pending outgoing operations
# ---------------------------------------------------------


def test_increase_pending_outgoing(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    balance.increase_pending_outgoing(Money(3000, inr))

    assert balance.pending_outgoing == Money(3000, inr)
    assert balance.version == 1


def test_increase_pending_outgoing_multiple_times(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    balance.increase_pending_outgoing(Money(3000, inr))
    balance.increase_pending_outgoing(Money(2000, inr))

    assert balance.pending_outgoing == Money(5000, inr)
    assert balance.version == 2


def test_decrease_pending_outgoing(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money(5000, inr),
    )

    balance.decrease_pending_outgoing(Money(2000, inr))

    assert balance.pending_outgoing == Money(3000, inr)
    assert balance.version == 1


def test_decrease_pending_outgoing_to_zero(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money(5000, inr),
    )

    balance.decrease_pending_outgoing(Money(5000, inr))

    assert balance.pending_outgoing.is_zero
    assert balance.version == 1


@pytest.mark.parametrize("amount", [0, -100])
def test_increase_pending_rejects_non_positive_amount(
    balance: AccountBalance,
    inr: Currency,
    amount: int,
) -> None:
    with pytest.raises(InvalidAmountError):
        balance.increase_pending_outgoing(Money(amount, inr))

    assert balance.pending_outgoing.is_zero
    assert balance.version == 0


@pytest.mark.parametrize("amount", [0, -100])
def test_decrease_pending_rejects_non_positive_amount(
    inr: Currency,
    amount: int,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money(5000, inr),
    )

    with pytest.raises(InvalidAmountError):
        balance.decrease_pending_outgoing(Money(amount, inr))

    assert balance.pending_outgoing == Money(5000, inr)
    assert balance.version == 0


def test_increase_pending_rejects_currency_mismatch(
    balance: AccountBalance,
    usd: Currency,
) -> None:
    with pytest.raises(CurrencyMismatchError):
        balance.increase_pending_outgoing(Money(1000, usd))

    assert balance.pending_outgoing.is_zero
    assert balance.version == 0


def test_decrease_pending_rejects_currency_mismatch(
    inr: Currency,
    usd: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money(5000, inr),
    )

    with pytest.raises(CurrencyMismatchError):
        balance.decrease_pending_outgoing(Money(1000, usd))

    assert balance.pending_outgoing == Money(5000, inr)
    assert balance.version == 0


def test_pending_reduction_cannot_exceed_existing_amount(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money(3000, inr),
    )

    with pytest.raises(InvalidAccountOperationError):
        balance.decrease_pending_outgoing(Money(4000, inr))

    assert balance.pending_outgoing == Money(3000, inr)
    assert balance.version == 0


def test_pending_increase_overflow_leaves_state_unchanged(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money.zero(inr),
        pending_outgoing=Money(MAX_AMOUNT, inr),
    )

    with pytest.raises(InvalidAmountError):
        balance.increase_pending_outgoing(Money(1, inr))

    assert balance.pending_outgoing == Money(MAX_AMOUNT, inr)
    assert balance.version == 0


# ---------------------------------------------------------
# Outgoing capture
# ---------------------------------------------------------


def test_partial_outgoing_capture(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money(3000, inr),
    )

    balance.apply_outgoing_capture(
        Money(1000, inr),
        EntryDirection.DEBIT,
    )

    assert balance.posted_balance == Money(-9000, inr)
    assert balance.pending_outgoing == Money(2000, inr)
    assert balance.version == 1


def test_full_outgoing_capture(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money(3000, inr),
    )

    balance.apply_outgoing_capture(
        Money(3000, inr),
        EntryDirection.DEBIT,
    )

    assert balance.posted_balance == Money(-7000, inr)
    assert balance.pending_outgoing.is_zero
    assert balance.version == 1


def test_capture_with_credit_direction(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(10000, inr),
        pending_outgoing=Money(3000, inr),
    )

    balance.apply_outgoing_capture(
        Money(1000, inr),
        EntryDirection.CREDIT,
    )

    assert balance.posted_balance == Money(9000, inr)
    assert balance.pending_outgoing == Money(2000, inr)
    assert balance.version == 1


def test_capture_cannot_exceed_pending_outgoing(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money(3000, inr),
    )

    with pytest.raises(InvalidAccountOperationError):
        balance.apply_outgoing_capture(
            Money(4000, inr),
            EntryDirection.DEBIT,
        )

    assert balance.posted_balance == Money(-10000, inr)
    assert balance.pending_outgoing == Money(3000, inr)
    assert balance.version == 0


def test_capture_rejects_non_positive_amount(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money(3000, inr),
    )

    with pytest.raises(InvalidAmountError):
        balance.apply_outgoing_capture(
            Money(0, inr),
            EntryDirection.DEBIT,
        )

    assert balance.posted_balance == Money(-10000, inr)
    assert balance.pending_outgoing == Money(3000, inr)
    assert balance.version == 0


def test_capture_rejects_currency_mismatch(
    inr: Currency,
    usd: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money(3000, inr),
    )

    with pytest.raises(CurrencyMismatchError):
        balance.apply_outgoing_capture(
            Money(1000, usd),
            EntryDirection.DEBIT,
        )

    assert balance.posted_balance == Money(-10000, inr)
    assert balance.pending_outgoing == Money(3000, inr)
    assert balance.version == 0


def test_capture_rejects_invalid_direction(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(-10000, inr),
        pending_outgoing=Money(3000, inr),
    )

    with pytest.raises(InvalidAccountOperationError):
        balance.apply_outgoing_capture(
            Money(1000, inr),
            "INVALID",  # type: ignore[arg-type]
        )

    assert balance.posted_balance == Money(-10000, inr)
    assert balance.pending_outgoing == Money(3000, inr)
    assert balance.version == 0


def test_capture_posted_balance_overflow_leaves_all_state_unchanged(
    inr: Currency,
) -> None:
    balance = AccountBalance(
        account_id=uuid4(),
        currency=inr,
        posted_balance=Money(MAX_AMOUNT, inr),
        pending_outgoing=Money(1000, inr),
    )

    with pytest.raises(InvalidAmountError):
        balance.apply_outgoing_capture(
            Money(1000, inr),
            EntryDirection.DEBIT,
        )

    assert_balance_unchanged(
        balance,
        Money(MAX_AMOUNT, inr),
        Money(1000, inr),
        0,
    )


# ---------------------------------------------------------
# Version behaviour
# ---------------------------------------------------------


def test_each_successful_mutation_increments_version_once(
    balance: AccountBalance,
    inr: Currency,
) -> None:
    balance.apply_posting(
        EntryDirection.DEBIT,
        Money(1000, inr),
    )
    assert balance.version == 1

    balance.increase_pending_outgoing(Money(500, inr))
    assert balance.version == 2

    balance.decrease_pending_outgoing(Money(200, inr))
    assert balance.version == 3

    balance.apply_outgoing_capture(
        Money(100, inr),
        EntryDirection.DEBIT,
    )
    assert balance.version == 4
