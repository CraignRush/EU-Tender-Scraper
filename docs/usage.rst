Usage
=====

The EU Vergabe Scraper can be used in four ways:

1. **Weekly Automation**: Scheduled execution with ``weekly_scraper.py`` (recommended for production)
2. **Interactive Notebooks**: For development, testing, and debugging
3. **Programmatic API**: Import modules in your own scripts
4. **Command Line**: Manual one-off executions

Weekly Automation (Recommended)
--------------------------------

The ``weekly_scraper.py`` script orchestrates the complete workflow and is designed for scheduled execution.

Manual Execution
^^^^^^^^^^^^^^^^

.. code-block:: bash

    # Activate environment
    micromamba activate EU-Vergabe-Scraper

    # Run scraper
    python scripts/weekly_scraper.py

The script will:

1. Query TED API for tenders matching your criteria (from ``config.yml``)
2. Process and enrich data with CPV/NUTS descriptions
3. Export to Excel with ISO week naming (e.g., ``output/EU_Ausschreibungen_KW52_2025.xlsx``)
4. Send HTML email notification with embedded tender table and Excel attachment
5. Archive email copy to ``sent_emails/YYYY/MM/`` directory
6. On error: Send error notification email with log file reference

**Exit Codes:**

* ``0``: Success (use for monitoring in schedulers)
* ``1``: Error (triggers error notification email)

Scheduled Execution
^^^^^^^^^^^^^^^^^^^

**Windows (Task Scheduler):**

.. code-block:: text

    Program: C:\Users\YourName\path\to\.conda\python.exe
    Arguments: scripts\weekly_scraper.py
    Start in: C:\Users\YourName\path\to\EU-Vergabe-Scraper
    Trigger: Weekly, Monday 8:00 AM

**Linux (Cron):**

.. code-block:: bash

    # Edit crontab
    crontab -e

    # Add weekly run (Monday 8 AM)
    0 8 * * 1 cd /opt/EU-Vergabe-Scraper && /opt/micromamba/envs/EU-Vergabe-Scraper/bin/python scripts/weekly_scraper.py >> logs/cron.log 2>&1

**Linux (Systemd Timer):**

.. code-block:: bash

    # See docs/WEEKLY_SCRAPER_GUIDE.md for complete systemd setup
    systemctl enable ted-scraper.timer
    systemctl start ted-scraper.timer

For complete automation setup guides, see ``docs/WEEKLY_SCRAPER_GUIDE.md``.

Interactive Notebooks
----------------------

Running the TED Scraper
^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: bash

    jupyter notebook notebooks/ted_scraper.ipynb

The notebook guides you through:

1. Loading configuration
2. Initializing components
3. Querying the TED API
4. Processing and enriching data
5. Exporting to Excel
6. Displaying results

Running the Email Sender
^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: bash

    jupyter notebook notebooks/email_sender.ipynb

The notebook demonstrates:

1. Loading configuration and credentials
2. Finding the latest Excel file
3. Generating email previews
4. Sending notifications

Programmatic Usage
------------------

Complete Scraper Workflow
^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    from eu_vergabe_scraper.common import load_config, setup_logging, CacheManager
    from eu_vergabe_scraper.scraper import (
        TEDApiClient, DataProcessor, HistoryManager, ExcelExporter
    )
    from datetime import datetime, timedelta

    # Setup
    config = load_config("config.yml")
    logger = setup_logging(config=config)

    # Initialize components
    cache = CacheManager(logger=logger)
    api_client = TEDApiClient(config, logger=logger)
    processor = DataProcessor(config, cache, logger=logger)
    history = HistoryManager(config, logger=logger)
    exporter = ExcelExporter(config, logger=logger)

    # Load reference data
    cache.load_nuts_data()
    cache.load_cpv_codes()

    # Calculate search regions
    zentrum = config["suche"]["zentrum_nuts"]
    radius = config["suche"]["radius_km"]
    regionen = cache.get_nuts_within_radius(zentrum, radius)

    # Query API
    end_date = datetime.now()
    start_date = end_date - timedelta(days=config["suche"]["tage_zurueck"])
    
    results = api_client.suche_ted_notices(
        cpv_codes=config["suche"]["cpv_codes"],
        regionen=regionen,
        start_datum=start_date.strftime("%Y-%m-%d"),
        end_datum=end_date.strftime("%Y-%m-%d")
    )

    # Process and track
    processed = [processor.verarbeite_ausschreibung(r) for r in results]
    processed = [p for p in processed if p]  # Filter None
    
    hist = history.lade_history()
    processed_with_status = history.markiere_als_neu(processed, hist)

    # Export
    if processed_with_status:
        excel_file = exporter.erstelle_excel_export(
            processed_with_status,
            api_client.last_query
        )
        history.speichere_history(
            hist,
            [p for p in processed_with_status if p.get("neu")]
        )
        print(f"Exported to: {excel_file}")

Sending Email Notifications
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    from eu_vergabe_scraper.common import load_config, load_env_file, setup_logging
    from eu_vergabe_scraper.notifications import EmailNotifier

    # Setup
    config = load_config("config.yml")
    credentials = load_env_file(".env")
    logger = setup_logging(name="EmailSender", config=config)

    # Initialize and send
    notifier = EmailNotifier(config, credentials, logger)
    
    try:
        excel_file = notifier.finde_neueste_excel_datei()
        notifier.sende_email(excel_file)
        print("Email sent successfully")
    except FileNotFoundError:
        print("No Excel file found")
    except Exception as e:
        print(f"Error: {e}")

Generate Email Preview
^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    # Generate HTML preview without sending
    notifier = EmailNotifier(config, credentials, logger)
    excel_file = notifier.finde_neueste_excel_datei()
    
    preview_file = notifier.generiere_vorschau(excel_file)
    print(f"Preview saved to: {preview_file}")

Common Tasks
------------

Manual Excel Generation
^^^^^^^^^^^^^^^^^^^^^^^

Generate Excel file without sending email:

.. code-block:: python

    from eu_vergabe_scraper.common import load_config, setup_logging
    from eu_vergabe_scraper.scraper import ExcelExporter
    from datetime import datetime

    config = load_config("config.yml")
    logger = setup_logging(config=config)
    exporter = ExcelExporter(config, logger=logger)

    # Sample data (in practice, load from scraper)
    tenders = [
        {
            "notice_id": "123456-2025",
            "title": "Bridge Construction Services",
            "buyer": "City of Munich",
            "published": "2025-12-20",
            "deadline": "2026-01-15",
            "location": "Munich, Germany",
            "cpv_codes": ["71322300"],
            "neu": True  # Mark as new (green)
        }
    ]

    excel_file = exporter.erstelle_excel_export(tenders)
    print(f"Excel created: {excel_file}")

Find Latest Excel File
^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    from pathlib import Path
    import re

    output_dir = Path("output")
    excel_files = sorted(
        output_dir.glob("EU_Ausschreibungen_KW*.xlsx"),
        key=lambda f: f.stat().st_mtime,
        reverse=True
    )

    if excel_files:
        latest = excel_files[0]
        print(f"Latest: {latest.name}")

        # Extract week and year
        match = re.search(r'KW(\d+)_(\d{4})', latest.name)
        if match:
            week, year = match.groups()
            print(f"Week {week} of {year}")

View Email Archive
^^^^^^^^^^^^^^^^^^

.. code-block:: python

    import json
    from pathlib import Path

    # List all archived emails
    sent_dir = Path("sent_emails")
    for metadata_file in sent_dir.rglob("*.json"):
        with open(metadata_file) as f:
            meta = json.load(f)
        
        print(f"Sent: {meta['timestamp']}")
        print(f"Subject: {meta['subject']}")
        print(f"Recipients: {', '.join(meta['recipients'])}")
        print(f"Attachments: {len(meta['attachments'])}")
        print()

Update NUTS/CPV Cache
^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    from eu_vergabe_scraper.common import CacheManager, setup_logging

    logger = setup_logging()
    cache = CacheManager(logger=logger)
    
    # Force refresh NUTS data from Eurostat
    cache.load_nuts_data(force_reload=True)
    print("✓ NUTS data updated")
    
    # Force refresh CPV codes from EU SPARQL
    cache.load_cpv_codes(force_reload=True)
    print("✓ CPV codes updated")

Calculate Distance Between Regions
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    cache = CacheManager()
    cache.load_nuts_data()

    # Distance from Ingolstadt to Munich
    distance = cache.calculate_haversine_distance(
        48.7665, 11.4257,  # Ingolstadt
        48.1351, 11.5820   # Munich
    )
    print(f"Distance: {distance:.1f} km")

Get Regions Within Radius
^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    regions = cache.get_nuts_within_radius("DE211", 100)
    print(f"Found {len(regions)} regions")
    
    for region in regions[:5]:
        name = cache.get_nuts_name(region)
        print(f"  {region}: {name}")

Clean Up Old History
^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

    from eu_vergabe_scraper.scraper import HistoryManager

    history_mgr = HistoryManager(config)
    hist = history_mgr.lade_history()
    
    # Remove entries older than 180 days
    cleaned = history_mgr.bereinige_history(hist, behalte_tage=180)
    history_mgr.speichere_history(cleaned, [])
    
    print(f"Removed {len(hist) - len(cleaned)} old entries")

Automated Workflows
-------------------

Linux/Container Cron
^^^^^^^^^^^^^^^^^^^^

Create a shell script ``run_scraper.sh``:

.. code-block:: bash

    #!/bin/bash
    cd /opt/EU-Vergabe-Scraper
    source .venv/bin/activate  # or: micromamba activate EU-Vergabe-Scraper
    python scripts/weekly_scraper.py

Make executable and schedule with cron:

.. code-block:: bash

    chmod +x run_scraper.sh
    crontab -e
    # Add: 0 8 * * 1 /opt/EU-Vergabe-Scraper/run_scraper.sh

For complete Proxmox LXC container setup, see ``docs/WEEKLY_SCRAPER_GUIDE.md``.

Testing Email Notifications
---------------------------

Test Error Email
^^^^^^^^^^^^^^^^

Verify email configuration by sending a test error notification:

.. code-block:: bash

    python scripts/test_error_email.py

This sends a sample error email to verify:

* SMTP credentials are correct
* Recipients receive emails
* Email format renders properly
* Error notification workflow works

Expected output:

.. code-block:: text

    Testing error email functionality...
    ✓ Configuration loaded
    ✓ Credentials loaded from .env
    ✓ Error email sent successfully

Check Email Output
^^^^^^^^^^^^^^^^^^

After running the scraper, verify outputs:

* **Email Inbox**: Check for success email with tender table
* **Excel File**: ``output/EU_Ausschreibungen_KW*.xlsx``
* **Email Archive**: ``sent_emails/YYYY/MM/*.eml`` and ``*.json`` metadata
* **Logs**: ``logs/ted_scraper.log`` for detailed execution log

Troubleshooting
---------------

No Results Found
^^^^^^^^^^^^^^^^

* **Check CPV codes**: Verify they exist at https://simap.ted.europa.eu/cpv
* **Verify NUTS region**: Ensure ``zentrum_nuts`` is valid NUTS3 code (e.g., DE211)
* **Increase radius**: Try larger ``radius_km`` (e.g., 100 → 200)
* **Extend lookback**: Increase ``tage_zurueck`` (e.g., 7 → 30 days)
* **Check TED API**: Visit https://api.ted.europa.eu/v3/notices/search to verify accessibility
* **Review logs**: Check ``logs/ted_scraper.log`` for API errors

Email Sending Fails
^^^^^^^^^^^^^^^^^^^

* **Verify SMTP credentials**: Check ``SMTP_USER`` and ``SMTP_PASSWORD`` in ``.env``
* **Test credentials**: Run ``python scripts/test_error_email.py``
* **Check SMTP server**: Verify ``smtp_server`` and ``smtp_port`` in ``config.yml``
* **App passwords**: Use app-specific password, not regular account password

  * Gmail: https://myaccount.google.com/apppasswords
  * Ionos: Webmail → Settings → App Passwords
  * Office 365: Account Security → App Passwords

* **Firewall**: Ensure outbound port 587 (SMTP) is allowed
* **Recipient addresses**: Verify ``EMAIL_RECIPIENTS`` has valid email addresses
* **Check logs**: Look for "✓ Email sent successfully" in ``logs/ted_scraper.log``

Excel File Not Generated
^^^^^^^^^^^^^^^^^^^^^^^^^

* **Check output directory**: Verify ``ausgabe.verzeichnis`` exists or can be created
* **File permissions**: Ensure write access to output directory
* **Verify openpyxl**: Run ``pip list | grep openpyxl`` (should show version 3.x+)
* **Check logs**: Look for Excel export errors in ``logs/ted_scraper.log``
* **Test manually**: Run ``python scripts/weekly_scraper.py`` and check for errors

Import Errors
^^^^^^^^^^^^^

* **Install package**: Run ``pip install -e .`` from project root
* **Activate environment**: Run ``micromamba activate EU-Vergabe-Scraper``
* **Check Python version**: Run ``python --version`` (should be 3.12+)
* **Verify installation**: Run ``pip show eu-vergabe-scraper``
* **Clean install**: Delete ``*.egg-info`` and reinstall with ``pip install -e .``

Scheduler Not Running
^^^^^^^^^^^^^^^^^^^^^

**Windows Task Scheduler:**

* **Check task history**: Task Scheduler → Select task → History tab
* **Verify Python path**: Use full path to conda/micromamba Python executable
* **Test manually**: Run command from task's "Actions" tab in regular terminal
* **Check permissions**: Run task as your user account, not SYSTEM
* **Enable history**: Task Scheduler → Actions → Enable All Tasks History

**Linux Cron:**

* **Check cron logs**: ``grep CRON /var/log/syslog`` or ``journalctl -u cron``
* **Verify crontab**: Run ``crontab -l`` to list scheduled jobs
* **Test script**: Run shell script manually to verify it works
* **Absolute paths**: Use full paths for Python executable and working directory
* **Environment variables**: Cron has minimal environment, source conda/micromamba init

**Linux Systemd:**

* **Check timer status**: ``systemctl status ted-scraper.timer``
* **List timers**: ``systemctl list-timers ted-scraper.timer``
* **Check service logs**: ``journalctl -u ted-scraper.service -n 50``
* **Test service**: ``systemctl start ted-scraper.service``
* **Verify timer enabled**: ``systemctl is-enabled ted-scraper.timer``

Slow Performance
^^^^^^^^^^^^^^^^

* **NUTS/CPV cached**: Data cached after first run, no network delays afterward
* **Reduce page size**: Lower ``api.max_ergebnisse`` if memory constrained (default: 100)
* **Limit pages**: Decrease ``api.max_pages`` to retrieve fewer results
* **Increase rate limit**: Higher ``api.rate_limit_delay`` prevents API throttling (at cost of speed)
* **Check network**: Slow API responses may indicate network issues
* **Review logs**: Check ``logs/ted_scraper.log`` for slow API calls or timeouts
