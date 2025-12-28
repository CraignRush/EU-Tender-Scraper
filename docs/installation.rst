Installation
============

Requirements
------------

* Python 3.12 or higher
* Micromamba (recommended for environment management)
* Git

Micromamba Environment Setup
----------------------------

1. Clone the repository:

.. code-block:: bash

    git clone https://github.com/yourusername/EU-Vergabe-Scraper.git
    cd EU-Vergabe-Scraper

2. Create and activate the micromamba environment:

.. code-block:: bash

    micromamba create -f environment.yml
    micromamba activate EU-Vergabe-Scraper

3. Install the package in development mode:

.. code-block:: bash

    pip install -e .

Configuration Files
-------------------

1. Copy the example environment file:

.. code-block:: bash

    cp .env.example .env

2. Edit ``.env`` and add your SMTP credentials:

.. code-block:: ini

    SMTP_USERNAME=your-email@example.com
    SMTP_PASSWORD=your-password
    EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com

3. Review and customize ``config.yml`` for your search criteria.

Verifying Installation
----------------------

Run the test suite to verify everything is working:

.. code-block:: bash

    pytest

Expected output: All tests pass with 80%+ coverage.

Next Steps
----------

* See :doc:`configuration` for configuration options
* See :doc:`usage` for examples
* See :doc:`architecture` to understand the project structure
