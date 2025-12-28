"""Unit tests for cache management module.

Tests cover loading NUTS and CPV data, distance calculations,
and geographic region lookups with proper mocking of external API calls.
"""

import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import responses

from eu_vergabe_scraper.common.cache import CacheManager
from eu_vergabe_scraper.common.constants import (
    CPV_SPARQL_QUERY,
    EU_SPARQL_URL_DEFAULT,
    NUTS_URL_DEFAULT,
)


# ==================== Tests for NUTS Data Loading ====================

@pytest.mark.unit
def test_load_nuts_data_from_cache(temp_dir, nuts_sample_data, mock_logger):
    """Test loading NUTS data from existing cache file.
    
    Verifies that cached NUTS data is loaded from file without
    making external HTTP requests.
    """
    # Create cache file
    nuts_cache = temp_dir / "nuts_cache.json"
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    
    # Load from cache
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    data = manager.load_nuts_data()
    
    assert isinstance(data, dict)
    assert "features" in data
    assert len(data["features"]) == len(nuts_sample_data["features"])
    assert data["features"][0]["properties"]["id"] == "DE211"


@pytest.mark.unit
@responses.activate
def test_load_nuts_data_download(temp_dir, nuts_sample_data, mock_logger):
    """Test downloading NUTS data when cache doesn't exist.
    
    Verifies that NUTS data is downloaded from Eurostat when
    no cache file exists, and then cached locally.
    """
    # Mock HTTP response
    responses.add(
        responses.GET,
        NUTS_URL_DEFAULT,
        json=nuts_sample_data,
        status=200
    )
    
    nuts_cache = temp_dir / "nuts_cache.json"
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    data = manager.load_nuts_data()
    
    # Verify data was downloaded
    assert isinstance(data, dict)
    assert "features" in data
    assert len(data["features"]) > 0
    
    # Verify cache file was created
    assert nuts_cache.exists()
    
    # Verify cache content
    with open(nuts_cache, 'r', encoding='utf-8') as f:
        cached_data = json.load(f)
    assert cached_data == nuts_sample_data


@pytest.mark.unit
def test_load_nuts_data_force_reload(temp_dir, nuts_sample_data, mock_logger):
    """Test force reloading NUTS data ignores cache.
    
    Verifies that force_reload=True bypasses the cache and
    downloads fresh data.
    """
    # Create cache with old data
    nuts_cache = temp_dir / "nuts_cache.json"
    old_data = {"features": [{"old": "data"}]}
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(old_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    # Mock HTTP response
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.GET,
            NUTS_URL_DEFAULT,
            json=nuts_sample_data,
            status=200
        )
        
        data = manager.load_nuts_data(force_reload=True)
    
    # Verify fresh data was downloaded
    assert data == nuts_sample_data
    assert data != old_data


@pytest.mark.unit
@responses.activate
def test_load_nuts_data_download_failure(temp_dir, mock_logger):
    """Test handling of NUTS download failure.
    
    Verifies that RequestException is raised when download fails.
    """
    # Mock HTTP error
    responses.add(
        responses.GET,
        NUTS_URL_DEFAULT,
        status=500
    )
    
    nuts_cache = temp_dir / "nuts_cache.json"
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    with pytest.raises(Exception):  # requests.HTTPError
        manager.load_nuts_data()


# ==================== Tests for CPV Code Loading ====================

@pytest.mark.unit
def test_load_cpv_codes_from_cache(temp_dir, cpv_sample_data, mock_logger):
    """Test loading CPV codes from existing cache file.
    
    Verifies that cached CPV data is loaded from file without
    making external SPARQL requests.
    """
    # Create cache file
    cpv_cache = temp_dir / "cpv_cache.json"
    with open(cpv_cache, 'w', encoding='utf-8') as f:
        json.dump(cpv_sample_data, f)
    
    # Load from cache
    manager = CacheManager(
        cpv_cache_file=str(cpv_cache),
        logger=mock_logger
    )
    codes = manager.load_cpv_codes()
    
    assert isinstance(codes, dict)
    assert len(codes) == len(cpv_sample_data)
    assert "71200000" in codes
    assert codes["71200000"] == cpv_sample_data["71200000"]


@pytest.mark.unit
@responses.activate
def test_load_cpv_codes_download(temp_dir, cpv_sample_data, mock_logger):
    """Test downloading CPV codes via SPARQL when cache doesn't exist.
    
    Verifies that CPV codes are fetched via SPARQL query when
    no cache file exists, and then cached locally.
    """
    # Mock SPARQL response
    sparql_response = {
        "results": {
            "bindings": [
                {
                    "code": {"value": "71200000"},
                    "label": {"value": "Dienstleistungen von Architekturbüros"}
                },
                {
                    "code": {"value": "71220000"},
                    "label": {"value": "Architekturentwurf"}
                }
            ]
        }
    }
    
    responses.add(
        responses.POST,
        EU_SPARQL_URL_DEFAULT,
        json=sparql_response,
        status=200
    )
    
    cpv_cache = temp_dir / "cpv_cache.json"
    manager = CacheManager(
        cpv_cache_file=str(cpv_cache),
        logger=mock_logger
    )
    
    codes = manager.load_cpv_codes()
    
    # Verify data was downloaded
    assert isinstance(codes, dict)
    assert len(codes) == 2
    assert codes["71200000"] == "Dienstleistungen von Architekturbüros"
    
    # Verify cache file was created
    assert cpv_cache.exists()


@pytest.mark.unit
def test_load_cpv_codes_force_reload(temp_dir, mock_logger):
    """Test force reloading CPV codes ignores cache.
    
    Verifies that force_reload=True bypasses the cache and
    fetches fresh SPARQL data.
    """
    # Create cache with old data
    cpv_cache = temp_dir / "cpv_cache.json"
    old_data = {"00000000": "Old code"}
    with open(cpv_cache, 'w', encoding='utf-8') as f:
        json.dump(old_data, f)
    
    manager = CacheManager(
        cpv_cache_file=str(cpv_cache),
        logger=mock_logger
    )
    
    # Mock SPARQL response
    new_sparql_response = {
        "results": {
            "bindings": [
                {
                    "code": {"value": "71200000"},
                    "label": {"value": "New code"}
                }
            ]
        }
    }
    
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.POST,
            EU_SPARQL_URL_DEFAULT,
            json=new_sparql_response,
            status=200
        )
        
        codes = manager.load_cpv_codes(force_reload=True)
    
    # Verify fresh data was downloaded
    assert "71200000" in codes
    assert codes["71200000"] == "New code"
    assert "00000000" not in codes


# ==================== Tests for CPV Description Lookup ====================

@pytest.mark.unit
def test_get_cpv_description_found(temp_dir, cpv_sample_data, mock_logger):
    """Test retrieving CPV description for existing code.
    
    Verifies that the correct German description is returned
    for a valid CPV code.
    """
    cpv_cache = temp_dir / "cpv_cache.json"
    with open(cpv_cache, 'w', encoding='utf-8') as f:
        json.dump(cpv_sample_data, f)
    
    manager = CacheManager(
        cpv_cache_file=str(cpv_cache),
        logger=mock_logger
    )
    
    description = manager.get_cpv_description("71200000")
    
    assert description == "Dienstleistungen von Architekturbüros"


@pytest.mark.unit
def test_get_cpv_description_not_found(temp_dir, cpv_sample_data, mock_logger):
    """Test retrieving CPV description for non-existent code.
    
    Verifies that the original code is returned when no
    description is found.
    """
    cpv_cache = temp_dir / "cpv_cache.json"
    with open(cpv_cache, 'w', encoding='utf-8') as f:
        json.dump(cpv_sample_data, f)
    
    manager = CacheManager(
        cpv_cache_file=str(cpv_cache),
        logger=mock_logger
    )
    
    description = manager.get_cpv_description("99999999")
    
    assert description == "99999999"


# ==================== Tests for Haversine Distance Calculation ====================

@pytest.mark.unit
def test_calculate_haversine_distance_berlin_munich(mock_logger):
    """Test distance calculation between Berlin and Munich.
    
    Verifies that the Haversine formula correctly calculates
    the distance between two known cities.
    """
    manager = CacheManager(logger=mock_logger)
    
    # Berlin: 52.5200°N, 13.4050°E
    # Munich: 48.1351°N, 11.5820°E
    distance = manager.calculate_haversine_distance(
        52.5200, 13.4050,  # Berlin
        48.1351, 11.5820   # Munich
    )
    
    # Expected: ~504 km (allow 5 km tolerance)
    assert 500 <= distance <= 510


@pytest.mark.unit
def test_calculate_haversine_distance_same_location(mock_logger):
    """Test distance calculation for same location.
    
    Verifies that the distance between identical coordinates is zero.
    """
    manager = CacheManager(logger=mock_logger)
    
    distance = manager.calculate_haversine_distance(
        48.7665, 11.4257,  # Ingolstadt
        48.7665, 11.4257   # Ingolstadt
    )
    
    assert distance < 0.01  # Essentially zero


@pytest.mark.unit
def test_calculate_haversine_distance_ingolstadt_munich(mock_logger):
    """Test distance calculation between Ingolstadt and Munich.
    
    Verifies accurate distance for nearby cities.
    """
    manager = CacheManager(logger=mock_logger)
    
    # Ingolstadt: 48.7665°N, 11.4257°E
    # Munich: 48.1351°N, 11.5820°E
    distance = manager.calculate_haversine_distance(
        48.7665, 11.4257,  # Ingolstadt
        48.1351, 11.5820   # Munich
    )
    
    # Expected: ~70 km (allow 5 km tolerance)
    assert 65 <= distance <= 75


# ==================== Tests for NUTS Region Radius Search ====================

@pytest.mark.unit
def test_get_nuts_within_radius(temp_dir, nuts_sample_data, mock_logger):
    """Test finding NUTS regions within a specified radius.
    
    Verifies that all regions within the given radius from a
    center point are correctly identified.
    """
    nuts_cache = temp_dir / "nuts_cache.json"
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    # Find regions within 100 km of Ingolstadt (DE211)
    regions = manager.get_nuts_within_radius("DE211", 100)
    
    assert isinstance(regions, list)
    assert "DE211" in regions  # Center should be included
    assert len(regions) > 0


@pytest.mark.unit
def test_get_nuts_within_radius_small_radius(temp_dir, nuts_sample_data, mock_logger):
    """Test NUTS region search with very small radius.
    
    Verifies that only the center region is found when radius
    is very small (e.g., 1 km).
    """
    nuts_cache = temp_dir / "nuts_cache.json"
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    # Very small radius - should only include center
    regions = manager.get_nuts_within_radius("DE211", 1)
    
    assert len(regions) == 1
    assert regions[0] == "DE211"


@pytest.mark.unit
def test_get_nuts_within_radius_large_radius(temp_dir, nuts_sample_data, mock_logger):
    """Test NUTS region search with large radius.
    
    Verifies that multiple regions are found when radius
    is large enough to cover multiple areas.
    """
    nuts_cache = temp_dir / "nuts_cache.json"
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    # Large radius - should include multiple regions
    regions = manager.get_nuts_within_radius("DE211", 200)
    
    assert len(regions) >= 3  # Should include multiple regions
    assert "DE211" in regions
    assert "DE212" in regions  # Munich is ~70km away


@pytest.mark.unit
def test_get_nuts_within_radius_invalid_center(temp_dir, nuts_sample_data, mock_logger):
    """Test NUTS region search with invalid center code.
    
    Verifies that ValueError is raised when center NUTS code
    doesn't exist in the dataset.
    """
    nuts_cache = temp_dir / "nuts_cache.json"
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    with pytest.raises(ValueError) as exc_info:
        manager.get_nuts_within_radius("INVALID", 100)
    
    assert "nicht gefunden" in str(exc_info.value).lower()


# ==================== Tests for NUTS Name Lookup ====================

@pytest.mark.unit
def test_get_nuts_name_found(temp_dir, nuts_sample_data, mock_logger):
    """Test retrieving NUTS region name for existing code.
    
    Verifies that the correct region name is returned for
    a valid NUTS code.
    """
    nuts_cache = temp_dir / "nuts_cache.json"
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    name = manager.get_nuts_name("DE211")
    
    assert name == "Ingolstadt, Kreisfreie Stadt"


@pytest.mark.unit
def test_get_nuts_name_not_found(temp_dir, nuts_sample_data, mock_logger):
    """Test retrieving NUTS name for non-existent code.
    
    Verifies that the original code is returned when no
    matching region is found.
    """
    nuts_cache = temp_dir / "nuts_cache.json"
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        logger=mock_logger
    )
    
    name = manager.get_nuts_name("INVALID")
    
    assert name == "INVALID"


# ==================== Integration Tests ====================

@pytest.mark.unit
def test_cache_manager_complete_workflow(temp_dir, nuts_sample_data, cpv_sample_data, mock_logger):
    """Test complete cache manager workflow.
    
    Verifies that NUTS and CPV data can be loaded and used
    together in a typical workflow.
    """
    nuts_cache = temp_dir / "nuts_cache.json"
    cpv_cache = temp_dir / "cpv_cache.json"
    
    with open(nuts_cache, 'w', encoding='utf-8') as f:
        json.dump(nuts_sample_data, f)
    with open(cpv_cache, 'w', encoding='utf-8') as f:
        json.dump(cpv_sample_data, f)
    
    manager = CacheManager(
        nuts_cache_file=str(nuts_cache),
        cpv_cache_file=str(cpv_cache),
        logger=mock_logger
    )
    
    # Load both datasets
    nuts_data = manager.load_nuts_data()
    cpv_codes = manager.load_cpv_codes()
    
    # Use the data
    cpv_desc = manager.get_cpv_description("71200000")
    nuts_name = manager.get_nuts_name("DE211")
    distance = manager.calculate_haversine_distance(48.7665, 11.4257, 48.1351, 11.5820)
    regions = manager.get_nuts_within_radius("DE211", 100)
    
    # Verify everything works
    assert nuts_data is not None
    assert cpv_codes is not None
    assert "Architektur" in cpv_desc
    assert "Ingolstadt" in nuts_name
    assert 65 <= distance <= 75
    assert len(regions) > 0
