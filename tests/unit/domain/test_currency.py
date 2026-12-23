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


def test_currency_precision_remains_unchanged():
    assert Currency._REGISTRY["USD"] == 2
    assert Currency._REGISTRY["EUR"] == 2
    assert Currency._REGISTRY["INR"] == 2
    assert Currency._REGISTRY["JPY"] == 0
    assert Currency._REGISTRY["KWD"] == 3


def test_currency_registry_has_no_mutable_backing_attribute():
    assert not hasattr(Currency, "_SUPPORTED")


def test_currency_registry_is_immutable():
    with pytest.raises(TypeError):
        Currency._REGISTRY["INR"] = 3

    assert Currency.from_code("INR").exponent == 2
