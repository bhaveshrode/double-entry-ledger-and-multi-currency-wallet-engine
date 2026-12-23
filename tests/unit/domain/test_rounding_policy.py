from decimal import (
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    Decimal,
)

import pytest

from ledger.domain.exceptions import InvalidAmountError
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.rounding_policy import RoundingPolicy


@pytest.mark.parametrize(
    "value, expected",
    [
        ("1.235", "1.24"),
        ("1.245", "1.25"),
        ("-1.235", "-1.24"),
        ("-1.245", "-1.25"),
    ],
)
def test_round_half_up(value, expected):
    policy = RoundingPolicy(ROUND_HALF_UP)

    result = policy.round(
        Decimal(value),
        2,
    )

    assert result == Decimal(expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("1.235", "1.24"),
        ("1.245", "1.24"),
        ("-1.235", "-1.24"),
        ("-1.245", "-1.24"),
    ],
)
def test_round_half_even(value, expected):
    policy = RoundingPolicy(ROUND_HALF_EVEN)

    result = policy.round(
        Decimal(value),
        2,
    )

    assert result == Decimal(expected)


def test_rounds_jpy_to_zero_decimal_places():
    currency = Currency.from_code("JPY")
    policy = RoundingPolicy(ROUND_HALF_UP)

    result = policy.round(
        Decimal("123.5"),
        currency.exponent,
    )

    assert result == Decimal("124")


def test_rejects_float():
    policy = RoundingPolicy()

    with pytest.raises(InvalidAmountError):
        policy.round(1.235, 2)


def test_rejects_negative_decimal_places():
    policy = RoundingPolicy()

    with pytest.raises(InvalidAmountError):
        policy.round(Decimal("1.25"), -1)


def test_rejects_invalid_rounding_mode():
    with pytest.raises(InvalidAmountError):
        RoundingPolicy("INVALID")


@pytest.mark.parametrize(
    ("mode", "value", "expected"),
    [
        (ROUND_HALF_UP, "1.235", "1.24"),
        (ROUND_HALF_UP, "1.245", "1.25"),
        (ROUND_HALF_UP, "-1.235", "-1.24"),
        (ROUND_HALF_UP, "-1.245", "-1.25"),
        (ROUND_HALF_EVEN, "1.235", "1.24"),
        (ROUND_HALF_EVEN, "1.245", "1.24"),
        (ROUND_HALF_EVEN, "-1.235", "-1.24"),
        (ROUND_HALF_EVEN, "-1.245", "-1.24"),
        (ROUND_DOWN, "1.239", "1.23"),
        (ROUND_DOWN, "-1.239", "-1.23"),
        (ROUND_FLOOR, "1.239", "1.23"),
        (ROUND_FLOOR, "-1.239", "-1.24"),
    ],
)
def test_rounding_modes(mode, value, expected):
    policy = RoundingPolicy(mode)

    result = policy.round(
        Decimal(value),
        2,
    )

    assert result == Decimal(expected)


def test_rejects_amount_exceeding_decimal_context():
    policy = RoundingPolicy(ROUND_HALF_EVEN)

    with pytest.raises(InvalidAmountError):
        policy.round(
            Decimal("1e100"),
            2,
        )


@pytest.mark.parametrize(
    "rounding_mode",
    [
        [],
        {},
        None,
        123,
        True,
    ],
)
def test_rejects_non_string_rounding_mode(rounding_mode):
    with pytest.raises(
        InvalidAmountError,
        match="Rounding mode must be a string",
    ):
        RoundingPolicy(rounding_mode)


def test_rejects_unsupported_string_rounding_mode():
    with pytest.raises(
        InvalidAmountError,
        match="Unsupported rounding mode",
    ):
        RoundingPolicy("INVALID")
