from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from ledger.domain.entities.journal_transaction import JournalTransaction
from ledger.domain.entities.posting import Posting
from ledger.domain.enums.entry_direction import EntryDirection
from ledger.domain.enums.journal_transaction_status import (
    JournalTransactionStatus,
)
from ledger.domain.enums.transaction_type import TransactionType
from ledger.domain.exceptions import (
    InvalidAccountOperationError,
    UnbalancedTransactionError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.money import Money


@pytest.fixture
def inr():
    return Currency.from_code("INR")

@pytest.fixture
def usd():
    return Currency.from_code("USD")

@pytest.fixture
def posting(inr):
    return Posting(
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(10000, inr),
    )

@pytest.fixture
def transaction():
    return JournalTransaction(
        transaction_type=TransactionType.TRANSFER
    )


# ---------------------------------------------------------
# Construction
# ---------------------------------------------------------
def test_journal_transaction_creation(transaction):
    assert transaction.transaction_type == TransactionType.TRANSFER
    assert isinstance(transaction.id, type(uuid4()))
    assert transaction.status == JournalTransactionStatus.DRAFT
    assert transaction.postings == ()
    assert transaction.posted_at is None
    assert transaction.voided_at is None

def test_journal_transaction_generates_unique_ids():
    transaction1 = JournalTransaction(
        transaction_type=TransactionType.TRANSFER
    )
    transaction2 = JournalTransaction(
        transaction_type=TransactionType.TRANSFER
    )

    assert transaction1.id != transaction2.id

def test_journal_transaction_accepts_custom_id():
    transaction_id = uuid4()

    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        id=transaction_id,
    )

    assert transaction.id == transaction_id

def test_journal_transaction_rejects_invalid_id():
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            id="invalid-id",
        )

def test_journal_transaction_rejects_invalid_transaction_type():
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type="TRANSFER",
        )

def test_journal_transaction_accepts_posting_tuple(posting):
    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        postings=(posting,),
    )

    assert transaction.postings == (posting,)
    assert isinstance(transaction.postings, tuple)

def test_journal_transaction_converts_list_to_tuple(posting):
    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        postings=[posting],
    )

    assert transaction.postings == (posting,)
    assert isinstance(transaction.postings, tuple)

def test_journal_transaction_rejects_invalid_postings_collection():
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            postings="invalid",
        )

def test_journal_transaction_rejects_non_posting_elements():
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            postings=("invalid-posting",),
        )

def test_journal_transaction_rejects_duplicate_posting_ids(inr):
    posting_id = uuid4()

    posting1 = Posting(
        id=posting_id,
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(10000, inr),
    )

    posting2 = Posting(
        id=posting_id,
        account_id=uuid4(),
        direction=EntryDirection.CREDIT,
        amount=Money(10000, inr),
    )

    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            postings=(posting1, posting2),
        )


# ---------------------------------------------------------
# Timestamp validation
# ---------------------------------------------------------
def test_journal_transaction_rejects_invalid_created_at():
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            created_at="2026-12-19",
        )

def test_journal_transaction_rejects_naive_created_at():
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            created_at=datetime(2026, 12, 19, 10, 0),
        )

def test_journal_transaction_normalizes_created_at_to_utc():
    original = datetime(
        2026, 12, 19, 15, 30,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        created_at=original,
    )

    assert transaction.created_at == datetime(
        2026, 12, 19, 10, 0,
        tzinfo=timezone.utc,
    )

    assert transaction.created_at.tzinfo == timezone.utc


# ---------------------------------------------------------
# Description and reference validation
# ---------------------------------------------------------
@pytest.mark.parametrize("field_name", ["description", "reference"])
def test_journal_transaction_rejects_invalid_text_type(field_name):
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            **{field_name: 123},
        )

@pytest.mark.parametrize("field_name", ["description", "reference"])
@pytest.mark.parametrize("value", ["", "   ", "\t\n"])
def test_journal_transaction_rejects_blank_text(field_name, value):
    with pytest.raises(InvalidAccountOperationError):
        JournalTransaction(
            transaction_type=TransactionType.TRANSFER,
            **{field_name: value},
        )

def test_journal_transaction_normalizes_description_and_reference():
    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        description="  Wallet transfer  ",
        reference="  REF-001  ",
    )

    assert transaction.description == "Wallet transfer"
    assert transaction.reference == "REF-001"

def test_journal_transaction_allows_optional_text_to_be_none():
    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
    )

    assert transaction.description is None
    assert transaction.reference is None


# ---------------------------------------------------------
# Draft posting management
# ---------------------------------------------------------
def test_add_posting(posting, transaction):
    transaction.add_posting(posting)

    assert transaction.postings == (posting,)

def test_add_posting_rejects_non_posting(transaction):
    with pytest.raises(InvalidAccountOperationError):
        transaction.add_posting("invalid")

def test_add_posting_rejects_duplicate_posting_id(posting, transaction):
    transaction.add_posting(posting)

    duplicate = Posting(
        id=posting.id,
        account_id=uuid4(),
        direction=EntryDirection.CREDIT,
        amount=posting.amount,
    )

    with pytest.raises(InvalidAccountOperationError):
        transaction.add_posting(duplicate)

    assert transaction.postings == (posting,)

def test_remove_posting(posting, transaction):
    transaction.add_posting(posting)

    transaction.remove_posting(posting.id)

    assert transaction.postings == ()

def test_remove_posting_rejects_invalid_id(transaction):
    with pytest.raises(InvalidAccountOperationError):
        transaction.remove_posting("invalid-id")

def test_remove_posting_rejects_unknown_id(transaction):
    with pytest.raises(InvalidAccountOperationError):
        transaction.remove_posting(uuid4())

def test_posting_management_preserves_other_postings(inr, transaction):
    posting1 = Posting(
        account_id=uuid4(),
        direction=EntryDirection.DEBIT,
        amount=Money(10000, inr),
    )

    posting2 = Posting(
        account_id=uuid4(),
        direction=EntryDirection.CREDIT,
        amount=Money(10000, inr),
    )

    transaction.add_posting(posting1)
    transaction.add_posting(posting2)

    transaction.remove_posting(posting1.id)

    assert transaction.postings == (posting2,)


# ---------------------------------------------------------
# Immutability and identity
# ---------------------------------------------------------
def test_journal_transaction_rejects_direct_field_assignment(transaction):
    with pytest.raises(AttributeError):
        transaction.status = JournalTransactionStatus.POSTED

def test_journal_transaction_rejects_direct_postings_assignment(
    transaction,
    posting,
):
    with pytest.raises(AttributeError):
        transaction.postings = (posting,)

def test_journal_transaction_identity_equality():
    transaction_id = uuid4()

    transaction1 = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        id=transaction_id,
        description="First transaction",
    )

    transaction2 = JournalTransaction(
        transaction_type=TransactionType.DEPOSIT,
        id=transaction_id,
        description="Different transaction",
    )

    assert transaction1 == transaction2
    assert hash(transaction1) == hash(transaction2)

def test_journal_transactions_with_different_ids_are_not_equal():
    transaction1 = JournalTransaction(
        transaction_type=TransactionType.TRANSFER
    )

    transaction2 = JournalTransaction(
        transaction_type=TransactionType.TRANSFER
    )

    assert transaction1 != transaction2

def test_journal_transaction_hash_is_stable():
    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER
    )

    transaction_hash = hash(transaction)

    assert transaction_hash == hash(transaction)

    transaction.add_posting(
        Posting(
            account_id=uuid4(),
            direction=EntryDirection.DEBIT,
            amount=Money(
                10000,
                Currency.from_code("INR"),
            ),
        )
    )

    assert hash(transaction) == transaction_hash


# ---------------------------------------------------------
# Helpers for lifecycle and accounting tests
# ---------------------------------------------------------
def create_posting(account_id, direction, amount, currency):
    return Posting(
        account_id=account_id,
        direction=direction,
        amount=Money(amount, currency),
    )

def create_balanced_transaction(currency):
    debit = create_posting(
        uuid4(),
        EntryDirection.DEBIT,
        10000,
        currency,
    )

    credit = create_posting(
        uuid4(),
        EntryDirection.CREDIT,
        10000,
        currency,
    )

    return JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        postings=(debit, credit),
    )


# ---------------------------------------------------------
# Minimum posting count
# ---------------------------------------------------------
def test_post_rejects_transaction_with_no_postings(transaction):
    with pytest.raises(UnbalancedTransactionError):
        transaction.post(datetime.now(timezone.utc))


def test_post_rejects_transaction_with_one_posting(posting, transaction):
    transaction.add_posting(posting)

    with pytest.raises(UnbalancedTransactionError):
        transaction.post(datetime.now(timezone.utc))


# ---------------------------------------------------------
# Single-currency balancing
# ---------------------------------------------------------
def test_post_accepts_balanced_single_currency_transaction(inr):
    transaction = create_balanced_transaction(inr)

    posted_at = datetime.now(timezone.utc)
    transaction.post(posted_at)

    assert transaction.status == JournalTransactionStatus.POSTED
    assert transaction.posted_at == posted_at
    assert transaction.voided_at is None

def test_post_rejects_unbalanced_single_currency_transaction(inr):
    debit = create_posting(
        uuid4(),
        EntryDirection.DEBIT,
        10000,
        inr,
    )

    credit = create_posting(
        uuid4(),
        EntryDirection.CREDIT,
        9000,
        inr,
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        postings=(debit, credit),
    )

    with pytest.raises(UnbalancedTransactionError):
        transaction.post(datetime.now(timezone.utc))

def test_post_accepts_multiple_postings_per_account(inr):
    account_id = uuid4()

    debit1 = create_posting(
        account_id,
        EntryDirection.DEBIT,
        4000,
        inr,
    )

    debit2 = create_posting(
        account_id,
        EntryDirection.DEBIT,
        6000,
        inr,
    )

    credit = create_posting(
        uuid4(),
        EntryDirection.CREDIT,
        10000,
        inr,
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        postings=(debit1, debit2, credit),
    )

    transaction.post(datetime.now(timezone.utc))

    assert transaction.status == JournalTransactionStatus.POSTED


# ---------------------------------------------------------
# Multi-currency balancing
# ---------------------------------------------------------
def test_post_accepts_independently_balanced_multiple_currencies(
    inr,
    usd,
):
    postings = (
        create_posting(
            uuid4(), EntryDirection.DEBIT, 10000, inr
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, 10000, inr
        ),
        create_posting(
            uuid4(), EntryDirection.DEBIT, 5000, usd
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, 5000, usd
        ),
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.FX_CONVERSION,
        postings=postings,
    )

    transaction.post(datetime.now(timezone.utc))

    assert transaction.status == JournalTransactionStatus.POSTED

def test_post_rejects_unbalanced_inr_even_if_usd_balances(
    inr,
    usd,
):
    postings = (
        create_posting(
            uuid4(), EntryDirection.DEBIT, 10000, inr
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, 9000, inr
        ),
        create_posting(
            uuid4(), EntryDirection.DEBIT, 5000, usd
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, 5000, usd
        ),
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.FX_CONVERSION,
        postings=postings,
    )

    with pytest.raises(UnbalancedTransactionError):
        transaction.post(datetime.now(timezone.utc))

def test_post_rejects_unbalanced_usd_even_if_inr_balances(
    inr,
    usd,
):
    postings = (
        create_posting(
            uuid4(), EntryDirection.DEBIT, 10000, inr
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, 10000, inr
        ),
        create_posting(
            uuid4(), EntryDirection.DEBIT, 5000, usd
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, 4000, usd
        ),
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.FX_CONVERSION,
        postings=postings,
    )

    with pytest.raises(UnbalancedTransactionError):
        transaction.post(datetime.now(timezone.utc))

def test_post_does_not_balance_different_currencies_against_each_other(
    inr,
    usd,
):
    postings = (
        create_posting(
            uuid4(), EntryDirection.DEBIT, 10000, inr
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, 10000, usd
        ),
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.FX_CONVERSION,
        postings=postings,
    )

    with pytest.raises(UnbalancedTransactionError):
        transaction.post(datetime.now(timezone.utc))


# ---------------------------------------------------------
# Large aggregate totals
# ---------------------------------------------------------
def test_post_accepts_balanced_totals_exceeding_bigint_range(inr):
    large_amount = 6_000_000_000_000_000_000

    postings = (
        create_posting(
            uuid4(), EntryDirection.DEBIT, large_amount, inr
        ),
        create_posting(
            uuid4(), EntryDirection.DEBIT, large_amount, inr
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, large_amount, inr
        ),
        create_posting(
            uuid4(), EntryDirection.CREDIT, large_amount, inr
        ),
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.ADJUSTMENT,
        postings=postings,
    )

    transaction.post(datetime.now(timezone.utc))

    assert transaction.status == JournalTransactionStatus.POSTED


# ---------------------------------------------------------
# Posting timestamp validation
# ---------------------------------------------------------
def test_post_rejects_naive_timestamp(inr):
    transaction = create_balanced_transaction(inr)

    with pytest.raises(InvalidAccountOperationError):
        transaction.post(datetime(2026, 12, 19, 10, 0))

    assert transaction.status == JournalTransactionStatus.DRAFT
    assert transaction.posted_at is None

def test_post_normalizes_timestamp_to_utc(inr):
    transaction = create_balanced_transaction(inr)

    timestamp = datetime(
        2026, 12, 19, 15, 30,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    transaction.post(timestamp)

    assert transaction.posted_at == datetime(
        2026, 12, 19, 10, 0,
        tzinfo=timezone.utc,
    )

def test_post_rejects_timestamp_before_creation(inr):
    created_at = datetime(
        2026, 12, 19, 12, 0,
        tzinfo=timezone.utc,
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        postings=(
            create_posting(
                uuid4(), EntryDirection.DEBIT, 10000, inr
            ),
            create_posting(
                uuid4(), EntryDirection.CREDIT, 10000, inr
            ),
        ),
        created_at=created_at,
    )

    earlier_timestamp = created_at - timedelta(seconds=1)

    with pytest.raises(InvalidAccountOperationError):
        transaction.post(earlier_timestamp)

    assert transaction.status == JournalTransactionStatus.DRAFT
    assert transaction.posted_at is None


# ---------------------------------------------------------
# Posting failure atomicity
# ---------------------------------------------------------
def test_failed_post_preserves_transaction_state(inr):
    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        postings=(
            create_posting(
                uuid4(), EntryDirection.DEBIT, 10000, inr
            ),
            create_posting(
                uuid4(), EntryDirection.CREDIT, 9000, inr
            ),
        ),
    )

    original_postings = transaction.postings
    original_status = transaction.status
    original_posted_at = transaction.posted_at
    original_voided_at = transaction.voided_at

    with pytest.raises(UnbalancedTransactionError):
        transaction.post(datetime.now(timezone.utc))

    assert transaction.postings == original_postings
    assert transaction.status == original_status
    assert transaction.posted_at == original_posted_at
    assert transaction.voided_at == original_voided_at


# ---------------------------------------------------------
# Void lifecycle
# ---------------------------------------------------------
def test_void_draft_transaction(transaction):
    voided_at = datetime.now(timezone.utc)

    transaction.void(voided_at)

    assert transaction.status == JournalTransactionStatus.VOIDED
    assert transaction.voided_at == voided_at
    assert transaction.posted_at is None

def test_void_normalizes_timestamp_to_utc(transaction):
    timestamp = datetime(
        2026, 12, 19, 15, 30,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    transaction.void(timestamp)

    assert transaction.voided_at == datetime(
        2026, 12, 19, 10, 0,
        tzinfo=timezone.utc,
    )

def test_void_rejects_naive_timestamp(transaction):
    with pytest.raises(InvalidAccountOperationError):
        transaction.void(datetime(2026, 12, 19, 10, 0))

    assert transaction.status == JournalTransactionStatus.DRAFT
    assert transaction.voided_at is None

def test_void_rejects_timestamp_before_creation():
    created_at = datetime(
        2026, 12, 19, 12, 0,
        tzinfo=timezone.utc,
    )

    transaction = JournalTransaction(
        transaction_type=TransactionType.TRANSFER,
        created_at=created_at,
    )

    with pytest.raises(InvalidAccountOperationError):
        transaction.void(created_at - timedelta(seconds=1))

    assert transaction.status == JournalTransactionStatus.DRAFT
    assert transaction.voided_at is None


# ---------------------------------------------------------
# Terminal-state restrictions
# ---------------------------------------------------------
def test_posted_transaction_cannot_be_posted_again(inr):
    transaction = create_balanced_transaction(inr)
    transaction.post(datetime.now(timezone.utc))

    with pytest.raises(InvalidAccountOperationError):
        transaction.post(datetime.now(timezone.utc))

def test_posted_transaction_cannot_be_voided(inr):
    transaction = create_balanced_transaction(inr)
    transaction.post(datetime.now(timezone.utc))

    with pytest.raises(InvalidAccountOperationError):
        transaction.void(datetime.now(timezone.utc))

def test_voided_transaction_cannot_be_posted(inr):
    transaction = create_balanced_transaction(inr)
    transaction.void(datetime.now(timezone.utc))

    with pytest.raises(InvalidAccountOperationError):
        transaction.post(datetime.now(timezone.utc))

def test_voided_transaction_cannot_be_voided_again(transaction):
    transaction.void(datetime.now(timezone.utc))

    with pytest.raises(InvalidAccountOperationError):
        transaction.void(datetime.now(timezone.utc))

def test_posted_transaction_cannot_be_modified(inr):
    transaction = create_balanced_transaction(inr)
    transaction.post(datetime.now(timezone.utc))

    new_posting = create_posting(
        uuid4(), EntryDirection.DEBIT, 10000, inr
    )

    with pytest.raises(InvalidAccountOperationError):
        transaction.add_posting(new_posting)

    with pytest.raises(InvalidAccountOperationError):
        transaction.remove_posting(transaction.postings[0].id)

def test_voided_transaction_cannot_be_modified(inr):
    transaction = create_balanced_transaction(inr)
    transaction.void(datetime.now(timezone.utc))

    new_posting = create_posting(
        uuid4(), EntryDirection.DEBIT, 10000, inr
    )

    with pytest.raises(InvalidAccountOperationError):
        transaction.add_posting(new_posting)

    with pytest.raises(InvalidAccountOperationError):
        transaction.remove_posting(transaction.postings[0].id)