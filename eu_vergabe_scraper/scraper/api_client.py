"""TED API client for querying European tender notices.

This module provides a client class for interacting with the TED (Tenders Electronic Daily)
API to search for public procurement notices based on CPV codes, geographic regions, and
date ranges.
"""

import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import requests

from ..common.constants import (
    API_CONTENT_TYPE,
    TED_API_FIELDS,
    TED_API_URL_DEFAULT,
)


logger = logging.getLogger(__name__)


class TEDApiClient:
    """Client for querying the TED (Tenders Electronic Daily) API.
    
    This client handles the construction of search queries, pagination, retry logic,
    and rate limiting when communicating with the TED API.
    
    Attributes:
        api_url: The base URL for the TED API endpoint.
        timeout: Timeout in seconds for API requests.
        max_pages: Maximum number of pages to retrieve.
        max_results_per_page: Maximum results per page.
        retry_attempts: Number of retry attempts for failed requests.
        retry_delay: Initial delay in seconds between retries (uses exponential backoff).
        rate_limit_delay: Delay in seconds between page requests.
        api_scope: API scope filter (typically "ACTIVE").
    """
    
    def __init__(
        self,
        api_url: str = TED_API_URL_DEFAULT,
        timeout: int = 30,
        max_pages: int = 10,
        max_results_per_page: int = 100,
        retry_attempts: int = 3,
        retry_delay: int = 2,
        rate_limit_delay: float = 0.5,
        api_scope: str = "ACTIVE"
    ):
        """Initialize the TED API client.
        
        Args:
            api_url: The TED API endpoint URL.
            timeout: Request timeout in seconds.
            max_pages: Maximum number of pages to retrieve.
            max_results_per_page: Maximum results to retrieve per page.
            retry_attempts: Number of retry attempts for failed requests.
            retry_delay: Initial delay between retries (exponential backoff).
            rate_limit_delay: Delay between page requests to respect rate limits.
            api_scope: API scope filter (e.g., "ACTIVE").
        """
        self.api_url = api_url
        self.timeout = timeout
        self.max_pages = max_pages
        self.max_results_per_page = max_results_per_page
        self.retry_attempts = retry_attempts
        self.retry_delay = retry_delay
        self.rate_limit_delay = rate_limit_delay
        self.api_scope = api_scope
        
        logger.debug(
            f"TEDApiClient initialized: url={api_url}, timeout={timeout}s, "
            f"max_pages={max_pages}, max_results={max_results_per_page}"
        )
    
    def erstelle_suchanfrage(
        self,
        cpv_codes: List[str],
        regionen: List[str],
        tage_zurueck: int,
        fields: Optional[List[str]] = None
    ) -> Dict:
        """Create a search query for the TED API.
        
        Constructs a query using the TED Expert Search format with CPV codes,
        geographic regions (NUTS codes), and publication date constraints.
        
        Args:
            cpv_codes: List of CPV (Common Procurement Vocabulary) codes.
            regionen: List of NUTS region codes for place of performance.
            tage_zurueck: Number of days to look back from today.
            fields: Optional list of field names to return. Uses default if None.
        
        Returns:
            Dictionary containing the API request payload with query, fields,
            pagination settings, and scope.
            
        Example:
            >>> client = TEDApiClient()
            >>> query = client.erstelle_suchanfrage(
            ...     cpv_codes=["71322200", "71322300"],
            ...     regionen=["DE211", "DE21A"],
            ...     tage_zurueck=30
            ... )
        """
        start_datum = (datetime.now() - timedelta(days=tage_zurueck)).strftime("%Y%m%d")
        cpv_string = " ".join(cpv_codes)
        regionen_string = " ".join(regionen)
        
        query = (
            f"classification-cpv IN ({cpv_string}) "
            f"AND place-of-performance IN ({regionen_string}) "
            f"AND publication-date >= {start_datum}"
        )
        
        if fields is None:
            fields = TED_API_FIELDS
        
        return {
            "query": query,
            "fields": fields,
            "limit": self.max_results_per_page,
            "scope": self.api_scope,
            "paginationMode": "PAGE_NUMBER",
            "page": 1,
            "onlyLatestVersions": True
        }
    
    def suche_ted_notices(
        self,
        cpv_codes: List[str],
        regionen: List[str],
        tage_zurueck: int,
        fields: Optional[List[str]] = None
    ) -> List[Dict]:
        """Search for TED notices with pagination, retry logic, and rate limiting.
        
        Executes a search query against the TED API, automatically handling
        pagination across multiple pages, retrying failed requests with exponential
        backoff, and respecting rate limits.
        
        Args:
            cpv_codes: List of CPV codes to search for.
            regionen: List of NUTS region codes.
            tage_zurueck: Number of days to search back from today.
            fields: Optional list of fields to return in results.
        
        Returns:
            List of dictionaries, each representing a tender notice with the
            requested fields.
            
        Raises:
            requests.exceptions.RequestException: If all retry attempts fail.
            
        Example:
            >>> client = TEDApiClient()
            >>> notices = client.suche_ted_notices(
            ...     cpv_codes=["71322200"],
            ...     regionen=["DE211"],
            ...     tage_zurueck=7
            ... )
            >>> print(f"Found {len(notices)} notices")
        """
        anfrage = self.erstelle_suchanfrage(cpv_codes, regionen, tage_zurueck, fields)
        
        logger.info(
            f"Starting API search: {len(cpv_codes)} CPV codes, "
            f"{len(regionen)} regions, {tage_zurueck} days"
        )
        logger.debug(f"Query: {anfrage['query']}")
        logger.debug(
            f"Retry: {self.retry_attempts} attempts, "
            f"Rate limit: {self.rate_limit_delay}s between pages"
        )
        
        alle_ausschreibungen = []
        page = 1
        
        while page <= self.max_pages:
            anfrage["page"] = page
            
            # Retry logic with exponential backoff
            for attempt in range(1, self.retry_attempts + 1):
                try:
                    logger.debug(f"Page {page}, attempt {attempt}/{self.retry_attempts}...")
                    
                    response = requests.post(
                        self.api_url,
                        json=anfrage,
                        headers={"Content-Type": API_CONTENT_TYPE},
                        timeout=self.timeout
                    )
                    response.raise_for_status()
                    
                    daten = response.json()
                    ausschreibungen = daten.get("notices", [])
                    
                    if not ausschreibungen:
                        logger.info(
                            f"Page {page}: No more results, search completed"
                        )
                        return alle_ausschreibungen
                    
                    alle_ausschreibungen.extend(ausschreibungen)
                    logger.info(
                        f"✓ Page {page}: {len(ausschreibungen)} notices "
                        f"(Total: {len(alle_ausschreibungen)})"
                    )
                    
                    # Sample first entry on this page
                    if ausschreibungen:
                        erste = ausschreibungen[0]
                        pub_nr = erste.get('publication-number', 'N/A')
                        titel = erste.get('notice-title', {})
                        if isinstance(titel, dict):
                            titel = str(list(titel.values())[0])[:50] if titel else 'N/A'
                        elif isinstance(titel, str):
                            titel = titel[:50]
                        else:
                            titel = str(titel)[:50] if titel else 'N/A'
                        logger.debug(f"Sample: Pub#{pub_nr} - {titel}...")
                    
                    # Success - break out of retry loop
                    break
                    
                except requests.exceptions.Timeout:
                    logger.warning(f"Page {page}, attempt {attempt}: Timeout")
                    if attempt < self.retry_attempts:
                        wait_time = self.retry_delay * (2 ** (attempt - 1))
                        logger.debug(f"Waiting {wait_time}s before retry...")
                        time.sleep(wait_time)
                    else:
                        logger.error(
                            f"Page {page}: All {self.retry_attempts} attempts "
                            f"failed (Timeout)"
                        )
                        return alle_ausschreibungen
                        
                except requests.exceptions.RequestException as e:
                    logger.warning(
                        f"Page {page}, attempt {attempt}: "
                        f"{type(e).__name__}: {e}"
                    )
                    if attempt < self.retry_attempts:
                        wait_time = self.retry_delay * (2 ** (attempt - 1))
                        logger.debug(f"Waiting {wait_time}s before retry...")
                        time.sleep(wait_time)
                    else:
                        logger.error(
                            f"Page {page}: All {self.retry_attempts} attempts failed"
                        )
                        return alle_ausschreibungen
            
            # Rate limiting between pages
            if page < self.max_pages and self.rate_limit_delay > 0:
                logger.debug(f"Rate limit: Pausing {self.rate_limit_delay}s...")
                time.sleep(self.rate_limit_delay)
            
            page += 1
        
        logger.info(
            f"✓ Total: {len(alle_ausschreibungen)} notices from {page-1} pages"
        )
        
        return alle_ausschreibungen
    
    def extrahiere_links(self, notice: Dict) -> Dict[str, Dict[str, str]]:
        """Extract document links from a TED notice.
        
        Extracts XML and PDF links from the notice's link field, organized
        by document type and language.
        
        Args:
            notice: Dictionary containing a TED notice with a 'links' field.
        
        Returns:
            Dictionary with structure: {"xml": {lang: url}, "pdf": {lang: url}}
            Returns empty dict if no links found.
            
        Example:
            >>> client = TEDApiClient()
            >>> links = client.extrahiere_links(notice)
            >>> pdf_de = links.get("pdf", {}).get("DEU")
        """
        links = notice.get("links", {})
        
        if not isinstance(links, dict):
            return {}
        
        return {
            "xml": links.get("xml", {}),
            "pdf": links.get("pdf", {})
        }
