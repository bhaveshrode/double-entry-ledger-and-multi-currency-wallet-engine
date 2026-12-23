from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from ledger.domain.enums.fx_quote_status import FXQuoteStatus
from ledger.domain.exceptions import (
    InvalidQuoteError,
    QuoteAlreadyConsumedError,
    QuoteExpiredError,
)
from ledger.domain.value_objects.fx_execution_terms import FXExecutionTerms


def _normalize_utc_datetime(value: datetime, field_name: str) -> datetime:
    """Validate a timezone-aware datetime and normalize it to UTC."""
    if not isinstance(value, datetime):
        raise InvalidQuoteError(f"{field_name} must be a datetime.")

    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidQuoteError(f"{field_name} must be timezone-aware")

    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True, eq=False)
class FXQuote:
    id: UUID
    customer_id: UUID
    source_account_id: UUID
    execution_terms: FXExecutionTerms
    created_at: datetime
    expires_at: datetime

    status: FXQuoteStatus = field(
        default=FXQuoteStatus.ACTIVE,
        init=False,
    )
    consumed_at: datetime | None = field(default=None, init=False)
    expired_at: datetime | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.id, UUID):
            raise InvalidQuoteError("id must be a UUID.")

        if not isinstance(self.customer_id, UUID):
            raise InvalidQuoteError("customer_id must be a UUID.")

        if not isinstance(self.source_account_id, UUID):
            raise InvalidQuoteError("source_account_id must be a UUID.")

        if not isinstance(self.execution_terms, FXExecutionTerms):
            raise InvalidQuoteError(
                "execution_terms must be a FXExecutionTerms instance."
            )

        created_at = _normalize_utc_datetime(self.created_at, "created_at")
        expires_at = _normalize_utc_datetime(self.expires_at, "expires_at")

        if expires_at <= created_at:
            raise InvalidQuoteError("expires_at must be later than created_at.")

        object.__setattr__(self, "created_at", created_at)
        object.__setattr__(self, "expires_at", expires_at)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FXQuote):
            return NotImplemented

        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def _validate_operation_timestamp(self, timestamp: datetime) -> datetime:
        timestamp = _normalize_utc_datetime(timestamp, "timestamp")

        if timestamp < self.created_at:
            raise InvalidQuoteError(
                "Lifecycle timestamp cannot be earlier than created_at."
            )

        return timestamp

    def _ensure_active(self) -> None:
        if self.status == FXQuoteStatus.CONSUMED:
            raise QuoteAlreadyConsumedError("FX quote has already been consumed.")

        if self.status == FXQuoteStatus.EXPIRED:
            raise QuoteExpiredError("FX quote has expired.")

    def consume(self, timestamp: datetime) -> None:
        timestamp = self._validate_operation_timestamp(timestamp)
        self._ensure_active()

        if timestamp >= self.expires_at:
            raise QuoteExpiredError("FX quote has expired.")

        object.__setattr__(self, "consumed_at", timestamp)
        object.__setattr__(self, "status", FXQuoteStatus.CONSUMED)

    def expire(self, timestamp: datetime) -> None:
        timestamp = self._validate_operation_timestamp(timestamp)
        self._ensure_active()

        if timestamp < self.expires_at:
            raise InvalidQuoteError(
                "An FX quote cannot expire before its expiry deadline."
            )

        object.__setattr__(self, "expired_at", timestamp)
        object.__setattr__(self, "status", FXQuoteStatus.EXPIRED)

    @classmethod
    def reconstitute(
        cls,
        *,
        id: UUID,
        customer_id: UUID,
        source_account_id: UUID,
        execution_terms: FXExecutionTerms,
        created_at: datetime,
        expires_at: datetime,
        status: FXQuoteStatus,
        consumed_at: datetime | None,
        expired_at: datetime | None,
    ) -> "FXQuote":
        if not isinstance(status, FXQuoteStatus):
            raise InvalidQuoteError("status must be an FXQuoteStatus.")

        quote = cls(
            id=id,
            customer_id=customer_id,
            source_account_id=source_account_id,
            execution_terms=execution_terms,
            created_at=created_at,
            expires_at=expires_at,
        )

        if consumed_at is not None:
            consumed_at = _normalize_utc_datetime(consumed_at, "consumed_at")

        if expired_at is not None:
            expired_at = _normalize_utc_datetime(expired_at, "expired_at")

        if status == FXQuoteStatus.ACTIVE:
            if consumed_at is not None or expired_at is not None:
                raise InvalidQuoteError(
                    "An ACTIVE quote cannot have lifecycle timestamps."
                )

        elif status == FXQuoteStatus.CONSUMED:
            if consumed_at is None or expired_at is not None:
                raise InvalidQuoteError(
                    "A CONSUMED quote requires consumed_at and forbids expired_at."
                )

            if not quote.created_at <= consumed_at < quote.expires_at:
                raise InvalidQuoteError(
                    "consumed_at must be on or after created_at "
                    "and strictly before expires_at."
                )

        elif status == FXQuoteStatus.EXPIRED:
            if expired_at is None or consumed_at is not None:
                raise InvalidQuoteError(
                    "An EXPIRED quote requires expired_at and forbids consumed_at."
                )

            if expired_at < quote.expires_at:
                raise InvalidQuoteError("expired_at must be on or after expires_at.")

            if expired_at < quote.created_at:
                raise InvalidQuoteError("expired_at cannot be earlier than created_at.")

        object.__setattr__(quote, "status", status)
        object.__setattr__(quote, "consumed_at", consumed_at)
        object.__setattr__(quote, "expired_at", expired_at)

        return quote
