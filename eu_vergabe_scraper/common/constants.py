"""Constants used throughout the EU Vergabe Scraper.

This module centralizes all hardcoded values to improve maintainability.
"""

# ==================== Language Settings ====================

GERMAN_LANGUAGE_CODES = ["deu", "DEU", "ger", "GER"]
"""List of ISO 639 language codes for German."""

LANGUAGE_PRIORITY = ["deu", "DEU", "ger", "GER", "mul", "eng", "ENG"]
"""Priority order for selecting language in multilingual fields."""


# ==================== TED API Settings ====================

TED_API_FIELDS = [
    # Identification
    "publication-number",
    "internal-identifier-proc",
    # Dates & Deadlines
    "publication-date",
    "deadline-receipt-tender-date-lot",
    "deadline-receipt-tender-time-lot",
    # Content
    "notice-title",
    "buyer-name",
    "description-lot",
    # Classification
    "procedure-type",
    "notice-type",
    "contract-nature",
    "classification-cpv",
    # Location - validated TED API fields only
    "place-of-performance",
    "place-of-performance-city-lot",
    "place-of-performance-city-part",
    "place-of-performance-city-proc",
    "place-of-performance-post-code-lot",
    "place-of-performance-post-code-part",
    "place-of-performance-country-lot",
    "place-of-performance-subdiv-lot",
    "place-of-performance-additional-part",
    "place-of-performance-other-part",
    "place-performance-streetline1-part",
    "place-performance-streetline2-part",
    # Value & Duration
    "estimated-value-lot",
    "contract-duration-period-lot",
    # Contact
    "buyer-email",
    "buyer-contact-point",
    "buyer-city",
    "buyer-country",
    # URLs
    "announcement-url",
    "document-url-lot",
    "submission-url-lot",
]
"""List of field names to request from the TED API."""

TED_API_URL_DEFAULT = "https://api.ted.europa.eu/v3/notices/search"
"""Default URL for the TED API search endpoint."""

TED_WEBSITE_URL_TEMPLATE = "https://ted.europa.eu/en/notice/-/detail/{publication_number}"
"""Template for constructing TED website URLs. Use .format(publication_number=...)"""


# ==================== Procedure Types ====================

PROCEDURE_TYPE_MAPPING = {
    "open": "Offenes Verfahren",
    "restricted": "Nichtoffenes Verfahren",
    "neg-w-call": "Verhandlungsverfahren mit Teilnahmewettbewerb",
    "neg-wo-call": "Verhandlungsverfahren ohne Teilnahmewettbewerb",
    "comp-dial": "Wettbewerblicher Dialog",
    "innovation": "Innovationspartnerschaft",
    "direct": "Direktvergabe",
    "design-cont": "Planungswettbewerb",
    "design-cont-restricted": "Nichtoffener Planungswettbewerb",
    "award-wo-prior-pub": "Vergabe ohne vorherige Bekanntmachung",
}
"""Mapping of TED procedure type codes to German descriptions."""


# ==================== Date & Time Formats ====================

DATE_FORMATS = ["%Y%m%d", "%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d.%m.%Y"]
"""Supported date formats for parsing."""

TIME_FORMATS = ["%H:%M:%S", "%H:%M", "%H%M"]
"""Supported time formats for parsing."""

OUTPUT_DATE_FORMAT = "%d.%m.%Y"
"""Standard date format for output (German style)."""

OUTPUT_TIME_FORMAT = "%H:%M"
"""Standard time format for output."""


# ==================== Duration Units ====================

DURATION_UNIT_MAPPING = {
    "DAY": "Tage",
    "MONTH": "Monate",
    "YEAR": "Jahre"
}
"""Mapping of duration unit codes to German descriptions."""


# ==================== Excel Formatting ====================

EXCEL_COLUMNS = [
    ("nr", "Nr.", False, False),
    ("bekanntmachungsnummer", "Bekanntmachung", False, False),
    ("website", "Website", True, False),
    ("veroeffentlicht", "Veröffentlicht", False, False),
    ("abgabefrist", "Abgabefrist", False, False),
    ("titel", "Titel", False, False),
    ("auftraggeber", "Auftraggeber", False, False),
    ("erfuellungsort", "Erfüllungsort", False, False),
    ("zweck", "Zweck", False, False),
    ("wert", "Wert", False, True),
    ("waehrung", "Währung", False, False),
    ("verfahrensart", "Verfahrensart", False, False),
    ("cpv_codes", "CPV-Codes", False, False),
    ("geschaetzte_dauer", "Geschätzte Dauer", False, False),
    ("kontaktperson", "Kontaktperson", False, False),
    ("email", "E-Mail", False, False),
    ("pdf", "PDF", True, False),
    ("unterlagen", "Unterlagen", True, False),
]
"""Excel column definitions: (key, header, is_link, is_number)"""

REQUIRED_EXCEL_FIELDS = ["nr", "bekanntmachungsnummer", "titel"]
"""Minimum required fields for Excel export."""

# Excel colors (hex codes without #)
EXCEL_HEADER_COLOR = "2E75B6"
EXCEL_HEADER_TEXT_COLOR = "FFFFFF"
EXCEL_NEW_ROW_COLOR = "92D050"
EXCEL_KNOWN_ROW_COLOR = "D9D9D9"
EXCEL_QUERY_BG_COLOR = "F2F2F2"
EXCEL_QUERY_TEXT_COLOR = "666666"
EXCEL_LINK_COLOR = "0563C1"

# Column sizing
EXCEL_MIN_COLUMN_WIDTH = 8
EXCEL_MAX_COLUMN_WIDTH = 80

# Font sizes
EXCEL_HEADER_FONT_SIZE = 10
EXCEL_CELL_FONT_SIZE = 9
EXCEL_QUERY_FONT_SIZE = 8

# Number formatting
EXCEL_NUMBER_FORMAT = '#,##0.00'


# ==================== External Data Sources ====================

EU_SPARQL_URL_DEFAULT = "https://publications.europa.eu/webapi/rdf/sparql"
"""URL for EU SPARQL endpoint to query CPV codes."""

NUTS_URL_DEFAULT = "https://raw.githubusercontent.com/eurostat/Nuts2json/master/pub/v2/2021/4326/nutspt_3.json"
"""URL for NUTS geographic data (GeoJSON)."""

CPV_SPARQL_QUERY = """
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    PREFIX dc: <http://purl.org/dc/elements/1.1/>
    
    SELECT ?code ?label WHERE {
        ?concept a skos:Concept ;
                 skos:inScheme <http://data.europa.eu/cpv/cpv> ;
                 skos:notation ?code ;
                 skos:prefLabel ?label .
        FILTER(lang(?label) = "de")
    }
    """
"""SPARQL query template for fetching CPV code descriptions in German."""


# ==================== Patterns & Regular Expressions ====================

NUTS_CODE_PATTERN = r'\bDE[A-Z0-9]{2,3}\b'
"""Regex pattern for matching German NUTS codes."""

EMAIL_REGEX_PATTERN = r'^[\w\.-]+@[\w\.-]+\.\w{2,}$'
"""Regex pattern for validating email addresses."""

EMAIL_EXTRACTION_PATTERN = r'[\w\.-]+@[\w\.-]+\.\w{2,}'
"""Regex pattern for extracting email addresses from text."""


# ==================== Geographic Constants ====================

EARTH_RADIUS_KM = 6371
"""Earth radius in kilometers (used for Haversine distance calculations)."""


# ==================== API Headers ====================

API_CONTENT_TYPE = "application/json"
"""Default content type for API requests."""

SPARQL_ACCEPT_HEADER = "application/sparql-results+json"
"""Accept header for SPARQL queries."""

SPARQL_CONTENT_TYPE = "application/x-www-form-urlencoded"
"""Content type for SPARQL POST requests."""


# ==================== Link Types ====================

LINK_TYPES = ["xml", "pdf"]
"""Types of document links to extract from TED notices."""

XML_LANGUAGE_DEFAULT = "MUL"
"""Default language code for XML documents (Multilingual)."""

PDF_LANGUAGE_PREFERRED = "DEU"
"""Preferred language for PDF documents (German)."""


# ==================== Party Roles ====================

BUYER_ROLE = "buyer"
"""Role identifier for buyer/contracting authority in TED API."""
