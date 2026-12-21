from dataclasses import dataclass
from datetime import datetime, timezone

from ledger.domain.enums.rate_source_type import RateSourceType
from ledger.domain.exceptions import InvalidQuoteError

@dataclass(frozen=True, slots=True)
class RateProvenance:
    """
    Records the origin and timestamps associated with an exchange rate.

    This value object records provenance only.
    It does not determine whether a rate is sufficiently fresh for use.
    """

    source_type: RateSourceType
    source_id: str
    retrieved_at: datetime
    observation_id: str | None = None
    observed_at: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.source_type, RateSourceType):
            raise InvalidQuoteError(
                "Source type must be a RateSourceType"
            )

        if not isinstance(self.source_id, str):
            raise InvalidQuoteError(
                "Source ID must be a string"
            )

        normalized_source_id = self.source_id.strip()

        if not normalized_source_id:
            raise InvalidQuoteError(
                "Source ID cannot be empty"
            )

        object.__setattr__(
            self,
            "source_id",
            normalized_source_id,
        )

        if self.observation_id is not None:
            if not isinstance(self.observation_id, str):
                raise InvalidQuoteError(
                    "Observation ID must be a string or None"
                )

            normalized_observation_id = self.observation_id.strip()

            if not normalized_observation_id:
                raise InvalidQuoteError(
                    "Observation ID cannot be empty"
                )

            object.__setattr__(
                self,
                "observation_id",
                normalized_observation_id,
            )

        normalized_retrieved_at = self._normalize_timestamp(
            self.retrieved_at,
            "Retrieved timestamp",
        )

        object.__setattr__(
            self,
            "retrieved_at",
            normalized_retrieved_at,
        )

        if self.observed_at is not None:
            normalized_observed_at = self._normalize_timestamp(
                self.observed_at,
                "Observed timestamp",
            )

            if normalized_retrieved_at < normalized_observed_at:
                raise InvalidQuoteError(
                    "Retrieved timestamp cannot precede observed timestamp"
                )

            object.__setattr__(
                self,
                "observed_at",
                normalized_observed_at,
            )

    @staticmethod
    def _normalize_timestamp(
        timestamp: datetime,
        field_name: str,
    ) -> datetime:
        if  not isinstance(timestamp, datetime):
            raise InvalidQuoteError(
                f"{field_name} must be a datetime"
            )

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise InvalidQuoteError(
                f"{field_name} must be timezone-aware"
            )

        return timestamp.astimezone(timezone.utc)