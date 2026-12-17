
from dataclasses import dataclass
from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
)

from ledger.domain.exceptions import InvalidAmountError


SUPPORTED_ROUNDING_MODES = frozenset({
    ROUND_HALF_UP,
    ROUND_HALF_EVEN,
    ROUND_DOWN,
    ROUND_FLOOR,
})


@dataclass(frozen=True, slots=True)
class RoundingPolicy:
    """
    Defines explicit Decimal rounding behavior.

    Supported modes:
        ROUND_HALF_UP:
            Nearest value, ties away from zero.

        ROUND_HALF_EVEN:
            Nearest value, ties to even.

        ROUND_DOWN:
            Round toward zero.

        ROUND_FLOOR:
            Round toward negative infinity.

    Currency precision is supplied by the caller.
    """

    rounding_mode: str = ROUND_HALF_EVEN

    def __post_init__(self) -> None:
        if not isinstance(self.rounding_mode, str):
            raise InvalidAmountError(
                "Rounding mode must be a string"
            )

        if self.rounding_mode not in SUPPORTED_ROUNDING_MODES:
            raise InvalidAmountError(
                f"Unsupported rounding mode: {self.rounding_mode}"
            )

    def round(
        self,
        amount: Decimal,
        decimal_places: int,
    ) -> Decimal:

        if not isinstance(amount, Decimal):
            raise InvalidAmountError(
                "Amount must be a Decimal"
            )

        if not amount.is_finite():
            raise InvalidAmountError(
                "Amount must be finite"
            )

        if (
            isinstance(decimal_places, bool)
            or not isinstance(decimal_places, int)
            or decimal_places < 0
        ):
            raise InvalidAmountError(
                "Decimal places must be a non-negative integer"
            )

        try:
            quantum = Decimal("1").scaleb(-decimal_places)

            return amount.quantize(
                quantum,
                rounding=self.rounding_mode,
            )

        except InvalidOperation as exc:
            raise InvalidAmountError(
                "Amount exceeds supported rounding precision"
            ) from exc
