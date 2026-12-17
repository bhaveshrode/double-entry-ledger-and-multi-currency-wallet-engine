from ledger.domain.exceptions import InvalidCurrencyError

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import ClassVar


# Design decisions
# A currency is a Value Object because its identity is determined by its currency code and exponent.
# We will use:
# 1. @dataclass(frozen=True) for immutability
# 2. slots=True to avoid unnecessary instance dictionaries.
# 3. Three-letter uppercase currency codes.
# 4. A central registry for supported currencies.
# 5. Explicit currency exponent validation
# One important distinction: the registry below is the application's initial supported-currency registry, not a complete ISO-4217 database. Production currency definitions should be maintained against an authoritative ISO 4217 data source.
# Note: The currency registry is responsible for determining precision. Callers cannot arbitrarily redefine INR to have three decimal places.

@dataclass(frozen=True, slots=True)
class Currency:
    code: str
    exponent: int

    _REGISTRY: ClassVar[Mapping[str, int]] = MappingProxyType({
        "USD": 2,
        "EUR": 2,
        "INR": 2,
        "JPY": 0,
        "KWD": 3,
    })

    def __post_init__(self) -> None:
        if not isinstance(self.code, str):
            raise InvalidCurrencyError("Currency code must be a string")

        if len(self.code) != 3 or not self.code.isascii() or not self.code.isalpha():
            raise InvalidCurrencyError(
                "Currency code must contain exactly three ASCII letters"
            )

        normalized_code = self.code.upper()

        if normalized_code not in self._REGISTRY:
            raise InvalidCurrencyError(
                f"Unsupported currency: {normalized_code}"
            )

        if isinstance(self.exponent, bool) or not isinstance(self.exponent, int):
            raise InvalidCurrencyError(
                "Currency exponent must be an integer"
            )

        expected_exponent = self._REGISTRY[normalized_code]

        if self.exponent != expected_exponent:
            raise InvalidCurrencyError(
                f"Invalid exponent for {normalized_code}: "
                f"expected {expected_exponent}, got {self.exponent}"
            )

        object.__setattr__(self, "code", normalized_code)

    @classmethod
    def from_code(cls, code:str) -> "Currency":
        if not isinstance(code, str):
            raise InvalidCurrencyError("Currency code must be a string")

        normalized_code = code.upper()

        try:
            exponent = cls._REGISTRY[normalized_code]
        except KeyError as exc:
            raise InvalidCurrencyError(
                f"Unsupported currency: {normalized_code}"
            ) from exc

        return cls(
            code = normalized_code,
            exponent = exponent,
        )

    @classmethod
    def supported_codes(cls) -> tuple[str, ...]:
        return tuple(sorted(cls._REGISTRY))