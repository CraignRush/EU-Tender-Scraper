Architecture
============

Project Structure
-----------------

The project follows a modular architecture with clear separation of concerns:

.. code-block:: text

    EU-Vergabe-Scraper/
    ├── eu_vergabe_scraper/          # Main package
    │   ├── common/                  # Shared utilities
    │   │   ├── config.py           # Configuration loading (YAML + .env)
    │   │   ├── logging_setup.py    # Rotating log file handlers
    │   │   ├── cache.py            # NUTS/CPV cache with distance calc
    │   │   └── constants.py        # API fields, colors, formats
    │   ├── scraper/                 # Scraper modules
    │   │   ├── api_client.py       # TED API with retry logic
    │   │   ├── data_processor.py   # Data extraction & enrichment
    │   │   ├── history.py          # Deduplication tracking
    │   │   └── excel_exporter.py   # Excel with ISO week naming
    │   └── notifications/           # Notification system
    │       └── email_notifier.py   # SMTP with HTML tables & archiving
    ├── scripts/                     # Automation scripts
    │   ├── weekly_scraper.py       # Main orchestration script
    │   └── test_error_email.py     # Error notification testing
    ├── notebooks/                   # Interactive notebooks
    │   ├── ted_scraper.ipynb       # Main scraper workflow
    │   └── email_sender.ipynb      # Email notification
    ├── cache/                       # Cached data (gitignored)
    │   ├── nuts_cache.json         # NUTS geographic data
    │   ├── cpv_cache.json          # CPV descriptions
    │   ├── history.json            # Deduplication database
    │   └── last_query.json         # Last TED API query
    ├── output/                      # Excel files (gitignored)
    │   └── EU_Ausschreibungen_KW*.xlsx
    ├── logs/                        # Rotating logs (gitignored)
    │   └── ted_scraper.log
    ├── sent_emails/                 # Email archive (gitignored)
    │   └── YYYY/MM/                # Organized by year/month
    ├── tests/                       # Test suite
    │   ├── unit/                   # Unit tests
    │   ├── integration/            # Integration tests
    │   ├── fixtures/               # Test data
    │   └── conftest.py             # Pytest configuration
    ├── docs/                        # Sphinx documentation
    │   └── WEEKLY_SCRAPER_GUIDE.md # Automation setup guide
    └── deprecated/                  # Legacy code (PHP scraper)

Module Descriptions
-------------------

Common Utilities (``eu_vergabe_scraper.common``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**config.py**
    Configuration management for YAML and .env files.

**logging_setup.py**
    Centralized logging with rotating file handlers.

**cache.py**
    Manages NUTS geographic data and CPV code descriptions.
    Implements Haversine distance calculations for region searches.

**constants.py**
    Centralizes all hardcoded values (API fields, procedure types, colors, etc.).

Scraper Modules (``eu_vergabe_scraper.scraper``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**api_client.py**
    ``TEDApiClient`` class for querying the TED API with pagination and retry logic.

**data_processor.py**
    ``DataProcessor`` class for extracting and enriching tender data.
    Handles multilingual text extraction, date parsing, and NUTS/CPV lookups.

**history.py**
    ``HistoryManager`` class for tracking previously seen tenders.
    Implements automatic cleanup based on retention period.

**excel_exporter.py**
    ``ExcelExporter`` class for creating formatted Excel spreadsheets.
    Includes color coding, hyperlinks, and professional styling.

Notifications (``eu_vergabe_scraper.notifications``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**email_notifier.py**
    ``EmailNotifier`` class for sending email notifications via SMTP.
    Supports both HTML and plaintext formats with Excel attachments.

Data Flow
---------

Weekly Scraper Workflow (``scripts/weekly_scraper.py``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: text

    1. Load Configuration
       ├── config.yml (search params, API settings)
       ├── .env (SMTP credentials)
       └── Initialize logging (rotating file handler)
       ↓
    2. Initialize Components
       ├── CacheManager (NUTS/CPV data)
       ├── TEDApiClient (API queries)
       ├── DataProcessor (extraction)
       ├── HistoryManager (deduplication)
       ├── ExcelExporter (export)
       └── EmailNotifier (notifications)
       ↓
    3. Load Reference Data
       ├── NUTS geographic data (cached)
       ├── CPV code descriptions (cached)
       └── Calculate regions within radius
       ↓
    4. Query TED API
       ├── Construct search query (CPV + regions + date range)
       ├── Handle pagination (multiple pages)
       ├── Apply retry logic (exponential backoff)
       └── Save last query to cache/last_query.json
       ↓
    5. Process Results
       ├── Extract multilingual text (prioritize German)
       ├── Enrich with CPV descriptions
       ├── Convert NUTS codes to region names
       ├── Parse and format dates
       └── Calculate distances from center point
       ↓
    6. Track History
       ├── Load cache/history.json
       ├── Mark new vs. known tenders
       ├── Clean up old entries (retention_days)
       └── Save updated history
       ↓
    7. Export to Excel
       ├── Generate filename with ISO week (KW52_2025)
       ├── Apply formatting and colors (green=new, grey=known)
       ├── Add hyperlinks to TED website
       ├── Save to output/ directory
       └── Return file path
       ↓
    8. Send Notifications
       ├── Generate HTML email with embedded tender table
       ├── Include statistics (new vs. total)
       ├── Attach Excel file (if enabled)
       ├── Send via SMTP
       └── Archive to sent_emails/YYYY/MM/
       ↓
    9. Error Handling
       ├── Catch all exceptions
       ├── Send error notification email
       ├── Log detailed error with traceback
       └── Exit with code 1 (for scheduler monitoring)

Design Decisions
----------------

Refactoring from Notebooks
^^^^^^^^^^^^^^^^^^^^^^^^^^^

The project was originally implemented as Jupyter notebooks (``ted_scraper.ipynb``, ``email_sender.ipynb``).
The refactoring to a modular structure provides:

* **Testability**: Unit and integration tests now possible
* **Reusability**: Modules can be imported and used programmatically
* **Maintainability**: Clear separation of concerns reduces code duplication
* **Version Control**: Python modules are more git-friendly than notebook JSON

Dependency Injection
^^^^^^^^^^^^^^^^^^^^

All classes accept configuration and dependencies via constructor arguments:

.. code-block:: python

    # Good: Testable, no globals
    api_client = TEDApiClient(config=CONFIG, logger=logger)

    # Bad: Hard to test
    api_client = TEDApiClient()  # Uses global CONFIG

This approach enables:

* Easy unit testing with mock objects
* Independent module initialization
* Clear dependency visualization

Constants Centralization
^^^^^^^^^^^^^^^^^^^^^^^^

All hardcoded values are centralized in ``common/constants.py``:

* API field names
* Procedure type mappings
* Excel formatting colors
* Date/time formats
* Regular expressions

Benefits:

* Single source of truth
* Easy updates when TED API changes
* Improved code readability
* Reduced risk of typos

Caching Strategy
^^^^^^^^^^^^^^^^

NUTS and CPV data are cached locally to reduce API calls:

* First run: Downloads from Eurostat/EU SPARQL
* Subsequent runs: Loads from JSON cache files
* Manual refresh: ``force_reload=True`` parameter

This improves:

* Startup performance (no network latency)
* Reliability (works offline after first run)
* TED API rate limit compliance

Error Handling
^^^^^^^^^^^^^^

All modules implement comprehensive error handling:

* Retry logic with exponential backoff for API calls
* Graceful degradation (e.g., use code if description unavailable)
* Detailed logging at DEBUG and INFO levels
* User-friendly error messages

Logging Strategy
^^^^^^^^^^^^^^^^

Two-level logging:

* **File (DEBUG)**: Comprehensive diagnostics for troubleshooting
* **Console (INFO)**: Progress updates for user visibility

Rotating file handler prevents log files from growing indefinitely.
