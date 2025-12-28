"""History manager for tracking and deduplicating TED tender notices.

This module provides functionality for maintaining a history of processed tender
notices to avoid duplicate processing and to enable incremental updates.
"""

import json
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, Set


logger = logging.getLogger(__name__)


class HistoryManager:
    """Manager for tracking processed tender notices and preventing duplicates.
    
    Maintains a JSON file with publication numbers and their first sighting dates,
    automatically cleaning up entries older than the retention period.
    
    Attributes:
        history_datei: Path to the JSON history file.
        retention_days: Number of days to keep history entries.
    """
    
    def __init__(self, history_datei: str = "history.json", retention_days: int = 30):
        """Initialize the history manager.
        
        Args:
            history_datei: Path to the JSON file storing the history.
            retention_days: Number of days to retain history entries.
                Set to 0 to disable automatic cleanup.
        """
        self.history_datei = history_datei
        self.retention_days = retention_days
        
        logger.debug(
            f"HistoryManager initialized: file={history_datei}, "
            f"retention={retention_days} days"
        )
    
    def lade_history(self) -> Set[str]:
        """Load known publication numbers from history.
        
        Reads the history file and optionally cleans up old entries based
        on the retention period. If the file doesn't exist, returns an empty set.
        
        Returns:
            Set of publication numbers that have been seen before.
            
        Example:
            >>> manager = HistoryManager("history.json", retention_days=30)
            >>> bekannte = manager.lade_history()
            >>> if "123456-2025" in bekannte:
            ...     print("Already processed")
        """
        if not os.path.exists(self.history_datei):
            logger.debug("No history file found, starting fresh")
            return set()
        
        try:
            with open(self.history_datei, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Clean up old entries
            if self.retention_days > 0:
                cutoff = (
                    datetime.now() - timedelta(days=self.retention_days)
                ).isoformat()[:10]
                alte_anzahl = len(data)
                data = {k: v for k, v in data.items() if v >= cutoff}
                bereinigt = alte_anzahl - len(data)
                
                if bereinigt > 0:
                    logger.info(f"History cleaned: {bereinigt} old entries removed")
                    # Save cleaned history
                    with open(self.history_datei, 'w', encoding='utf-8') as f:
                        json.dump(data, f, indent=2)
            
            logger.info(f"✓ History loaded: {len(data)} known tenders")
            return set(data.keys())
            
        except json.JSONDecodeError as e:
            logger.error(f"History file corrupted: {e}")
            # Backup corrupted file
            backup_file = f"{self.history_datei}.backup"
            try:
                os.rename(self.history_datei, backup_file)
                logger.info(f"Corrupted history backed up to {backup_file}")
            except OSError:
                pass
            return set()
            
        except Exception as e:
            logger.warning(f"Failed to load history: {e}")
            return set()
    
    def speichere_history(self, bekannte: Set[str], neue: Set[str]) -> None:
        """Save history with dates (publication-number + first_sighting).
        
        Merges existing history with new entries, preserving original sighting
        dates for already known entries and adding today's date for new ones.
        
        Args:
            bekannte: Set of publication numbers that were already in history.
            neue: Set of new publication numbers to add to history.
            
        Example:
            >>> manager = HistoryManager()
            >>> bekannte = manager.lade_history()
            >>> neue = {"789012-2025", "789013-2025"}
            >>> manager.speichere_history(bekannte, neue)
        """
        try:
            # Load existing history
            data = {}
            if os.path.exists(self.history_datei):
                try:
                    with open(self.history_datei, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                except json.JSONDecodeError:
                    logger.warning("Could not read existing history, starting fresh")
            
            # Add new entries
            heute = datetime.now().isoformat()[:10]
            anzahl_neu = 0
            for pub_nr in neue:
                if pub_nr not in data:
                    data[pub_nr] = heute
                    anzahl_neu += 1
            
            # Save to file
            with open(self.history_datei, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            logger.debug(
                f"History saved: {len(data)} entries (+{anzahl_neu} new)"
            )
            
        except Exception as e:
            logger.error(f"Failed to save history: {e}")
    
    def ist_bekannt(self, publication_number: str, bekannte: Set[str]) -> bool:
        """Check if a publication number is already known.
        
        Simple helper method to check membership in the known set.
        
        Args:
            publication_number: The TED publication number to check.
            bekannte: Set of known publication numbers (from lade_history).
        
        Returns:
            True if the publication number is in the known set, False otherwise.
            
        Example:
            >>> manager = HistoryManager()
            >>> bekannte = manager.lade_history()
            >>> if manager.ist_bekannt("123456-2025", bekannte):
            ...     print("Skip processing")
        """
        return publication_number in bekannte
    
    def markiere_als_neu(
        self,
        ausschreibungen: list,
        bekannte: Set[str]
    ) -> tuple:
        """Mark tenders as new or known and collect new publication numbers.
        
        Adds an "_ist_neu" flag to each tender dictionary and returns the set
        of new publication numbers for history updates.
        
        Args:
            ausschreibungen: List of processed tender dictionaries.
            bekannte: Set of known publication numbers from history.
        
        Returns:
            Tuple of (modified ausschreibungen list, set of new publication numbers).
            
        Example:
            >>> manager = HistoryManager()
            >>> bekannte = manager.lade_history()
            >>> tenders = [{"bekanntmachungsnummer": "123456-2025"}]
            >>> tenders, neue = manager.markiere_als_neu(tenders, bekannte)
            >>> print(tenders[0]["_ist_neu"])
        """
        neue_nummern = set()
        
        for ausschreibung in ausschreibungen:
            pub_nr = ausschreibung.get("bekanntmachungsnummer", "")
            ist_neu = pub_nr not in bekannte
            ausschreibung["_ist_neu"] = ist_neu
            
            if ist_neu and pub_nr:
                neue_nummern.add(pub_nr)
        
        logger.info(
            f"Marked tenders: {len(neue_nummern)} new, "
            f"{len(ausschreibungen) - len(neue_nummern)} known"
        )
        
        return ausschreibungen, neue_nummern
    
    def bereinige_alte_eintraege(self, cutoff_date: str = None) -> int:
        """Manually clean up old history entries.
        
        Removes entries older than the specified cutoff date. Can be used
        for manual cleanup beyond automatic retention.
        
        Args:
            cutoff_date: ISO date string (YYYY-MM-DD). If None, uses retention_days
                from initialization.
        
        Returns:
            Number of entries removed.
            
        Example:
            >>> manager = HistoryManager()
            >>> removed = manager.bereinige_alte_eintraege("2024-01-01")
            >>> print(f"Removed {removed} old entries")
        """
        if not os.path.exists(self.history_datei):
            logger.debug("No history file to clean")
            return 0
        
        try:
            with open(self.history_datei, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if cutoff_date is None:
                if self.retention_days <= 0:
                    logger.warning("No cutoff date specified and retention disabled")
                    return 0
                cutoff_date = (
                    datetime.now() - timedelta(days=self.retention_days)
                ).isoformat()[:10]
            
            alte_anzahl = len(data)
            data = {k: v for k, v in data.items() if v >= cutoff_date}
            bereinigt = alte_anzahl - len(data)
            
            if bereinigt > 0:
                with open(self.history_datei, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                logger.info(
                    f"Manual cleanup: {bereinigt} entries removed "
                    f"(cutoff: {cutoff_date})"
                )
            else:
                logger.debug("No old entries to clean")
            
            return bereinigt
            
        except Exception as e:
            logger.error(f"Failed to clean history: {e}")
            return 0
    
    def exportiere_statistik(self) -> Dict:
        """Export statistics about the history.
        
        Provides insights into the history file including entry count,
        date range, and distribution by month.
        
        Returns:
            Dictionary with statistics: total_entries, oldest_date, newest_date,
            entries_by_month.
            
        Example:
            >>> manager = HistoryManager()
            >>> stats = manager.exportiere_statistik()
            >>> print(f"Total entries: {stats['total_entries']}")
        """
        if not os.path.exists(self.history_datei):
            return {
                "total_entries": 0,
                "oldest_date": None,
                "newest_date": None,
                "entries_by_month": {}
            }
        
        try:
            with open(self.history_datei, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if not data:
                return {
                    "total_entries": 0,
                    "oldest_date": None,
                    "newest_date": None,
                    "entries_by_month": {}
                }
            
            dates = sorted(data.values())
            oldest = dates[0] if dates else None
            newest = dates[-1] if dates else None
            
            # Count by month
            by_month = {}
            for date_str in data.values():
                month = date_str[:7]  # YYYY-MM
                by_month[month] = by_month.get(month, 0) + 1
            
            stats = {
                "total_entries": len(data),
                "oldest_date": oldest,
                "newest_date": newest,
                "entries_by_month": by_month
            }
            
            logger.debug(f"History stats: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Failed to export statistics: {e}")
            return {
                "total_entries": 0,
                "oldest_date": None,
                "newest_date": None,
                "entries_by_month": {},
                "error": str(e)
            }
