from ledger.domain.enums.fx_quote_status import FXQuoteStatus


def test_fx_quote_status_has_expected_members():
    assert list(FXQuoteStatus) == [
        FXQuoteStatus.ACTIVE,
        FXQuoteStatus.CONSUMED,
        FXQuoteStatus.EXPIRED,
    ]


def test_fx_quote_status_values():
    assert FXQuoteStatus.ACTIVE.value == "ACTIVE"
    assert FXQuoteStatus.CONSUMED.value == "CONSUMED"
    assert FXQuoteStatus.EXPIRED.value == "EXPIRED"


def test_fx_quote_status_is_str_enum():
    assert isinstance(FXQuoteStatus.ACTIVE, str)
    assert isinstance(FXQuoteStatus.CONSUMED, str)
    assert isinstance(FXQuoteStatus.EXPIRED, str)


def test_fx_quote_status_string_conversion():
    assert str(FXQuoteStatus.ACTIVE) == "ACTIVE"
    assert str(FXQuoteStatus.CONSUMED) == "CONSUMED"
    assert str(FXQuoteStatus.EXPIRED) == "EXPIRED"


def test_fx_quote_status_lookup_by_value():
    assert FXQuoteStatus("ACTIVE") is FXQuoteStatus.ACTIVE
    assert FXQuoteStatus("CONSUMED") is FXQuoteStatus.CONSUMED
    assert FXQuoteStatus("EXPIRED") is FXQuoteStatus.EXPIRED
