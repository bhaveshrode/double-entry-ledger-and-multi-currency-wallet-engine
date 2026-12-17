from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP, InvalidOperation

from ledger.domain.exceptions import InvalidAmountError

# FX calculations frequently produce fractional minor units.
# For example: 
# 100 USD * 84.5075 = 8450.75 INR
# If the target currency has two decimal places, the result must be rounded to an integer number of paise.
# Policy Behavior
# ROUND_HALF_UP Half rounds away from zero
# ROUND_HALF_EVEN Half rounds to nearest even
# ROUND_DOWN Rounds toward zero
# ROUND_FLOOR Rounds toward negative infinity
# Important: Rounding policy selection should eventually be part of the FX business configuration, not something individual API requests can arbitrarily choose.

@dataclass(frozen = True, slots = True)
class RoundingPolicy:
    """
    Explicit monetary rounding policy.

    Supported policies:
        ROUND_HALF_UP
        ROUND_HALF_EVEN

    Currency precision is supplied by the caller.
    """

    rounding_mode: str = ROUND_HALF_EVEN

    def __post_init__(self) -> None:
        supported_modes = {
            ROUND_HALF_EVEN,
            ROUND_HALF_UP,
        }

        if self.rounding_mode not in supported_modes:
            raise InvalidAmountError("Unsupported rounding mode")

    def round(
        self,
        amount: Decimal,
        decimal_places: int,
    ) -> Decimal:
        if not isinstance(amount, Decimal):
            raise InvalidAmountError("Amount must be a Decimal")

        if not amount.is_finite():
            raise InvalidAmountError("Amount must be finite")

        if (
            isinstance(decimal_places, bool)
            or not isinstance(decimal_places, int)
            or decimal_places < 0
        ): 
            raise InvalidAmountError("Decimal places must be a non-negative integer")

        quantum = Decimal("1").scaleb(-decimal_places)

        return amount.quantize(
            quantum,
            rounding = self.rounding_mode,
        )