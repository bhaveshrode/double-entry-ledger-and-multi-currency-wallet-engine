from decimal import Decimal

import pytest

from ledger.domain.exceptions import InvalidQuoteError
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.exchange_rate import ExchangeRate


def test_valid_exchange_rate() -> None:
    rate = ExchangeRate(
        Currency.from_code("USD"),
        Currency.from_code("INR"),
        Decimal("84.50"),
    )

    assert rate.rate == Decimal("84.50")

@pytest.mark.parametrize(
    "rate",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_invalid_exchange_rate(rate: Decimal) -> None:
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(
            Currency.from_code("USD"),
            Currency.from_code("INR"),
            rate,
        )

def test_same_currency_pair_rejected() -> None:
    usd = Currency.from_code("USD")

    with pytest.raises(InvalidQuoteError):
        ExchangeRate(usd, usd, Decimal("1"))

def test_float_exchange_rate_rejected() -> None:
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(
            Currency.from_code("USD"),
            Currency.from_code("INR"),
            84.50,  # type: ignore[arg-type]
        )

def test_exchange_rate_inversion() -> None:
    rate = ExchangeRate(
        Currency.from_code("USD"),
        Currency.from_code("INR"),
        Decimal("2"),
    )

    inverse = rate.invert()

    assert inverse.base_currency.code == "INR"
    assert inverse.quote_currency.code == "USD"
    assert inverse.rate == Decimal("0.5")