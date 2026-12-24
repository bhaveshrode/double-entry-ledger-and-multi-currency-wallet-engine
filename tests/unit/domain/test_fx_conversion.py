
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from decimal import Decimal
from uuid import uuid4

import pytest

from ledger.domain.entities.fx_conversion import FXConversion
from ledger.domain.enums.rate_source_type import RateSourceType
from ledger.domain.exceptions import InvalidQuoteError
from ledger.domain.value_objects.currency import Currency
from ledger.domain.value_objects.exchange_rate import ExchangeRate
from ledger.domain.value_objects.fx_execution_terms import FXExecutionTerms
from ledger.domain.value_objects.money import Money
from ledger.domain.value_objects.rate_provenance import RateProvenance
from ledger.domain.value_objects.rounding_policy import RoundingPolicy


@pytest.fixture
def execution_terms() -> FXExecutionTerms:
    usd = Currency.from_code("USD")
    inr = Currency.from_code("INR")

    provenance = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observation_id="observation_123",
        retrieved_at=datetime(2026, 12, 20, 12, 0, tzinfo=UTC),
    )

    return FXExecutionTerms(
        source_amount=Money(10000, usd),
        target_amount=Money(845000, inr),
        reference_rate=ExchangeRate(
            usd,
            inr,
            Decimal("84.50"),
        ),
        offered_rate=ExchangeRate(
            usd,
            inr,
            Decimal("84.0775"),
        ),
        spread=Decimal("0.005"),
        fee_amount=Money(100, usd),
        rounding_policy=RoundingPolicy(),
        pricing_policy_version="pricing-v1",
        rate_provenance=provenance,
    )


@pytest.fixture
def conversion_values(
    execution_terms: FXExecutionTerms,
) -> dict:
    return {
        "id": uuid4(),
        "quote_id": uuid4(),
        "customer_id": uuid4(),
        "source_account_id": uuid4(),
        "target_account_id": uuid4(),
        "journal_transaction_id": uuid4(),
        "execution_terms": execution_terms,
        "completed_at": datetime(
            2026, 12, 22, 15, 30, tzinfo=UTC
        ),
    }


@pytest.fixture
def make_conversion(conversion_values):
    def _make_conversion(**overrides) -> FXConversion:
        values = conversion_values.copy()
        values.update(overrides)
        return FXConversion(**values)

    return _make_conversion


class NullOffsetTimezone(tzinfo):
    def utcoffset(self, dt):
        return None


class TestFXConversionConstruction:
    def test_successful_construction_preserves_all_fields(
        self,
        conversion_values,
    ):
        conversion = FXConversion(**conversion_values)

        assert conversion.id == conversion_values["id"]
        assert conversion.quote_id == conversion_values["quote_id"]
        assert conversion.customer_id == conversion_values["customer_id"]
        assert (
            conversion.source_account_id
            == conversion_values["source_account_id"]
        )
        assert (
            conversion.target_account_id
            == conversion_values["target_account_id"]
        )
        assert (
            conversion.journal_transaction_id
            == conversion_values["journal_transaction_id"]
        )
        assert (
            conversion.execution_terms
            is conversion_values["execution_terms"]
        )
        assert (
            conversion.completed_at
            == conversion_values["completed_at"]
        )

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "quote_id",
            "customer_id",
            "source_account_id",
            "target_account_id",
            "journal_transaction_id",
        ],
    )
    def test_rejects_non_uuid_identifiers(
        self,
        make_conversion,
        field,
    ):
        with pytest.raises(InvalidQuoteError):
            make_conversion(**{field: "not-a-uuid"})

    def test_rejects_invalid_execution_terms(
        self,
        make_conversion,
    ):
        with pytest.raises(InvalidQuoteError):
            make_conversion(execution_terms=object())

    def test_rejects_non_datetime_completion_timestamp(
        self,
        make_conversion,
    ):
        with pytest.raises(InvalidQuoteError):
            make_conversion(completed_at="2026-12-22T15:30:00Z")

    def test_rejects_naive_completion_timestamp(
        self,
        make_conversion,
    ):
        with pytest.raises(InvalidQuoteError):
            make_conversion(
                completed_at=datetime(2026, 12, 22, 15, 30)
            )

    def test_rejects_datetime_with_timezone_without_utc_offset(
        self,
        make_conversion,
    ):
        timestamp = datetime(
            2026,
            12,
            22,
            15,
            30,
            tzinfo=NullOffsetTimezone(),
        )

        with pytest.raises(InvalidQuoteError):
            make_conversion(completed_at=timestamp)

    def test_normalizes_completion_timestamp_to_utc(
        self,
        make_conversion,
    ):
        original_timestamp = datetime(
            2026,
            12,
            22,
            21,
            0,
            tzinfo=timezone(timedelta(hours=5, minutes=30)),
        )

        conversion = make_conversion(
            completed_at=original_timestamp
        )

        assert conversion.completed_at.tzinfo is UTC
        assert conversion.completed_at == datetime(
            2026, 12, 22, 15, 30, tzinfo=UTC
        )

    def test_rejects_identical_source_and_target_account_ids(
        self,
        make_conversion,
    ):
        account_id = uuid4()

        with pytest.raises(InvalidQuoteError):
            make_conversion(
                source_account_id=account_id,
                target_account_id=account_id,
            )


class TestFXConversionImmutability:
    def test_conversion_is_frozen(
        self,
        make_conversion,
    ):
        conversion = make_conversion()

        with pytest.raises(FrozenInstanceError):
            conversion.customer_id = uuid4()

    def test_conversion_uses_slots(
        self,
        make_conversion,
    ):
        conversion = make_conversion()

        assert not hasattr(conversion, "__dict__")


class TestFXConversionEquality:
    def test_same_id_means_equal_entities(
        self,
        make_conversion,
    ):
        conversion = make_conversion()
        another_conversion = make_conversion(
            id=conversion.id,
            quote_id=uuid4(),
            customer_id=uuid4(),
        )

        assert conversion == another_conversion

    def test_different_ids_mean_unequal_entities(
        self,
        make_conversion,
    ):
        conversion = make_conversion()
        another_conversion = make_conversion(id=uuid4())

        assert conversion.id != another_conversion.id
        assert conversion != another_conversion

    def test_equality_with_unrelated_type_returns_not_implemented(
        self,
        make_conversion,
    ):
        conversion = make_conversion()

        assert conversion.__eq__(object()) is NotImplemented
        assert conversion != object()

    def test_equal_entities_have_equal_hashes(
        self,
        make_conversion,
    ):
        conversion = make_conversion()
        another_conversion = make_conversion(
            id=conversion.id,
            quote_id=uuid4(),
        )

        assert conversion == another_conversion
        assert hash(conversion) == hash(another_conversion)

    def test_hash_depends_only_on_entity_id(
        self,
        make_conversion,
    ):
        conversion = make_conversion()
        another_conversion = make_conversion(
            id=conversion.id,
            customer_id=uuid4(),
            source_account_id=uuid4(),
            target_account_id=uuid4(),
        )

        assert hash(conversion) == hash(another_conversion)

    def test_entity_can_be_used_in_a_set(
        self,
        make_conversion,
    ):
        conversion = make_conversion()
        another_conversion = make_conversion(id=conversion.id)

        conversions = {conversion, another_conversion}

        assert len(conversions) == 1
