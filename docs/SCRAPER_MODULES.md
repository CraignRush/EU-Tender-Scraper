# TED Scraper Module Documentation

## Overview

The TED Scraper has been refactored into four modular components extracted from `notebooks/ted_scraper.ipynb`:

## Module Structure

### 1. **scraper/api_client.py** - TEDApiClient
API communication and query construction.

**Key Features:**
- `erstelle_suchanfrage()` - Constructs TED Expert Search queries
- `suche_ted_notices()` - Executes searches with pagination, retry logic, and rate limiting
- `extrahiere_links()` - Extracts XML and PDF document links

**Usage Example:**
```python
from eu_vergabe_scraper.scraper import TEDApiClient

client = TEDApiClient(
    timeout=30,
    max_pages=10,
    retry_attempts=3,
    rate_limit_delay=0.5
)

notices = client.suche_ted_notices(
    cpv_codes=["71322200", "71322300"],
    regionen=["DE211", "DE21A"],
    tage_zurueck=30
)
```

### 2. **scraper/data_processor.py** - DataProcessor
Data extraction, parsing, and enrichment.

**Key Features:**
- `extrahiere_deutschen_text()` - Language-specific text extraction
- `formatiere_datum()` / `formatiere_frist()` - Date/time parsing
- `extrahiere_wert()` - Value and currency extraction
- `extrahiere_cpv_codes()` - CPV code enrichment with descriptions
- `konvertiere_nuts_zu_namen()` - NUTS code to region name conversion
- `verarbeite_ausschreibung()` - Main orchestration method

**Usage Example:**
```python
from eu_vergabe_scraper.scraper import DataProcessor

processor = DataProcessor(
    cpv_beschreibungen=cpv_dict,
    nuts_lookup=nuts_dict
)

processed = processor.verarbeite_ausschreibung(raw_notice)
```

### 3. **scraper/history.py** - HistoryManager
Deduplication and history tracking.

**Key Features:**
- `lade_history()` - Loads known publication numbers
- `speichere_history()` - Saves new entries with timestamps
- `markiere_als_neu()` - Flags new vs. known tenders
- `bereinige_alte_eintraege()` - Automatic cleanup based on retention period
- `exportiere_statistik()` - History analytics

**Usage Example:**
```python
from eu_vergabe_scraper.scraper import HistoryManager

manager = HistoryManager(
    history_datei="history.json",
    retention_days=30
)

bekannte = manager.lade_history()
tenders, neue = manager.markiere_als_neu(tenders, bekannte)
manager.speichere_history(bekannte, neue)
```

### 4. **scraper/excel_exporter.py** - ExcelExporter
Excel formatting and export.

**Key Features:**
- `erstelle_excel_export()` - Creates formatted Excel workbooks
- Professional styling (colors, fonts, borders)
- Hyperlink support for URLs
- Auto-fit column widths
- Color-coding for new/known tenders
- Frozen header row and autofilter
- Expert Query footer

**Usage Example:**
```python
from eu_vergabe_scraper.scraper import ExcelExporter

exporter = ExcelExporter(ausgabe_verzeichnis="output")

filepath = exporter.erstelle_excel_export(
    ausschreibungen=tenders,
    dateiname="EU_Ausschreibungen_2025-12-27.xlsx",
    expert_query=query_string
)
```

## Complete Workflow Example

```python
from eu_vergabe_scraper.scraper import (
    TEDApiClient,
    DataProcessor,
    HistoryManager,
    ExcelExporter
)
from eu_vergabe_scraper.common.cache import lade_cpv_beschreibungen, erstelle_nuts_lookup

# 1. Setup
client = TEDApiClient(max_pages=10)
processor = DataProcessor(
    cpv_beschreibungen=lade_cpv_beschreibungen(),
    nuts_lookup=erstelle_nuts_lookup()
)
history = HistoryManager("history.json", retention_days=30)
exporter = ExcelExporter()

# 2. Load history
bekannte = history.lade_history()

# 3. Fetch from API
raw_notices = client.suche_ted_notices(
    cpv_codes=["71322200"],
    regionen=["DE211"],
    tage_zurueck=30
)

# 4. Process data
processed = [processor.verarbeite_ausschreibung(n) for n in raw_notices]

# 5. Mark new/known
processed, neue = history.markiere_als_neu(processed, bekannte)

# 6. Export to Excel
filepath = exporter.erstelle_excel_export(
    processed,
    "ausschreibungen.xlsx",
    expert_query="classification-cpv IN (71322200)"
)

# 7. Update history
history.speichere_history(bekannte, neue)
```

## Design Principles

### Dependency Injection
All modules use constructor injection for dependencies:
- No global variables
- Easy testing with mocks
- Configurable behavior

### Separation of Concerns
- **api_client.py**: API communication only
- **data_processor.py**: Data transformation only
- **history.py**: State management only
- **excel_exporter.py**: Presentation only

### Constants Usage
All hardcoded values moved to `common.constants`:
- URL templates
- Field names
- Format strings
- Color codes
- Mappings

### Comprehensive Docstrings
Google-style docstrings on all classes and methods:
- Clear descriptions
- Args with types
- Returns with types
- Examples
- Raises information

### Logging
Structured logging throughout:
- DEBUG: Detailed execution flow
- INFO: Important milestones
- WARNING: Non-critical issues
- ERROR: Failures

## Benefits of Refactoring

1. **Testability**: Each module can be tested independently
2. **Reusability**: Modules can be used in other scripts/notebooks
3. **Maintainability**: Clear structure, easy to locate functionality
4. **Extensibility**: Easy to add new features or modify behavior
5. **Type Safety**: Clear interfaces with type hints
6. **Documentation**: Comprehensive docstrings for all public APIs

## Migration from Notebook

The notebook code has been preserved with equivalent functionality:
- All extraction functions → DataProcessor methods
- API functions → TEDApiClient methods
- History functions → HistoryManager methods
- Excel functions → ExcelExporter methods

To use in notebooks, simply import and instantiate the classes instead of running cells sequentially.
