"""Unit tests for TED API client module.

Tests cover query construction, API searches with pagination and retry logic,
link extraction, and proper mocking of HTTP requests.
"""

import time
from unittest.mock import Mock, patch

import pytest
import responses
from requests.exceptions import RequestException, Timeout

from eu_vergabe_scraper.scraper.api_client import TEDApiClient
from eu_vergabe_scraper.common.constants import (
    API_CONTENT_TYPE,
    TED_API_FIELDS,
    TED_API_URL_DEFAULT,
)


# ==================== Tests for Query Construction ====================

@pytest.mark.unit
def test_erstelle_suchanfrage_basic():
    """Test basic search query construction.
    
    Verifies that a valid TED API query is created with the
    correct structure and parameters.
    """
    client = TEDApiClient()
    
    query = client.erstelle_suchanfrage(
        cpv_codes=["71320000", "71322000"],
        regionen=["DE211", "DE212"],
        tage_zurueck=30
    )
    
    assert isinstance(query, dict)
    assert "query" in query
    assert "fields" in query
    assert "limit" in query
    assert "scope" in query
    assert "page" in query
    
    # Check query string construction
    assert "classification-cpv IN (71320000 71322000)" in query["query"]
    assert "place-of-performance IN (DE211 DE212)" in query["query"]
    assert "publication-date >=" in query["query"]
    
    # Check default values
    assert query["limit"] == 100
    assert query["scope"] == "ACTIVE"
    assert query["page"] == 1


@pytest.mark.unit
def test_erstelle_suchanfrage_custom_fields():
    """Test query construction with custom field list.
    
    Verifies that custom field lists override the default fields.
    """
    client = TEDApiClient()
    custom_fields = ["publication-number", "notice-title"]
    
    query = client.erstelle_suchanfrage(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=7,
        fields=custom_fields
    )
    
    assert query["fields"] == custom_fields
    assert len(query["fields"]) == 2


@pytest.mark.unit
def test_erstelle_suchanfrage_date_calculation():
    """Test correct date calculation in query.
    
    Verifies that the start date is correctly calculated based
    on the number of days back.
    """
    from datetime import datetime, timedelta
    
    client = TEDApiClient()
    tage_zurueck = 15
    
    query = client.erstelle_suchanfrage(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=tage_zurueck
    )
    
    # Extract date from query string
    query_str = query["query"]
    expected_date = (datetime.now() - timedelta(days=tage_zurueck)).strftime("%Y%m%d")
    
    assert expected_date in query_str


@pytest.mark.unit
def test_erstelle_suchanfrage_single_values():
    """Test query construction with single CPV code and region.
    
    Verifies that queries work with single values (not just lists).
    """
    client = TEDApiClient()
    
    query = client.erstelle_suchanfrage(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    assert "71320000" in query["query"]
    assert "DE211" in query["query"]


# ==================== Tests for API Search ====================

@pytest.mark.unit
@responses.activate
def test_suche_ted_notices_single_page():
    """Test successful API search with single page of results.
    
    Verifies that a single-page search correctly retrieves
    and returns all notices.
    """
    # Mock API response
    mock_response = {
        "notices": [
            {"publication-number": "123456-2025"},
            {"publication-number": "123457-2025"}
        ]
    }
    
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json=mock_response,
        status=200
    )
    
    client = TEDApiClient(max_pages=1)
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    assert len(notices) == 2
    assert notices[0]["publication-number"] == "123456-2025"
    assert len(responses.calls) == 1


@pytest.mark.unit
@responses.activate
def test_suche_ted_notices_with_pagination():
    """Test API search with multiple pages.
    
    Verifies that pagination works correctly and all pages
    are retrieved and combined.
    """
    # Mock responses for multiple pages
    page1_response = {
        "notices": [
            {"publication-number": "123456-2025"},
            {"publication-number": "123457-2025"}
        ]
    }
    page2_response = {
        "notices": [
            {"publication-number": "123458-2025"}
        ]
    }
    page3_response = {
        "notices": []  # Empty page signals end
    }
    
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json=page1_response,
        status=200
    )
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json=page2_response,
        status=200
    )
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json=page3_response,
        status=200
    )
    
    client = TEDApiClient(max_pages=5, rate_limit_delay=0)
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    assert len(notices) == 3
    assert len(responses.calls) == 3  # Should stop after empty page


@pytest.mark.unit
@responses.activate
def test_suche_ted_notices_max_pages_limit():
    """Test that max_pages limit is respected.
    
    Verifies that search stops after max_pages even if more
    results are available.
    """
    # Mock response with data on all pages
    mock_response = {
        "notices": [
            {"publication-number": f"12345{i}-2025"}
            for i in range(10)
        ]
    }
    
    # Add many responses
    for _ in range(10):
        responses.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json=mock_response,
            status=200
        )
    
    client = TEDApiClient(max_pages=3, rate_limit_delay=0)
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    # Should only fetch 3 pages
    assert len(responses.calls) == 3
    assert len(notices) == 30  # 10 notices per page * 3 pages


@pytest.mark.unit
@responses.activate
def test_suche_ted_notices_with_retry_success():
    """Test retry logic on temporary failure.
    
    Verifies that failed requests are retried and eventually
    succeed.
    """
    # First attempt fails, second succeeds
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        body=RequestException("Temporary error"),
        status=500
    )
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": [{"publication-number": "123456-2025"}]},
        status=200
    )
    
    client = TEDApiClient(retry_attempts=3, retry_delay=0, max_pages=1, max_results_per_page=10)
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    # Should succeed after retry (page 1 fails, retry succeeds)
    assert len(notices) == 1
    assert len(responses.calls) == 2


@pytest.mark.unit
@responses.activate
def test_suche_ted_notices_all_retries_fail():
    """Test behavior when all retries fail.
    
    Verifies that search returns partial results when a page
    fails after all retry attempts.
    """
    # First page succeeds
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": [{"publication-number": "123456-2025"}]},
        status=200
    )
    
    # Second page fails all attempts
    for _ in range(3):
        responses.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            body=RequestException("Persistent error"),
            status=500
        )
    
    client = TEDApiClient(retry_attempts=3, retry_delay=0, rate_limit_delay=0)
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    # Should return results from first page only
    assert len(notices) == 1


@pytest.mark.unit
@responses.activate
def test_suche_ted_notices_timeout_retry():
    """Test retry logic on timeout.
    
    Verifies that timeout errors trigger retries.
    """
    # First attempt times out, second succeeds
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        body=Timeout("Request timeout"),
    )
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": [{"publication-number": "123456-2025"}]},
        status=200
    )
    
    client = TEDApiClient(retry_attempts=3, retry_delay=0, max_pages=1, max_results_per_page=10)
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    assert len(notices) == 1
    assert len(responses.calls) == 2


@pytest.mark.unit
@responses.activate
def test_suche_ted_notices_empty_response():
    """Test handling of empty response from API.
    
    Verifies that empty response on first page returns empty list.
    """
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": []},
        status=200
    )
    
    client = TEDApiClient()
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    assert len(notices) == 0
    assert len(responses.calls) == 1


# ==================== Tests for Rate Limiting ====================

@pytest.mark.unit
@responses.activate
def test_rate_limiting_delay():
    """Test that rate limiting delay is applied between pages.
    
    Verifies that the configured delay is applied between
    successive page requests.
    """
    # Mock responses for 2 pages
    for _ in range(2):
        responses.add(
            responses.POST,
            TED_API_URL_DEFAULT,
            json={"notices": [{"publication-number": "123456-2025"}]},
            status=200
        )
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": []},
        status=200
    )
    
    client = TEDApiClient(max_pages=3, rate_limit_delay=0.1)
    
    start_time = time.time()
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    elapsed_time = time.time() - start_time
    
    # Should have delays between 3 requests (2 delays)
    assert elapsed_time >= 0.2  # At least 2 * 0.1 seconds


# ==================== Tests for Link Extraction ====================

@pytest.mark.unit
def test_extrahiere_links_complete():
    """Test link extraction with all link types.
    
    Verifies that XML and PDF links are correctly extracted
    from a notice.
    """
    client = TEDApiClient()
    
    notice = {
        "links": {
            "xml": {
                "MUL": "https://ted.europa.eu/123456.xml"
            },
            "pdf": {
                "DEU": "https://ted.europa.eu/123456-de.pdf",
                "ENG": "https://ted.europa.eu/123456-en.pdf"
            }
        }
    }
    
    links = client.extrahiere_links(notice)
    
    assert "xml" in links
    assert "pdf" in links
    assert links["xml"]["MUL"] == "https://ted.europa.eu/123456.xml"
    assert links["pdf"]["DEU"] == "https://ted.europa.eu/123456-de.pdf"


@pytest.mark.unit
def test_extrahiere_links_missing():
    """Test link extraction when links are missing.
    
    Verifies that empty dict is returned when notice has no links.
    """
    client = TEDApiClient()
    
    notice = {"publication-number": "123456-2025"}
    
    links = client.extrahiere_links(notice)
    
    # Returns dict with empty xml and pdf
    assert links == {"xml": {}, "pdf": {}}


@pytest.mark.unit
def test_extrahiere_links_invalid_format():
    """Test link extraction with invalid link format.
    
    Verifies that invalid link structure returns empty dict.
    """
    client = TEDApiClient()
    
    notice = {
        "links": "invalid_string_not_dict"
    }
    
    links = client.extrahiere_links(notice)
    
    # Returns empty dict for invalid format
    assert links == {}


@pytest.mark.unit
def test_extrahiere_links_partial():
    """Test link extraction with only some link types.
    
    Verifies that partial link data is correctly handled.
    """
    client = TEDApiClient()
    
    notice = {
        "links": {
            "pdf": {
                "DEU": "https://ted.europa.eu/123456.pdf"
            }
        }
    }
    
    links = client.extrahiere_links(notice)
    
    assert "pdf" in links
    assert "xml" in links
    assert links["pdf"]["DEU"] == "https://ted.europa.eu/123456.pdf"
    assert links["xml"] == {}


# ==================== Integration Tests ====================

@pytest.mark.unit
@responses.activate
def test_complete_search_workflow(sample_ted_response):
    """Test complete search workflow with realistic data.
    
    Verifies that a full search workflow with realistic TED
    API response data works correctly.
    """
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": sample_ted_response["results"]},  # Convert results to notices format
        status=200
    )
    responses.add(
        responses.POST,
        TED_API_URL_DEFAULT,
        json={"notices": []},
        status=200
    )
    
    client = TEDApiClient(rate_limit_delay=0)
    
    notices = client.suche_ted_notices(
        cpv_codes=["71320000"],
        regionen=["DE211"],
        tage_zurueck=30
    )
    
    assert len(notices) == len(sample_ted_response["results"])
    assert all("publication-number" in notice for notice in notices)


@pytest.mark.unit
def test_client_configuration():
    """Test TEDApiClient initialization with custom configuration.
    
    Verifies that all configuration parameters are correctly
    stored and accessible.
    """
    client = TEDApiClient(
        api_url="https://custom.api.url",
        timeout=60,
        max_pages=5,
        max_results_per_page=50,
        retry_attempts=5,
        retry_delay=3,
        rate_limit_delay=1.0,
        api_scope="TEST"
    )
    
    assert client.api_url == "https://custom.api.url"
    assert client.timeout == 60
    assert client.max_pages == 5
    assert client.max_results_per_page == 50
    assert client.retry_attempts == 5
    assert client.retry_delay == 3
    assert client.rate_limit_delay == 1.0
    assert client.api_scope == "TEST"

