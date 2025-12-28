Configuration
=============

The EU Vergabe Scraper uses two configuration files:

* ``config.yml``: Search parameters, API settings, output formatting
* ``.env``: Sensitive credentials (SMTP, email recipients)

config.yml Structure
--------------------

Search Parameters (``suche``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    suche:
      cpv_codes:
        - "71000000"  # Architecture/engineering services
        - "71200000"  # Architecture services
      zentrum_nuts: "DE211"  # Ingolstadt
      radius_km: 100
      tage_zurueck: 26

* **cpv_codes**: List of CPV codes for service types
* **zentrum_nuts**: Center NUTS3 region code
* **radius_km**: Search radius in kilometers
* **tage_zurueck**: Days to look back for tenders

TED API Settings (``api``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    api:
      url: "https://api.ted.europa.eu/v3/notices/search"
      max_ergebnisse: 100
      max_pages: 10
      timeout: 30
      retry_attempts: 3
      retry_delay: 2
      rate_limit_delay: 0.5
      scope: "ACTIVE"

* **url**: TED API endpoint
* **max_ergebnisse**: Maximum results per page (100 is API limit)
* **max_pages**: Maximum number of pages to retrieve
* **timeout**: Request timeout in seconds
* **retry_attempts**: Number of retry attempts for failed requests
* **retry_delay**: Base delay between retries in seconds (uses exponential backoff)
* **rate_limit_delay**: Pause between API pages to avoid rate limiting
* **scope**: Search scope (ACTIVE = only active tenders)

Output Settings (``ausgabe``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    ausgabe:
      verzeichnis: ""  # Current directory
      dateiname_praefix: "EU_Ausschreibungen"
      datum_format: "%Y-%m-%d"

Email Settings (``email``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    email:
      enabled: true
      smtp_server: "smtp.ionos.de"
      smtp_port: 587
      use_tls: true
      subject: "Neue EU-Ausschreibungen gefunden"
      format: "html"  # or "plain"
      send_on_no_results: true
      attach_excel: true

* **enabled**: Enable/disable email notifications
* **smtp_server**: SMTP server hostname
* **smtp_port**: SMTP port (usually 587 for TLS)
* **use_tls**: Use TLS encryption (recommended)
* **subject**: Email subject line
* **format**: Email format (``html`` for rich formatting with embedded tables, ``plain`` for simple text)
* **send_on_no_results**: Send email even when no new tenders are found (useful for weekly confirmation)
* **attach_excel**: Attach Excel file to email

**Email Features:**

* **HTML Emails**: Rich formatting with embedded tender table (6 core columns visible in inbox)
* **Color Coding**: Green background for new tenders, grey for previously seen
* **Clickable Links**: Notice numbers link directly to TED website
* **Statistics**: Summary showing new vs. total tenders found
* **Excel Attachment**: Complete data with all fields (if ``attach_excel: true``)
* **Email Archiving**: All sent emails automatically archived to ``sent_emails/YYYY/MM/`` with metadata
* **Error Notifications**: Automatic error emails sent when scraper fails, includes error message and log file reference

**Note**: SMTP credentials (username, password, recipients) are loaded from ``.env`` file for security.

History Settings (``history``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    history:
      file: "cache/history.json"
      retention_days: 90

* **file**: Path to history JSON file (stored in cache directory)
* **retention_days**: Days to retain history before automatic cleanup (0 = never delete)

**History Tracking:**

The history system prevents duplicate notifications by tracking all previously seen tenders:

* Stores notice number, title, and first-seen timestamp for each tender
* Automatically marks tenders as "new" (green) or "known" (grey) in Excel and emails
* Runs automatic cleanup on each scraper execution to remove entries older than ``retention_days``
* Typical values: 90 days for weekly runs, 180-365 days for less frequent execution

Output Settings (``ausgabe``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    ausgabe:
      verzeichnis: "output"
      dateiname_praefix: "EU_Ausschreibungen"

* **verzeichnis**: Directory for Excel output files (created automatically if missing)
* **dateiname_praefix**: Filename prefix for Excel files

**Filename Format:**

Excel files use ISO 8601 week numbering:

* Format: ``{praefix}_KW{week}_{year}.xlsx``
* Example: ``EU_Ausschreibungen_KW52_2025.xlsx``
* Week starts on Monday (European standard)
* Week 1 is the first week with a Thursday in the new year

Cache Settings (``cache``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    cache:
      nuts_file: "cache/nuts_cache.json"
      cpv_file: "cache/cpv_cache.json"
      nuts_url: "https://raw.githubusercontent.com/eurostat/Nuts2json/master/pub/v2/2021/4326/nutspt_3.json"
      cpv_sparql_url: "https://publications.europa.eu/webapi/rdf/sparql"

* **nuts_file**: Cache file for NUTS geographic data
* **cpv_file**: Cache file for CPV code descriptions
* **nuts_url**: Eurostat API URL for downloading NUTS data
* **cpv_sparql_url**: EU Publications Office SPARQL endpoint for CPV descriptions

**Caching Behavior:**

* First run downloads NUTS and CPV data from external sources (requires internet)
* Subsequent runs load from local cache files (works offline)
* Cache files stored in ``cache/`` directory (gitignored)
* Manual refresh: Delete cache files to force re-download

Logging Settings (``logging``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    logging:
      file: "ted_scraper.log"
      file_level: "DEBUG"
      console_level: "INFO"
      max_size_mb: 5
      backup_count: 3

.env File Structure
-------------------

The ``.env`` file contains sensitive credentials:

.. code-block:: ini

    # SMTP Authentication (required for email notifications)
    SMTP_USER=your-email@example.com
    SMTP_PASSWORD=your-app-specific-password

    # Email Recipients (required, comma-separated for multiple)
    EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com

    # Sender Display Name (optional, defaults to "TED Scraper")
    EMAIL_SENDER_NAME=EU Tender Monitor

**Security Note**: The ``.env`` file is gitignored and never committed to version control.

Environment Variables
^^^^^^^^^^^^^^^^^^^^^

* **SMTP_USER**: Email account username for sending notifications via SMTP
* **SMTP_PASSWORD**: App-specific password (NOT your regular email password!)

  * For Gmail: Generate at https://myaccount.google.com/apppasswords
  * For Ionos: Use webmail app password from settings
  * For Office 365: Use app password from account security settings

* **EMAIL_RECIPIENTS**: Comma-separated list of notification recipients (required)

  * Single recipient: ``recipient@example.com``
  * Multiple recipients: ``user1@example.com,user2@example.com,user3@example.com``
  * Both success and error emails sent to all recipients

* **EMAIL_SENDER_NAME**: Display name shown in "From" field (optional, defaults to "TED Scraper")

**Creating .env File:**

1. Copy ``.env.example`` (if available) or create new ``.env`` file in project root
2. Fill in your SMTP credentials and recipient email addresses
3. Save file - it will be automatically loaded by the scraper
4. Verify credentials by running ``python scripts/test_error_email.py``

Configuration Validation
-------------------------

The package validates configuration at runtime:

.. code-block:: python

    from eu_vergabe_scraper.common import load_config

    try:
        config = load_config("config.yml")
    except FileNotFoundError:
        print("config.yml not found!")
    except ValueError as e:
        print(f"Invalid YAML: {e}")

Example Configurations
----------------------

Minimal Configuration
^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    suche:
      cpv_codes: ["71000000"]
      zentrum_nuts: "DE211"
      radius_km: 50
      tage_zurueck: 7

    email:
      enabled: false

Production Configuration
^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: yaml

    suche:
      cpv_codes:
        - "71000000"
        - "71200000"
        - "71300000"
      zentrum_nuts: "DE211"
      radius_km: 100
      tage_zurueck: 26

    ted_api:
      max_ergebnisse: 1000
      seiten_groesse: 100
      wartezeit_sekunden: 0.5
      max_versuche: 3

    email:
      enabled: true
      smtp_server: "smtp.ionos.de"
      smtp_port: 587
      use_tls: true
      attach_excel: true

    history:
      automatische_bereinigung: true
      behalte_tage: 365

    logging:
      file_level: "DEBUG"
      console_level: "INFO"
