"""Pytest configuration and shared fixtures for EU Vergabe Scraper tests.

This module provides shared fixtures for testing all components of the scraper,
including mock data, temporary directories, loggers, and configuration.
"""

import json
import logging
import os
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Generator

import pytest
import yaml


# ==================== Test Data Paths ====================

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ==================== Pytest Configuration ====================

def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "slow: Tests that are slow")
    config.addinivalue_line("markers", "requires_network: Tests requiring network")
    config.addinivalue_line("markers", "requires_credentials: Tests requiring credentials")


# ==================== Directory & File Fixtures ====================

@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """Create a temporary directory for test file operations.
    
    Yields:
        Path object for the temporary directory.
    
    The directory is automatically cleaned up after the test.
    
    Examples:
        >>> def test_file_creation(temp_dir):
        ...     test_file = temp_dir / "test.txt"
        ...     test_file.write_text("content")
        ...     assert test_file.exists()
    """
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    # Cleanup
    if temp_path.exists():
        shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture
def fixtures_dir() -> Path:
    """Get the path to the fixtures directory.
    
    Returns:
        Path object pointing to tests/fixtures/.
    """
    return FIXTURES_DIR


# ==================== Data Fixtures ====================

@pytest.fixture
def cpv_sample_data(fixtures_dir: Path) -> Dict[str, str]:
    """Load CPV sample data from fixtures.
    
    Returns:
        Dictionary mapping CPV codes to German descriptions.
    
    Examples:
        >>> def test_cpv_lookup(cpv_sample_data):
        ...     assert "71200000" in cpv_sample_data
        ...     assert cpv_sample_data["71200000"] == "Dienstleistungen von Architekturbüros"
    """
    cpv_file = fixtures_dir / "cpv_sample.json"
    with open(cpv_file, 'r', encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture
def nuts_sample_data(fixtures_dir: Path) -> Dict:
    """Load NUTS sample data from fixtures.
    
    Returns:
        GeoJSON dictionary with NUTS region features.
    
    Examples:
        >>> def test_nuts_lookup(nuts_sample_data):
        ...     features = nuts_sample_data['features']
        ...     assert len(features) > 0
        ...     assert features[0]['properties']['id'] == 'DE211'
    """
    nuts_file = fixtures_dir / "nuts_sample.json"
    with open(nuts_file, 'r', encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture
def sample_ted_response(fixtures_dir: Path) -> Dict:
    """Load sample TED API response from fixtures.
    
    Returns:
        Dictionary containing TED API response structure with sample notices.
    
    Examples:
        >>> def test_api_processing(sample_ted_response):
        ...     notices = sample_ted_response['results']
        ...     assert len(notices) == 2
        ...     assert notices[0]['publication-number'] == '123456-2025'
    """
    response_file = fixtures_dir / "ted_api_response.json"
    with open(response_file, 'r', encoding='utf-8') as f:
        return json.load(f)


@pytest.fixture
def sample_history(fixtures_dir: Path) -> Dict[str, str]:
    """Load sample history data from fixtures.
    
    Returns:
        Dictionary mapping publication numbers to dates.
    
    Examples:
        >>> def test_history_tracking(sample_history):
        ...     assert "123456-2025" in sample_history
        ...     assert sample_history["123456-2025"] == "2025-12-20T10:30:00Z"
    """
    history_file = fixtures_dir / "history_sample.json"
    with open(history_file, 'r', encoding='utf-8') as f:
        return json.load(f)


# ==================== Configuration Fixtures ====================

@pytest.fixture
def mock_config(temp_dir: Path, cpv_sample_data: Dict, nuts_sample_data: Dict) -> Dict:
    """Create a complete mock configuration for testing.
    
    Args:
        temp_dir: Temporary directory for output files.
        cpv_sample_data: CPV codes from fixtures.
        nuts_sample_data: NUTS data from fixtures.
    
    Returns:
        Complete configuration dictionary with all required sections.
    
    Examples:
        >>> def test_with_config(mock_config):
        ...     assert mock_config['suche']['tage_zurueck'] == 30
        ...     assert len(mock_config['suche']['cpv_codes']) > 0
    """
    config = {
        "suche": {
            "tage_zurueck": 30,
            "cpv_codes": list(cpv_sample_data.keys())[:3],
            "zentrum_nuts": "DE211",
            "radius_km": 100,
            "max_pages": 5,
            "max_results_per_page": 100,
        },
        "api": {
            "url": "https://api.ted.europa.eu/v3/notices/search",
            "timeout": 30,
            "retry_attempts": 3,
            "retry_delay": 2,
            "rate_limit_delay": 0.5,
        },
        "ausgabe": {
            "verzeichnis": str(temp_dir),
            "dateiname_praefix": "EU_Ausschreibungen",
        },
        "history": {
            "file": str(temp_dir / "history.json"),
            "retention_days": 30,
        },
        "cache": {
            "nuts_file": str(temp_dir / "nuts_cache.json"),
            "cpv_file": str(temp_dir / "cpv_cache.json"),
        },
        "email": {
            "enabled": False,
            "smtp_server": "smtp.example.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test Email",
            "format": "html",
            "send_on_no_results": False,
            "attach_excel": True,
        },
    }
    return config


@pytest.fixture
def mock_config_file(temp_dir: Path, mock_config: Dict) -> Path:
    """Create a temporary YAML config file.
    
    Args:
        temp_dir: Temporary directory.
        mock_config: Configuration dictionary.
    
    Returns:
        Path to the created config.yml file.
    
    Examples:
        >>> def test_config_loading(mock_config_file):
        ...     from eu_vergabe_scraper.common.config import load_config
        ...     config = load_config(str(mock_config_file))
        ...     assert config['suche']['tage_zurueck'] == 30
    """
    config_file = temp_dir / "config.yml"
    with open(config_file, 'w', encoding='utf-8') as f:
        yaml.dump(mock_config, f)
    return config_file


@pytest.fixture
def mock_env_file(temp_dir: Path) -> Path:
    """Create a temporary .env file with test credentials.
    
    Args:
        temp_dir: Temporary directory.
    
    Returns:
        Path to the created .env file.
    
    Examples:
        >>> def test_env_loading(mock_env_file):
        ...     from eu_vergabe_scraper.common.config import load_env_file
        ...     env = load_env_file(str(mock_env_file))
        ...     assert env['SMTP_USER'] == 'test@example.com'
    """
    env_file = temp_dir / ".env"
    env_content = """# Test environment variables
SMTP_USER=test@example.com
SMTP_PASSWORD=test_password
EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com

# API Keys (optional)
TED_API_KEY=test_api_key
"""
    env_file.write_text(env_content)
    return env_file


# ==================== Logger Fixtures ====================

@pytest.fixture
def mock_logger() -> logging.Logger:
    """Create a mock logger for testing.
    
    Returns:
        Configured logger instance that writes to NullHandler.
    
    Examples:
        >>> def test_logging(mock_logger):
        ...     mock_logger.info("Test message")
        ...     # No output, but no errors either
    """
    logger = logging.getLogger("test_logger")
    logger.setLevel(logging.DEBUG)
    # Clear any existing handlers
    logger.handlers = []
    # Add null handler to suppress output during tests
    logger.addHandler(logging.NullHandler())
    return logger


@pytest.fixture
def capturing_logger() -> logging.Logger:
    """Create a logger that captures log messages for testing.
    
    Returns:
        Logger with a ListHandler that stores log records.
    
    Examples:
        >>> def test_logging_output(capturing_logger):
        ...     capturing_logger.info("Test message")
        ...     records = capturing_logger.handlers[0].records
        ...     assert len(records) == 1
        ...     assert records[0].message == "Test message"
    """
    logger = logging.getLogger("capturing_logger")
    logger.setLevel(logging.DEBUG)
    logger.handlers = []
    
    # Custom handler that stores records
    class ListHandler(logging.Handler):
        def __init__(self):
            super().__init__()
            self.records = []
        
        def emit(self, record):
            self.records.append(record)
    
    handler = ListHandler()
    logger.addHandler(handler)
    return logger


# ==================== Date/Time Fixtures ====================

@pytest.fixture
def fixed_datetime() -> datetime:
    """Provide a fixed datetime for consistent testing.
    
    Returns:
        Fixed datetime object (2025-12-27 14:30:00).
    
    Examples:
        >>> def test_date_calculation(fixed_datetime):
        ...     assert fixed_datetime.year == 2025
        ...     assert fixed_datetime.month == 12
        ...     assert fixed_datetime.day == 27
    """
    return datetime(2025, 12, 27, 14, 30, 0)


@pytest.fixture
def date_range(fixed_datetime: datetime) -> tuple:
    """Provide a date range for testing (30 days back from fixed date).
    
    Args:
        fixed_datetime: Fixed datetime fixture.
    
    Returns:
        Tuple of (start_date, end_date).
    
    Examples:
        >>> def test_date_range(date_range):
        ...     start, end = date_range
        ...     assert (end - start).days == 30
    """
    end_date = fixed_datetime
    start_date = end_date - timedelta(days=30)
    return (start_date, end_date)


# ==================== Mock Data Generators ====================

@pytest.fixture
def sample_notice() -> Dict:
    """Generate a single sample tender notice for testing.
    
    Returns:
        Dictionary with a complete tender notice structure.
    
    Examples:
        >>> def test_notice_processing(sample_notice):
        ...     assert sample_notice['publication-number'] == 'TEST-2025-001'
        ...     assert sample_notice['notice-title'] is not None
    """
    return {
        "publication-number": "TEST-2025-001",
        "publication-date": "2025-12-20",
        "deadline-receipt-tender-date-lot": ["2026-01-15"],
        "deadline-receipt-tender-time-lot": ["14:00:00"],
        "notice-title": [
            {
                "language": "DEU",
                "text": "Test Ausschreibung"
            }
        ],
        "buyer-name": [
            {
                "language": "DEU",
                "text": "Test Auftraggeber"
            }
        ],
        "description-lot": [
            {
                "language": "DEU",
                "text": "Test Beschreibung"
            }
        ],
        "procedure-type": "open",
        "classification-cpv": ["71320000"],
        "place-of-performance-subdiv-lot": ["DE211"],
        "estimated-value-lot": [
            {
                "amount": 100000,
                "currency": "EUR"
            }
        ],
        "links": {
            "pdf": {
                "DEU": "https://ted.europa.eu/test.pdf"
            },
            "xml": {
                "MUL": "https://ted.europa.eu/test.xml"
            }
        }
    }


@pytest.fixture
def processed_tender() -> Dict:
    """Generate a processed tender for Excel export testing.
    
    Returns:
        Dictionary with processed tender data ready for export.
    
    Examples:
        >>> def test_excel_export(processed_tender):
        ...     assert processed_tender['titel'] == 'Test Ausschreibung'
        ...     assert processed_tender['wert'] == 100000.0
    """
    return {
        "nr": 1,
        "bekanntmachungsnummer": "TEST-2025-001",
        "website": "https://ted.europa.eu/en/notice/-/detail/TEST-2025-001",
        "veroeffentlicht": "20.12.2025",
        "abgabefrist": "15.01.2026 14:00",
        "titel": "Test Ausschreibung",
        "auftraggeber": "Test Auftraggeber",
        "erfuellungsort": "85049 Ingolstadt",
        "zweck": "Test Beschreibung",
        "wert": 100000.0,
        "waehrung": "EUR",
        "verfahrensart": "Offenes Verfahren",
        "cpv_codes": "71320000",
        "geschaetzte_dauer": "18 Monate",
        "kontaktperson": "Dr. Test Person",
        "email": "test@example.com",
        "pdf": "https://ted.europa.eu/test.pdf",
        "unterlagen": "https://vergabe.test.de/submission/123",
        "_ist_neu": True
    }


# ==================== Cleanup ====================

@pytest.fixture(autouse=True)
def cleanup_test_files():
    """Automatically clean up test files after each test.
    
    This fixture runs automatically for all tests and ensures
    no test artifacts are left behind.
    """
    # Setup: nothing to do
    yield
    # Teardown: clean up any test files in current directory
    test_files = [
        "test_config.yml",
        "test_history.json",
        "test_cache.json",
        "test_output.xlsx",
    ]
    for filename in test_files:
        if os.path.exists(filename):
            try:
                os.remove(filename)
            except OSError:
                pass
