from dataclasses import dataclass
from uuid import UUID

from ledger.domain.enums.entry_direction import EntryDirection
from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAccountOperationError,
    InvalidAmountError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.money import Money


@dataclass(frozen=True, slots=True, eq=False)
class AccountBalance:
    """
    Represents the financial state projection of a ledger account.

    AccountBalance tracks:
        - Signed posted accounting balance.
        - Aggregate pending outgoing amount.
        - Projection version.

    It is not the authoritative source of posted financial activity.
    The journal remains authoritative.

    Monetary values are represented using integer minor units.

    AccountBalance does not:
        - Create or authorize journal transactions.
        - Validate Hold lifecycle operations.
        - Enforce overdraft limits.
        - Determine whether an account represents a customer wallet.
        - Calculate a universal available balance.

    State changes are performed exclusively through domain methods.
    """

    account_id: UUID
    currency: Currency
    posted_balance: Money
    pending_outgoing: Money
    version: int = 0

    def __post_init__(self) -> None:
        self._validate_account_id()
        self._validate_currency()
        self._validate_posted_balance()
        self._validate_pending_outgoing()
        self._validate_version()

    def _validate_account_id(self) -> None:
        if not isinstance(self.account_id, UUID):
            raise InvalidAccountOperationError(
                "Account ID must be a UUID"
            )

    def _validate_currency(self) -> None:
        if not isinstance(self.currency, Currency):
            raise InvalidAccountOperationError(
                "AccountBalance requires a valid Currency object"
            )

    def _validate_posted_balance(self) -> None:
        if not isinstance(self.posted_balance, Money):
            raise InvalidAccountOperationError(
                "Posted balance must be a Money object"
            )

        if self.posted_balance.currency != self.currency:
            raise CurrencyMismatchError(
                "Posted balance currency must match AccountBalance currency"
            )

    def _validate_pending_outgoing(self) -> None:
        if not isinstance(self.pending_outgoing, Money):
            raise InvalidAccountOperationError(
                "Pending outgoing must be a Money object"
            )

        if self.pending_outgoing.currency != self.currency:
            raise CurrencyMismatchError(
                "Pending outgoing currency must match AccountBalance currency"
            )

        try:
            self.pending_outgoing.require_non_negative()
        except InvalidAmountError as exc:
            raise InvalidAccountOperationError(
                "Pending outgoing cannot be negative"
            ) from exc

    def _validate_version(self) -> None:
        if (
            isinstance(self.version, bool)
            or not isinstance(self.version, int)
            or self.version < 0
        ):
            raise InvalidAccountOperationError(
                "AccountBalance version must be a non-negative integer"
            )

    def _validate_mutation_amount(self, amount: Money) -> None:
        if not isinstance(amount, Money):
            raise InvalidAccountOperationError(
                "Mutation amount must be a Money object"
            )

        if amount.currency != self.currency:
            raise CurrencyMismatchError(
                "Mutation amount currency must match AccountBalance currency"
            )

        amount.require_positive()

    def _validate_direction(self, direction: EntryDirection) -> None:
        if not isinstance(direction, EntryDirection):
            raise InvalidAccountOperationError(
                "Invalid journal entry direction"
            )

    def _apply_posting_to_balance(
        self,
        direction: EntryDirection,
        amount: Money,
    ) -> Money:
        if direction == EntryDirection.DEBIT:
            return self.posted_balance + amount

        return self.posted_balance - amount

    def apply_posting(
        self,
        direction: EntryDirection,
        amount: Money,
    ) -> None:
        """
        Apply a posted journal entry to the signed accounting balance.

        Debit increases the signed balance.
        Credit decreases the signed balance.

        The caller is responsible for ensuring that the corresponding
        journal transaction has been successfully posted.
        """

        self._validate_direction(direction)
        self._validate_mutation_amount(amount)

        new_posted_balance = self._apply_posting_to_balance(
            direction,
            amount,
        )
        new_version = self.version + 1

        object.__setattr__(
            self,
            "posted_balance",
            new_posted_balance,
        )
        object.__setattr__(
            self,
            "version",
            new_version,
        )

    def increase_pending_outgoing(self, amount: Money) -> None:
        """
        Increase the aggregate pending outgoing amount.

        The corresponding Hold must be managed by the application layer.
        """

        self._validate_mutation_amount(amount)

        new_pending_outgoing = self.pending_outgoing + amount
        new_version = self.version + 1

        object.__setattr__(
            self,
            "pending_outgoing",
            new_pending_outgoing,
        )
        object.__setattr__(
            self,
            "version",
            new_version,
        )

    def decrease_pending_outgoing(self, amount: Money) -> None:
        """
        Decrease the aggregate pending outgoing amount.

        The amount cannot exceed the currently pending outgoing amount.
        """

        self._validate_mutation_amount(amount)

        if amount.amount > self.pending_outgoing.amount:
            raise InvalidAccountOperationError(
                "Cannot decrease pending outgoing by more than "
                "the existing pending amount"
            )

        new_pending_outgoing = self.pending_outgoing - amount
        new_version = self.version + 1

        object.__setattr__(
            self,
            "pending_outgoing",
            new_pending_outgoing,
        )
        object.__setattr__(
            self,
            "version",
            new_version,
        )

    def apply_outgoing_capture(
        self,
        amount: Money,
        direction: EntryDirection,
    ) -> None:
        """
        Apply the financial effects of an outgoing capture.

        Updates both:
            1. Posted accounting balance.
            2. Pending outgoing amount.

        Both calculations are completed before any state is modified.

        The application layer remains responsible for coordinating
        this operation with the Hold and journal transaction.
        """

        self._validate_direction(direction)
        self._validate_mutation_amount(amount)

        if amount.amount > self.pending_outgoing.amount:
            raise InvalidAccountOperationError(
                "Capture amount cannot exceed pending outgoing amount"
            )

        new_posted_balance = self._apply_posting_to_balance(
            direction,
            amount,
        )

        new_pending_outgoing = self.pending_outgoing - amount
        new_version = self.version + 1

        object.__setattr__(
            self,
            "posted_balance",
            new_posted_balance,
        )
        object.__setattr__(
            self,
            "pending_outgoing",
            new_pending_outgoing,
        )
        object.__setattr__(
            self,
            "version",
            new_version,
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, AccountBalance):
            return NotImplemented

        return self.account_id == other.account_id

    def __hash__(self) -> int:
        return hash(self.account_id)
