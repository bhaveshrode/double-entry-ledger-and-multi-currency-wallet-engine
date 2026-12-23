from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone

import pytest

from ledger.domain.enums.rate_source_type import RateSourceType
from ledger.domain.exceptions import InvalidQuoteError
from ledger.domain.value_objects.rate_provenance import RateProvenance


@pytest.fixture
def retrieved_at():
    return datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


@pytest.fixture
def observed_at():
    return datetime(2026, 12, 20, 11, 59, tzinfo=UTC)


@pytest.fixture
def provenance(retrieved_at, observed_at):
    return RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observation_id="observation_123",
        observed_at=observed_at,
        retrieved_at=retrieved_at,
    )


# Construction


def test_valid_external_provider_provenance(retrieved_at):
    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        retrieved_at=retrieved_at,
    )

    assert result.source_type == RateSourceType.EXTERNAL_PROVIDER
    assert result.source_id == "provider_a"
    assert result.retrieved_at == retrieved_at
    assert result.observation_id is None
    assert result.observed_at is None


def test_valid_internal_source_provenance(retrieved_at):
    result = RateProvenance(
        source_type=RateSourceType.INTERNAL_SOURCE,
        source_id="internal_market_feed",
        retrieved_at=retrieved_at,
    )

    assert result.source_type == RateSourceType.INTERNAL_SOURCE
    assert result.source_id == "internal_market_feed"


def test_provenance_accepts_all_optional_fields(
    retrieved_at,
    observed_at,
):
    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observation_id="observation_123",
        observed_at=observed_at,
        retrieved_at=retrieved_at,
    )

    assert result.observation_id == "observation_123"
    assert result.observed_at == observed_at


def test_provenance_accepts_observation_id_without_observed_at(
    retrieved_at,
):
    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observation_id="observation_123",
        retrieved_at=retrieved_at,
    )

    assert result.observation_id == "observation_123"
    assert result.observed_at is None


def test_provenance_accepts_observed_at_without_observation_id(
    retrieved_at,
    observed_at,
):
    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observed_at=observed_at,
        retrieved_at=retrieved_at,
    )

    assert result.observation_id is None
    assert result.observed_at == observed_at


# Source type validation
@pytest.mark.parametrize(
    "source_type",
    [
        "EXTERNAL_PROVIDER",
        "INTERNAL_SOURCE",
        None,
        123,
    ],
)
def test_invalid_source_type_rejected(source_type, retrieved_at):
    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=source_type,
            source_id="provider_a",
            retrieved_at=retrieved_at,
        )


# Source ID validation
@pytest.mark.parametrize(
    "source_id",
    [
        None,
        123,
        True,
        "",
        "  ",
    ],
)
def test_invalid_source_id_rejected(source_id, retrieved_at):
    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id=source_id,
            retrieved_at=retrieved_at,
        )


def test_source_id_is_trimmed(retrieved_at):
    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="  provider_a  ",
        retrieved_at=retrieved_at,
    )

    assert result.source_id == "provider_a"


# Observation ID validation
@pytest.mark.parametrize(
    "observation_id",
    [
        123,
        True,
        "",
        "  ",
    ],
)
def test_invalid_observation_id_rejected(
    observation_id,
    retrieved_at,
):
    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id="provider_a",
            observation_id=observation_id,
            retrieved_at=retrieved_at,
        )


def test_observation_id_is_trimmed(retrieved_at):
    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observation_id="  observation_123  ",
        retrieved_at=retrieved_at,
    )

    assert result.observation_id == "observation_123"


# Retrieved timestamp validation
@pytest.mark.parametrize(
    "retrieved_at",
    [
        None,
        "2026-12-20T12:00:00Z",
        123,
    ],
)
def test_invalid_retrieved_timestamp_type_rejected(retrieved_at):
    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id="provider_a",
            retrieved_at=retrieved_at,
        )


def test_naive_retrieved_timestamp_rejected():
    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id="provider_a",
            retrieved_at=datetime(2026, 12, 20, 12, 0),
        )


# Observed timestamp validation


@pytest.mark.parametrize(
    "observed_at",
    [
        "2026-12-20T11:59:00Z",
        123,
    ],
)
def test_invalid_observed_timestamp_type_rejected(
    observed_at,
    retrieved_at,
):
    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id="provider_a",
            observed_at=observed_at,
            retrieved_at=retrieved_at,
        )


def test_naive_observed_timestamp_rejected(retrieved_at):
    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id="provider_a",
            observed_at=datetime(2026, 12, 20, 11, 59),
            retrieved_at=retrieved_at,
        )


# Timestamp chronology


def test_retrieved_timestamp_before_observed_timestamp_rejected():
    observed_at = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)

    retrieved_at = observed_at - timedelta(seconds=1)

    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id="provider_a",
            observed_at=observed_at,
            retrieved_at=retrieved_at,
        )


def test_equal_observed_and_retrieved_timestamps_accepted(
    retrieved_at,
):
    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observed_at=retrieved_at,
        retrieved_at=retrieved_at,
    )

    assert result.observed_at == result.retrieved_at


# UTC normalization


def test_retrieved_timestamp_normalized_to_utc():
    retrieved_at = datetime(
        2026,
        12,
        20,
        17,
        30,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        retrieved_at=retrieved_at,
    )

    assert result.retrieved_at == datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


def test_observed_timestamp_normalized_to_utc():
    observed_at = datetime(
        2026,
        12,
        20,
        11,
        59,
        tzinfo=UTC,
    )

    retrieved_at = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)

    result = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        observed_at=observed_at,
        retrieved_at=retrieved_at,
    )

    assert result.observed_at == datetime(
        2026,
        12,
        20,
        11,
        59,
        tzinfo=UTC,
    )


def test_chronology_validated_after_utc_normalization():
    observed_at = datetime(
        2026,
        12,
        20,
        17,
        31,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    retrieved_at = datetime(
        2026,
        12,
        20,
        12,
        0,
        tzinfo=UTC,
    )

    with pytest.raises(InvalidQuoteError):
        RateProvenance(
            source_type=RateSourceType.EXTERNAL_PROVIDER,
            source_id="provider_a",
            observed_at=observed_at,
            retrieved_at=retrieved_at,
        )


def test_equivalent_timezone_representations_produce_equal_objects():
    first = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        retrieved_at=datetime(2026, 12, 20, 12, 0, tzinfo=UTC),
    )

    second = RateProvenance(
        source_type=RateSourceType.EXTERNAL_PROVIDER,
        source_id="provider_a",
        retrieved_at=datetime(
            2026,
            12,
            20,
            17,
            30,
            tzinfo=timezone(timedelta(hours=5, minutes=30)),
        ),
    )

    assert first == second


# Immutability


def test_provenance_is_immutable(provenance):
    with pytest.raises(FrozenInstanceError):
        provenance.source_id = "provider_b"


def test_provenance_has_no_instance_dictionary(provenance):
    assert not hasattr(provenance, "__dict__")


# Equality and hashing


def test_provenance_with_same_fields_are_equal(provenance):
    duplicate = RateProvenance(
        source_type=provenance.source_type,
        source_id=provenance.source_id,
        observation_id=provenance.observation_id,
        observed_at=provenance.observed_at,
        retrieved_at=provenance.retrieved_at,
    )

    assert provenance == duplicate
    assert hash(provenance) == hash(duplicate)


@pytest.mark.parametrize(
    "changed_field, changed_value",
    [
        ("source_type", RateSourceType.INTERNAL_SOURCE),
        ("source_id", "provider_b"),
        ("observation_id", "observation_456"),
        (
            "observed_at",
            datetime(2026, 12, 20, 11, 58, tzinfo=UTC),
        ),
        (
            "retrieved_at",
            datetime(2026, 12, 20, 12, 1, tzinfo=UTC),
        ),
    ],
)
def test_provenance_with_different_fields_are_not_equal(
    provenance,
    changed_field,
    changed_value,
):
    values = {
        "source_type": provenance.source_type,
        "source_id": provenance.source_id,
        "observation_id": provenance.observation_id,
        "observed_at": provenance.observed_at,
        "retrieved_at": provenance.retrieved_at,
    }

    values[changed_field] = changed_value

    different = RateProvenance(**values)

    assert provenance != different


def test_provenance_can_be_used_in_a_set(provenance):
    duplicate = RateProvenance(
        source_type=provenance.source_type,
        source_id=provenance.source_id,
        observation_id=provenance.observation_id,
        observed_at=provenance.observed_at,
        retrieved_at=provenance.retrieved_at,
    )

    assert len({provenance, duplicate}) == 1
