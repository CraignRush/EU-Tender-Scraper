"""Unit tests for data processing module.

Tests cover text extraction, date/time formatting, value parsing,
and complete tender processing workflow.
"""

import pytest

from eu_vergabe_scraper.scraper.data_processor import DataProcessor


# ==================== Tests for Text Extraction ====================

@pytest.mark.unit
def test_extrahiere_deutschen_text_dict():
    """Test extracting German text from multilingual dictionary.
    
    Verifies that German text is correctly extracted when available
    in a dict with language keys.
    """
    processor = DataProcessor()
    
    feld = {"deu": "Deutscher Text", "eng": "English text"}
    
    result = processor.extrahiere_deutschen_text(feld)
    
    assert result == "Deutscher Text"


@pytest.mark.unit
def test_extrahiere_deutschen_text_list_with_dict():
    """Test extracting German text from list of dicts.
    
    Verifies that German text is found in a list containing
    multilingual dictionaries.
    """
    processor = DataProcessor()
    
    feld = [
        {"deu": "Erster Text", "eng": "First text"},
        {"deu": "Zweiter Text"}
    ]
    
    result = processor.extrahiere_deutschen_text(feld)
    
    assert result == "Erster Text"


@pytest.mark.unit
def test_extrahiere_deutschen_text_fallback_mul():
    """Test fallback to multilingual when German not available.
    
    Verifies that 'mul' (multilingual) is used as fallback when
    German is not available.
    """
    processor = DataProcessor()
    
    feld = [{"mul": ["Multilingual text"], "eng": "English"}]
    
    result = processor.extrahiere_deutschen_text(feld)
    
    assert result == "Multilingual text"


@pytest.mark.unit
def test_extrahiere_deutschen_text_fallback_english():
    """Test fallback to English when German and mul not available.
    
    Verifies that English is used as last resort.
    """
    processor = DataProcessor()
    
    feld = {"eng": "English text", "fra": "French text"}
    
    result = processor.extrahiere_deutschen_text(feld)
    
    assert result == "English text"


@pytest.mark.unit
def test_extrahiere_deutschen_text_plain_string():
    """Test extraction from plain string.
    
    Verifies that plain strings are returned as-is.
    """
    processor = DataProcessor()
    
    feld = "Plain text"
    
    result = processor.extrahiere_deutschen_text(feld)
    
    assert result == "Plain text"


@pytest.mark.unit
def test_extrahiere_deutschen_text_none():
    """Test extraction from None value.
    
    Verifies that None returns empty string.
    """
    processor = DataProcessor()
    
    result = processor.extrahiere_deutschen_text(None)
    
    assert result == ""


# ==================== Tests for Date Formatting ====================

@pytest.mark.unit
def test_formatiere_datum_iso_format():
    """Test formatting ISO date (YYYY-MM-DD).
    
    Verifies correct conversion to German format (DD.MM.YYYY).
    """
    processor = DataProcessor()
    
    result = processor.formatiere_datum("2025-12-27")
    
    assert result == "27.12.2025"


@pytest.mark.unit
def test_formatiere_datum_compact_format():
    """Test formatting compact date (YYYYMMDD).
    
    Verifies correct conversion from compact format.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_datum("20251227")
    
    assert result == "27.12.2025"


@pytest.mark.unit
def test_formatiere_datum_with_timezone():
    """Test formatting date with timezone information.
    
    Verifies that timezone info is stripped before parsing.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_datum("2025-12-27+01:00")
    
    assert result == "27.12.2025"


@pytest.mark.unit
def test_formatiere_datum_with_time():
    """Test formatting date with time component.
    
    Verifies that time is stripped when formatting date only.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_datum("2025-12-27T14:30:00")
    
    assert result == "27.12.2025"


@pytest.mark.unit
def test_formatiere_datum_invalid():
    """Test formatting invalid date.
    
    Verifies that invalid dates are returned as-is.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_datum("invalid-date")
    
    assert result == "invalid-date"


@pytest.mark.unit
def test_formatiere_datum_empty():
    """Test formatting empty date.
    
    Verifies that empty string returns empty string.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_datum("")
    
    assert result == ""


# ==================== Tests for Deadline Formatting ====================

@pytest.mark.unit
def test_formatiere_frist_with_time():
    """Test formatting deadline with date and time.
    
    Verifies that date and time are combined correctly.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_frist("2025-12-27", "14:30:00")
    
    assert result == "27.12.2025 14:30"


@pytest.mark.unit
def test_formatiere_frist_date_only():
    """Test formatting deadline with date but no time.
    
    Verifies that date-only deadline is formatted correctly.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_frist("2025-12-27", "")
    
    assert result == "27.12.2025"


@pytest.mark.unit
def test_formatiere_frist_with_timezone():
    """Test formatting deadline with timezone in date/time.
    
    Verifies that timezones are stripped from both components.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_frist(
        "2025-12-27+01:00",
        "14:30:00+01:00"
    )
    
    assert result == "27.12.2025 14:30"


@pytest.mark.unit
def test_formatiere_frist_empty_date():
    """Test formatting deadline with empty date.
    
    Verifies that empty date returns empty string.
    """
    processor = DataProcessor()
    
    result = processor.formatiere_frist("", "14:30:00")
    
    assert result == ""


# ==================== Tests for Value Extraction ====================

@pytest.mark.unit
def test_extrahiere_wert_dict_with_currency():
    """Test extracting value from dict with currency.
    
    Verifies correct extraction of amount and currency.
    """
    processor = DataProcessor()
    
    feld = {"value": 100000, "currency": "EUR"}
    
    wert, waehrung = processor.extrahiere_wert(feld)
    
    assert wert == 100000.0
    assert waehrung == "EUR"


@pytest.mark.unit
def test_extrahiere_wert_plain_number():
    """Test extracting value from plain number.
    
    Verifies that plain numbers default to EUR.
    """
    processor = DataProcessor()
    
    wert, waehrung = processor.extrahiere_wert(50000)
    
    assert wert == 50000.0
    assert waehrung == "EUR"


@pytest.mark.unit
def test_extrahiere_wert_string():
    """Test extracting value from string.
    
    Verifies that numeric strings are converted correctly.
    """
    processor = DataProcessor()
    
    wert, waehrung = processor.extrahiere_wert("75000.50")
    
    assert wert == 75000.5
    assert waehrung == "EUR"


@pytest.mark.unit
def test_extrahiere_wert_list():
    """Test extracting value from list.
    
    Verifies that first list element is used.
    """
    processor = DataProcessor()
    
    feld = [{"value": 100000, "currency": "EUR"}]
    
    wert, waehrung = processor.extrahiere_wert(feld)
    
    assert wert == 100000.0
    assert waehrung == "EUR"


@pytest.mark.unit
def test_extrahiere_wert_none():
    """Test extracting value from None.
    
    Verifies that None returns (None, "").
    """
    processor = DataProcessor()
    
    wert, waehrung = processor.extrahiere_wert(None)
    
    assert wert is None
    assert waehrung == ""


@pytest.mark.unit
def test_extrahiere_wert_invalid():
    """Test extracting value from invalid data.
    
    Verifies that invalid value returns (None, "").
    """
    processor = DataProcessor()
    
    wert, waehrung = processor.extrahiere_wert("not-a-number")
    
    assert wert is None
    assert waehrung == ""


# ==================== Tests for CPV Code Extraction ====================

@pytest.mark.unit
def test_extrahiere_cpv_codes_with_descriptions(cpv_sample_data):
    """Test CPV extraction with descriptions.
    
    Verifies that CPV codes are enriched with German descriptions.
    """
    processor = DataProcessor(cpv_beschreibungen=cpv_sample_data)
    
    feld = ["71200000", "71220000"]
    
    result = processor.extrahiere_cpv_codes(feld)
    
    assert "71200000 - Dienstleistungen von Architekturbüros" in result
    assert "71220000 - Architekturentwurf" in result


@pytest.mark.unit
def test_extrahiere_cpv_codes_without_descriptions():
    """Test CPV extraction without descriptions.
    
    Verifies that codes are returned as-is when no descriptions available.
    """
    processor = DataProcessor()
    
    feld = ["71200000", "71220000"]
    
    result = processor.extrahiere_cpv_codes(feld)
    
    assert "71200000" in result
    assert "71220000" in result
    assert " - " not in result  # No descriptions added


@pytest.mark.unit
def test_extrahiere_cpv_codes_dict_format():
    """Test CPV extraction from dict format.
    
    Verifies extraction from TED API dict structure.
    """
    processor = DataProcessor(cpv_beschreibungen={"71200000": "Test"})
    
    feld = [{"code": "71200000"}]
    
    result = processor.extrahiere_cpv_codes(feld)
    
    assert "71200000 - Test" in result


@pytest.mark.unit
def test_extrahiere_cpv_codes_deduplicate():
    """Test CPV extraction deduplicates codes.
    
    Verifies that duplicate codes are only listed once.
    """
    processor = DataProcessor()
    
    feld = ["71200000", "71200000", "71220000"]
    
    result = processor.extrahiere_cpv_codes(feld)
    
    # Count occurrences of the code
    assert result.count("71200000") == 1


@pytest.mark.unit
def test_extrahiere_cpv_codes_limit_three():
    """Test CPV extraction limits to first 3 codes.
    
    Verifies that only first 3 codes are returned even if more exist.
    """
    processor = DataProcessor()
    
    feld = ["71200000", "71220000", "71320000", "71000000", "45000000"]
    
    result = processor.extrahiere_cpv_codes(feld)
    
    # Should contain first 3 codes
    codes = result.split(", ")
    assert len(codes) <= 3


# ==================== Tests for NUTS Region Extraction ====================

@pytest.mark.unit
def test_konvertiere_nuts_zu_namen(nuts_sample_data):
    """Test NUTS code to name conversion in text.
    
    Verifies that NUTS codes in text are replaced with names.
    """
    # Build NUTS lookup
    nuts_lookup = {
        feature["properties"]["id"]: feature["properties"]["na"]
        for feature in nuts_sample_data["features"]
    }
    
    processor = DataProcessor(nuts_lookup=nuts_lookup)
    
    text = "Erfüllungsort: DE211"
    
    result = processor.konvertiere_nuts_zu_namen(text)
    
    assert "Ingolstadt, Kreisfreie Stadt (DE211)" in result


@pytest.mark.unit
def test_konvertiere_nuts_zu_namen_no_match():
    """Test NUTS conversion with no matches.
    
    Verifies that text without NUTS codes is unchanged.
    """
    processor = DataProcessor(nuts_lookup={"DE211": "Ingolstadt"})
    
    text = "No NUTS codes here"
    
    result = processor.konvertiere_nuts_zu_namen(text)
    
    assert result == text


@pytest.mark.unit
def test_konvertiere_nuts_zu_namen_unknown_code():
    """Test NUTS conversion with unknown code.
    
    Verifies that unknown codes are left unchanged.
    """
    processor = DataProcessor(nuts_lookup={"DE211": "Ingolstadt"})
    
    text = "Region: DE999"
    
    result = processor.konvertiere_nuts_zu_namen(text)
    
    assert "DE999" in result
    assert "(" not in result  # No name added


# ==================== Tests for Complete Tender Processing ====================

@pytest.mark.unit
def test_verarbeite_ausschreibung_complete(sample_notice, cpv_sample_data):
    """Test complete processing of a tender notice.
    
    Verifies that all fields are correctly extracted and processed.
    """
    processor = DataProcessor(cpv_beschreibungen=cpv_sample_data)
    
    result = processor.verarbeite_ausschreibung(sample_notice)
    
    assert isinstance(result, dict)
    assert result["bekanntmachungsnummer"] == "TEST-2025-001"
    assert "Test Ausschreibung" in result["titel"]
    assert result["veroeffentlicht"] == "20.12.2025"
    assert "15.01.2026" in result["abgabefrist"]
    assert result["wert"] == 100000.0
    assert result["waehrung"] == "EUR"


@pytest.mark.unit
def test_verarbeite_ausschreibung_minimal():
    """Test processing tender with minimal data.
    
    Verifies that processing works even with sparse data.
    """
    processor = DataProcessor()
    
    minimal_notice = {
        "publication-number": "MIN-2025-001",
        "notice-title": "Minimal Notice"
    }
    
    result = processor.verarbeite_ausschreibung(minimal_notice)
    
    assert result["bekanntmachungsnummer"] == "MIN-2025-001"
    assert result["titel"] == "Minimal Notice"
    # Other fields should be empty but present
    assert "auftraggeber" in result
    assert "wert" in result


@pytest.mark.unit
def test_extrahiere_erfuellungsort(nuts_sample_data):
    """Test place of performance extraction.
    
    Verifies that postal code, city, and NUTS codes are combined.
    """
    nuts_lookup = {
        feature["properties"]["id"]: feature["properties"]["na"]
        for feature in nuts_sample_data["features"]
    }
    
    processor = DataProcessor(nuts_lookup=nuts_lookup)
    
    ausschreibung = {
        "place-of-performance-post-code-lot": "85049",
        "place-of-performance-city-lot": "Ingolstadt"
    }
    
    result = processor.extrahiere_erfuellungsort(ausschreibung)
    
    assert "85049" in result
    assert "Ingolstadt" in result


@pytest.mark.unit
def test_extrahiere_verfahrensart():
    """Test procedure type extraction.
    
    Verifies that procedure type codes are translated to German.
    """
    processor = DataProcessor()
    
    result = processor.extrahiere_verfahrensart("open")
    
    assert result == "Offenes Verfahren"


@pytest.mark.unit
def test_extrahiere_titel():
    """Test title extraction from multilingual field.
    
    Verifies that titles are correctly extracted.
    """
    processor = DataProcessor()
    
    # Use old API format with lowercase language codes
    feld = [{"deu": "Deutscher Titel", "eng": "English Title"}]
    
    result = processor.extrahiere_deutschen_text(feld)
    
    assert "Deutscher Titel" in result
