# Deprecated Code

This folder contains deprecated code that is no longer actively maintained.

## initial_scraper.php

**Status:** Deprecated as of December 2025

**Reason:** Replaced by the modular Python implementation in `eu_vergabe_scraper/`

This PHP script was the original implementation of the TED scraper. It has been superseded by a more robust Python-based solution with the following advantages:

- Better error handling and retry logic
- Excel export with formatting
- Email notification system
- Proper logging and debugging
- Modular architecture for easier maintenance
- Comprehensive test coverage

**Migration Path:**

If you are currently using `initial_scraper.php`, please migrate to the new Python implementation:

1. Ensure you have the conda environment set up: `conda env create -f environment.yml`
2. Activate the environment: `conda activate EU-Vergabe-Scraper`
3. Install the package: `pip install -e .`
4. Use the notebooks in `notebooks/` or import the modules directly

The Python implementation provides equivalent functionality with significant improvements in reliability and maintainability.
