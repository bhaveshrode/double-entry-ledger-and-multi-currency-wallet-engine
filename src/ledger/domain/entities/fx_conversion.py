from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from ledger.domain.exceptions import InvalidQuoteError
from ledger.domain.value_objects.fx_execution_terms import FXExecutionTerms


@dataclass(frozen=True, slots=True, eq=False)
class FXConversion:
    """
    Represents a successfully completed foreign exchange execution.

    FXConversion is an immutable record of a completed financial execution.
    It references the originating quote and posted journal transaction
    wihtout owning either entity.

    Cross-entity consistency and financial execution verification are
    responsibilities of the application overflow.
    """

    id: UUID
    quote_id: UUID
    customer_id: UUID
    source_account_id: UUID
    target_account_id: UUID
    journal_transaction_id: UUID
    execution_terms: FXExecutionTerms
    completed_at: datetime

    def __post_init__(self) -> None:
        # Stage 1: Validate identifiers in declaration order
        if not isinstance(self.id, UUID):
            raise InvalidQuoteError("id must be a UUID.")

        if not isinstance(self.quote_id, UUID):
            raise InvalidQuoteError("quote_id must be a UUID.")

        if not isinstance(self.customer_id, UUID):
            raise InvalidQuoteError("customer_id must be a UUID.")

        if not isinstance(self.source_account_id, UUID):
            raise InvalidQuoteError("source_account_id must be a UUID.")

        if not isinstance(self.target_account_id, UUID):
            raise InvalidQuoteError("target_account_id must be a UUID.")

        if not isinstance(self.journal_transaction_id, UUID):
            raise InvalidQuoteError("journal_transaction_id must be a UUID.")

        # Stage 2: Validate execution terms
        if not isinstance(self.execution_terms, FXExecutionTerms):
            raise InvalidQuoteError(
                "execution_terms must be an FXExecutionTerms instance."
            )

        # Stage 3: Validate completion timestamp type
        if not isinstance(self.completed_at, datetime):
            raise InvalidQuoteError("completed_at must be a datetime.")

        # Stage 4: Validate timezone awareness
        if (
            self.completed_at.tzinfo is None
            or self.completed_at.utcoffset() is None
        ):
            raise InvalidQuoteError(
                "completed_at must be timezone-aware."
            )

        # Stage 5: Normalize completion timestamp to UTC
        object.__setattr__(
            self,
            "completed_at",
            self.completed_at.astimezone(UTC),
        )

        # Stage 6: Validate source and target account distinction
        if self.source_account_id == self.target_account_id:
            raise InvalidQuoteError(
                "Source and target account IDs must be different."
            )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FXConversion):
            return NotImplemented

        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)
