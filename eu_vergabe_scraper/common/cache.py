"""Cache management for NUTS and CPV data.

This module handles loading, caching, and updating of static reference data
from external sources (Eurostat NUTS, EU SPARQL CPV codes).
"""

import json
import logging
import requests
from typing import Dict, Any, Optional, List, Tuple
from pathlib import Path

from .constants import (
    NUTS_URL_DEFAULT,
    EU_SPARQL_URL_DEFAULT,
    CPV_SPARQL_QUERY,
    SPARQL_ACCEPT_HEADER,
    SPARQL_CONTENT_TYPE,
    EARTH_RADIUS_KM
)


class CacheManager:
    """Manages cached reference data for NUTS regions and CPV codes.
    
    Attributes:
        nuts_cache_file: Path to NUTS cache JSON file.
        cpv_cache_file: Path to CPV cache JSON file.
        logger: Logger instance for diagnostics.
        nuts_data: Cached NUTS geographic data.
        cpv_lookup: Dictionary mapping CPV codes to German descriptions.
    """
    
    def __init__(
        self,
        nuts_cache_file: str = "nuts_cache.json",
        cpv_cache_file: str = "cpv_cache.json",
        logger: Optional[logging.Logger] = None
    ):
        """Initialize cache manager.
        
        Args:
            nuts_cache_file: Path to NUTS cache file. Defaults to "nuts_cache.json".
            cpv_cache_file: Path to CPV cache file. Defaults to "cpv_cache.json".
            logger: Optional logger instance. Creates default logger if None.
        """
        self.nuts_cache_file = Path(nuts_cache_file)
        self.cpv_cache_file = Path(cpv_cache_file)
        self.logger = logger or logging.getLogger(__name__)
        
        self.nuts_data: Optional[Dict[str, Any]] = None
        self.cpv_lookup: Dict[str, str] = {}
    
    def load_nuts_data(self, force_reload: bool = False) -> Dict[str, Any]:
        """Load NUTS geographic data from cache or download if needed.
        
        Args:
            force_reload: If True, download fresh data even if cache exists.
        
        Returns:
            Dictionary containing NUTS GeoJSON features.
        
        Raises:
            requests.RequestException: If download fails.
            json.JSONDecodeError: If cached data is corrupted.
        """
        if self.nuts_data is not None and not force_reload:
            return self.nuts_data
        
        # Try loading from cache
        if not force_reload and self.nuts_cache_file.exists():
            try:
                with open(self.nuts_cache_file, 'r', encoding='utf-8') as f:
                    self.nuts_data = json.load(f)
                    features_count = len(self.nuts_data.get('features', []))
                    self.logger.info(f"✓ NUTS-Cache HIT: {features_count} Features geladen")
                    return self.nuts_data
            except Exception as e:
                self.logger.debug(f"NUTS-Cache Fehler: {e}")
        
        # Download fresh data
        self.logger.info("Lade NUTS-Daten von Eurostat (erstes Mal)...")
        
        response = requests.get(NUTS_URL_DEFAULT, timeout=30)
        response.raise_for_status()
        self.nuts_data = response.json()
        
        # Cache the data
        with open(self.nuts_cache_file, 'w', encoding='utf-8') as f:
            json.dump(self.nuts_data, f, ensure_ascii=False, indent=2)
        
        features_count = len(self.nuts_data.get('features', []))
        self.logger.info(f"✓ NUTS-Daten geladen: {features_count} Regionen gecacht")
        
        return self.nuts_data
    
    def load_cpv_codes(self, force_reload: bool = False) -> Dict[str, str]:
        """Load CPV code descriptions from cache or download via SPARQL.
        
        Args:
            force_reload: If True, download fresh data even if cache exists.
        
        Returns:
            Dictionary mapping CPV codes to German descriptions.
        
        Raises:
            requests.RequestException: If SPARQL query fails.
            json.JSONDecodeError: If response cannot be parsed.
        """
        if self.cpv_lookup and not force_reload:
            return self.cpv_lookup
        
        # Try loading from cache
        if not force_reload and self.cpv_cache_file.exists():
            try:
                with open(self.cpv_cache_file, 'r', encoding='utf-8') as f:
                    self.cpv_lookup = json.load(f)
                    self.logger.info(f"✓ CPV-Cache HIT: {len(self.cpv_lookup)} Codes geladen")
                    return self.cpv_lookup
            except Exception as e:
                self.logger.debug(f"CPV-Cache Fehler: {e}")
        
        # Download via SPARQL
        self.logger.info("Lade CPV-Codes via SPARQL (erstes Mal)...")
        
        headers = {
            'Accept': SPARQL_ACCEPT_HEADER,
            'Content-Type': SPARQL_CONTENT_TYPE
        }
        
        response = requests.post(
            EU_SPARQL_URL_DEFAULT,
            data={'query': CPV_SPARQL_QUERY},
            headers=headers,
            timeout=60
        )
        response.raise_for_status()
        
        data = response.json()
        
        # Parse SPARQL results
        self.cpv_lookup = {}
        for binding in data.get('results', {}).get('bindings', []):
            code = binding.get('code', {}).get('value', '')
            label = binding.get('label', {}).get('value', '')
            if code and label:
                self.cpv_lookup[code] = label
        
        # Cache the data
        with open(self.cpv_cache_file, 'w', encoding='utf-8') as f:
            json.dump(self.cpv_lookup, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"✓ CPV-Codes geladen: {len(self.cpv_lookup)} Codes gecacht")
        
        return self.cpv_lookup
    
    def get_cpv_description(self, cpv_code: str) -> str:
        """Get German description for a CPV code.
        
        Args:
            cpv_code: CPV code to look up.
        
        Returns:
            German description if found, otherwise the original code.
        """
        if not self.cpv_lookup:
            self.load_cpv_codes()
        
        return self.cpv_lookup.get(cpv_code, cpv_code)
    
    def calculate_haversine_distance(
        self,
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float
    ) -> float:
        """Calculate distance between two points using Haversine formula.
        
        Args:
            lat1: Latitude of first point in degrees.
            lon1: Longitude of first point in degrees.
            lat2: Latitude of second point in degrees.
            lon2: Longitude of second point in degrees.
        
        Returns:
            Distance in kilometers.
        
        Examples:
            >>> manager = CacheManager()
            >>> # Distance Berlin to Munich
            >>> distance = manager.calculate_haversine_distance(
            ...     52.5200, 13.4050, 48.1351, 11.5820
            ... )
            >>> print(f"{distance:.1f} km")
            504.2 km
        """
        from math import radians, sin, cos, sqrt, atan2
        
        lat1_rad = radians(lat1)
        lon1_rad = radians(lon1)
        lat2_rad = radians(lat2)
        lon2_rad = radians(lon2)
        
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad
        
        a = sin(dlat / 2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2)**2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        
        return EARTH_RADIUS_KM * c
    
    def get_nuts_within_radius(
        self,
        center_nuts_code: str,
        radius_km: float
    ) -> List[str]:
        """Find all NUTS3 regions within a given radius of a center region.
        
        Args:
            center_nuts_code: NUTS code of the center region (e.g., "DE211").
            radius_km: Search radius in kilometers.
        
        Returns:
            List of NUTS codes within the specified radius (includes center).
        
        Raises:
            ValueError: If center NUTS code is not found.
        
        Examples:
            >>> manager = CacheManager()
            >>> regions = manager.get_nuts_within_radius("DE211", 100)
            >>> print(f"Found {len(regions)} regions")
        """
        nuts_data = self.load_nuts_data()
        
        features = nuts_data.get('features', [])
        
        # Find center coordinates
        center_coords = None
        for feature in features:
            props = feature.get('properties', {})
            if props.get('id') == center_nuts_code:
                geometry = feature.get('geometry', {})
                coords = geometry.get('coordinates', [])
                if coords:
                    center_coords = (coords[1], coords[0])  # lat, lon
                    break
        
        if center_coords is None:
            raise ValueError(f"Zentrum NUTS-Code '{center_nuts_code}' nicht gefunden")
        
        center_lat, center_lon = center_coords
        
        # Find all regions within radius
        nearby_nuts = []
        for feature in features:
            props = feature.get('properties', {})
            nuts_code = props.get('id', '')
            
            geometry = feature.get('geometry', {})
            coords = geometry.get('coordinates', [])
            
            if coords:
                lat, lon = coords[1], coords[0]
                distance = self.calculate_haversine_distance(
                    center_lat, center_lon, lat, lon
                )
                
                if distance <= radius_km:
                    nearby_nuts.append(nuts_code)
        
        self.logger.info(
            f"✓ {len(nearby_nuts)} NUTS-Regionen innerhalb {radius_km}km von {center_nuts_code}"
        )
        
        return nearby_nuts
    
    def get_nuts_name(self, nuts_code: str) -> str:
        """Get the name of a NUTS region.
        
        Args:
            nuts_code: NUTS region code.
        
        Returns:
            Region name if found, otherwise the code itself.
        """
        if self.nuts_data is None:
            self.load_nuts_data()
        
        for feature in self.nuts_data.get('features', []):
            props = feature.get('properties', {})
            if props.get('id') == nuts_code:
                return props.get('na', nuts_code)
        
        return nuts_code
