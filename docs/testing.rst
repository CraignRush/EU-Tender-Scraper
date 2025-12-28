Testing
=======

The EU Vergabe Scraper includes a comprehensive test suite with 80%+ code coverage.

Running Tests
-------------

Run All Tests
^^^^^^^^^^^^^

.. code-block:: bash

    pytest

Run with Verbose Output
^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: bash

    pytest -v

Run Specific Test File
^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: bash

    pytest tests/unit/test_config.py

Run Tests by Marker
^^^^^^^^^^^^^^^^^^^

.. code-block:: bash

    # Only unit tests
    pytest -m unit

    # Only integration tests
    pytest -m integration

    # Skip slow tests
    pytest -m "not slow"

Generate Coverage Report
^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: bash

    # Terminal report
    pytest --cov=eu_vergabe_scraper

    # HTML report
    pytest --cov=eu_vergabe_scraper --cov-report=html

    # Open the report
    open htmlcov/index.html  # Mac/Linux
    start htmlcov\\index.html  # Windows

Test Structure
--------------

Unit Tests (``tests/unit/``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Test individual modules in isolation with mocked dependencies:

* **test_config.py**: Configuration loading
* **test_cache.py**: NUTS/CPV cache management
* **test_api_client.py**: TED API communication
* **test_data_processor.py**: Data extraction and enrichment
* **test_history.py**: History tracking
* **test_excel_exporter.py**: Excel generation
* **test_email_notifier.py**: Email notifications

Integration Tests (``tests/integration/``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Test complete workflows with real components:

* **test_scraper_workflow.py**: Full scraping pipeline
* **test_email_workflow.py**: Full notification pipeline

Test Fixtures (``tests/fixtures/``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Sample data for testing:

* **ted_api_response.json**: Sample TED API response
* **nuts_sample.json**: Sample NUTS geographic data
* **cpv_sample.json**: Sample CPV codes
* **history_sample.json**: Sample history file

Writing New Tests
-----------------

Unit Test Example
^^^^^^^^^^^^^^^^^

.. code-block:: python

    import pytest
    from eu_vergabe_scraper.common import load_config

    def test_load_config_success(temp_dir):
        """Test successful configuration loading."""
        config_file = temp_dir / "config.yml"
        config_file.write_text("suche:\\n  cpv_codes: ['71000000']")
        
        config = load_config(str(config_file))
        
        assert config is not None
        assert "suche" in config
        assert config["suche"]["cpv_codes"] == ["71000000"]

    def test_load_config_missing_file():
        """Test configuration loading with missing file."""
        with pytest.raises(FileNotFoundError):
            load_config("nonexistent.yml")

Integration Test Example
^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    import pytest
    from eu_vergabe_scraper.common import CacheManager
    from eu_vergabe_scraper.scraper import TEDApiClient

    @pytest.mark.integration
    @pytest.mark.requires_network
    def test_full_scraper_workflow(mock_config, mock_logger):
        """Test complete scraper workflow from API to Excel."""
        # Initialize components
        cache = CacheManager(logger=mock_logger)
        api_client = TEDApiClient(mock_config, logger=mock_logger)
        
        # Load reference data
        cache.load_nuts_data()
        cache.load_cpv_codes()
        
        # Query API (mocked)
        results = api_client.suche_ted_notices(
            cpv_codes=["71000000"],
            regionen=["DE211"],
            start_datum="2025-12-01",
            end_datum="2025-12-27"
        )
        
        assert len(results) > 0
        assert "publication-number" in results[0]

Using Fixtures
^^^^^^^^^^^^^^

Fixtures are defined in ``conftest.py`` and automatically available:

.. code-block:: python

    def test_with_temp_dir(temp_dir):
        """Use temporary directory fixture."""
        test_file = temp_dir / "test.txt"
        test_file.write_text("test content")
        assert test_file.exists()

    def test_with_mock_config(mock_config):
        """Use mock configuration fixture."""
        assert "suche" in mock_config
        assert mock_config["suche"]["zentrum_nuts"] == "DE211"

    def test_with_sample_data(sample_ted_response):
        """Use sample TED API response fixture."""
        assert "results" in sample_ted_response
        assert len(sample_ted_response["results"]) > 0

Test Markers
------------

Available markers for categorizing tests:

* **@pytest.mark.unit**: Unit tests (fast, no external dependencies)
* **@pytest.mark.integration**: Integration tests (may be slower)
* **@pytest.mark.slow**: Tests that take significant time
* **@pytest.mark.requires_network**: Tests needing internet access
* **@pytest.mark.requires_credentials**: Tests needing SMTP credentials

Example:

.. code-block:: python

    @pytest.mark.unit
    def test_fast_unit_test():
        pass

    @pytest.mark.integration
    @pytest.mark.slow
    def test_full_pipeline():
        pass

Coverage Goals
--------------

The project aims for 80%+ code coverage:

* **Current coverage**: See pytest output or HTML report
* **Focus areas**: Business logic, data processing, API communication
* **Excluded**: UI code, deprecated modules

To check coverage:

.. code-block:: bash

    pytest --cov=eu_vergabe_scraper --cov-report=term-missing

The ``--cov-report=term-missing`` flag shows which lines are not covered.

Mocking External Services
--------------------------

TED API Requests
^^^^^^^^^^^^^^^^

Use the ``responses`` library to mock HTTP requests:

.. code-block:: python

    import responses
    from eu_vergabe_scraper.scraper import TEDApiClient

    @responses.activate
    def test_api_request():
        # Mock the TED API endpoint
        responses.add(
            responses.POST,
            "https://api.ted.europa.eu/v3/notices/search",
            json={"results": [], "total": 0},
            status=200
        )
        
        api_client = TEDApiClient(config, logger)
        results = api_client.suche_ted_notices(
            cpv_codes=["71000000"],
            regionen=["DE211"],
            start_datum="2025-12-01",
            end_datum="2025-12-27"
        )
        
        assert results == []

SMTP Email Sending
^^^^^^^^^^^^^^^^^^

Use ``unittest.mock`` to mock SMTP:

.. code-block:: python

    from unittest.mock import patch, MagicMock
    from eu_vergabe_scraper.notifications import EmailNotifier

    @patch('smtplib.SMTP')
    def test_send_email(mock_smtp):
        # Configure mock
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        # Send email
        notifier = EmailNotifier(config, credentials, logger)
        notifier.sende_email("test.xlsx")
        
        # Verify SMTP methods were called
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once()
        mock_server.send_message.assert_called_once()

Continuous Integration
----------------------

The test suite can be integrated with CI/CD pipelines:

GitHub Actions Example
^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    name: Tests

    on: [push, pull_request]

    jobs:
      test:
        runs-on: ubuntu-latest
        
        steps:
        - uses: actions/checkout@v3
        
        - name: Set up Python
          uses: actions/setup-python@v4
          with:
            python-version: '3.12'
        
        - name: Install dependencies
          run: |
            pip install -e .
            pip install pytest pytest-cov responses
        
        - name: Run tests
          run: pytest --cov=eu_vergabe_scraper --cov-fail-under=80

This ensures all commits maintain 80%+ coverage.
