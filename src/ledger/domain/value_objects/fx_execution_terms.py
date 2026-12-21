from dataclasses import dataclass
from decimal import Decimal

from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAmountError,
    InvalidQuoteError,
)
from ledger.domain.value_objects.exchange_rate import ExchangeRate
from ledger.domain.value_objects.money import Money
from ledger.domain.value_objects.rate_provenance import RateProvenance
from ledger.domain.value_objects.rounding_policy import RoundingPolicy

@dataclass(frozen=True, slots=True)
class FXExecutionTerms:
    """
    Immutable snapshot of the commercial terms of an FX execution.

    Structural validation is performed during construction.
    Economic pricing correctness is the responsibility of the pricing workflow.
    """

    source_amount: Money
    target_amount: Money
    reference_rate: ExchangeRate
    offered_rate: ExchangeRate
    spread: Decimal
    fee_amount: Money
    rounding_policy: RoundingPolicy
    pricing_policy_version: str
    rate_provenance: RateProvenance

    def __post_init__(self) -> None:
        # Stage 1: Validate all field types in declaration order.
        if not isinstance(self.source_amount, Money):
            raise InvalidAmountError(
                "Source amount must be a Money object"
            )

        if not isinstance(self.target_amount, Money):
            raise InvalidAmountError(
                "Target amount must be a Money object"
            )

        if not isinstance(self.reference_rate, ExchangeRate):
            raise InvalidQuoteError(
                "Reference rate must be an ExchangeRate object"
            )

        if not isinstance(self.offered_rate, ExchangeRate):
            raise InvalidQuoteError(
                "Offered rate must be an ExchangeRate object"
            )

        if not isinstance(self.spread, Decimal):
            raise InvalidQuoteError(
                "Spread must be a Decimal"
            )

        if not isinstance(self.fee_amount, Money):
            raise InvalidAmountError(
                "Fee amount must be a Money object"
            )

        if not isinstance(self.rounding_policy, RoundingPolicy):
            raise InvalidQuoteError(
                "Rounding policy must be a RoundingPolicy object"
            )

        if not isinstance(self.pricing_policy_version, str):
            raise InvalidQuoteError(
                "Pricing policy version must be a string"
            )

        if not isinstance(self.rate_provenance, RateProvenance):
            raise InvalidQuoteError(
                "Rate provenance must be a RateProvenance object"
            )

        # Stage 2: Validate individual values.
        self.source_amount.require_positive()
        self.target_amount.require_positive()

        if not self.spread.is_finite():
            raise InvalidQuoteError(
                "Spread must be finite"
            )

        if self.spread < Decimal("0") or self.spread >= Decimal("1"):
            raise InvalidQuoteError(
                "Spread must be greater than or equal to zero and strictly less than one"
            )
        
        self.fee_amount.require_non_negative()

        # Stage 3: Validate currency and rate-pair consistency.
        source_currency = self.source_amount.currency
        target_currency = self.target_amount.currency

        if source_currency == target_currency:
            raise CurrencyMismatchError(
                "Source and target currencies must differ"
            )

        if self.fee_amount.currency != source_currency:
            raise CurrencyMismatchError(
                "Fee currency must match source currency"
            )

        reference_base = self.reference_rate.base_currency
        reference_quote = self.reference_rate.quote_currency

        offered_base = self.offered_rate.base_currency
        offered_quote = self.offered_rate.quote_currency

        if (
            reference_base != offered_base
            or reference_quote != offered_quote
        ):
            raise CurrencyMismatchError(
                "Reference and offered rates must use the same currency pair"
            )

        if source_currency == reference_base:
            expected_target_currency = reference_quote
        elif source_currency == reference_quote:
            expected_target_currency = reference_base
        else:
            raise CurrencyMismatchError(
                "Source currency must belong to the exchange-rate pair"
            )

        if target_currency != expected_target_currency:
            raise CurrencyMismatchError(
                "Target currency must be the opposite side of the exchange-rate pair"
            )

        # Stage 4: Normalize and validate pricing policy version.
        normalized_version = self.pricing_policy_version.strip()

        if not normalized_version:
            raise InvalidQuoteError(
                "Pricing policy version cannot be empty"
            )

        object.__setattr__(
            self,
            "pricing_policy_version",
            normalized_version,
        )

        # Stage 5: Validate derived total source debit.
        # Discard the result; do not cache it.
        self.source_amount + self.fee_amount

    @property
    def total_source_debit(self) -> Money:
        """
        Return source amount plus explicit source-currency fee.
        """
        return self.source_amount + self.fee_amount