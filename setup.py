"""Setup configuration for EU Vergabe Scraper package."""

from setuptools import setup, find_packages
from pathlib import Path

# Read README for long description
this_directory = Path(__file__).parent
long_description = ""
readme_path = this_directory / "README.md"
if readme_path.exists():
    long_description = readme_path.read_text(encoding="utf-8")

setup(
    name="eu-vergabe-scraper",
    version="2.0.0",
    author="Johann Brenner",
    description="EU TED (Tenders Electronic Daily) scraper and notification system",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/EU-Vergabe-Scraper",
    packages=find_packages(exclude=["tests", "tests.*", "notebooks", "deprecated", "docs"]),
    python_requires=">=3.12",
    install_requires=[
        "requests>=2.32.0",
        "openpyxl>=3.1.0",
        "pyyaml>=6.0",
        "python-dateutil>=2.9.0",
    ],
    extras_require={
        "dev": [
            "pytest>=8.0.0",
            "pytest-mock>=3.12.0",
            "pytest-cov>=4.1.0",
            "responses>=0.24.0",
            "sphinx>=7.2.0",
            "sphinx-rtd-theme>=2.0.0",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Office/Business",
        "Topic :: Internet :: WWW/HTTP :: Indexing/Search",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
    ],
    keywords="tender procurement eu ted scraper notification",
    project_urls={
        "Bug Reports": "https://github.com/yourusername/EU-Vergabe-Scraper/issues",
        "Source": "https://github.com/yourusername/EU-Vergabe-Scraper",
    },
    include_package_data=True,
    package_data={
        "eu_vergabe_scraper": ["py.typed"],
    },
)
