"""Integration tests for scraper workflow.

Tests cover the complete end-to-end scraper pipeline including
API search, data processing, history management, and Excel export.
"""

import json
import os
from datetime import datetime
from pathlib import Path

import pytest
import responses

from eu_vergabe_scraper.common.cache import CacheManager
from eu_vergabe_scraper.common.config import load_config
from eu_vergabe_scraper.common.constants import TED_API_URL_DEFAULT
from eu_vergabe_scraper.scraper.api_client import TEDApiClient
from eu_vergabe_scraper.scraper.data_processor import DataProcessor
from eu_vergabe_scraper.scraper.excel_exporter import ExcelExporter
from eu_vergabe_scraper.scraper.history import HistoryManager


# ==================== Integration Test Fixtures ====================

@pytest.fixture
def integration_config(temp_dir, cpv_sample_data, nuts_sample_data):
    """Create complete integration test configuration."""
    # Setup cache files
    nuts_cache = temp_dir / "nuts_cache.json"
    cpv_cache = temp_dir / "cpv_cache.json"
    
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    with open(cpv_cache, 'w', encoding='utf-8') as f:
        json.dump(cpv_sample_data, f)
    
    return {
        "suche": {
            "tage_zurueck": 30,
            "cpv_codes": ["71320000", "71322000"],
            "zentrum_nuts": "DE211",
            "radius_km": 100,
        },
        "api": {
            "url": TED_API_URL_DEFAULT,
            "timeout": 30,
            "retry_attempts": 3,
            "rate_limit_delay": 0,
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
            "nuts_file": str(nuts_cache),
            "cpv_file": str(cpv_cache),
        },
    }


# ==================== Complete Scraper Workflow Tests ====================

@pytest.mark.integration
@responses.activate
def test_scraper_workflow_complete(
    integration_config,
    sample_ted_response,
    mock_logger,
    temp_dir
):
    """Test complete scraper workflow from API to Excel.
    
    Verifies that all components work together to process
    tender data from search through export.
    """
    # Mock API response
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": sample_ted_response["results"]},
        status=200
    )
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": []},
        status=200
    )
    
    # Step 1: Initialize components
    cache_manager = CacheManager(
        nuts_cache_file=integration_config["cache"]["nuts_file"],
        cpv_cache_file=integration_config["cache"]["cpv_file"],
        logger=mock_logger
    )
    
    api_client = TEDApiClient(
        api_url=integration_config["api"]["url"],
        timeout=integration_config["api"]["timeout"],
        retry_attempts=integration_config["api"]["retry_attempts"],
        rate_limit_delay=integration_config["api"]["rate_limit_delay"]
    )
    
    # Step 2: Load cache data
    nuts_data = cache_manager.load_nuts_data()
    cpv_codes = cache_manager.load_cpv_codes()
    
    assert len(nuts_data["features"]) > 0
    assert len(cpv_codes) > 0
    
    # Step 3: Determine search regions
    regionen = cache_manager.get_nuts_within_radius(
        integration_config["suche"]["zentrum_nuts"],
        integration_config["suche"]["radius_km"]
    )
    
    assert len(regionen) > 0
    
    # Step 4: Search TED API
    notices = api_client.suche_ted_notices(
        cpv_codes=integration_config["suche"]["cpv_codes"],
        regionen=regionen,
        tage_zurueck=integration_config["suche"]["tage_zurueck"]
    )
    
    assert len(notices) > 0
    
    # Step 5: Process notices
    nuts_lookup = {
        f["properties"]["id"]: f["properties"]["na"]
        for f in nuts_data["features"]
    }
    
    processor = DataProcessor(
        cpv_beschreibungen=cpv_codes,
        nuts_lookup=nuts_lookup
    )
    
    verarbeitete = [
        processor.verarbeite_ausschreibung(notice)
        for notice in notices
    ]
    
    assert len(verarbeitete) == len(notices)
    assert all("bekanntmachungsnummer" in v for v in verarbeitete)
    
    # Step 6: History management
    history_manager = HistoryManager(
        history_datei=integration_config["history"]["file"],
        retention_days=integration_config["history"]["retention_days"]
    )
    
    bekannte = history_manager.lade_history()
    marked, neue = history_manager.markiere_als_neu(verarbeitete, bekannte)
    
    # Step 7: Save updated history
    history_manager.speichere_history(bekannte, neue)
    
    # Step 8: Export to Excel
    exporter = ExcelExporter(
        ausgabe_verzeichnis=integration_config["ausgabe"]["verzeichnis"]
    )
    
    excel_file = exporter.erstelle_excel_export(
        marked,
        f"integration_test_{datetime.now().strftime('%Y%m%d')}.xlsx"
    )
    
    # Verify Excel file exists and is valid
    assert os.path.exists(excel_file)
    assert os.path.getsize(excel_file) > 0
    
    from openpyxl import load_workbook
    wb = load_workbook(excel_file)
    ws = wb.active
    
    # Should have header + data rows
    assert ws.max_row > 1
    assert ws.max_column > 0


@pytest.mark.integration
def test_scraper_workflow_with_existing_history(
    integration_config,
    sample_ted_response,
    mock_logger,
    temp_dir
):
    """Test scraper workflow with pre-existing history.
    
    Verifies that existing history is correctly loaded and updated.
    """
    # Create existing history
    history_file = Path(integration_config["history"]["file"])
    existing_history = {
        sample_ted_response["results"][0]["publication-number"]: "2025-12-20T10:30:00Z"
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(existing_history, f)
    
    # Setup components
    cache_manager = CacheManager(
        nuts_cache_file=integration_config["cache"]["nuts_file"],
        cpv_cache_file=integration_config["cache"]["cpv_file"],
        logger=mock_logger
    )
    
    history_manager = HistoryManager(
        history_datei=integration_config["history"]["file"]
    )
    
    processor = DataProcessor(
        cpv_beschreibungen=cache_manager.load_cpv_codes()
    )
    
    # Mock API response for processing
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": sample_ted_response["results"]},
            status=200
        )
        
        # Load history
        bekannte = history_manager.lade_history()
        assert len(bekannte) == 1
        
        # Process notices
        verarbeitete = [
            processor.verarbeite_ausschreibung(notice)
            for notice in sample_ted_response["results"]
        ]
        
        # Mark as new/known
        marked, neue = history_manager.markiere_als_neu(verarbeitete, bekannte)
        
        # First notice should be known, second should be new
        assert marked[0]["_ist_neu"] is False
        assert marked[1]["_ist_neu"] is True
        assert len(neue) == 1


@pytest.mark.integration
def test_scraper_workflow_no_results(
    integration_config,
    mock_logger
):
    """Test scraper workflow when API returns no results.
    
    Verifies that empty results are handled gracefully.
    """
    # Mock empty API response
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": []},
            status=200
        )
        
        api_client = TEDApiClient(
            api_url=integration_config["api"]["url"],
            rate_limit_delay=0
        )
        
        cache_manager = CacheManager(
            nuts_cache_file=integration_config["cache"]["nuts_file"],
            logger=mock_logger
        )
        
        regionen = cache_manager.get_nuts_within_radius(
            integration_config["suche"]["zentrum_nuts"],
            integration_config["suche"]["radius_km"]
        )
        
        notices = api_client.suche_ted_notices(
            cpv_codes=integration_config["suche"]["cpv_codes"],
            regionen=regionen,
            tage_zurueck=integration_config["suche"]["tage_zurueck"]
        )
        
        assert len(notices) == 0


@pytest.mark.integration
def test_scraper_workflow_with_pagination(
    integration_config,
    sample_ted_response,
    mock_logger
):
    """Test scraper workflow with paginated results.
    
    Verifies that multiple pages are correctly processed.
    """
    # Mock paginated responses
    with responses.RequestsMock() as rsps:
        # Page 1
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": sample_ted_response["results"]},
            status=200
        )
        # Page 2
        page2 = {
            "notices": [
                {
                    "publication-number": "999999-2025",
                    "notice-title": "Additional Notice"
                }
            ]
        }
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json=page2,
            status=200
        )
        # Page 3 - empty
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": []},
            status=200
        )
        
        api_client = TEDApiClient(
            max_pages=5,
            rate_limit_delay=0
        )
        
        cache_manager = CacheManager(
            nuts_cache_file=integration_config["cache"]["nuts_file"],
            logger=mock_logger
        )
        
        regionen = cache_manager.get_nuts_within_radius(
            integration_config["suche"]["zentrum_nuts"],
            integration_config["suche"]["radius_km"]
        )
        
        notices = api_client.suche_ted_notices(
            cpv_codes=integration_config["suche"]["cpv_codes"],
            regionen=regionen,
            tage_zurueck=integration_config["suche"]["tage_zurueck"]
        )
        
        # Should have results from both pages
        assert len(notices) == len(sample_ted_response["results"]) + 1


# ==================== Error Handling Integration Tests ====================

@pytest.mark.integration
def test_scraper_workflow_api_failure_recovery(
    integration_config,
    sample_ted_response,
    mock_logger
):
    """Test scraper workflow with API failure and recovery.
    
    Verifies that retry logic works in the complete workflow.
    """
    with responses.RequestsMock() as rsps:
        # First attempt fails
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            status=500
        )
        # Second attempt succeeds
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": sample_ted_response["results"]},
            status=200
        )
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": []},
            status=200
        )
        
        api_client = TEDApiClient(
            retry_attempts=3,
            retry_delay=0,
            rate_limit_delay=0
        )
        
        cache_manager = CacheManager(
            nuts_cache_file=integration_config["cache"]["nuts_file"],
            logger=mock_logger
        )
        
        regionen = cache_manager.get_nuts_within_radius(
            integration_config["suche"]["zentrum_nuts"],
            integration_config["suche"]["radius_km"]
        )
        
        notices = api_client.suche_ted_notices(
            cpv_codes=integration_config["suche"]["cpv_codes"],
            regionen=regionen,
            tage_zurueck=integration_config["suche"]["tage_zurueck"]
        )
        
        # Should succeed after retry
        assert len(notices) > 0


@pytest.mark.integration
def test_scraper_workflow_invalid_nuts_code(
    integration_config,
    mock_logger
):
    """Test scraper workflow with invalid NUTS center code.
    
    Verifies that invalid NUTS codes are handled gracefully.
    """
    cache_manager = CacheManager(
        nuts_cache_file=integration_config["cache"]["nuts_file"],
        logger=mock_logger
    )
    
    # Try to use invalid NUTS code
    with pytest.raises(ValueError) as exc_info:
        cache_manager.get_nuts_within_radius("INVALID", 100)
    
    assert "nicht gefunden" in str(exc_info.value).lower()


# ==================== Performance Integration Tests ====================

@pytest.mark.integration
@pytest.mark.slow
def test_scraper_workflow_large_dataset(
    integration_config,
    mock_logger,
    temp_dir
):
    """Test scraper workflow with large dataset.
    
    Verifies that the workflow handles many tenders efficiently.
    """
    # Create large mock response
    large_response = {
        "notices": [
            {
                "publication-number": f"TEST-2025-{i:06d}",
                "publication-date": "2025-12-20",
                "notice-title": f"Test Notice {i}",
                "buyer-name": "Test Buyer",
                "classification-cpv": ["71320000"]
            }
            for i in range(500)
        ]
    }
    
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json=large_response,
            status=200
        )
        rsps.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": []},
            status=200
        )
        
        # Run workflow
        api_client = TEDApiClient(rate_limit_delay=0)
        cache_manager = CacheManager(
            nuts_cache_file=integration_config["cache"]["nuts_file"],
            cpv_cache_file=integration_config["cache"]["cpv_file"],
            logger=mock_logger
        )
        
        regionen = cache_manager.get_nuts_within_radius(
            integration_config["suche"]["zentrum_nuts"],
            integration_config["suche"]["radius_km"]
        )
        
        notices = api_client.suche_ted_notices(
            cpv_codes=integration_config["suche"]["cpv_codes"],
            regionen=regionen,
            tage_zurueck=integration_config["suche"]["tage_zurueck"]
        )
        
        processor = DataProcessor(
            cpv_beschreibungen=cache_manager.load_cpv_codes()
        )
        
        verarbeitete = [
            processor.verarbeite_ausschreibung(notice)
            for notice in notices
        ]
        
        history_manager = HistoryManager(
            history_datei=integration_config["history"]["file"]
        )
        
        bekannte = history_manager.lade_history()
        marked, neue = history_manager.markiere_als_neu(verarbeitete, bekannte)
        
        exporter = ExcelExporter(
            ausgabe_verzeichnis=integration_config["ausgabe"]["verzeichnis"]
        )
        
        excel_file = exporter.erstelle_excel_export(
            marked,
            "large_dataset.xlsx"
        )
        
        # Verify results
        assert len(marked) == 500
        assert os.path.exists(excel_file)


# ==================== Configuration Integration Tests ====================

@pytest.mark.integration
def test_scraper_workflow_with_config_file(
    mock_config_file,
    mock_config,
    temp_dir,
    mock_logger
):
    """Test scraper workflow loading configuration from file.
    
    Verifies that config file is correctly used throughout workflow.
    """
    # Load config from file
    config = load_config(str(mock_config_file))
    
    # Initialize components with config
    cache_manager = CacheManager(
        nuts_cache_file=config["cache"]["nuts_file"],
        cpv_cache_file=config["cache"]["cpv_file"],
        logger=mock_logger
    )
    
    api_client = TEDApiClient(
        api_url=config["api"]["url"],
        timeout=config["api"]["timeout"],
        max_pages=config["suche"]["max_pages"]
    )
    
    history_manager = HistoryManager(
        history_datei=config["history"]["file"],
        retention_days=config["history"]["retention_days"]
    )
    
    # Verify components are initialized with correct values
    assert api_client.api_url == mock_config["api"]["url"]
    assert api_client.timeout == mock_config["api"]["timeout"]
    assert history_manager.retention_days == mock_config["history"]["retention_days"]
