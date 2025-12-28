# EU Tender Scraper

Automated monitoring of EU public procurement tenders from the [TED (Tenders Electronic Daily)](https://ted.europa.eu/) database. Set your criteria once, run weekly, and receive clean Excel reports with email notifications.

## Features

- 🔍 **Automated Weekly Scraping**: Set-and-forget weekly execution with configurable search parameters
- 📧 **Rich Email Notifications**: HTML emails with embedded tender tables, color-coded rows, and clickable links
- 📊 **Excel Reports**: Professional spreadsheets with ISO week naming (KW52_2025), color coding, and hyperlinks
- 🌍 **Geographic Filtering**: Search within radius of NUTS regions using Haversine distance calculation
- 📝 **Smart Deduplication**: History tracking prevents duplicate notifications across runs
- 🗂️ **Email Archiving**: Automatic archiving of all sent emails with metadata for audit trails
- 🇩🇪 **Multilingual Support**: Prioritizes German text extraction from multilingual notices
- ⚙️ **Production Ready**: Error handling, rotating logs, comprehensive configuration options

## Quick Start

### 1. Installation

```bash
# Clone repository
git clone https://github.com/yourusername/EU-Vergabe-Scraper.git
cd EU-Vergabe-Scraper

# Create micromamba environment
micromamba create -f environment.yml
micromamba activate EU-Vergabe-Scraper

# Install package in development mode
pip install -e .
```

### 2. Configuration

Create a `.env` file with your SMTP credentials:

```ini
SMTP_USERNAME=your-email@example.com
SMTP_PASSWORD=your-app-password
EMAIL_RECIPIENTS=recipient@example.com
EMAIL_SENDER_NAME=EU Tender Monitor
```

Customize `config.yml` for your search criteria:

```yaml
suche:
  cpv_codes:
    - "71000000"  # Architecture/engineering services
  zentrum_nuts: "DE211"  # Ingolstadt
  radius_km: 100
  tage_zurueck: 7  # Weekly lookback
```

### 3. Run Weekly Scraper

```bash
# Manual execution
python scripts/weekly_scraper.py
```
> Or automate with Task Scheduler (see  
> [WEEKLY_SCRAPER_GUIDE.md](/docs/WEEKLY_SCRAPER_GUIDE.md))

The scraper will:
1. Query TED API for matching tenders
2. Enrich data with geographic and CPV code descriptions
3. Generate Excel file: `output/EU_Ausschreibungen_KW52_2025.xlsx`
4. Send HTML email with embedded tender table
5. Archive email copy to `sent_emails/2025/12/`

## Project Structure

```
EU-Vergabe-Scraper/
├── cache/                       # Cached data (NUTS, CPV, history)
├── output/                      # Generated Excel files
├── logs/                        # Rotating log files
├── sent_emails/                 # Archived email copies
├── scripts/                     # Automation scripts
│   ├── weekly_scraper.py       # Main orchestration script
│   └── test_error_email.py     # Error notification testing
├── eu_vergabe_scraper/          # Main package
│   ├── common/                  # Shared utilities
│   │   ├── config.py           # YAML + .env configuration
│   │   ├── logging_setup.py    # Rotating file handlers
│   │   ├── cache.py            # NUTS/CPV cache with distance calc
│   │   └── constants.py        # API fields, colors, formats
│   ├── scraper/                 # Scraper modules
│   │   ├── api_client.py       # TED API client with retry logic
│   │   ├── data_processor.py   # Data extraction & enrichment
│   │   ├── history.py          # Deduplication tracking
│   │   └── excel_exporter.py   # Excel generation with styling
│   └── notifications/           # Notification system
│       └── email_notifier.py   # SMTP email with HTML tables
├── tests/                       # Test suite (80%+ coverage)
├── notebooks/                   # Interactive Jupyter notebooks
├── docs/                        # Sphinx documentation
└── deprecated/                  # Legacy code reference
```

## Email Notifications

Every successful run sends a comprehensive email with:

- **Embedded Tender Table**: View all tenders directly in your inbox without opening attachments
- **Color-Coded Rows**: 🟢 Green background for new tenders, ⚪ Grey for previously seen
- **Clickable Links**: Notice numbers link directly to TED website for full details
- **Excel Attachment**: Complete data with all fields for offline analysis
- **Statistics**: Quick overview of new vs. total tenders found

Example email includes 6 core columns: Notice Number, Title, Contracting Authority, Published Date, Deadline, Location.

## Configuration Overview

### Search Parameters (`config.yml`)

```yaml
suche:
  cpv_codes:
    - "71000000"        # Architecture/engineering services
    - "71300000"        # Engineering services
  zentrum_nuts: "DE211" # Center point (Ingolstadt)
  radius_km: 100        # Search radius
  tage_zurueck: 7       # Days to look back (weekly)

ted_api:
  base_url: "https://api.ted.europa.eu/v3/notices/search"
  max_results_per_page: 100
  max_retries: 3

ausgabe:
  verzeichnis: "output"  # Excel output directory
  
history:
  file: "cache/history.json"
  retention_days: 90  # Keep history for 3 months

email:
  smtp_server: "smtp.ionos.de"
  smtp_port: 587
  sender_name_env: "EMAIL_SENDER_NAME"
```

### Environment Variables (`.env`)

```ini
SMTP_USERNAME=your-email@example.com
SMTP_PASSWORD=your-app-specific-password
EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com
EMAIL_SENDER_NAME=EU Tender Monitor
```

## Testing

```bash
# Run all tests with coverage
pytest --cov=eu_vergabe_scraper --cov-report=html

# Test specific components
pytest tests/unit/test_api_client.py
pytest tests/unit/test_email_notifier.py

# Test email functionality
python scripts/test_error_email.py
```

## Development

### Using as a Library

```python
from eu_vergabe_scraper.common import load_config, setup_logging, CacheManager
from eu_vergabe_scraper.scraper import TEDApiClient, DataProcessor, HistoryManager
from eu_vergabe_scraper.notifications import EmailNotifier

# Initialize
config = load_config("config.yml")
logger = setup_logging(config=config)
cache = CacheManager(logger=logger)

# Load cache data
cache.load_nuts_data()
cache.load_cpv_codes()

# Query TED API
api_client = TEDApiClient(config, logger=logger)
results = api_client.suche_ted_notices()

# Process and deduplicate
processor = DataProcessor(config, cache, logger=logger)
history = HistoryManager(config, logger=logger)
processed = [processor.verarbeite_ausschreibung(r) for r in results if history.ist_neue_notice(r['ND'])]

# Generate Excel and send email
from eu_vergabe_scraper.scraper import ExcelExporter
exporter = ExcelExporter(config, logger=logger)
excel_file = exporter.erstelle_excel_export(processed)

notifier = EmailNotifier(config, logger=logger)
notifier.sende_email(excel_file, processed)
```

### Interactive Notebooks

For exploration and testing:

```bash
jupyter notebook notebooks/ted_scraper.ipynb
jupyter notebook notebooks/email_sender.ipynb
```

## Scheduling (Windows Task Scheduler)

Complete guide in [docs/WEEKLY_SCRAPER_GUIDE.md](docs/WEEKLY_SCRAPER_GUIDE.md)

**Quick Setup:**

1. Open Task Scheduler → Create Basic Task
2. Set weekly trigger (e.g., Monday 8:00 AM)
3. Action: Start a program
   - Program: `python.exe`
   - Arguments: `scripts\weekly_scraper.py`
   - Start in: `EU-Vergabe-Scraper`

The scraper will email you on errors with log file reference.

## Directory Organization

| Directory | Purpose | Gitignored |
|-----------|---------|------------|
| `cache/` | NUTS/CPV data, history, last query | ✅ Yes |
| `output/` | Generated Excel files | ✅ Yes |
| `logs/` | Rotating log files (5MB × 3 backups) | ✅ Yes |
| `sent_emails/` | Archived email copies by year/month | ✅ Yes |
| `scripts/` | Automation scripts | ❌ No |
| `eu_vergabe_scraper/` | Main package code | ❌ No |
| `tests/` | Test suite | ❌ No |
| `docs/` | Documentation | ❌ No |

## Architecture Highlights

### Modular Design

- **Separation of Concerns**: API client, data processing, export, and notifications are independent modules
- **Shared Utilities**: Common config, logging, and caching eliminate code duplication
- **Testable**: All components have clear interfaces and can be unit tested in isolation
- **Extensible**: Easy to add new notification channels or export formats

### Data Flow

```
TED API → TEDApiClient → Raw notices
           ↓
Raw notices → DataProcessor → Enriched tender data
           ↓
Enriched data → HistoryManager → Filtered new tenders
           ↓
New tenders → ExcelExporter → Excel file (KW naming)
           ↓
Excel + tenders → EmailNotifier → HTML email with table
           ↓
Email copy → sent_emails/ archive
```

### Error Handling

- **Network Retries**: Automatic retry with exponential backoff for API calls
- **Error Notifications**: Failed runs send error emails with log file path
- **Graceful Degradation**: Missing CPV descriptions or NUTS data don't block execution
- **Comprehensive Logging**: DEBUG-level file logs, INFO-level console output

## Documentation

Full Sphinx documentation:

```bash
cd docs
make html  # On Windows: make.bat html
# Open _build/html/index.html
```

Key documentation pages:
- [Installation](docs/installation.rst): Environment setup
- [Configuration](docs/configuration.rst): All config options explained
- [Usage](docs/usage.rst): Interactive and programmatic usage
- [API Reference](docs/api/): Module-level documentation
- [Testing](docs/testing.rst): Running tests and writing new ones

## Troubleshooting

### Common Issues

**Email not sending:**
- Check `.env` file has correct SMTP credentials
- Verify SMTP server allows connections from your IP
- Review `logs/ted_scraper.log` for authentication errors

**No tenders found:**
- Verify CPV codes match your industry (search at [SIMAP](https://simap.ted.europa.eu/cpv))
- Increase `radius_km` or try different `zentrum_nuts` center point
- Adjust `tage_zurueck` to look further back

**Excel file not generated:**
- Check `output/` directory exists and is writable
- Verify `openpyxl` is installed: `pip list | grep openpyxl`

**Python version issues:**
- Use micromamba environment Python: `.conda/python.exe` or micromamba's Python
- Do not use system Python from PATH

## Requirements

- **Python**: 3.12+ (micromamba environment recommended)
- **Core Dependencies**: requests, openpyxl, pyyaml, python-dateutil, python-dotenv
- **Dev Dependencies**: pytest, pytest-cov, responses, sphinx
- **Runtime**: Windows (tested), Linux/Mac (should work with minor path adjustments)

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Write tests for changes
4. Ensure tests pass: `pytest`
5. Update documentation if needed
6. Commit: `git commit -m 'Add amazing feature'`
7. Push: `git push origin feature/amazing-feature`
8. Open Pull Request

**Code Standards:**
- Google-style docstrings
- Type hints throughout
- 80%+ test coverage
- PEP 8 compliant

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- **TED API**: European Commission's Tenders Electronic Daily
- **Eurostat**: NUTS geographic classifications
- **EU Publications Office**: CPV code descriptions via SPARQL endpoint

## Support & Contact

- **Issues**: [GitHub Issues](https://github.com/yourusername/EU-Vergabe-Scraper/issues)
- **Documentation**: See `docs/` folder
- **Author**: Johann Brenner

---

**Version**: 2.0 (Refactored from notebook-based v1.0 to modular package with weekly automation)
