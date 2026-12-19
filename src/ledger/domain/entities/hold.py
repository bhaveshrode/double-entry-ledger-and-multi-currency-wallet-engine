from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from ledger.domain.enums.hold_status import HoldStatus
from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAmountError,
    InvalidHoldAmountError,
    InvalidHoldOperationError,
    OverCaptureError,
)
from ledger.domain.value_objects.money import Money


@dataclass(frozen=True, slots=True, eq=False)
class Hold:
    """
    Represents an authorization reserving funds for a potential
    outgoing transaction.

    A Hold tracks authorized, captured, and released amounts.
    Remaining authorization is derived from those amounts.

    The Hold does not modify AccountBalance or create journal
    transactions. Those responsibilities belong to the application
    workflow.

    State changes are performed through validated domain methods.
    """

    account_id: UUID
    authorized_amount: Money
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    expires_at: datetime | None = None

    captured_amount: Money = field(init=False)
    released_amount: Money = field(init=False)
    status: HoldStatus = field(
        default=HoldStatus.ACTIVE,
        init=False,
    )

    def __post_init__(self) -> None:
        self._validate_identity()
        self._validate_account_id()
        self._validate_authorized_amount()
        self._validate_created_at()
        self._validate_expires_at()

        currency = self.authorized_amount.currency

        object.__setattr__(
            self,
            "captured_amount",
            Money.zero(currency),
        )
        object.__setattr__(
            self,
            "released_amount",
            Money.zero(currency),
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Hold):
            return NotImplemented

        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    @property
    def remaining_amount(self) -> Money:
        return (
            self.authorized_amount
            - self.captured_amount
            - self.released_amount
        )

    def _validate_identity(self) -> None:
        if not isinstance(self.id, UUID):
            raise InvalidHoldOperationError(
                "Hold ID must be a UUID"
            )

    def _validate_account_id(self) -> None:
        if not isinstance(self.account_id, UUID):
            raise InvalidHoldOperationError(
                "Hold account ID must be a UUID"
            )

    def _validate_authorized_amount(self) -> None:
        if not isinstance(self.authorized_amount, Money):
            raise InvalidHoldOperationError(
                "Authorized amount must be a Money object"
            )

        self.authorized_amount.require_positive()

    def _validate_created_at(self) -> None:
        if not isinstance(self.created_at, datetime):
            raise InvalidHoldOperationError(
                "Creation timestamp must be a datetime"
            )

        if (
            self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise InvalidHoldOperationError(
                "Creation timestamp must be timezone-aware"
            )

        object.__setattr__(
            self,
            "created_at",
            self.created_at.astimezone(timezone.utc),
        )

    def _validate_expires_at(self) -> None:
        if self.expires_at is None:
            return

        if not isinstance(self.expires_at, datetime):
            raise InvalidHoldOperationError(
                "Expiration timestamp must be a datetime or None"
            )

        if (
            self.expires_at.tzinfo is None
            or self.expires_at.utcoffset() is None
        ):
            raise InvalidHoldOperationError(
                "Expiration timestamp must be timezone-aware"
            )

        normalized = self.expires_at.astimezone(timezone.utc)

        if normalized <= self.created_at:
            raise InvalidHoldOperationError(
                "Expiration timestamp must be later than creation"
            )

        object.__setattr__(self, "expires_at", normalized)

    def _ensure_active(self) -> None:
        if self.status != HoldStatus.ACTIVE:
            raise InvalidHoldOperationError(
                "Only active Holds can perform lifecycle operations"
            )

    def _validate_operation_timestamp(
        self,
        timestamp: datetime,
    ) -> datetime:
        if not isinstance(timestamp, datetime):
            raise InvalidHoldOperationError(
                "Operation timestamp must be a datetime"
            )

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise InvalidHoldOperationError(
                "Operation timestamp must be timezone-aware"
            )

        normalized = timestamp.astimezone(timezone.utc)

        if normalized < self.created_at:
            raise InvalidHoldOperationError(
                "Operation timestamp cannot precede Hold creation"
            )

        return normalized

    def _ensure_before_expiration(
        self,
        timestamp: datetime,
    ) -> None:
        if (
            self.expires_at is not None
            and timestamp >= self.expires_at
        ):
            raise InvalidHoldOperationError(
                "Hold has reached or passed its expiration deadline"
            )

    def _validate_operation_amount(self, amount: Money) -> None:
        if not isinstance(amount, Money):
            raise InvalidHoldOperationError(
                "Operation amount must be a Money object"
            )

        if amount.currency != self.authorized_amount.currency:
            raise CurrencyMismatchError(
                "Operation amount currency must match Hold currency"
            )

        amount.require_positive()

    def _validate_within_remaining(
        self,
        amount: Money,
        *,
        capture: bool,
    ) -> None:
        if amount.amount > self.remaining_amount.amount:
            if capture:
                raise OverCaptureError(
                    "Capture amount exceeds remaining authorization"
                )

            raise InvalidHoldAmountError(
                "Release amount exceeds remaining authorization"
            )

    def capture(self, amount: Money, timestamp: datetime) -> None:
        """
        Capture part or all of the remaining authorization.

        The corresponding journal transaction and AccountBalance
        updates must be coordinated by the application layer.
        """

        normalized_timestamp = self._validate_operation_timestamp(
            timestamp
        )
        self._ensure_active()
        self._ensure_before_expiration(normalized_timestamp)
        self._validate_operation_amount(amount)
        self._validate_within_remaining(amount, capture=True)

        new_captured_amount = self.captured_amount + amount
        new_remaining_amount = (
            self.authorized_amount
            - new_captured_amount
            - self.released_amount
        )

        new_status = (
            HoldStatus.COMPLETED
            if new_remaining_amount.is_zero
            else HoldStatus.ACTIVE
        )

        object.__setattr__(
            self,
            "captured_amount",
            new_captured_amount,
        )
        object.__setattr__(self, "status", new_status)

    def release(self, amount: Money, timestamp: datetime) -> None:
        """
        Release part or all of the remaining authorization.

        Releasing the full remainder completes the Hold.
        """

        normalized_timestamp = self._validate_operation_timestamp(
            timestamp
        )
        self._ensure_active()
        self._ensure_before_expiration(normalized_timestamp)
        self._validate_operation_amount(amount)
        self._validate_within_remaining(amount, capture=False)

        new_released_amount = self.released_amount + amount
        new_remaining_amount = (
            self.authorized_amount
            - self.captured_amount
            - new_released_amount
        )

        new_status = (
            HoldStatus.COMPLETED
            if new_remaining_amount.is_zero
            else HoldStatus.ACTIVE
        )

        object.__setattr__(
            self,
            "released_amount",
            new_released_amount,
        )
        object.__setattr__(self, "status", new_status)

    def void(self, timestamp: datetime) -> None:
        """
        Cancel the Hold and release its entire remaining authorization.

        Void is an intentional cancellation, not an expiration.
        """

        normalized_timestamp = self._validate_operation_timestamp(
            timestamp
        )
        self._ensure_active()
        self._ensure_before_expiration(normalized_timestamp)

        remainder = self.remaining_amount
        new_released_amount = self.released_amount + remainder

        object.__setattr__(
            self,
            "released_amount",
            new_released_amount,
        )
        object.__setattr__(self, "status", HoldStatus.VOIDED)

    def expire(self, timestamp: datetime) -> None:
        """
        Expire the Hold and release its entire remaining authorization.

        Expiration is valid only when a deadline is configured and
        the operation timestamp has reached or passed that deadline.
        """

        normalized_timestamp = self._validate_operation_timestamp(
            timestamp
        )
        self._ensure_active()

        if self.expires_at is None:
            raise InvalidHoldOperationError(
                "Cannot expire a Hold without an expiration deadline"
            )

        if normalized_timestamp < self.expires_at:
            raise InvalidHoldOperationError(
                "Cannot expire a Hold before its expiration deadline"
            )

        remainder = self.remaining_amount
        new_released_amount = self.released_amount + remainder

        object.__setattr__(
            self,
            "released_amount",
            new_released_amount,
        )
        object.__setattr__(self, "status", HoldStatus.EXPIRED)