from dataclasses import dataclass, field
from uuid import UUID, uuid4

from ledger.domain.enums.entry_direction import EntryDirection
from ledger.domain.exceptions import InvalidAccountOperationError
from ledger.domain.value_objects.money import Money

@dataclass(frozen=True, slots=True, eq=False)
class Posting:
    """
    Represents one debit or credit instruction against a ledger account.

    A Posting is an immutable child of a JournalTransaction.
    It does not maintain an independent lifecycle or parent reference.
    """

    account_id: UUID
    direction: EntryDirection
    amount: Money
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        self._validate_id()
        self._validate_account_id()
        self._validate_direction()
        self._validate_amount()

    def _validate_id(self) -> None:
        if not isinstance(self.id, UUID):
            raise InvalidAccountOperationError(
                "Posting ID must be a UUID"
            )

    def _validate_account_id(self) -> None:
        if not isinstance(self.account_id, UUID):
            raise InvalidAccountOperationError(
                "Posting Account ID must be a UUID"
            )

    def _validate_direction(self) -> None:
        if not isinstance(self.direction, EntryDirection):
            raise InvalidAccountOperationError(
                "Invalid posting direction"
            )

    def _validate_amount(self) -> None:
        if not isinstance(self.amount, Money):
            raise InvalidAccountOperationError(
                "Posting amount must be a Money object"
            )

        self.amount.require_positive()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Posting):
            return NotImplemented

        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)