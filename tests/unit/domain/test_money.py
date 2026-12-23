import pytest

from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAmountError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.money import MAX_AMOUNT, MIN_AMOUNT, Money


@pytest.fixture
def inr() -> Currency:
    return Currency.from_code("INR")


@pytest.fixture
def usd() -> Currency:
    return Currency.from_code("USD")


def test_money_creation(inr: Currency) -> None:
    money = Money(10050, inr)

    assert money.amount == 10050
    assert money.currency == inr


@pytest.mark.parametrize("amount", [100.50, 10.25, True, False])
def test_invalid_amount(amount: object, inr: Currency) -> None:
    with pytest.raises(InvalidAmountError):
        Money(amount, inr)  # type: ignore[arg-type]


def test_money_addition(inr: Currency) -> None:
    first = Money(10000, inr)
    second = Money(5000, inr)

    result = first + second

    assert result.amount == 15000


def test_money_subtraction(inr: Currency) -> None:
    first = Money(10000, inr)
    second = Money(3000, inr)

    result = first - second

    assert result.amount == 7000


def test_negative_money_is_supported(inr: Currency) -> None:
    money = Money(-500, inr)

    assert money.is_negative


def test_zero_money(inr: Currency) -> None:
    money = Money.zero(inr)

    assert money.amount == 0
    assert money.is_zero


def test_currency_mismatch_on_addition(
    inr: Currency,
    usd: Currency,
) -> None:
    with pytest.raises(CurrencyMismatchError):
        Money(1000, inr) + Money(1000, usd)


def test_currency_mismatch_on_subtraction(
    inr: Currency,
    usd: Currency,
) -> None:
    with pytest.raises(CurrencyMismatchError):
        Money(1000, inr) - Money(500, usd)


def test_positive_validation(inr: Currency) -> None:
    Money(100, inr).require_positive()

    with pytest.raises(InvalidAmountError):
        Money(0, inr).require_positive()


def test_non_negative_validation(inr: Currency) -> None:
    Money(0, inr).require_non_negative()

    with pytest.raises(InvalidAmountError):
        Money(-100, inr).require_non_negative()


def test_money_formatting(inr: Currency) -> None:
    assert str(Money(10050, inr)) == "100.50 INR"


def test_zero_decimal_currency_formatting() -> None:
    jpy = Currency.from_code("JPY")

    assert str(Money(500, jpy)) == "500 JPY"


def test_money_is_immutable(inr: Currency) -> None:
    money = Money(1000, inr)

    with pytest.raises(AttributeError):
        money.amount = 2000  # type: ignore[misc]


def test_accepts_maximum_bigint_amount(usd):
    money = Money(MAX_AMOUNT, usd)
    assert money.amount == MAX_AMOUNT


def test_accepts_minimum_bigint_amount(usd):
    money = Money(MIN_AMOUNT, usd)
    assert money.amount == MIN_AMOUNT


def test_rejects_amount_above_bigint_range(usd):
    with pytest.raises(InvalidAmountError):
        Money(MAX_AMOUNT + 1, usd)


def test_rejects_amount_below_bigint_range(usd):
    with pytest.raises(InvalidAmountError):
        Money(MIN_AMOUNT - 1, usd)


@pytest.mark.parametrize("amount", [True, False, 1.5, "100"])
def test_rejects_non_integer_amounts(usd, amount):
    with pytest.raises(InvalidAmountError):
        Money(amount, usd)


def test_addition_overflow_is_rejected(usd):
    money = Money(MAX_AMOUNT, usd)

    with pytest.raises(InvalidAmountError):
        money + Money(1, usd)


def test_subtraction_overflow_is_rejected(usd):
    money = Money(MIN_AMOUNT, usd)

    with pytest.raises(InvalidAmountError):
        money - Money(1, usd)


def test_negation_overflow_is_rejected(usd):
    money = Money(MIN_AMOUNT, usd)

    with pytest.raises(InvalidAmountError):
        -money
