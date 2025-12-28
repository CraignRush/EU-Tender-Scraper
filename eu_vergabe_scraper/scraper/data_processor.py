"""Data processing and enrichment for TED tender notices.

This module provides functionality for extracting, parsing, and enriching data
from TED API responses, including text extraction, date formatting, value parsing,
and NUTS code resolution.
"""

import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from ..common.constants import (
    DATE_FORMATS,
    DURATION_UNIT_MAPPING,
    EMAIL_EXTRACTION_PATTERN,
    EMAIL_REGEX_PATTERN,
    GERMAN_LANGUAGE_CODES,
    LANGUAGE_PRIORITY,
    LINK_TYPES,
    NUTS_CODE_PATTERN,
    OUTPUT_DATE_FORMAT,
    OUTPUT_TIME_FORMAT,
    PDF_LANGUAGE_PREFERRED,
    PROCEDURE_TYPE_MAPPING,
    TED_WEBSITE_URL_TEMPLATE,
    TIME_FORMATS,
)


logger = logging.getLogger(__name__)


class DataProcessor:
    """Processor for extracting and enriching TED tender notice data.
    
    This class handles extraction of structured data from TED API responses,
    including multilingual text extraction, date/time parsing, value formatting,
    and geographic code resolution.
    
    Attributes:
        cpv_beschreibungen: Dictionary mapping CPV codes to German descriptions.
        nuts_lookup: Dictionary mapping NUTS codes to region names.
        verfahrensart_mapping: Dictionary mapping procedure type codes to German text.
    """
    
    def __init__(
        self,
        cpv_beschreibungen: Optional[Dict[str, str]] = None,
        nuts_lookup: Optional[Dict[str, str]] = None,
        verfahrensart_mapping: Optional[Dict[str, str]] = None
    ):
        """Initialize the data processor.
        
        Args:
            cpv_beschreibungen: Optional mapping of CPV codes to descriptions.
                If None, CPV codes will be returned without descriptions.
            nuts_lookup: Optional mapping of NUTS codes to region names.
                If None, NUTS codes will not be converted to names.
            verfahrensart_mapping: Optional mapping of procedure type codes.
                If None, uses default mapping from constants.
        """
        self.cpv_beschreibungen = cpv_beschreibungen or {}
        self.nuts_lookup = nuts_lookup or {}
        self.verfahrensart_mapping = verfahrensart_mapping or PROCEDURE_TYPE_MAPPING
        
        logger.debug(
            f"DataProcessor initialized: {len(self.cpv_beschreibungen)} CPV codes, "
            f"{len(self.nuts_lookup)} NUTS regions"
        )
    
    def als_string(self, wert: Any) -> str:
        """Convert any value safely to a string.
        
        Handles None, strings, lists, and dictionaries, extracting the most
        relevant string representation.
        
        Args:
            wert: Value to convert (can be any type).
        
        Returns:
            String representation of the value, or empty string if None or empty.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.als_string(["value1", "value2"])
            'value1'
            >>> processor.als_string({"deu": "German", "eng": "English"})
            'German'
        """
        if wert is None:
            return ""
        if isinstance(wert, str):
            return wert
        if isinstance(wert, list):
            if len(wert) == 0:
                return ""
            return self.als_string(wert[0])
        if isinstance(wert, dict):
            for v in wert.values():
                if isinstance(v, str):
                    return v
            return str(wert)
        return str(wert)
    
    def extrahiere_deutschen_text(self, feld: Any) -> str:
        """Extract German text from multilingual fields.
        
        Searches for German text in multilingual TED API fields, falling back
        to multilingual or English if German is not available.
        
        Args:
            feld: Field value from TED API (can be str, list, dict, or nested).
        
        Returns:
            German text if available, otherwise the best alternative language,
            or empty string if no text found.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_deutschen_text({"deu": "Deutsch", "eng": "English"})
            'Deutsch'
            >>> processor.extrahiere_deutschen_text([{"mul": ["Text"]}])
            'Text'
        """
        if feld is None:
            return ""
        
        if isinstance(feld, str):
            return feld
        
        if isinstance(feld, list):
            for eintrag in feld:
                if isinstance(eintrag, dict):
                    # German preferred
                    for key in GERMAN_LANGUAGE_CODES:
                        if key in eintrag:
                            return self.als_string(eintrag[key])
                    # Multilingual as fallback
                    if "mul" in eintrag:
                        mul_value = eintrag["mul"]
                        if isinstance(mul_value, list) and mul_value:
                            return self.als_string(mul_value[0])
                    # English as further fallback
                    for key in ["eng", "ENG"]:
                        if key in eintrag:
                            return self.als_string(eintrag[key])
                    # First available value
                    for key, value in eintrag.items():
                        if isinstance(value, str):
                            return value
                        elif isinstance(value, list) and value:
                            return self.als_string(value[0])
            return self.als_string(feld[0]) if feld else ""
        
        if isinstance(feld, dict):
            # German preferred
            for key in GERMAN_LANGUAGE_CODES:
                if key in feld:
                    return self.als_string(feld[key])
            # Multilingual as fallback
            if "mul" in feld:
                mul_value = feld["mul"]
                if isinstance(mul_value, list) and mul_value:
                    return self.als_string(mul_value[0])
            # English as further fallback
            for key in ["eng", "ENG"]:
                if key in feld:
                    return self.als_string(feld[key])
            # First available value
            for key, value in feld.items():
                if isinstance(value, str):
                    return value
                elif isinstance(value, list) and value:
                    return self.als_string(value[0])
        
        return self.als_string(feld)
    
    def formatiere_datum(self, datum_str: Any) -> str:
        """Convert date string to German format (DD.MM.YYYY).
        
        Attempts to parse various date formats and convert to standard German
        date format. Handles timezone information and ISO date formats.
        
        Args:
            datum_str: Date string in various formats (e.g., "2025-12-27", "20251227").
        
        Returns:
            Date in German format "DD.MM.YYYY", or original string if parsing fails.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.formatiere_datum("2025-12-27")
            '27.12.2025'
            >>> processor.formatiere_datum("2025-12-04+01:00")
            '04.12.2025'
        """
        if not datum_str:
            return ""
        
        datum_str = self.als_string(datum_str)
        
        # Remove timezone if present
        if "+" in datum_str:
            datum_str = datum_str.split("+")[0]
        if "T" in datum_str:
            datum_str = datum_str.split("T")[0]
        
        for fmt in DATE_FORMATS:
            try:
                datum = datetime.strptime(datum_str, fmt)
                return datum.strftime(OUTPUT_DATE_FORMAT)
            except ValueError:
                continue
        
        return datum_str
    
    def formatiere_frist(self, datum_feld: Any, zeit_feld: Any) -> str:
        """Combine date and time to 'DD.MM.YYYY HH:MM' format.
        
        Merges separate date and time fields into a single formatted string
        in German datetime format.
        
        Args:
            datum_feld: Date field value.
            zeit_feld: Time field value.
        
        Returns:
            Combined date and time string, or just date if time is unavailable.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.formatiere_frist("2025-12-27", "14:30:00")
            '27.12.2025 14:30'
        """
        datum_str = self.als_string(datum_feld)
        zeit_str = self.als_string(zeit_feld)
        
        if not datum_str:
            return ""
        
        # Remove timezone
        if "+" in datum_str:
            datum_str = datum_str.split("+")[0]
        
        datum_formatiert = self.formatiere_datum(datum_str)
        
        if zeit_str:
            # Remove timezone from time
            if "+" in zeit_str:
                zeit_str = zeit_str.split("+")[0]
            
            for fmt in TIME_FORMATS:
                try:
                    zeit = datetime.strptime(zeit_str, fmt)
                    return f"{datum_formatiert} {zeit.strftime(OUTPUT_TIME_FORMAT)}"
                except ValueError:
                    continue
            return f"{datum_formatiert} {zeit_str[:5]}"
        
        return datum_formatiert
    
    def extrahiere_wert(self, feld: Any) -> Tuple[Optional[float], str]:
        """Extract contract value as (number, currency) tuple.
        
        Parses value fields from TED API, handling various formats including
        plain numbers, strings, and structured dictionaries with currency.
        
        Args:
            feld: Value field from TED API.
        
        Returns:
            Tuple of (numeric_value, currency_code). Returns (None, "") if
            parsing fails or value is unavailable.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_wert({"value": 50000, "currency": "EUR"})
            (50000.0, 'EUR')
            >>> processor.extrahiere_wert("100000")
            (100000.0, 'EUR')
        """
        if feld is None:
            return (None, "")
        
        if isinstance(feld, (int, float)):
            return (float(feld), "EUR")
        
        if isinstance(feld, str):
            try:
                return (float(feld.replace(",", ".")), "EUR")
            except ValueError:
                return (None, "")
        
        if isinstance(feld, list) and len(feld) > 0:
            return self.extrahiere_wert(feld[0])
        
        if isinstance(feld, dict):
            wert = feld.get("value", feld.get("amount"))
            waehrung = feld.get("currency", "EUR")
            if wert is not None:
                try:
                    return (float(wert), self.als_string(waehrung))
                except (ValueError, TypeError):
                    return (None, "")
        
        return (None, "")
    
    def extrahiere_laufzeit(self, feld: Any) -> str:
        """Extract contract duration as text.
        
        Parses duration fields and converts to German text representation
        with appropriate unit labels (Tage, Monate, Jahre).
        
        Args:
            feld: Duration field from TED API.
        
        Returns:
            Duration string like "24 Monate" or "2 Jahre", or empty string.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_laufzeit({"value": 24, "unit": "MONTH"})
            '24 Monate'
        """
        if feld is None:
            return ""
        
        if isinstance(feld, str):
            return feld
        
        if isinstance(feld, list) and len(feld) > 0:
            return self.extrahiere_laufzeit(feld[0])
        
        if isinstance(feld, dict):
            wert = feld.get("value", feld.get("duration"))
            einheit = feld.get("unit", "")
            if wert:
                einheit_text = DURATION_UNIT_MAPPING.get(
                    str(einheit).upper(), 
                    einheit
                )
                return f"{wert} {einheit_text}".strip()
        
        return ""
    
    def extrahiere_auftraggeber(self, feld: Any) -> str:
        """Extract buyer/contracting authority name.
        
        Extracts the official name of the contracting authority from various
        field structures in TED API responses.
        
        Args:
            feld: Buyer field from TED API.
        
        Returns:
            Buyer name string, or empty string if not found.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_auftraggeber([{"officialName": {"deu": "Stadt München"}}])
            'Stadt München'
        """
        if feld is None:
            return ""
        
        if isinstance(feld, str):
            return feld
        
        if isinstance(feld, list) and len(feld) > 0:
            erster = feld[0]
            if isinstance(erster, str):
                return erster
            if isinstance(erster, list):
                return self.als_string(erster)
            if isinstance(erster, dict):
                if "officialName" in erster:
                    return self.als_string(
                        self.extrahiere_deutschen_text(erster["officialName"])
                    )
                return self.als_string(self.extrahiere_deutschen_text(erster))
            return self.als_string(erster)
        
        if isinstance(feld, dict):
            if "officialName" in feld:
                return self.als_string(
                    self.extrahiere_deutschen_text(feld["officialName"])
                )
            return self.als_string(self.extrahiere_deutschen_text(feld))
        
        return self.als_string(feld)
    
    def extrahiere_beschreibung(self, feld: Any) -> str:
        """Extract description from lot specifications.
        
        Extracts and combines descriptions from multiple lots, separating
        them with pipe characters for readability.
        
        Args:
            feld: Description field from TED API (lot-level).
        
        Returns:
            Combined description string, or empty string if not found.
            Limited to first 3 lots if multiple exist.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_beschreibung([{"deu": "Desc 1"}, {"deu": "Desc 2"}])
            'Desc 1 | Desc 2'
        """
        if feld is None:
            return ""
        
        if isinstance(feld, str):
            return feld
        
        if isinstance(feld, list) and len(feld) > 0:
            beschreibungen = []
            for los in feld[:3]:  # Limit to first 3 lots
                text = self.als_string(self.extrahiere_deutschen_text(los))
                if text:
                    beschreibungen.append(text)
            return " | ".join(beschreibungen)
        
        return self.als_string(self.extrahiere_deutschen_text(feld))
    
    def extrahiere_cpv_codes(self, feld: Any) -> str:
        """Extract CPV codes with descriptions.
        
        Extracts CPV classification codes and enriches them with German
        descriptions if available in the cpv_beschreibungen dictionary.
        
        Args:
            feld: CPV field from TED API.
        
        Returns:
            Formatted CPV codes with descriptions like "71322200 - Software",
            limited to first 3 codes if multiple exist.
            
        Example:
            >>> processor = DataProcessor(cpv_beschreibungen={"71322200": "Software"})
            >>> processor.extrahiere_cpv_codes(["71322200", "71322300"])
            '71322200 - Software, 71322300'
        """
        if feld is None:
            return ""
        
        if isinstance(feld, str):
            beschreibung = self.cpv_beschreibungen.get(feld, "")
            return f"{feld} - {beschreibung}" if beschreibung else feld
        
        if isinstance(feld, list):
            codes_gesehen = set()
            ergebnisse = []
            for eintrag in feld:
                code = ""
                if isinstance(eintrag, str):
                    code = eintrag
                elif isinstance(eintrag, dict):
                    code = eintrag.get("code", eintrag.get("cpvCode", ""))
                    code = self.als_string(code)
                
                if code and code not in codes_gesehen:
                    codes_gesehen.add(code)
                    beschreibung = self.cpv_beschreibungen.get(code, "")
                    if beschreibung:
                        ergebnisse.append(f"{code} - {beschreibung}")
                    else:
                        ergebnisse.append(code)
            
            return ", ".join(ergebnisse[:3])  # Limit to first 3
        
        return self.als_string(feld)
    
    def extrahiere_verfahrensart(self, feld: Any) -> str:
        """Extract and translate procedure type.
        
        Converts TED procedure type codes to German descriptions.
        
        Args:
            feld: Procedure type field from TED API.
        
        Returns:
            German procedure type description, or original code if no mapping exists.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_verfahrensart("open")
            'Offenes Verfahren'
        """
        if feld is None:
            return ""
        
        code = self.als_string(feld)
        return self.verfahrensart_mapping.get(code, code)
    
    def extrahiere_kontaktperson(self, ausschreibung: Dict) -> str:
        """Extract contact person from all available fields.
        
        Searches through contact fields and party information to find
        contact person names associated with the buyer/contracting authority.
        
        Args:
            ausschreibung: Complete TED notice dictionary.
        
        Returns:
            Comma-separated list of contact names, limited to first 3.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_kontaktperson(notice_dict)
            'John Doe, Jane Smith'
        """
        kontakt_infos = []
        
        # Contacts from main field
        kontakte = ausschreibung.get("contact", [])
        if kontakte and isinstance(kontakte, list):
            for kontakt in kontakte:
                if isinstance(kontakt, dict):
                    name = kontakt.get("officialName", kontakt.get("firstName", ""))
                    if name:
                        name = self.als_string(self.extrahiere_deutschen_text(name))
                        if name and name not in kontakt_infos:
                            kontakt_infos.append(name)
        
        # Additional contacts from parties
        partien = ausschreibung.get("parties", [])
        if partien and isinstance(partien, list):
            for partei in partien:
                if isinstance(partei, dict):
                    # Role = buyer is the contracting authority
                    rollen = partei.get("roles", [])
                    if isinstance(rollen, list) and "buyer" in rollen:
                        name = partei.get("officialName", partei.get("name", ""))
                        if name:
                            name = self.als_string(
                                self.extrahiere_deutschen_text(name)
                            )
                            if name and name not in kontakt_infos:
                                kontakt_infos.append(name)
                    
                    # Contact person within party
                    kontakte_partei = partei.get("contactPoint", {})
                    if isinstance(kontakte_partei, dict):
                        person_name = kontakte_partei.get("name", "")
                        if person_name:
                            person_name = self.als_string(
                                self.extrahiere_deutschen_text(person_name)
                            )
                            if person_name and person_name not in kontakt_infos:
                                kontakt_infos.append(person_name)
        
        return ", ".join(kontakt_infos[:3]) if kontakt_infos else ""
    
    def extrahiere_email(self, ausschreibung: Dict) -> str:
        """Extract and validate email address from tender notice.
        
        Searches through multiple email fields and validates the format
        using regex patterns.
        
        Args:
            ausschreibung: Complete TED notice dictionary.
        
        Returns:
            Valid email address, or empty string if none found or invalid.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_email({"buyer-email": "contact@city.de"})
            'contact@city.de'
        """
        email_felder = [
            "buyer-email",
            "buyer-contact-point",
        ]
        
        email_pattern = re.compile(EMAIL_REGEX_PATTERN)
        
        for feld in email_felder:
            wert = ausschreibung.get(feld)
            if wert:
                email = self.als_string(wert).strip()
                # Validation with regex pattern
                if email_pattern.match(email):
                    return email
                # Fallback: Try to extract email from text
                elif "@" in email:
                    match = re.search(EMAIL_EXTRACTION_PATTERN, email)
                    if match:
                        return match.group(0)
        
        return ""
    
    def extrahiere_ted_website_url(self, publication_number: str) -> str:
        """Generate TED website URL for a tender notice.
        
        Creates the public-facing TED website URL for viewing the full notice.
        
        Args:
            publication_number: TED publication number.
        
        Returns:
            Complete TED website URL, or empty string if no publication number.
            
        Example:
            >>> processor = DataProcessor()
            >>> processor.extrahiere_ted_website_url("123456-2025")
            'https://ted.europa.eu/en/notice/-/detail/123456-2025'
        """
        if publication_number:
            pub_num = self.als_string(publication_number)
            return TED_WEBSITE_URL_TEMPLATE.format(publication_number=pub_num)
        return ""
    
    def extrahiere_url(self, feld: Any) -> str:
        """Extract URL from various field types.
        
        Generic URL extractor handling strings, lists, and dictionaries.
        
        Args:
            feld: URL field from TED API.
        
        Returns:
            URL string, or empty string if not found.
        """
        if feld is None:
            return ""
        
        if isinstance(feld, str):
            return feld
        
        if isinstance(feld, list) and len(feld) > 0:
            erster = feld[0]
            if isinstance(erster, str):
                return erster
            if isinstance(erster, dict):
                return self.als_string(erster.get("url", ""))
        
        if isinstance(feld, dict):
            return self.als_string(feld.get("url", ""))
        
        return self.als_string(feld)
    
    def extrahiere_pdf_url(self, links: Dict) -> str:
        """Extract PDF document URL (prefer German).
        
        Extracts the PDF link from a links dictionary, preferring German
        language versions when available.
        
        Args:
            links: Links dictionary from TED API notice.
        
        Returns:
            PDF URL, preferring German version, or empty string if not available.
            
        Example:
            >>> processor = DataProcessor()
            >>> links = {"pdf": {"DEU": "url1", "ENG": "url2"}}
            >>> processor.extrahiere_pdf_url(links)
            'url1'
        """
        if not isinstance(links, dict):
            return ""
        
        pdf_links = links.get("pdf", {})
        if isinstance(pdf_links, dict):
            # Prefer German
            if PDF_LANGUAGE_PREFERRED in pdf_links:
                return self.als_string(pdf_links[PDF_LANGUAGE_PREFERRED])
            # Fallback: First available PDF URL
            for sprache, url in pdf_links.items():
                if url:
                    return self.als_string(url)
        
        return ""
    
    def konvertiere_nuts_zu_namen(self, text: str) -> str:
        """Convert NUTS codes in text to readable names.
        
        Searches for NUTS codes (format: DE + 2-3 alphanumeric chars) in text
        and replaces them with "Name (Code)" if name is available in lookup.
        
        Args:
            text: Text potentially containing NUTS codes.
        
        Returns:
            Text with NUTS codes converted to names, or original if no lookup available.
            
        Example:
            >>> processor = DataProcessor(nuts_lookup={"DE211": "Ingolstadt"})
            >>> processor.konvertiere_nuts_zu_namen("Region: DE211")
            'Region: Ingolstadt (DE211)'
        """
        if not text or not self.nuts_lookup:
            return text
        
        def replace_nuts_code(match):
            nuts_code = match.group(0)
            nuts_name = self.nuts_lookup.get(nuts_code)
            if nuts_name:
                return f"{nuts_name} ({nuts_code})"
            return nuts_code
        
        return re.sub(NUTS_CODE_PATTERN, replace_nuts_code, text)
    
    def extrahiere_erfuellungsort(self, ausschreibung: Dict) -> str:
        """Extract place of performance with NUTS name conversion.
        
        Combines postal code, city, and NUTS codes to create a complete
        place of performance description with human-readable names.
        
        Args:
            ausschreibung: Complete TED notice dictionary.
        
        Returns:
            Formatted place of performance string with NUTS names.
            
        Example:
            >>> processor = DataProcessor(nuts_lookup={"DE211": "Ingolstadt"})
            >>> processor.extrahiere_erfuellungsort({
            ...     "place-of-performance-post-code-lot": "85049",
            ...     "place-of-performance-city-lot": "Ingolstadt"
            ... })
            '85049 Ingolstadt'
        """
        erfuellungsort = ""
        plz = self.als_string(
            ausschreibung.get("place-of-performance-post-code-lot", "")
        )
        stadt = self.als_string(
            ausschreibung.get("place-of-performance-city-lot", "")
        )
        
        if plz and stadt:
            erfuellungsort = f"{plz} {stadt}"
        elif stadt:
            erfuellungsort = stadt
        elif plz:
            erfuellungsort = plz
        else:
            # Fallback to NUTS code
            erfuellungsort = self.als_string(
                ausschreibung.get("place-of-performance", "")
            )
        
        # Convert NUTS codes to names
        erfuellungsort = self.konvertiere_nuts_zu_namen(erfuellungsort)
        
        return erfuellungsort
    
    def verarbeite_ausschreibung(self, ausschreibung: Dict) -> Dict:
        """Process a single tender notice and extract all relevant data.
        
        Main processing function that orchestrates all extraction methods
        to create a complete structured record from a TED API notice.
        
        Args:
            ausschreibung: Raw TED API notice dictionary.
        
        Returns:
            Dictionary with all extracted and processed fields ready for export.
            
        Example:
            >>> processor = DataProcessor()
            >>> processed = processor.verarbeite_ausschreibung(raw_notice)
            >>> print(processed["titel"])
        """
        wert, waehrung = self.extrahiere_wert(
            ausschreibung.get("estimated-value-lot")
        )
        links = ausschreibung.get("links", {})
        publication_number = self.als_string(
            ausschreibung.get("publication-number", "")
        )
        
        erfuellungsort = self.extrahiere_erfuellungsort(ausschreibung)
        
        return {
            "bekanntmachungsnummer": publication_number,
            "website": self.extrahiere_ted_website_url(publication_number),
            "veroeffentlicht": self.formatiere_datum(
                ausschreibung.get("publication-date", "")
            ),
            "abgabefrist": self.formatiere_frist(
                ausschreibung.get("deadline-receipt-tender-date-lot"),
                ausschreibung.get("deadline-receipt-tender-time-lot")
            ),
            "titel": self.extrahiere_deutschen_text(
                ausschreibung.get("notice-title")
            ),
            "auftraggeber": self.extrahiere_auftraggeber(
                ausschreibung.get("buyer-name")
            ),
            "erfuellungsort": erfuellungsort,
            "zweck": self.extrahiere_beschreibung(
                ausschreibung.get("description-lot")
            ),
            "wert": wert,
            "waehrung": waehrung,
            "verfahrensart": self.extrahiere_verfahrensart(
                ausschreibung.get("procedure-type")
            ),
            "cpv_codes": self.extrahiere_cpv_codes(
                ausschreibung.get("classification-cpv")
            ),
            "geschaetzte_dauer": self.extrahiere_laufzeit(
                ausschreibung.get("contract-duration-period-lot")
            ),
            "kontaktperson": self.extrahiere_kontaktperson(ausschreibung),
            "email": self.extrahiere_email(ausschreibung),
            "pdf": self.extrahiere_pdf_url(links),
            "unterlagen": self.als_string(
                ausschreibung.get("submission-url-lot", "")
            ),
        }
