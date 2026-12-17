from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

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
    Directional exchange rate between two currencies.

    Rate interpretation:
        1 base currency = rate quote currency.

    Example: 
        1 USD = 84.50 INR

    Design decisions:
    1. Exchange rates use Decimal, never float.
    2. Rates must be positive and finite.
    3. Base and quote currencies must differ.
    4. Inversion uses 50 significant digits.
    5. Inverted rates are finite-precision approximations.
    6. No inversion history is stored in this value object.

    Inverting an inverted rate may not reproduce the original rate exactly because the first inversion is approximate.
    """

    base_currency: Currency
    quote_currency: Currency
    rate: Decimal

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

    def invert(self) -> "ExchangeRate":
        with localcontext() as context:
            context.prec = INVERSION_PRECISION
            context.rounding = ROUND_HALF_EVEN

            inverted_rate = Decimal("1") / self.rate

        return ExchangeRate(
            base_currency=self.quote_currency,
            quote_currency=self.base_currency,
            rate=inverted_rate,
        )