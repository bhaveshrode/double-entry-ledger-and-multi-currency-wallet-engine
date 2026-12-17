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

@pytest.fixture
def usd():
    return Currency.from_code("USD")

@pytest.fixture
def inr():
    return Currency.from_code("INR")

def test_creates_valid_exchange_rate(usd, inr):
    rate = ExchangeRate(
        usd, inr, Decimal("84.50")
    )

    assert rate.rate == Decimal("84.50")
    assert not rate.is_derived

def test_rejects_zero_rate(usd, inr):
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(usd, inr, Decimal("0"))

def test_rejects_negative_rate(usd, inr):
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(usd, inr, Decimal("-1"))

def test_rejects_float_rate(usd, inr):
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(usd, inr, 84.50)

def test_rejects_infinite_rate(usd, inr):
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(usd, inr, Decimal("Infinity"))

def test_rejects_nan_rate(usd, inr):
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(usd, inr, Decimal("NaN"))

def test_rejects_same_currency(usd):
    with pytest.raises(InvalidQuoteError):
        ExchangeRate(usd, usd, Decimal("1"))

def test_inverts_exchange_rate(usd, inr):
    rate = ExchangeRate(
        usd, inr, Decimal("2"),
    )

    inverted = rate.invert()

    assert inverted.base_currency == inr
    assert inverted.quote_currency == usd
    assert inverted.rate == Decimal("0.5")
    assert inverted.is_derived

def test_inverts_repeating_decimal(usd, inr):
    rate = ExchangeRate(
        usd, inr, Decimal("3"),
    )

    inverted = rate.invert()

    assert inverted.rate == (
        Decimal("0." + "3" * 50)
    )

def test_double_inversion_restores_original_rate(usd, inr):
    original = ExchangeRate(
        usd, inr, Decimal("3"),
    )

    restored = original.invert().invert()

    assert restored.rate == original.rate
    assert restored.base_currency == original.base_currency
    assert restored.quote_currency == original.quote_currency
    assert not restored.is_derived

def test_preserves_high_precision_original_rate(usd, inr):
    original_rate = Decimal("84.123456789123456789")

    rate = ExchangeRate(
        usd, inr, original_rate
    )

    assert rate.rate == original_rate