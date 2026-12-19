from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from ledger.domain.entities.posting import Posting
from ledger.domain.enums.journal_transaction_status import (
    JournalTransactionStatus,
)
from ledger.domain.enums.entry_direction import EntryDirection
from ledger.domain.enums.transaction_type import TransactionType
from ledger.domain.exceptions import (
    InvalidAccountOperationError,
    UnbalancedTransactionError,
)
from ledger.domain.value_objects.money import Money


@dataclass(frozen=True, slots=True, eq=False)
class JournalTransaction:
    """
    Represents a double-entry journal transaction.

    A JournalTransaction is the aggregate root and owns its Posting
    entities. A transaction can be modified only while it is in DRAFT
    status.
    """

    transaction_type: TransactionType
    postings: tuple[Posting, ...] = ()
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    description: str | None = None
    reference: str | None = None

    status: JournalTransactionStatus = field(
        default=JournalTransactionStatus.DRAFT,
        init=False,
    )
    posted_at: datetime | None = field(default=None, init=False)
    voided_at: datetime | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self._validate_id()
        self._validate_transaction_type()
        self._validate_created_at()
        self._validate_description()
        self._validate_reference()
        self._validate_postings()

    def _validate_id(self) -> None:
        if not isinstance(self.id, UUID):
            raise InvalidAccountOperationError(
                "Journal transaction ID must be a UUID"
            )

    def _validate_transaction_type(self) -> None:
        if not isinstance(self.transaction_type, TransactionType):
            raise InvalidAccountOperationError(
                "Invalid journal transaction type"
            )

    def _validate_created_at(self) -> None:
        if not isinstance(self.created_at, datetime):
            raise InvalidAccountOperationError(
                "Created timestamp must be a datetime"
            )

        if (
            self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise InvalidAccountOperationError(
                "Created timestamp must be timezone-aware"
            )

        object.__setattr__(
            self,
            "created_at",
            self.created_at.astimezone(timezone.utc),
        )

    def _validate_description(self) -> None:
        if self.description is not None:
            if not isinstance(self.description, str):
                raise InvalidAccountOperationError(
                    "Description must be a string or None"
                )

            normalized = self.description.strip()

            if not normalized:
                raise InvalidAccountOperationError(
                    "Description cannot be empty or whitespace"
                )

            object.__setattr__(self, "description", normalized)

    def _validate_reference(self) -> None:
        if self.reference is not None:
            if not isinstance(self.reference, str):
                raise InvalidAccountOperationError(
                    "Reference must be a string or None"
                )

            normalized = self.reference.strip()

            if not normalized:
                raise InvalidAccountOperationError(
                    "Reference cannot be empty or whitespace"
                )

            object.__setattr__(self, "reference", normalized)

    def _validate_postings(self) -> None:
        if not isinstance(self.postings, (tuple, list)):
            raise InvalidAccountOperationError(
                "Postings must be provided as a tuple or list"
            )

        postings = tuple(self.postings)

        if not all(isinstance(posting, Posting) for posting in postings):
            raise InvalidAccountOperationError(
                "Every transaction posting must be a Posting object"
            )

        posting_ids = [posting.id for posting in postings]

        if len(posting_ids) != len(set(posting_ids)):
            raise InvalidAccountOperationError(
                "Duplicate posting IDs are not allowed"
            )

        object.__setattr__(self, "postings", postings)

    def _ensure_draft(self) -> None:
        if self.status != JournalTransactionStatus.DRAFT:
            raise InvalidAccountOperationError(
                "Only draft transactions can be modified"
            )

    def _validate_event_timestamp(self, timestamp: datetime) -> datetime:
        if not isinstance(timestamp, datetime):
            raise InvalidAccountOperationError(
                "Event timestamp must be a datetime"
            )

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise InvalidAccountOperationError(
                "Event timestamp must be timezone-aware"
            )

        normalized = timestamp.astimezone(timezone.utc)

        if normalized < self.created_at:
            raise InvalidAccountOperationError(
                "Event timestamp cannot precede transaction creation"
            )

        return normalized

    def add_posting(self, posting: Posting) -> None:
        self._ensure_draft()

        if not isinstance(posting, Posting):
            raise InvalidAccountOperationError(
                "Only Posting objects can be added"
            )

        if any(existing.id == posting.id for existing in self.postings):
            raise InvalidAccountOperationError(
                "Posting already exists in this transaction"
            )

        object.__setattr__(
            self,
            "postings",
            self.postings + (posting,),
        )

    def remove_posting(self, posting_id: UUID) -> None:
        self._ensure_draft()

        if not isinstance(posting_id, UUID):
            raise InvalidAccountOperationError(
                "Posting ID must be a UUID"
            )

        updated_postings = tuple(
            posting
            for posting in self.postings
            if posting.id != posting_id
        )

        if len(updated_postings) == len(self.postings):
            raise InvalidAccountOperationError(
                "Posting does not belong to this transaction"
            )

        object.__setattr__(self, "postings", updated_postings)

    def _validate_balance(self) -> None:
        if len(self.postings) < 2:
            raise UnbalancedTransactionError(
                "A journal transaction must contain at least two postings"
            )

        totals: dict[str, dict[str, int]] = {}

        for posting in self.postings:
            currency_code = posting.amount.currency.code

            if currency_code not in totals:
                totals[currency_code] = {
                    "debit": 0,
                    "credit": 0,
                }

            if posting.direction == EntryDirection.DEBIT:
                totals[currency_code]["debit"] += posting.amount.amount

            elif posting.direction == EntryDirection.CREDIT:
                totals[currency_code]["credit"] += posting.amount.amount

            else:
                raise InvalidAccountOperationError(
                    "Invalid posting direction"
                )

        for currency_code, currency_totals in totals.items():
            if currency_totals["debit"] != currency_totals["credit"]:
                raise UnbalancedTransactionError(
                    f"Transaction is unbalanced for {currency_code}"
                )

    def post(self, posted_at: datetime) -> None:
        self._ensure_draft()

        normalized_timestamp = self._validate_event_timestamp(posted_at)

        # Complete all validation before changing transaction state.
        self._validate_postings()
        self._validate_balance()

        object.__setattr__(self, "posted_at", normalized_timestamp)
        object.__setattr__(
            self,
            "status",
            JournalTransactionStatus.POSTED,
        )

    def void(self, voided_at: datetime) -> None:
        self._ensure_draft()

        normalized_timestamp = self._validate_event_timestamp(voided_at)

        object.__setattr__(self, "voided_at", normalized_timestamp)
        object.__setattr__(
            self,
            "status",
            JournalTransactionStatus.VOIDED,
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, JournalTransaction):
            return NotImplemented

        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)
