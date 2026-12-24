from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from ledger.domain.entities.fx_quote import FXQuote
from ledger.domain.enums.fx_quote_status import FXQuoteStatus
from ledger.domain.exceptions import (
    InvalidQuoteError,
    QuoteAlreadyConsumedError,
    QuoteExpiredError,
)
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.exchange_rate import ExchangeRate
from ledger.domain.value_objects.fx_execution_terms import FXExecutionTerms
from ledger.domain.value_objects.money import Money
from ledger.domain.value_objects.rate_provenance import RateProvenance, RateSourceType
from ledger.domain.value_objects.rounding_policy import RoundingPolicy


# FXExecutionTerms fixtures
@pytest.fixture
def usd():
    return Currency.from_code("USD")


@pytest.fixture
def inr():
    return Currency.from_code("INR")


@pytest.fixture
def provenance():
    return RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observation_id="observation_123",
        retrieved_at=datetime(2026, 12, 20, 12, 0, tzinfo=UTC),
    )


@pytest.fixture
def term_values(usd, inr, provenance):
    return {
        "source_amount": Money(10000, usd),
        "target_amount": Money(8450000, inr),
        "reference_rate": ExchangeRate(usd, inr, Decimal("84.50")),
        "offered_rate": ExchangeRate(usd, inr, Decimal("84.0775")),
        "spread": Decimal("0.005"),
        "fee_amount": Money(100, usd),
        "rounding_policy": RoundingPolicy(),
        "pricing_policy_version": "pricing-v1",
        "rate_provenance": provenance,
    }


@pytest.fixture
def make_terms(term_values):
    def factory(**overrides):
        values = term_values.copy()
        values.update(overrides)
        return FXExecutionTerms(**values)

    return factory


# FXQuote fixtures
@pytest.fixture
def quote_values(make_terms):
    created_at = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)

    return {
        "id": uuid4(),
        "customer_id": uuid4(),
        "source_account_id": uuid4(),
        "execution_terms": make_terms(),
        "created_at": created_at,
        "expires_at": created_at + timedelta(minutes=5),
    }


@pytest.fixture
def make_quote(quote_values):
    def factory(**overrides):
        values = quote_values.copy()
        values.update(overrides)
        return FXQuote(**values)

    return factory


# FXQuote construction
def test_fx_quote_creation(quote_values):
    quote = FXQuote(**quote_values)

    assert quote.id == quote_values["id"]
    assert quote.customer_id == quote_values["customer_id"]
    assert quote.source_account_id == quote_values["source_account_id"]
    assert quote.created_at == quote_values["created_at"]
    assert quote.expires_at == quote_values["expires_at"]


def test_default_quote_status_is_active(make_quote):
    quote = make_quote()

    assert quote.status == FXQuoteStatus.ACTIVE


def test_initial_consumed_at_is_none(make_quote):
    quote = make_quote()

    assert quote.consumed_at is None


def test_initial_expired_at_is_none(make_quote):
    quote = make_quote()

    assert quote.expired_at is None


# Identifier validation
@pytest.mark.parametrize(
    "field",
    ["id", "customer_id", "source_account_id"],
)
def test_reject_non_uuid_identifiers(
    make_quote,
    field,
):
    with pytest.raises(InvalidQuoteError):
        make_quote(**{field: "not-a-uuid"})


# Execution terms validation
def test_reject_invalid_execution_terms(make_quote):
    with pytest.raises(InvalidQuoteError):
        make_quote(execution_terms=object())


# Timestamp validation
@pytest.mark.parametrize(
    "field",
    ["created_at", "expires_at"],
)
def test_reject_non_datetime_timestamps(
    make_quote,
    field,
):
    with pytest.raises(InvalidQuoteError):
        make_quote(**{field: "not-a-datetime"})


@pytest.mark.parametrize(
    "field",
    ["created_at", "expires_at"],
)
def test_reject_naive_datetime_timestamps(
    make_quote,
    field,
):
    with pytest.raises(InvalidQuoteError):
        make_quote(**{field: datetime(2026, 12, 22, 10, 0)})


def test_expiry_must_be_later_than_creation(make_quote):
    quote = make_quote()

    with pytest.raises(InvalidQuoteError):
        make_quote(expires_at=quote.created_at)


def test_expiry_cannot_precede_creation(make_quote):
    quote = make_quote()

    with pytest.raises(InvalidQuoteError):
        make_quote(expires_at=quote.created_at - timedelta(seconds=1))


def test_creation_timestamp_is_normalized_to_utc(make_quote):
    offset = timezone(timedelta(hours=5, minutes=30))

    quote = make_quote(
        created_at=datetime(2026, 12, 22, 15, 30, tzinfo=offset),
        expires_at=datetime(2026, 12, 22, 15, 35, tzinfo=offset),
    )

    assert quote.created_at == datetime(2026, 12, 22, 10, 0, tzinfo=UTC)
    assert quote.created_at.tzinfo == UTC


def test_expiry_timestamp_is_normalized_to_utc(make_quote):
    offset = timezone(timedelta(hours=5, minutes=30))

    quote = make_quote(
        created_at=datetime(2026, 12, 22, 10, 0, tzinfo=UTC),
        expires_at=datetime(2026, 12, 22, 15, 35, tzinfo=offset),
    )

    assert quote.expires_at == datetime(2026, 12, 22, 10, 5, tzinfo=UTC)
    assert quote.expires_at.tzinfo == UTC


# Immutability and slots
def test_fx_quote_fields_are_immutable(make_quote):
    quote = make_quote()

    with pytest.raises(FrozenInstanceError):
        quote.customer_id = uuid4()


def test_fx_quote_identity_is_immutable(make_quote):
    quote = make_quote()

    with pytest.raises(FrozenInstanceError):
        quote.id = uuid4()


def test_fx_quote_has_no_instance_dictionary(make_quote):
    quote = make_quote()

    assert not hasattr(quote, "__dict__")


# Entity identity equality
def test_quotes_with_same_id_are_equal(quote_values):
    first = FXQuote(**quote_values)
    second = FXQuote(**quote_values.copy())

    assert first == second


def test_quotes_with_same_id_and_different_terms_are_equal(
    quote_values,
    make_terms,
):
    first = FXQuote(**quote_values)

    changed_values = quote_values.copy()
    changed_values["execution_terms"] = make_terms(pricing_policy_version="pricing-v2")

    second = FXQuote(**changed_values)

    assert first == second


def test_quotes_with_different_ids_are_not_equal(quote_values):
    first = FXQuote(**quote_values)

    changed_values = quote_values.copy()
    changed_values["id"] = uuid4()

    second = FXQuote(**changed_values)

    assert first != second


def test_quote_is_not_equal_to_non_quote_object(make_quote):
    quote = make_quote()

    assert quote.__eq__(object()) is NotImplemented
    assert quote != object()


# Identity hashing
def test_equal_quotes_have_equal_hashes(quote_values):
    first = FXQuote(**quote_values)
    second = FXQuote(**quote_values.copy())

    assert first == second
    assert hash(first) == hash(second)


def test_quotes_with_same_id_have_same_hash(
    quote_values,
    make_terms,
):
    first = FXQuote(**quote_values)

    changed_values = quote_values.copy()
    changed_values["execution_terms"] = make_terms(pricing_policy_version="pricing-v2")

    second = FXQuote(**changed_values)

    assert hash(first) == hash(second)


def test_quotes_with_different_ids_are_distinct_set_entries(
    quote_values,
):
    first = FXQuote(**quote_values)

    changed_values = quote_values.copy()
    changed_values["id"] = uuid4()

    second = FXQuote(**changed_values)

    assert len({first, second}) == 2


# Identity across lifecycle states
def test_active_and_consumed_quotes_with_same_id_are_equal(
    quote_values,
):
    active_quote = FXQuote(**quote_values)

    consumed_quote = FXQuote.reconstitute(
        **quote_values,
        status=FXQuoteStatus.CONSUMED,
        consumed_at=quote_values["created_at"] + timedelta(minutes=1),
        expired_at=None,
    )

    assert active_quote == consumed_quote


def test_active_and_expired_quotes_with_same_id_are_equal(
    quote_values,
):
    active_quote = FXQuote(**quote_values)

    expired_quote = FXQuote.reconstitute(
        **quote_values,
        status=FXQuoteStatus.EXPIRED,
        consumed_at=None,
        expired_at=quote_values["expires_at"],
    )

    assert active_quote == expired_quote


def test_quote_hash_remains_stable_after_consumption(make_quote):
    quote = make_quote()
    original_hash = hash(quote)

    quote.consume(quote.created_at + timedelta(minutes=1))

    assert quote.status == FXQuoteStatus.CONSUMED
    assert hash(quote) == original_hash


def test_quote_hash_remains_stable_after_expiration(make_quote):
    quote = make_quote()
    original_hash = hash(quote)

    quote.expire(quote.expires_at)

    assert quote.status == FXQuoteStatus.EXPIRED
    assert hash(quote) == original_hash


# Consumption lifecycle validation
def test_consumption_rejects_timestamp_before_creation(make_quote):
    quote = make_quote()

    with pytest.raises(InvalidQuoteError):
        quote.consume(quote.created_at - timedelta(seconds=1))

    assert quote.status == FXQuoteStatus.ACTIVE
    assert quote.consumed_at is None


def test_consumption_accepts_timestamp_immediately_before_expiry(make_quote):
    quote = make_quote()
    timestamp = quote.expires_at - timedelta(microseconds=1)

    quote.consume(timestamp)

    assert quote.status == FXQuoteStatus.CONSUMED
    assert quote.consumed_at == timestamp


def test_consumption_rejects_timestamp_exactly_at_expiry(make_quote):
    quote = make_quote()

    with pytest.raises(QuoteExpiredError):
        quote.consume(quote.expires_at)

    assert quote.status == FXQuoteStatus.ACTIVE
    assert quote.consumed_at is None
    assert quote.expired_at is None


# Expiration lifecycle validation
def test_expiration_rejects_timestamp_before_creation(make_quote):
    quote = make_quote()

    with pytest.raises(InvalidQuoteError):
        quote.expire(quote.created_at - timedelta(seconds=1))

    assert quote.status == FXQuoteStatus.ACTIVE
    assert quote.expired_at is None


def test_expiration_rejects_timestamp_before_deadline(make_quote):
    quote = make_quote()

    with pytest.raises(InvalidQuoteError):
        quote.expire(quote.expires_at - timedelta(microseconds=1))

    assert quote.status == FXQuoteStatus.ACTIVE
    assert quote.expired_at is None


def test_expiration_accepts_timestamp_exactly_at_deadline(make_quote):
    quote = make_quote()

    quote.expire(quote.expires_at)

    assert quote.status == FXQuoteStatus.EXPIRED
    assert quote.expired_at == quote.expires_at


# Terminal-state protection
def test_consumption_rejects_already_consumed_quote(make_quote):
    quote = make_quote()
    consumed_at = quote.created_at + timedelta(minutes=1)

    quote.consume(consumed_at)

    with pytest.raises(QuoteAlreadyConsumedError):
        quote.consume(consumed_at + timedelta(seconds=1))

    assert quote.status == FXQuoteStatus.CONSUMED
    assert quote.consumed_at == consumed_at


def test_expiration_rejects_already_expired_quote(make_quote):
    quote = make_quote()
    expired_at = quote.expires_at

    quote.expire(expired_at)

    with pytest.raises(QuoteExpiredError):
        quote.expire(expired_at + timedelta(seconds=1))

    assert quote.status == FXQuoteStatus.EXPIRED
    assert quote.expired_at == expired_at


def test_consumption_rejects_expired_quote(make_quote):
    quote = make_quote()
    quote.expire(quote.expires_at)

    with pytest.raises(QuoteExpiredError):
        quote.consume(quote.expires_at)

    assert quote.status == FXQuoteStatus.EXPIRED
    assert quote.consumed_at is None


def test_expiration_rejects_consumed_quote(make_quote):
    quote = make_quote()
    consumed_at = quote.created_at + timedelta(minutes=1)
    quote.consume(consumed_at)

    with pytest.raises(QuoteAlreadyConsumedError):
        quote.expire(quote.expires_at)

    assert quote.status == FXQuoteStatus.CONSUMED
    assert quote.consumed_at == consumed_at
    assert quote.expired_at is None


# Reconstitution validation
def test_reconstitution_rejects_active_quote_with_consumed_timestamp(
    quote_values,
):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.ACTIVE,
            consumed_at=quote_values["created_at"],
            expired_at=None,
        )


def test_reconstitution_rejects_active_quote_with_expired_timestamp(
    quote_values,
):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.ACTIVE,
            consumed_at=None,
            expired_at=quote_values["expires_at"],
        )


def test_reconstitution_rejects_consumed_quote_without_consumed_timestamp(
    quote_values,
):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.CONSUMED,
            consumed_at=None,
            expired_at=None,
        )


def test_reconstitution_rejects_consumed_quote_with_expired_timestamp(
    quote_values,
):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.CONSUMED,
            consumed_at=quote_values["created_at"] + timedelta(minutes=1),
            expired_at=quote_values["expires_at"],
        )


@pytest.mark.parametrize(
    "consumed_at",
    [
        datetime(2026, 12, 20, 9, 59, tzinfo=UTC),
        datetime(2026, 12, 20, 10, 5, tzinfo=UTC),
        datetime(2026, 12, 20, 10, 6, tzinfo=UTC),
    ],
)
def test_reconstitution_rejects_invalid_consumption_timestamp(
    quote_values,
    consumed_at,
):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.CONSUMED,
            consumed_at=consumed_at,
            expired_at=None,
        )


def test_reconstitution_rejects_expired_quote_without_expired_timestamp(
    quote_values,
):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.EXPIRED,
            consumed_at=None,
            expired_at=None,
        )


def test_reconstitution_rejects_expired_quote_with_consumed_timestamp(
    quote_values,
):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.EXPIRED,
            consumed_at=quote_values["created_at"] + timedelta(minutes=1),
            expired_at=quote_values["expires_at"],
        )


def test_reconstitution_rejects_expiration_before_deadline(quote_values):
    with pytest.raises(InvalidQuoteError):
        FXQuote.reconstitute(
            **quote_values,
            status=FXQuoteStatus.EXPIRED,
            consumed_at=None,
            expired_at=quote_values["expires_at"] - timedelta(microseconds=1),
        )