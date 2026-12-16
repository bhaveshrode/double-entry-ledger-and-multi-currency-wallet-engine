from decimal import Decimal

import pytest

from ledger.domain.value_objects.rounding_policy import RoundingPolicy


@pytest.mark.parametrize(
    ("policy", "expected"),
    [
        (RoundingPolicy.HALF_UP, Decimal("10.56")),
        (RoundingPolicy.HALF_EVEN, Decimal("10.56")),
        (RoundingPolicy.DOWN, Decimal("10.55")),
        (RoundingPolicy.FLOOR, Decimal("10.55")),
    ],
)
def test_rounding_policies(
    policy: RoundingPolicy,
    expected: Decimal,
) -> None:
    result = Decimal("10.555").quantize(
        Decimal("0.01"),
        rounding=policy.decimal_rounding_mode,
    )

    assert result == expected

def test_half_even_rounding() -> None:
    result = Decimal("10.545").quantize(
        Decimal("0.01"),
        rounding=RoundingPolicy.HALF_EVEN.decimal_rounding_mode,
    )

    assert result == Decimal("10.54")

def test_round_down_negative_value() -> None:
    result = Decimal("-10.559").quantize(
        Decimal("0.01"),
        rounding=RoundingPolicy.DOWN.decimal_rounding_mode,
    )

    assert result == Decimal("-10.55")

def test_floor_negative_value() -> None:
    result = Decimal("-10.551").quantize(
        Decimal("0.01"),
        rounding=RoundingPolicy.FLOOR.decimal_rounding_mode,
    )

    assert result == Decimal("-10.56")