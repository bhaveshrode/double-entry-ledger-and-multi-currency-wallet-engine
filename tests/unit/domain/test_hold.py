from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from ledger.domain.entities.hold import Hold
from ledger.domain.enums.hold_status import HoldStatus
from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAmountError,
    InvalidHoldAmountError,
    OverCaptureError,
    InvalidHoldOperationError,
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
def hold(inr: Currency) -> Hold:
    return Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )


# ---------------------------------------------------------
# Hold construction
# ---------------------------------------------------------
def test_hold_creation(
    inr: Currency,
) -> None:
    account_id = uuid4()
    hold_id = uuid4()
    created_at = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)
    expires_at = datetime(2026, 12, 19, 11, 0, tzinfo=timezone.utc)

    hold = Hold(
        account_id=account_id,
        authorized_amount=Money(10000, inr),
        id=hold_id,
        created_at=created_at,
        expires_at=expires_at,
    )

    assert hold.id == hold_id
    assert hold.account_id == account_id
    assert hold.authorized_amount == Money(10000, inr)
    assert hold.created_at == created_at
    assert hold.expires_at == expires_at

def test_hold_generates_unique_ids(
    inr: Currency,
) -> None:
    first = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    second = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    assert first.id != second.id

def test_default_hold_status_is_active(
    hold: Hold,
) -> None:
    assert hold.status == HoldStatus.ACTIVE

def test_initial_captured_amount_is_zero(
    hold: Hold,
    inr: Currency,
) -> None:
    assert hold.captured_amount == Money.zero(inr)

def test_initial_released_amount_is_zero(
    hold: Hold,
    inr: Currency,
) -> None:
    assert hold.released_amount == Money.zero(inr)

def test_initial_remaining_amount_equals_authorized_amount(
    hold: Hold,
) -> None:
    assert hold.remaining_amount == hold.authorized_amount

def test_hold_without_expiration_is_valid(
    hold: Hold,
) -> None:
    assert hold.expires_at is None

def test_hold_creation_with_expiration(
    inr: Currency,
) -> None:
    created_at = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)
    expires_at = datetime(2026, 12, 19, 11, 0, tzinfo=timezone.utc)

    hold = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
        created_at=created_at,
        expires_at=expires_at,
    )

    assert hold.expires_at == expires_at


# ---------------------------------------------------------
# Initial timestamp handling
# ---------------------------------------------------------
def test_default_creation_timestamp_is_utc(
    hold: Hold,
) -> None:
    assert hold.created_at.tzinfo == timezone.utc

def test_creation_timestamp_is_normalized_to_utc(
    inr: Currency,
) -> None:
    ist = timezone(timedelta(hours=5, minutes=30))

    local_timestamp = datetime(
        2026, 12, 19, 12, 0, tzinfo=ist
    )

    hold = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
        created_at=local_timestamp,
    )

    expected = datetime(
        2026, 12, 19, 6, 30, tzinfo=timezone.utc
    )

    assert hold.created_at == expected
    assert hold.created_at.tzinfo == timezone.utc

def test_expiration_timestamp_is_normalized_to_utc(
    inr: Currency,
) -> None:
    ist = timezone(timedelta(hours=5, minutes=30))

    created_at = datetime(
        2026, 12, 19, 10, 0, tzinfo=timezone.utc
    )
    expires_at = datetime(
        2026, 12, 19, 16, 30, tzinfo=ist
    )

    hold = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
        created_at=created_at,
        expires_at=expires_at,
    )

    expected = datetime(
        2026, 12, 19, 11, 0, tzinfo=timezone.utc
    )

    assert hold.expires_at == expected
    assert hold.expires_at.tzinfo == timezone.utc


# ---------------------------------------------------------
# Hold construction validation
# ---------------------------------------------------------
def test_invalid_hold_id_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(10000, inr),
            id="invalid-id",  # type: ignore[arg-type]
        )

def test_invalid_account_id_is_rejected(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id="invalid-account-id",  # type: ignore[arg-type]
            authorized_amount=Money(10000, inr),
        )

def test_invalid_authorized_amount_type_is_rejected() -> None:
    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=10000,  # type: ignore[arg-type]
        )

@pytest.mark.parametrize("amount", [0, -1, -10000])
def test_non_positive_authorized_amount_is_rejected(
    inr: Currency,
    amount: int,
) -> None:
    with pytest.raises(InvalidAmountError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(amount, inr),
        )

def test_creation_timestamp_must_be_datetime(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(10000, inr),
            created_at="2026-12-19",  # type: ignore[arg-type]
        )

def test_creation_timestamp_must_be_timezone_aware(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(10000, inr),
            created_at=datetime(2026, 12, 19, 10, 0),
        )

def test_expiration_timestamp_must_be_datetime(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(10000, inr),
            expires_at="2026-12-19",  # type: ignore[arg-type]
        )

def test_expiration_timestamp_must_be_timezone_aware(
    inr: Currency,
) -> None:
    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(10000, inr),
            expires_at=datetime(2026, 12, 19, 11, 0),
        )

def test_expiration_must_be_later_than_creation(
    inr: Currency,
) -> None:
    created_at = datetime(
        2026, 12, 19, 10, 0, tzinfo=timezone.utc
    )

    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(10000, inr),
            created_at=created_at,
            expires_at=created_at,
        )

def test_expiration_cannot_be_before_creation(
    inr: Currency,
) -> None:
    created_at = datetime(
        2026, 12, 19, 10, 0, tzinfo=timezone.utc
    )
    expires_at = created_at - timedelta(seconds=1)

    with pytest.raises(InvalidHoldOperationError):
        Hold(
            account_id=uuid4(),
            authorized_amount=Money(10000, inr),
            created_at=created_at,
            expires_at=expires_at,
        )


# ---------------------------------------------------------
# Immutability and identity
# ---------------------------------------------------------
def test_hold_fields_cannot_be_assigned_directly(
    hold: Hold,
    inr: Currency,
) -> None:
    with pytest.raises(AttributeError):
        hold.authorized_amount = Money(20000, inr)  # type: ignore[misc]

    with pytest.raises(AttributeError):
        hold.status = HoldStatus.VOIDED  # type: ignore[misc]

    with pytest.raises(AttributeError):
        hold.captured_amount = Money(1000, inr)  # type: ignore[misc]

    with pytest.raises(AttributeError):
        hold.released_amount = Money(1000, inr)  # type: ignore[misc]

def test_holds_with_same_ids_are_equal(
    inr: Currency,
) -> None:
    hold_id = uuid4()

    first = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
        id=hold_id,
    )

    second = Hold(
        account_id=uuid4(),
        authorized_amount=Money(20000, inr),
        id=hold_id,
    )

    assert first == second
    assert hash(first) == hash(second)

def test_holds_with_different_ids_are_not_equal(
    inr: Currency,
) -> None:
    first = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    second = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    assert first != second

def test_hold_hash_remains_stable(
    hold: Hold,
) -> None:
    original_hash = hash(hold)

    holds = {hold}

    assert hash(hold) == original_hash
    assert hold in holds



def test_partial_capture(hold, inr):
    amount = Money(3000, inr)

    hold.capture(amount, hold.created_at + timedelta(minutes=1))

    assert hold.captured_amount == amount
    assert hold.released_amount == Money.zero(inr)
    assert hold.remaining_amount == Money(7000, inr)
    assert hold.status == HoldStatus.ACTIVE


def test_full_capture_completes_hold(hold, inr):
    amount = Money(10000, inr)

    hold.capture(amount, hold.created_at + timedelta(minutes=1))

    assert hold.captured_amount == amount
    assert hold.remaining_amount.is_zero
    assert hold.status == HoldStatus.COMPLETED


def test_multiple_partial_captures(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)

    hold.capture(Money(2000, inr), timestamp)
    hold.capture(Money(3000, inr), timestamp + timedelta(minutes=1))

    assert hold.captured_amount == Money(5000, inr)
    assert hold.remaining_amount == Money(5000, inr)
    assert hold.status == HoldStatus.ACTIVE


def test_capture_after_partial_release(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)

    hold.release(Money(3000, inr), timestamp)
    hold.capture(Money(4000, inr), timestamp + timedelta(minutes=1))

    assert hold.captured_amount == Money(4000, inr)
    assert hold.released_amount == Money(3000, inr)
    assert hold.remaining_amount == Money(3000, inr)
    assert hold.status == HoldStatus.ACTIVE


def test_partial_release(hold, inr):
    amount = Money(3000, inr)

    hold.release(amount, hold.created_at + timedelta(minutes=1))

    assert hold.released_amount == amount
    assert hold.captured_amount == Money.zero(inr)
    assert hold.remaining_amount == Money(7000, inr)
    assert hold.status == HoldStatus.ACTIVE


def test_full_release_completes_hold(hold, inr):
    amount = Money(10000, inr)

    hold.release(amount, hold.created_at + timedelta(minutes=1))

    assert hold.released_amount == amount
    assert hold.remaining_amount.is_zero
    assert hold.status == HoldStatus.COMPLETED


def test_multiple_partial_releases(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)

    hold.release(Money(2000, inr), timestamp)
    hold.release(Money(3000, inr), timestamp + timedelta(minutes=1))

    assert hold.released_amount == Money(5000, inr)
    assert hold.remaining_amount == Money(5000, inr)
    assert hold.status == HoldStatus.ACTIVE


def test_release_after_partial_capture(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)

    hold.capture(Money(4000, inr), timestamp)
    hold.release(Money(3000, inr), timestamp + timedelta(minutes=1))

    assert hold.captured_amount == Money(4000, inr)
    assert hold.released_amount == Money(3000, inr)
    assert hold.remaining_amount == Money(3000, inr)
    assert hold.status == HoldStatus.ACTIVE


def test_final_capture_after_partial_release_completes_hold(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)

    hold.release(Money(3000, inr), timestamp)
    hold.capture(Money(7000, inr), timestamp + timedelta(minutes=1))

    assert hold.captured_amount == Money(7000, inr)
    assert hold.released_amount == Money(3000, inr)
    assert hold.remaining_amount.is_zero
    assert hold.status == HoldStatus.COMPLETED


def test_final_release_after_partial_capture_completes_hold(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)

    hold.capture(Money(4000, inr), timestamp)
    hold.release(Money(6000, inr), timestamp + timedelta(minutes=1))

    assert hold.captured_amount == Money(4000, inr)
    assert hold.released_amount == Money(6000, inr)
    assert hold.remaining_amount.is_zero
    assert hold.status == HoldStatus.COMPLETED


@pytest.mark.parametrize("amount", [0, -1, -1000])
def test_capture_rejects_non_positive_amount(hold, inr, amount):
    original_state = (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    )

    with pytest.raises(InvalidAmountError):
        hold.capture(
            Money(amount, inr),
            hold.created_at + timedelta(minutes=1),
        )

    assert (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    ) == original_state


@pytest.mark.parametrize("amount", [0, -1, -1000])
def test_release_rejects_non_positive_amount(hold, inr, amount):
    original_state = (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    )

    with pytest.raises(InvalidAmountError):
        hold.release(
            Money(amount, inr),
            hold.created_at + timedelta(minutes=1),
        )

    assert (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    ) == original_state


def test_capture_cannot_exceed_remaining_amount(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)
    hold.capture(Money(7000, inr), timestamp)

    original_state = (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    )

    with pytest.raises(OverCaptureError):
        hold.capture(Money(3001, inr), timestamp + timedelta(minutes=1))

    assert (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    ) == original_state


def test_release_cannot_exceed_remaining_amount(hold, inr):
    timestamp = hold.created_at + timedelta(minutes=1)
    hold.release(Money(7000, inr), timestamp)

    original_state = (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    )

    with pytest.raises(InvalidHoldAmountError):
        hold.release(Money(3001, inr), timestamp + timedelta(minutes=1))

    assert (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    ) == original_state

@pytest.fixture
def expiring_hold(inr: Currency) -> Hold:
    created_at = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)

    return Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
        created_at=created_at,
        expires_at=created_at + timedelta(hours=1),
    )

# ---------------------------------------------------------
# Hold void and expiration
# ---------------------------------------------------------

def test_void_releases_remaining_amount(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.capture(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.void(hold.created_at + timedelta(minutes=2))

    assert hold.captured_amount == Money(3000, inr)
    assert hold.released_amount == Money(7000, inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.VOIDED


def test_void_without_prior_capture_releases_full_amount(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.void(hold.created_at + timedelta(minutes=1))

    assert hold.captured_amount == Money.zero(inr)
    assert hold.released_amount == Money(10000, inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.VOIDED


def test_void_preserves_captured_amount(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.capture(
        Money(4000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.void(hold.created_at + timedelta(minutes=2))

    assert hold.captured_amount == Money(4000, inr)
    assert hold.released_amount == Money(6000, inr)


def test_void_is_allowed_without_expiration(
    hold: Hold,
) -> None:
    hold.void(hold.created_at + timedelta(minutes=1))

    assert hold.status == HoldStatus.VOIDED


def test_expire_releases_remaining_amount(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    expiring_hold.capture(
        Money(3000, inr),
        expiring_hold.created_at + timedelta(minutes=1),
    )

    expiring_hold.expire(expiring_hold.expires_at)

    assert expiring_hold.captured_amount == Money(3000, inr)
    assert expiring_hold.released_amount == Money(7000, inr)
    assert expiring_hold.remaining_amount == Money.zero(inr)
    assert expiring_hold.status == HoldStatus.EXPIRED


def test_expire_without_prior_capture_releases_full_amount(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    expiring_hold.expire(expiring_hold.expires_at)

    assert expiring_hold.captured_amount == Money.zero(inr)
    assert expiring_hold.released_amount == Money(10000, inr)
    assert expiring_hold.remaining_amount == Money.zero(inr)
    assert expiring_hold.status == HoldStatus.EXPIRED


def test_expiration_preserves_captured_amount(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    expiring_hold.capture(
        Money(4000, inr),
        expiring_hold.created_at + timedelta(minutes=1),
    )

    expiring_hold.expire(expiring_hold.expires_at)

    assert expiring_hold.captured_amount == Money(4000, inr)
    assert expiring_hold.released_amount == Money(6000, inr)


@pytest.mark.parametrize("seconds_after_expiry", [0, 1])
def test_expire_is_allowed_at_or_after_expiration(
    expiring_hold: Hold,
    seconds_after_expiry: int,
) -> None:
    timestamp = expiring_hold.expires_at + timedelta(
        seconds=seconds_after_expiry
    )

    expiring_hold.expire(timestamp)

    assert expiring_hold.status == HoldStatus.EXPIRED


def test_expire_before_deadline_is_rejected(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    state_before = (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    )

    with pytest.raises(InvalidHoldOperationError):
        expiring_hold.expire(
            expiring_hold.expires_at - timedelta(seconds=1)
        )

    state_after = (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    )

    assert state_after == state_before


def test_expire_without_configured_deadline_is_rejected(
    hold: Hold,
) -> None:
    with pytest.raises(InvalidHoldOperationError):
        hold.expire(hold.created_at + timedelta(days=1))


# ---------------------------------------------------------
# Expiration boundaries for capture, release, and void
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "operation",
    ["capture", "release", "void"],
)
@pytest.mark.parametrize("seconds_after_expiry", [0, 1])
def test_operations_are_rejected_at_or_after_expiration(
    expiring_hold: Hold,
    inr: Currency,
    operation: str,
    seconds_after_expiry: int,
) -> None:
    timestamp = expiring_hold.expires_at + timedelta(
        seconds=seconds_after_expiry
    )

    state_before = (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    )

    with pytest.raises(InvalidHoldOperationError):
        if operation == "capture":
            expiring_hold.capture(Money(1000, inr), timestamp)
        elif operation == "release":
            expiring_hold.release(Money(1000, inr), timestamp)
        else:
            expiring_hold.void(timestamp)

    state_after = (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    )

    assert state_after == state_before


def test_capture_is_allowed_immediately_before_expiration(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    timestamp = expiring_hold.expires_at - timedelta(seconds=1)

    expiring_hold.capture(Money(1000, inr), timestamp)

    assert expiring_hold.captured_amount == Money(1000, inr)
    assert expiring_hold.status == HoldStatus.ACTIVE


def test_release_is_allowed_immediately_before_expiration(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    timestamp = expiring_hold.expires_at - timedelta(seconds=1)

    expiring_hold.release(Money(1000, inr), timestamp)

    assert expiring_hold.released_amount == Money(1000, inr)
    assert expiring_hold.status == HoldStatus.ACTIVE


# ---------------------------------------------------------
# Operation timestamp cannot precede Hold creation
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "operation",
    ["capture", "release", "void", "expire"],
)
def test_operations_reject_timestamp_before_creation(
    expiring_hold: Hold,
    inr: Currency,
    operation: str,
) -> None:
    timestamp = expiring_hold.created_at - timedelta(seconds=1)

    state_before = (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    )

    with pytest.raises(InvalidHoldOperationError):
        if operation == "capture":
            expiring_hold.capture(Money(1000, inr), timestamp)
        elif operation == "release":
            expiring_hold.release(Money(1000, inr), timestamp)
        elif operation == "void":
            expiring_hold.void(timestamp)
        else:
            expiring_hold.expire(timestamp)

    state_after = (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    )

    assert state_after == state_before

# ---------------------------------------------------------
# Invalid amount types
# ---------------------------------------------------------

@pytest.mark.parametrize("operation", ["capture", "release"])
def test_operations_reject_non_money_amount(
    hold: Hold,
    operation: str,
) -> None:
    timestamp = hold.created_at + timedelta(minutes=1)

    state_before = (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    )

    with pytest.raises(InvalidHoldOperationError):
        if operation == "capture":
            hold.capture(1000, timestamp)  # type: ignore[arg-type]
        else:
            hold.release(1000, timestamp)  # type: ignore[arg-type]

    assert (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    ) == state_before


# ---------------------------------------------------------
# Currency mismatch
# ---------------------------------------------------------

@pytest.mark.parametrize("operation", ["capture", "release"])
def test_operations_reject_amount_with_different_currency(
    hold: Hold,
    usd: Currency,
    operation: str,
) -> None:
    timestamp = hold.created_at + timedelta(minutes=1)
    amount = Money(1000, usd)

    state_before = (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    )

    with pytest.raises(CurrencyMismatchError):
        if operation == "capture":
            hold.capture(amount, timestamp)
        else:
            hold.release(amount, timestamp)

    assert (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
    ) == state_before


# ---------------------------------------------------------
# Invalid operation timestamps
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "operation",
    ["capture", "release", "void", "expire"],
)
@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-12-19T11:00:00",
        datetime(2026, 12, 19, 11, 0),
    ],
    ids=["non-datetime", "naive-datetime"],
)
def test_operations_reject_invalid_timestamps(
    expiring_hold: Hold,
    inr: Currency,
    operation: str,
    timestamp: object,
) -> None:
    state_before = (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    )

    with pytest.raises(InvalidHoldOperationError):
        if operation == "capture":
            expiring_hold.capture(
                Money(1000, inr),
                timestamp,  # type: ignore[arg-type]
            )
        elif operation == "release":
            expiring_hold.release(
                Money(1000, inr),
                timestamp,  # type: ignore[arg-type]
            )
        elif operation == "void":
            expiring_hold.void(
                timestamp,  # type: ignore[arg-type]
            )
        else:
            expiring_hold.expire(
                timestamp,  # type: ignore[arg-type]
            )

    assert (
        expiring_hold.captured_amount,
        expiring_hold.released_amount,
        expiring_hold.status,
        expiring_hold.remaining_amount,
    ) == state_before


# ---------------------------------------------------------
# Terminal-state operation rejection
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "terminalization",
    [
        "full_capture",
        "full_release",
        "void",
        "expire",
    ],
)
@pytest.mark.parametrize(
    "operation",
    ["capture", "release", "void", "expire"],
)
def test_terminal_hold_rejects_all_lifecycle_operations(
    inr: Currency,
    terminalization: str,
    operation: str,
) -> None:
    created_at = datetime(
        2026, 12, 19, 10, 0, tzinfo=timezone.utc
    )
    expires_at = created_at + timedelta(hours=1)

    hold = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
        created_at=created_at,
        expires_at=expires_at,
    )

    if terminalization == "full_capture":
        hold.capture(Money(10000, inr), created_at + timedelta(minutes=1))
    elif terminalization == "full_release":
        hold.release(Money(10000, inr), created_at + timedelta(minutes=1))
    elif terminalization == "void":
        hold.void(created_at + timedelta(minutes=1))
    else:
        hold.expire(expires_at)

    state_before = (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
        hold.remaining_amount,
    )

    # Use the expiry boundary so the timestamp is valid for every
    # operation, including expire().
    timestamp = expires_at

    with pytest.raises(InvalidHoldOperationError):
        if operation == "capture":
            hold.capture(Money(1000, inr), timestamp)
        elif operation == "release":
            hold.release(Money(1000, inr), timestamp)
        elif operation == "void":
            hold.void(timestamp)
        else:
            hold.expire(timestamp)

    assert (
        hold.captured_amount,
        hold.released_amount,
        hold.status,
        hold.remaining_amount,
    ) == state_before

# ---------------------------------------------------------
# Hold identity and equality
# ---------------------------------------------------------

def test_holds_with_same_id_are_equal(
    inr: Currency,
) -> None:
    hold_id = uuid4()

    first = Hold(
        id=hold_id,
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    second = Hold(
        id=hold_id,
        account_id=uuid4(),
        authorized_amount=Money(20000, inr),
    )

    assert first == second


def test_hold_identity_equality_ignores_other_attributes(
    inr: Currency,
) -> None:
    first = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    second = Hold(
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    assert first != second


def test_hold_hash_is_based_on_identity(
    inr: Currency,
) -> None:
    hold_id = uuid4()

    first = Hold(
        id=hold_id,
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    second = Hold(
        id=hold_id,
        account_id=uuid4(),
        authorized_amount=Money(20000, inr),
    )

    assert hash(first) == hash(second)


def test_hold_can_be_used_in_a_set_by_identity(
    inr: Currency,
) -> None:
    hold_id = uuid4()

    first = Hold(
        id=hold_id,
        account_id=uuid4(),
        authorized_amount=Money(10000, inr),
    )

    second = Hold(
        id=hold_id,
        account_id=uuid4(),
        authorized_amount=Money(20000, inr),
    )

    holds = {first, second}

    assert len(holds) == 1

# ---------------------------------------------------------
# Hold immutability
# ---------------------------------------------------------

def test_hold_fields_remain_immutable_after_creation(
    hold: Hold,
    inr: Currency,
) -> None:
    with pytest.raises(AttributeError):
        hold.authorized_amount = Money(20000, inr)  # type: ignore[misc]

    with pytest.raises(AttributeError):
        hold.captured_amount = Money(1000, inr)  # type: ignore[misc]

    with pytest.raises(AttributeError):
        hold.released_amount = Money(1000, inr)  # type: ignore[misc]

    with pytest.raises(AttributeError):
        hold.status = HoldStatus.VOIDED  # type: ignore[misc]


def test_hold_identity_cannot_be_changed(
    hold: Hold,
) -> None:
    with pytest.raises(AttributeError):
        hold.id = uuid4()  # type: ignore[misc]


def test_hold_account_association_cannot_be_changed(
    hold: Hold,
) -> None:
    with pytest.raises(AttributeError):
        hold.account_id = uuid4()  # type: ignore[misc]

# ---------------------------------------------------------
# Partial operations followed by void
# ---------------------------------------------------------

def test_partial_capture_followed_by_void(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.capture(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.void(hold.created_at + timedelta(minutes=2))

    assert hold.captured_amount == Money(3000, inr)
    assert hold.released_amount == Money(7000, inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.VOIDED


def test_partial_release_followed_by_void(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.release(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.void(hold.created_at + timedelta(minutes=2))

    assert hold.captured_amount == Money.zero(inr)
    assert hold.released_amount == Money(10000, inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.VOIDED


def test_partial_capture_and_release_followed_by_void(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.capture(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.release(
        Money(2000, inr),
        hold.created_at + timedelta(minutes=2),
    )

    hold.void(hold.created_at + timedelta(minutes=3))

    assert hold.captured_amount == Money(3000, inr)
    assert hold.released_amount == Money(7000, inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.VOIDED


# ---------------------------------------------------------
# Partial operations followed by expiration
# ---------------------------------------------------------

def test_partial_capture_followed_by_expiration(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    expiring_hold.capture(
        Money(3000, inr),
        expiring_hold.created_at + timedelta(minutes=1),
    )

    expiring_hold.expire(expiring_hold.expires_at)

    assert expiring_hold.captured_amount == Money(3000, inr)
    assert expiring_hold.released_amount == Money(7000, inr)
    assert expiring_hold.remaining_amount == Money.zero(inr)
    assert expiring_hold.status == HoldStatus.EXPIRED


def test_partial_release_followed_by_expiration(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    expiring_hold.release(
        Money(3000, inr),
        expiring_hold.created_at + timedelta(minutes=1),
    )

    expiring_hold.expire(expiring_hold.expires_at)

    assert expiring_hold.captured_amount == Money.zero(inr)
    assert expiring_hold.released_amount == Money(10000, inr)
    assert expiring_hold.remaining_amount == Money.zero(inr)
    assert expiring_hold.status == HoldStatus.EXPIRED


def test_partial_capture_and_release_followed_by_expiration(
    expiring_hold: Hold,
    inr: Currency,
) -> None:
    expiring_hold.capture(
        Money(3000, inr),
        expiring_hold.created_at + timedelta(minutes=1),
    )

    expiring_hold.release(
        Money(2000, inr),
        expiring_hold.created_at + timedelta(minutes=2),
    )

    expiring_hold.expire(expiring_hold.expires_at)

    assert expiring_hold.captured_amount == Money(3000, inr)
    assert expiring_hold.released_amount == Money(7000, inr)
    assert expiring_hold.remaining_amount == Money.zero(inr)
    assert expiring_hold.status == HoldStatus.EXPIRED

# ---------------------------------------------------------
# Repeated operations and exact remaining amount
# ---------------------------------------------------------

def test_multiple_captures_can_consume_exact_authorization(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.capture(
        Money(2000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.capture(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=2),
    )

    hold.capture(
        Money(5000, inr),
        hold.created_at + timedelta(minutes=3),
    )

    assert hold.captured_amount == Money(10000, inr)
    assert hold.released_amount == Money.zero(inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.COMPLETED


def test_multiple_releases_can_consume_exact_authorization(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.release(
        Money(2000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.release(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=2),
    )

    hold.release(
        Money(5000, inr),
        hold.created_at + timedelta(minutes=3),
    )

    assert hold.captured_amount == Money.zero(inr)
    assert hold.released_amount == Money(10000, inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.COMPLETED


def test_capture_and_release_can_consume_exact_authorization(
    hold: Hold,
    inr: Currency,
) -> None:
    hold.capture(
        Money(4000, inr),
        hold.created_at + timedelta(minutes=1),
    )

    hold.release(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=2),
    )

    hold.capture(
        Money(3000, inr),
        hold.created_at + timedelta(minutes=3),
    )

    assert hold.captured_amount == Money(7000, inr)
    assert hold.released_amount == Money(3000, inr)
    assert hold.remaining_amount == Money.zero(inr)
    assert hold.status == HoldStatus.COMPLETED