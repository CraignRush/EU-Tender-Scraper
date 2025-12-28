EU Vergabe Scraper Documentation
==================================

Welcome to the documentation for the EU Vergabe Scraper - a comprehensive tool for monitoring EU public procurement tenders from the TED (Tenders Electronic Daily) database.

Overview
--------

The EU Vergabe Scraper is a production-ready Python application that automates EU public procurement monitoring:

* **Automated Weekly Execution**: Set-and-forget scheduling with Windows Task Scheduler or Linux cron
* **TED API Integration**: Queries TED API for tender notices matching CPV codes and geographic regions (NUTS)
* **Smart Filtering**: Haversine distance-based region search within configurable radius
* **Data Enrichment**: Prioritizes German language extraction and enriches with CPV/NUTS descriptions
* **Excel Reports**: Professional spreadsheets with ISO week naming (e.g., KW52_2025), color coding, hyperlinks
* **Rich Email Notifications**: HTML emails with embedded tender tables, statistics, and Excel attachments
* **Email Archiving**: Automatic archiving of all sent emails with metadata for audit trails
* **Smart Deduplication**: History tracking prevents duplicate notifications across runs
* **Error Notifications**: Automatic error emails with log file references when scraper fails
* **Comprehensive Testing**: 80%+ code coverage with unit and integration tests

Features
--------

* **Weekly Automation**: ``weekly_scraper.py`` orchestrates complete workflow for scheduled execution
* **Modular Architecture**: Clean separation into common utilities, scraper modules, and notification system
* **Geographic Filtering**: Haversine distance-based region search within configurable radius
* **Multilingual Support**: Prioritizes German text extraction from multilingual tender notices
* **Excel Export**: Professional formatting with ISO week naming, color coding, hyperlinks, and autofilter
* **Email Notifications**: HTML emails with embedded tender tables and Excel attachments
* **Email Archiving**: All sent emails archived in ``sent_emails/YYYY/MM/`` with metadata
* **Error Handling**: Automatic error notification emails with log file references
* **History Tracking**: Deduplication with automatic cleanup based on retention period
* **Comprehensive Testing**: 80%+ code coverage with unit and integration tests
* **Interactive Notebooks**: Jupyter notebooks for interactive development and debugging

Quick Start
-----------

.. code-block:: bash

    # Install with micromamba
    micromamba create -f environment.yml
    micromamba activate EU-Vergabe-Scraper
    pip install -e .

    # Configure credentials in .env
    # SMTP_USER=your-email@example.com
    # SMTP_PASSWORD=your-app-password
    # EMAIL_RECIPIENTS=recipient@example.com

    # Run weekly scraper manually
    python scripts/weekly_scraper.py

    # Or run interactively in notebook
    jupyter notebook notebooks/ted_scraper.ipynb

    # Run tests
    pytest

    # Schedule for weekly automation
    # Windows: See docs/WEEKLY_SCRAPER_GUIDE.md for Task Scheduler setup
    # Linux: See docs/WEEKLY_SCRAPER_GUIDE.md for cron/systemd setup

Contents
--------

.. toctree::
   :maxdepth: 2
   :caption: User Guide

   installation
   configuration
   usage
   testing

.. toctree::
   :maxdepth: 2
   :caption: Developer Documentation

   architecture
   api/index

.. toctree::
   :maxdepth: 1
   :caption: Additional Information

   changelog
   contributing

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
