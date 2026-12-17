from dataclasses import dataclass

from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAmountError,
)
from ledger.domain.value_objects.currency import Currency

# This is one of the most important domain objects.
# All monetary values are stored as integer minor units.
# For example: 
# Currency Human-readable amount Stored amount
# INR ₹100.50 10050
#
# Design decisions
# 1. Never accept Python float.
# 2. Reject bool, even though Python considers it as a subclass of int.
# 3. Allow zero and negative amounts when creating journal postings.
# 4. Require strictly positive amounts when creating journal postings.
# 5. Addition and subtraction require matching currencies.
# 6. Multiplication and division will be implemented later with explicit rounding semantics.
#
# Allowing negative money is useful for representing signed accounting adjustments. It does not mean negative journal posting amounts are permitted.

# PostgreSQL BIGINT supported range.
MIN_AMOUNT = -(2**63)
MAX_AMOUNT = 2**63 - 1

@dataclass(frozen = True, slots = True)
class Money:
    """
    Monetary value represented as integer minor units.

    Persistence policy:
        Amounts must fit PostgreSQL BIGINT.

    Supported range: -9,223,372,036,854,775,808 through 9,223,372,036,854,775,807

    Zero and negative values are permitted because Money also represents signed accounting adjustments.
    """

    amount: int
    currency: Currency

    def __post_init__(self) -> None:
        if isinstance(self.amount, bool) or not isinstance(self.amount, int):
            raise InvalidAmountError(
                "Money amount must be an integer in minor units"
            )

        if not MIN_AMOUNT <= self.amount <= MAX_AMOUNT:
            raise InvalidAmountError(
                f"Money amount must be between {MIN_AMOUNT} "
                f"and {MAX_AMOUNT} minor units"
            )

        if not isinstance(self.currency, Currency):
            raise InvalidAmountError(
                "Money requires a valid Currency object"
            )

    @classmethod
    def zero(cls, currency: Currency) -> "Money":
        return cls(amount = 0, currency = currency)

    @property
    def is_zero(self) -> bool:
        return self.amount == 0

    @property
    def is_positive(self) -> bool:
        return self.amount > 0

    @property
    def is_negative(self) -> bool:
        return self.amount < 0

    def require_positive(self) -> "Money":
        if self.amount <= 0:
            raise InvalidAmountError(
                "Amount must be strictly positive"
            )
        return self

    def require_non_negative(self) -> "Money":
        if self.amount < 0:
            raise InvalidAmountError(
                "Amount cannot be negative"
            )
        return self

    def _ensure_same_currency(self, other: "Money") -> None:
        if not isinstance(other, Money):
            raise TypeError("Operation requires another Money object")

        if self.currency != other.currency:
            raise CurrencyMismatchError(
                f"Cannot operate on {self.currency.code} and "
                f"{other.currency.code}"
            )

    def __add__(self, other: "Money") -> "Money":
        self._ensure_same_currency(other)

        return Money(
            amount = self.amount + other.amount,
            currency = self.currency,
        )

    def __sub__(self, other: "Money") -> "Money":
        self._ensure_same_currency(other)

        return Money(
            amount = self.amount - other.amount,
            currency = self.currency,
        )

    def __neg__(self) -> "Money":
        return Money(
            amount = -self.amount,
            currency = self.currency,
        )

    def __str__(self) -> str:
        sign = "-" if self.amount < 0 else ""
        absolute_amount = abs(self.amount)

        divisor = 10 ** self.currency.exponent
        major, minor = divmod(absolute_amount, divisor)

        if self.currency.exponent == 0:
            return f"{sign}{major} {self.currency.code}"

        minor_text = f"{minor:0{self.currency.exponent}d}"

        return (
            f"{sign}{major}.{minor_text} "
            f"{self.currency.code}"
        )