from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN

import pytest

from ledger.domain.value_objects.rounding_policy import RoundingPolicy
from ledger.domain.exceptions import InvalidAmountError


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

def test_rounds_by_jpy_without_decimal_places():
    policy = RoundingPolicy(ROUND_HALF_UP)

    result = policy.round(
        Decimal("1.2345"),
        3,
    )

    assert result == Decimal("1.235")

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