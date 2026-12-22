from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

import pytest

from ledger.domain.enums.rate_source_type import RateSourceType
from ledger.domain.exceptions import (
    CurrencyMismatchError,
    InvalidAmountError,
    InvalidQuoteError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.exchange_rate import ExchangeRate
from ledger.domain.value_objects.fx_execution_terms import FXExecutionTerms
from ledger.domain.value_objects.money import MAX_AMOUNT, Money
from ledger.domain.value_objects.rate_provenance import RateProvenance
from ledger.domain.value_objects.rounding_policy import RoundingPolicy

@pytest.fixture
def usd():
    return Currency.from_code("USD")

@pytest.fixture
def inr():
    return Currency.from_code("INR")

@pytest.fixture
def retrieved_at():
    return datetime(
        2026, 12, 20, 12, 0, tzinfo=timezone.utc
    )

@pytest.fixture
def provenance(retrieved_at):
    return RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observation_id="observation_123",
        retrieved_at=retrieved_at,
    )

@pytest.fixture
def terms_values(usd, inr, provenance):
    return {
        "source_amount": Money(10000, usd),
        "target_amount": Money(845000, inr),
        "reference_rate": ExchangeRate(
            usd, inr, Decimal("84.50")
        ),
        "offered_rate": ExchangeRate(
            usd, inr, Decimal("84.0775")
        ),
        "spread": Decimal("0.005"),
        "fee_amount": Money(100, usd),
        "rounding_policy": RoundingPolicy(),
        "pricing_policy_version": "pricing-v1",
        "rate_provenance": provenance,
    }

@pytest.fixture
def make_terms(terms_values):
    def factory(**overrides):
        values = terms_values.copy()
        values.update(overrides)
        return FXExecutionTerms(**values)

    return factory


# Construction
def test_valid_fx_execution_terms(make_terms):
    result = make_terms()

    assert result.source_amount == Money(
        10000, result.source_amount.currency
    )
    assert result.target_amount == Money(
        845000, result.target_amount.currency
    )
    assert result.spread == Decimal("0.005")
    assert result.pricing_policy_version == "pricing-v1"

def test_total_source_debit(make_terms, usd):
    result = make_terms()

    assert result.total_source_debit == Money(10100, usd)

def test_total_source_debit_is_derived(make_terms, usd):
    result = make_terms()

    assert result.total_source_debit == (
        result.source_amount + result.fee_amount
    )


# Field type validation
@pytest.mark.parametrize(
    "field,value,expected_exception",
    [
        ("source_amount", None, InvalidAmountError),
        ("target_amount", None, InvalidAmountError),
        ("reference_rate", None, InvalidQuoteError),
        ("offered_rate", None, InvalidQuoteError),
        ("spread", 0.005, InvalidQuoteError),
        ("fee_amount", None, InvalidAmountError),
        ("rounding_policy", None, InvalidQuoteError),
        ("pricing_policy_version", 123, InvalidQuoteError),
        ("rate_provenance", None, InvalidQuoteError),
    ],
)
def test_invalid_field_types_rejected(
    make_terms,
    field,
    value,
    expected_exception,
):
    with pytest.raises(expected_exception):
        make_terms(**{field: value})

def test_field_type_validation_precedes_value_validation(
    make_terms,
):
    from ledger.domain.enums.rate_source_type import RateSourceType

    with pytest.raises(InvalidQuoteError):
        make_terms(
            source_amount=Money(
                0,
                Currency.from_code("USD"),
            ),
            rate_provenance=None,
        )

def test_all_field_types_are_checked_before_spread_finiteness(
    make_terms,
):
    with pytest.raises(InvalidQuoteError):
        make_terms(
            spread=Decimal("NaN"),
            rate_provenance=None,
        )

def test_first_invalid_field_type_in_declaration_order_wins(
    make_terms,
):
    with pytest.raises(InvalidAmountError):
        make_terms(
            source_amount=None,
            target_amount=None,
            reference_rate=None,
        )


# Source and target amount validation
@pytest.mark.parametrize(
    "amount",
    [
        0,
        -1,
    ],
)
def test_non_positive_source_amount_rejected(
    make_terms,
    usd,
    amount,
):
    with pytest.raises(InvalidAmountError):
        make_terms(
            source_amount=Money(amount, usd)
        )

@pytest.mark.parametrize(
    "amount",
    [
        0,
        -1,
    ],
)
def test_non_positive_target_amount_rejected(
    make_terms,
    inr,
    amount,
):
    with pytest.raises(InvalidAmountError):
        make_terms(
            target_amount=Money(amount, inr)
        )


# Spread validation
@pytest.mark.parametrize(
    "spread",
    [
        0.005,
        1,
        True,
        "0.005",
        None,
    ],
)
def test_invalid_spread_types_rejected(
    make_terms,
    spread,
):
    with pytest.raises(InvalidQuoteError):
        make_terms(spread=spread)

@pytest.mark.parametrize(
    "spread",
    [
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_non_finite_spread_rejected(
    make_terms,
    spread,
):
    with pytest.raises(InvalidQuoteError):
        make_terms(spread=spread)

@pytest.mark.parametrize(
    "spread",
    [
        Decimal("-0.001"),
        Decimal("1"),
        Decimal("1.001"),
    ],
)
def test_out_of_range_spread_rejected(
    make_terms,
    spread,
):
    with pytest.raises(InvalidQuoteError):
        make_terms(spread=spread)

@pytest.mark.parametrize(
    "spread",
    [
        Decimal("0"),
        Decimal("0.005"),
        Decimal("0.999999"),
    ],
)
def test_valid_spread_accepted(
    make_terms,
    spread,
):
    result = make_terms(spread=spread)

    assert result.spread == spread


# Fee validation
def test_negative_fee_rejected(make_terms, usd):
    with pytest.raises(InvalidAmountError):
        make_terms(
            fee_amount=Money(-1, usd)
        )

def test_zero_fee_accepted(make_terms, usd):
    result = make_terms(
        fee_amount=Money(0, usd)
    )

    assert result.fee_amount == Money(0, usd)
    assert result.total_source_debit == result.source_amount


# Currency and rate-pair consistency
def test_same_source_and_target_currency_rejected(
    make_terms,
    usd,
):
    with pytest.raises(CurrencyMismatchError):
        make_terms(
            target_amount=Money(845000, usd)
        )

def test_fee_currency_must_match_source_currency(
    make_terms,
    inr,
):
    with pytest.raises(CurrencyMismatchError):
        make_terms(
            fee_amount=Money(100, inr)
        )

def test_reference_and_offered_rate_pairs_must_match(
    make_terms,
    usd,
    inr,
):
    with pytest.raises(CurrencyMismatchError):
        make_terms(
            offered_rate=ExchangeRate(
                inr,
                usd,
                Decimal("0.011"),
            )
        )

def test_source_currency_must_belong_to_rate_pair(
    make_terms,
    inr,
):
    eur = Currency.from_code("EUR")

    with pytest.raises(CurrencyMismatchError):
        make_terms(
            source_amount=Money(10000, eur),
            fee_amount=Money(100, eur),
        )

def test_target_currency_must_be_opposite_rate_currency(
    make_terms,
):
    eur = Currency.from_code("EUR")

    with pytest.raises(CurrencyMismatchError):
        make_terms(
            target_amount=Money(845000, eur)
        )

def test_reverse_conversion_direction_is_valid(
    make_terms,
    usd,
    inr,
):
    result = make_terms(
        source_amount=Money(845000, inr),
        target_amount=Money(10000, usd),
        fee_amount=Money(100, inr),
    )

    assert result.source_amount.currency == inr
    assert result.target_amount.currency == usd
    assert result.reference_rate.base_currency == usd
    assert result.reference_rate.quote_currency == inr


# Pricing policy version
@pytest.mark.parametrize(
    "version",
    [
        "",
        " ",
        "   ",
    ],
)
def test_empty_pricing_policy_version_rejected(
    make_terms,
    version,
):
    with pytest.raises(InvalidQuoteError):
        make_terms(pricing_policy_version=version)

def test_pricing_policy_version_is_trimmed(make_terms):
    result = make_terms(
        pricing_policy_version="  pricing-v2  "
    )

    assert result.pricing_policy_version == "pricing-v2"


# Derived amount overflow
def test_source_amount_plus_fee_overflow_rejected(
    make_terms,
    usd,
):
    with pytest.raises(InvalidAmountError):
        make_terms(
            source_amount=Money(MAX_AMOUNT, usd),
            fee_amount=Money(1, usd),
        )


# Immutability and slots
def test_fx_execution_terms_is_immutable(make_terms):
    result = make_terms()

    with pytest.raises(FrozenInstanceError):
        result.spread = Decimal("0.01")

def test_fx_execution_terms_has_no_instance_dictionary(
    make_terms,
):
    result = make_terms()

    assert not hasattr(result, "__dict__")


# Equality and hashing
def test_equal_terms_have_equal_hashes(make_terms):
    first = make_terms()
    second = make_terms()

    assert first == second
    assert hash(first) == hash(second)

@pytest.mark.parametrize(
    "field,change",
    [
        (
            "source_amount",
            lambda value: Money(
                value.amount + 1,
                value.currency,
            ),
        ),
        (
            "target_amount",
            lambda value: Money(
                value.amount + 1,
                value.currency,
            ),
        ),
        (
            "reference_rate",
            lambda value: ExchangeRate(
                value.base_currency,
                value.quote_currency,
                value.rate + Decimal("0.01"),
            ),
        ),
        (
            "offered_rate",
            lambda value: ExchangeRate(
                value.base_currency,
                value.quote_currency,
                value.rate + Decimal("0.01"),
            ),
        ),
        (
            "spread",
            lambda value: value + Decimal("0.001"),
        ),
        (
            "fee_amount",
            lambda value: Money(
                value.amount + 1,
                value.currency,
            ),
        ),
        (
            "rounding_policy",
            lambda value: RoundingPolicy(ROUND_HALF_UP),
        ),
        (
            "pricing_policy_version",
            lambda value: "pricing-v2",
        ),
        (
            "rate_provenance",
            lambda value: RateProvenance(
                source_type=value.source_type,
                source_id="provider_b",
                observation_id=value.observation_id,
                observed_at=value.observed_at,
                retrieved_at=value.retrieved_at,
            ),
        ),
    ],
)
def test_different_field_values_produce_unequal_terms(
    make_terms,
    terms_values,
    field,
    change,
):
    first = make_terms()

    changed_value = change(terms_values[field])
    second = make_terms(**{field: changed_value})

    assert first != second


# Systematic type-precedence coverage
@pytest.mark.parametrize(
    "first_invalid_field,expected_exception",
    [
        ("source_amount", InvalidAmountError),
        ("target_amount", InvalidAmountError),
        ("reference_rate", InvalidQuoteError),
        ("offered_rate", InvalidQuoteError),
        ("spread", InvalidQuoteError),
        ("fee_amount", InvalidAmountError),
        ("rounding_policy", InvalidQuoteError),
        ("pricing_policy_version", InvalidQuoteError),
        ("rate_provenance", InvalidQuoteError),
    ],
)
def test_field_type_validation_follows_declaration_order(
    make_terms,
    terms_values,
    first_invalid_field,
    expected_exception,
):
    invalid_values = {
        "source_amount": None,
        "target_amount": None,
        "reference_rate": None,
        "offered_rate": None,
        "spread": 0.005,
        "fee_amount": None,
        "rounding_policy": None,
        "pricing_policy_version": 123,
        "rate_provenance": None,
    }

    field_order = list(terms_values)
    first_index = field_order.index(first_invalid_field)

    overrides = {
        field: invalid_values[field]
        for field in field_order[first_index:]
    }

    with pytest.raises(expected_exception):
        make_terms(**overrides)


# Missing required constructor arguments
@pytest.mark.parametrize(
    "missing_field",
    [
        "source_amount",
        "target_amount",
        "reference_rate",
        "offered_rate",
        "spread",
        "fee_amount",
        "rounding_policy",
        "pricing_policy_version",
        "rate_provenance",
    ],
)
def test_all_constructor_fields_are_required(
    terms_values,
    missing_field,
):
    values = terms_values.copy()
    values.pop(missing_field)

    with pytest.raises(TypeError):
        FXExecutionTerms(**values)


# Fee and BIGINT boundary cases
def test_maximum_source_amount_with_zero_fee_is_valid(
    make_terms,
    usd,
):
    result = make_terms(
        source_amount=Money(MAX_AMOUNT, usd),
        fee_amount=Money(0, usd),
    )

    assert result.total_source_debit == Money(MAX_AMOUNT, usd)

def test_maximum_valid_source_debit_is_accepted(
    make_terms,
    usd,
):
    result = make_terms(
        source_amount=Money(MAX_AMOUNT - 1, usd),
        fee_amount=Money(1, usd),
    )

    assert result.total_source_debit == Money(MAX_AMOUNT, usd)


# Repeated derived-property access
def test_total_source_debit_is_recomputed_on_each_access(
    make_terms,
):
    result = make_terms()

    first = result.total_source_debit
    second = result.total_source_debit

    assert first == second
    assert first is not second


# Reconstruction through the normal constructor
def test_terms_can_be_reconstructed_through_normal_constructor(
    make_terms,
):
    original = make_terms()

    reconstructed = FXExecutionTerms(
        source_amount=original.source_amount,
        target_amount=original.target_amount,
        reference_rate=original.reference_rate,
        offered_rate=original.offered_rate,
        spread=original.spread,
        fee_amount=original.fee_amount,
        rounding_policy=original.rounding_policy,
        pricing_policy_version=original.pricing_policy_version,
        rate_provenance=original.rate_provenance,
    )

    assert reconstructed == original
    assert hash(reconstructed) == hash(original)

@pytest.mark.parametrize(
    "field,invalid_value,expected_exception",
    [
        ("target_amount", None, InvalidAmountError),
        ("reference_rate", None, InvalidQuoteError),
        ("offered_rate", None, InvalidQuoteError),
        ("spread", 0.005, InvalidQuoteError),
        ("fee_amount", None, InvalidAmountError),
        ("rounding_policy", None, InvalidQuoteError),
        ("pricing_policy_version", 123, InvalidQuoteError),
        ("rate_provenance", None, InvalidQuoteError),
    ],
)
def test_later_field_type_validation_precedes_source_value_validation(
    make_terms,
    usd,
    field,
    invalid_value,
    expected_exception,
):
    with pytest.raises(expected_exception):
        make_terms(
            source_amount=Money(0, usd),
            **{field: invalid_value},
        )