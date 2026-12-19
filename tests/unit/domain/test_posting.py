from uuid import uuid4

import pytest

from ledger.domain.entities.posting import Posting
from ledger.domain.enums.entry_direction import EntryDirection
from ledger.domain.exceptions import (
    InvalidAccountOperationError,
    InvalidAmountError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.money import Money


@pytest.fixture
def inr() -> Currency:
    return Currency.from_code("INR")

@pytest.fixture
def posting(inr: Currency) -> Posting:
    return Posting(
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(10000, inr),
    )


# ---------------------------------------------------------
# Posting construction
# ---------------------------------------------------------
def test_posting_creation(inr: Currency) -> None:
    account_id = uuid4()

    posting = Posting(
        account_id=account_id,
        direction=EntryDirection.DEBIT,
        amount=Money(10000, inr),
    )

    assert posting.account_id == account_id
    assert posting.direction == EntryDirection.DEBIT
    assert posting.amount == Money(10000, inr)
    assert isinstance(posting.id, type(uuid4()))

def test_posting_generates_unique_ids(
    inr: Currency,
) -> None:
    first = Posting(
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(10000, inr),
    )

    second = Posting(
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(10000, inr),
    )

    assert first.id != second.id


# ---------------------------------------------------------
# Posting field validation
# ---------------------------------------------------------
def test_posting_rejects_invalid_id(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Posting(
            account_id=uuid4(),
            direction=EntryDirection.DEBIT,
            amount=Money(10000, inr),
            id="invalid-id",     # type: ignore[arg-type]
        )

def test_posting_rejects_invalid_account_id(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Posting(
            account_id="invalid-id",    # type: ignore[arg-type]
            direction=EntryDirection.DEBIT,
            amount=Money(10000, inr),
        )

def test_posting_rejects_invalid_direction(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidAccountOperationError):
        Posting(
            account_id=uuid4(),
            direction="INVALID",    # type: ignore[arg-type]
            amount=Money(1000, inr),
        )

def test_posting_rejects_invalid_amount_type() -> None:
    inr = Currency.from_code("INR")

    with pytest.raises(InvalidAccountOperationError):
        Posting(
            account_id=uuid4(),
            direction=EntryDirection.DEBIT,
            amount=1000,    # type: ignore[arg-type]
        )

@pytest.mark.parametrize("amount", [0, -100])
def test_posting_rejects_non_positive_amount(
    inr: Currency,
    amount: int,
) -> None:
    with pytest.raises(InvalidAmountError):
        Posting(
            account_id=uuid4(),
            direction=EntryDirection.DEBIT,
            amount=Money(amount, inr),
        )

# ---------------------------------------------------------
# Immutability
# ---------------------------------------------------------
def test_posting_fields_cannot_be_modified(
    posting: Posting,
    inr: Currency,
) -> None:
    with pytest.raises(AttributeError):
        posting.account_id = uuid4()    # type: ignore[misc]

    with pytest.raises(AttributeError):
        posting.direction = EntryDirection.CREDIT   # type: ignore[misc]

    with pytest.raises(AttributeError):
        posting.amount = Money(5000, inr)      # type: ignore[misc] 

    with pytest.raises(AttributeError):
        posting.id = uuid4()    # type: ignore[misc]


# ---------------------------------------------------------
# Identity equality and hashing
# ---------------------------------------------------------
def test_posting_with_same_id_are_equal(
    inr: Currency,
) -> None:
    posting_id = uuid4()

    first = Posting(
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(1000, inr),
        id=posting_id,
    )

    second = Posting(
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(5000, inr),
        id=posting_id,
    )

    assert first == second
    assert hash(first) == hash(second)

def test_postings_with_different_ids_are_not_equal(
    inr: Currency,
) -> None:
    account_id = uuid4()

    first = Posting(
        account_id=account_id,
        direction=EntryDirection.DEBIT,
        amount=Money(1000, inr),
    )

    second = Posting(
        account_id=account_id,
        direction=EntryDirection.DEBIT,
        amount=Money(1000, inr)
    )

    assert first != second

def test_posting_hash_remains_stable(
    posting: Posting,
) -> None:
    original_hash = hash(posting)

    assert hash(posting) == original_hash

def test_posting_remains_retrievable_from_set(
    posting: Posting,
) -> None:
    postings = {posting}

    assert posting in postings