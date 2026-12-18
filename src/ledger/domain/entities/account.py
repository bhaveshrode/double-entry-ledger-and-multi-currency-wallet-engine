
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from ledger.domain.enums.account_status import AccountStatus
from ledger.domain.enums.account_type import AccountType
from ledger.domain.exceptions import (
    AccountFrozenError,
    InvalidAccountOperationError,
    InvalidAmountError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.money import Money


@dataclass(frozen = True, slots = True, eq = False)
class Account:
    """
    Represents a ledger account.

    An Account defines the identity, classification, currency,
    ownership, and lifecycle status of a ledger account.

    It does not maintain or calculate account balances.

    Account attributes are immutable externally.
    Lifecycle transitions are performed through domain methods.
    """

    account_type: AccountType
    currency: Currency
    overdraft_limit: Money | None = None
    """
    None means no overdraft facility is configured.
    It must never be interpreted as unlimited overdraft.
    """

    id: UUID = field(default_factory=uuid4)
    owner_id: UUID | None = None
    status: AccountStatus = AccountStatus.ACTIVE
    overdraft_limit: Money | None = None
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def __post_init__(self) -> None:
        self._validate_identity()
        self._validate_owner()
        self._validate_account_type()
        self._validate_currency()
        self._validate_status()
        self._validate_overdraft_limit()
        self._validate_created_at()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Account):
            return NotImplemented

        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def _validate_identity(self) -> None:
        if not isinstance(self.id, UUID):
            raise InvalidAccountOperationError(
                "Account ID must be a UUID"
            )

    def _validate_owner(self) -> None:
        if self.owner_id is not None and not isinstance(
            self.owner_id, UUID
        ):
            raise InvalidAccountOperationError(
                "Owner ID must be a UUID or None"
            )

    def _validate_account_type(self) -> None:
        if not isinstance(self.account_type, AccountType):
            raise InvalidAccountOperationError(
                "Invalid account type"
            )

    def _validate_currency(self) -> None:
        if not isinstance(self.currency, Currency):
            raise InvalidAccountOperationError(
                "Account requires a valid currency"
            )

    def _validate_status(self) -> None:
        if not isinstance(self.status, AccountStatus):
            raise InvalidAccountOperationError(
                "Invalid account status"
            )

    def _validate_overdraft_limit(self) -> None:
        if self.overdraft_limit is None:
            return

        if not isinstance(self.overdraft_limit, Money):
            raise InvalidAccountOperationError(
                "Overdraft limit must be a Money object"
            )

        if self.overdraft_limit.currency != self.currency:
            raise InvalidAccountOperationError(
                "Overdraft limit currency must match account currency"
            )

        try:
            self.overdraft_limit.require_non_negative()
        except InvalidAmountError as exc:
            raise InvalidAccountOperationError(
                "Overdraft limit cannot be negative"
            ) from exc

    def _validate_created_at(self) -> None:
        if (
            not isinstance(self.created_at, datetime)
            or self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise InvalidAccountOperationError(
                "Account creation timestamp must be timezone-aware"
            )

        object.__setattr__(
            self,
            "created_at",
            self.created_at.astimezone(timezone.utc),
        )

    def freeze(self) -> None:
        """Freeze an active account."""

        if self.status != AccountStatus.ACTIVE:
            raise InvalidAccountOperationError(
                "Only active accounts can be frozen"
            )

        object.__setattr__(
            self,
            "status",
            AccountStatus.FROZEN,
        )

    def activate(self) -> None:
        """Reactivate a frozen account."""

        if self.status != AccountStatus.FROZEN:
            raise InvalidAccountOperationError(
                "Only frozen accounts can be activated"
            )

        object.__setattr__(
            self,
            "status",
            AccountStatus.ACTIVE,
        )

    def close(self) -> None:
        """
        Close an active or frozen account.

        Settlement verification belongs to the application layer.
        """

        if self.status == AccountStatus.CLOSED:
            raise InvalidAccountOperationError(
                "Account is already closed"
            )

        object.__setattr__(
            self,
            "status",
            AccountStatus.CLOSED,
        )

    def ensure_posting_allowed(self) -> None:
        """Ensure the account is active before posting."""

        if self.status == AccountStatus.FROZEN:
            raise AccountFrozenError(
                "Cannot post transactions to a frozen account"
            )

        if self.status == AccountStatus.CLOSED:
            raise InvalidAccountOperationError(
                "Cannot post transactions to a closed account"
            )
