import pytest

from ledger.domain.exceptions import InvalidCurrencyError
from ledger.domain.value_objects.currency import Currency


@pytest.mark.parametrize(
    ("code", "exponent"),
    [
        ("INR", 2),
        ("USD", 2),
        ("EUR", 2),
        ("JPY", 0),
        ("KWD", 3),
    ],
)
def test_valid_currency(code: str, exponent: int) -> None:
    currency = Currency.from_code(code)

    assert currency.code == code
    assert currency.exponent == exponent

def test_currency_code_normalization() -> None:
    currency = Currency.from_code("inr")
    assert currency.code == "INR"

def test_invalid_currency_code() -> None:
    with pytest.raises(InvalidCurrencyError):
        Currency.from_code("XYZ")

def test_invalid_currency_exponent() -> None:
    with pytest.raises(InvalidCurrencyError):
        Currency(code="INR", exponent=3)

def test_currency_is_immutable() -> None:
    currency = Currency.from_code("INR")

    with pytest.raises(AttributeError):
        currency.exponent = 3

def test_boolean_exponent_is_rejected() -> None:
    with pytest.raises(InvalidCurrencyError):
        Currency(code="JPY", exponent=True)