from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

from ledger.domain.exceptions import InvalidQuoteError
from ledger.domain.value_objects.currency import Currency

# An exchange rate represents a directional relationship between two different currencies.
# For example:
# 1 USD = 84.50 INR
# Therefore:
# 1. Base currency = USD
# 2. Quoted currency = INR
# 3. Rate = 84.50
# Interpretation: one USD purchases 84.50 INR
#
# Design decisions:
# 1. Use Python Decimal, never float.
# 2. Require a strictly positive finite exchange rate.
# 3. Base and quote currencies must differ.
# 4. Preserve rate direction.
# 5. Do not automatically invert exchange rates.
# 
# Notice that inversion is explicit. This prevents accidental interpretation of an INR-per-USD rate as USD-per-INR.

# Significant digits used when calculating an inverted rate.
INVERSION_PRECISION = 50

@dataclass(frozen = True, slots = True)
class ExchangeRate:
    """
    Directional exchange rate.

    Example: 
        1 USD = 84.50 INR

    Inverted rates are finite Decimal approximations.
    The original rate is retained to prevent precision drift when reversing an inversion.
    """

    base_currency: Currency
    quote_currency: Currency
    rate: Decimal

    _inverse_source: tuple[
        Currency, 
        Currency, 
        Decimal,
    ] | None = field(
        default = None, 
        repr = False, 
        compare = False,
    )

    def __post_init__(self) -> None:
        if not isinstance(self.base_currency, Currency):
            raise InvalidQuoteError("Invalid base currency")

        if not isinstance(self.quote_currency, Currency):
            raise InvalidQuoteError("Invalid quote currency")

        if self.base_currency == self.quote_currency:
            raise InvalidQuoteError(
                "Base and quote currencies must differ"
            )

        if not isinstance(self.rate, Decimal):
            raise InvalidQuoteError("Exchange rate must use Decimal")

        if not self.rate.is_finite() or self.rate <= 0:
            raise InvalidQuoteError("Exchange rate must be positive and finite")

    @property
    def is_derived(self) -> bool:
        return self._inverse_source is not None

    def invert(self) -> "ExchangeRate":
        # Restore the original exact rate when reversing an inversion created by this object.
        if self._inverse_source is not None:
            original_base, original_quote, original_rate = (
                self._inverse_source
            )

            return ExchangeRate(
                base_currency = original_base,
                quote_currency = original_quote,
                rate = original_rate,
            )

        # Calculate a finite-precision reciprocal.
        with localcontext() as context:
            context.prec = INVERSION_PRECISION
            context.rounding = ROUND_HALF_EVEN

            inverted_rate = Decimal("1") / self.rate

        return ExchangeRate(
            base_currency = self.quote_currency,
            quote_currency = self.base_currency,
            rate = inverted_rate,
            _inverse_source = (
                self.base_currency,
                self.quote_currency,
                self.rate,
            ),
        )