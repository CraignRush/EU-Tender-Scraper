"""Unit tests for history management module.

Tests cover loading, saving, and cleaning history data, as well as
marking tenders as new or known.
"""

import json
import os
from datetime import datetime, timedelta

import pytest

from eu_vergabe_scraper.scraper.history import HistoryManager


# ==================== Tests for Loading History ====================

@pytest.mark.unit
def test_lade_history_new_file(temp_dir):
    """Test loading history when file doesn't exist.
    
    Verifies that empty set is returned for new history file.
    """
    history_file = temp_dir / "history.json"
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    bekannte = manager.lade_history()
    
    assert isinstance(bekannte, set)
    assert len(bekannte) == 0


@pytest.mark.unit
def test_lade_history_existing_file(temp_dir, sample_history):
    """Test loading history from existing file.
    
    Verifies that all entries are loaded correctly.
    """
    history_file = temp_dir / "history.json"
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(sample_history, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    bekannte = manager.lade_history()
    
    assert len(bekannte) == len(sample_history)
    assert "123456-2025" in bekannte


@pytest.mark.unit
def test_lade_history_with_cleanup(temp_dir):
    """Test loading history with automatic cleanup of old entries.
    
    Verifies that old entries are removed based on retention period.
    """
    history_file = temp_dir / "history.json"
    
    # Create history with old and new entries
    old_date = (datetime.now() - timedelta(days=60)).isoformat()[:10]
    new_date = datetime.now().isoformat()[:10]
    
    history_data = {
        "old-2025-001": old_date,
        "new-2025-001": new_date
    }
    
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file),
        retention_days=30
    )
    
    bekannte = manager.lade_history()
    
    # Old entry should be removed
    assert "old-2025-001" not in bekannte
    assert "new-2025-001" in bekannte


@pytest.mark.unit
def test_lade_history_corrupted_file(temp_dir):
    """Test loading history from corrupted JSON file.
    
    Verifies that corrupted file is backed up and empty set returned.
    """
    history_file = temp_dir / "history.json"
    history_file.write_text("{ invalid json content }")
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    bekannte = manager.lade_history()
    
    assert len(bekannte) == 0
    # Backup file should be created
    backup_file = temp_dir / "history.json.backup"
    assert backup_file.exists()


@pytest.mark.unit
def test_lade_history_no_retention(temp_dir):
    """Test loading history with retention disabled.
    
    Verifies that old entries are kept when retention_days=0.
    """
    history_file = temp_dir / "history.json"
    
    old_date = (datetime.now() - timedelta(days=365)).isoformat()[:10]
    history_data = {"old-2025-001": old_date}
    
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file),
        retention_days=0  # No retention
    )
    
    bekannte = manager.lade_history()
    
    # Old entry should still be there
    assert "old-2025-001" in bekannte


# ==================== Tests for Saving History ====================

@pytest.mark.unit
def test_speichere_history_new_entries(temp_dir):
    """Test saving history with new entries.
    
    Verifies that new entries are added with today's date.
    """
    history_file = temp_dir / "history.json"
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    bekannte = set()
    neue = {"123456-2025", "123457-2025"}
    
    manager.speichere_history(bekannte, neue)
    
    # Verify file was created
    assert history_file.exists()
    
    # Verify content
    with open(history_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    assert len(data) == 2
    assert "123456-2025" in data
    # Should have today's date
    assert data["123456-2025"] == datetime.now().isoformat()[:10]


@pytest.mark.unit
def test_speichere_history_preserve_existing(temp_dir, sample_history):
    """Test saving history preserves existing entries.
    
    Verifies that existing dates are not overwritten.
    """
    history_file = temp_dir / "history.json"
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(sample_history, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    bekannte = set(sample_history.keys())
    neue = {"999999-2025"}
    
    manager.speichere_history(bekannte, neue)
    
    # Verify content
    with open(history_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Old entries should have original dates
    assert data["123456-2025"] == sample_history["123456-2025"]
    # New entry should have today's date
    assert data["999999-2025"] == datetime.now().isoformat()[:10]


@pytest.mark.unit
def test_speichere_history_empty_neue(temp_dir):
    """Test saving history with no new entries.
    
    Verifies that saving with empty neue set doesn't corrupt file.
    """
    history_file = temp_dir / "history.json"
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    bekannte = set()
    neue = set()
    
    manager.speichere_history(bekannte, neue)
    
    # File should be created (empty)
    assert history_file.exists()


# ==================== Tests for Checking Known Entries ====================

@pytest.mark.unit
def test_ist_bekannt_true():
    """Test checking if publication number is known.
    
    Verifies that known publication numbers are identified.
    """
    manager = HistoryManager()
    
    bekannte = {"123456-2025", "123457-2025"}
    
    assert manager.ist_bekannt("123456-2025", bekannte) is True


@pytest.mark.unit
def test_ist_bekannt_false():
    """Test checking if publication number is unknown.
    
    Verifies that unknown publication numbers are identified.
    """
    manager = HistoryManager()
    
    bekannte = {"123456-2025"}
    
    assert manager.ist_bekannt("999999-2025", bekannte) is False


# ==================== Tests for Marking Tenders ====================

@pytest.mark.unit
def test_markiere_als_neu_all_new():
    """Test marking tenders when all are new.
    
    Verifies that all tenders are marked as new.
    """
    manager = HistoryManager()
    
    ausschreibungen = [
        {"bekanntmachungsnummer": "123456-2025"},
        {"bekanntmachungsnummer": "123457-2025"}
    ]
    bekannte = set()
    
    marked, neue = manager.markiere_als_neu(ausschreibungen, bekannte)
    
    assert len(neue) == 2
    assert all(a["_ist_neu"] is True for a in marked)


@pytest.mark.unit
def test_markiere_als_neu_all_known():
    """Test marking tenders when all are known.
    
    Verifies that all tenders are marked as known.
    """
    manager = HistoryManager()
    
    ausschreibungen = [
        {"bekanntmachungsnummer": "123456-2025"},
        {"bekanntmachungsnummer": "123457-2025"}
    ]
    bekannte = {"123456-2025", "123457-2025"}
    
    marked, neue = manager.markiere_als_neu(ausschreibungen, bekannte)
    
    assert len(neue) == 0
    assert all(a["_ist_neu"] is False for a in marked)


@pytest.mark.unit
def test_markiere_als_neu_mixed():
    """Test marking tenders with mix of new and known.
    
    Verifies correct marking of mixed tender list.
    """
    manager = HistoryManager()
    
    ausschreibungen = [
        {"bekanntmachungsnummer": "123456-2025"},
        {"bekanntmachungsnummer": "999999-2025"}
    ]
    bekannte = {"123456-2025"}
    
    marked, neue = manager.markiere_als_neu(ausschreibungen, bekannte)
    
    assert len(neue) == 1
    assert "999999-2025" in neue
    assert marked[0]["_ist_neu"] is False
    assert marked[1]["_ist_neu"] is True


@pytest.mark.unit
def test_markiere_als_neu_missing_number():
    """Test marking tenders with missing publication number.
    
    Verifies that tenders without publication number are handled.
    """
    manager = HistoryManager()
    
    ausschreibungen = [
        {"bekanntmachungsnummer": ""},
        {"titel": "No number"}
    ]
    bekannte = set()
    
    marked, neue = manager.markiere_als_neu(ausschreibungen, bekannte)
    
    # Tenders without number are marked as new but not added to neue
    assert len(neue) == 0
    assert all(a["_ist_neu"] is True for a in marked)


# ==================== Tests for Manual Cleanup ====================

@pytest.mark.unit
def test_bereinige_alte_eintraege_with_cutoff(temp_dir):
    """Test manual cleanup with specific cutoff date.
    
    Verifies that entries older than cutoff are removed.
    """
    history_file = temp_dir / "history.json"
    
    history_data = {
        "old-2024-001": "2024-01-01",
        "recent-2025-001": "2025-12-01"
    }
    
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    removed = manager.bereinige_alte_eintraege("2025-01-01")
    
    assert removed == 1
    
    # Verify file was updated
    with open(history_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    assert "old-2024-001" not in data
    assert "recent-2025-001" in data


@pytest.mark.unit
def test_bereinige_alte_eintraege_no_file(temp_dir):
    """Test manual cleanup when history file doesn't exist.
    
    Verifies that cleanup returns 0 when file is missing.
    """
    history_file = temp_dir / "nonexistent.json"
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    removed = manager.bereinige_alte_eintraege()
    
    assert removed == 0


@pytest.mark.unit
def test_bereinige_alte_eintraege_no_cutoff_no_retention(temp_dir):
    """Test manual cleanup with no cutoff and retention disabled.
    
    Verifies that warning is issued when no parameters provided.
    """
    history_file = temp_dir / "history.json"
    history_file.write_text("{}")
    
    manager = HistoryManager(
        history_datei=str(history_file),
        retention_days=0  # Disabled
    )
    
    removed = manager.bereinige_alte_eintraege()
    
    assert removed == 0


# ==================== Tests for Statistics Export ====================

@pytest.mark.unit
def test_exportiere_statistik(temp_dir):
    """Test exporting history statistics.
    
    Verifies that statistics are correctly calculated.
    """
    history_file = temp_dir / "history.json"
    
    history_data = {
        "123456-2025": "2025-12-01",
        "123457-2025": "2025-12-15",
        "123458-2025": "2025-11-01"
    }
    
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    stats = manager.exportiere_statistik()
    
    assert stats["total_entries"] == 3
    assert stats["oldest_date"] == "2025-11-01"
    assert stats["newest_date"] == "2025-12-15"
    assert "2025-12" in stats["entries_by_month"]
    assert stats["entries_by_month"]["2025-12"] == 2


@pytest.mark.unit
def test_exportiere_statistik_no_file(temp_dir):
    """Test exporting statistics when file doesn't exist.
    
    Verifies that empty statistics are returned.
    """
    history_file = temp_dir / "nonexistent.json"
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    stats = manager.exportiere_statistik()
    
    assert stats["total_entries"] == 0
    assert stats["oldest_date"] is None
    assert stats["newest_date"] is None
    assert len(stats["entries_by_month"]) == 0


@pytest.mark.unit
def test_exportiere_statistik_empty_file(temp_dir):
    """Test exporting statistics from empty history file.
    
    Verifies that empty statistics are returned for empty file.
    """
    history_file = temp_dir / "history.json"
    history_file.write_text("{}")
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    stats = manager.exportiere_statistik()
    
    assert stats["total_entries"] == 0


# ==================== Integration Tests ====================

@pytest.mark.unit
def test_history_complete_workflow(temp_dir, mock_logger):
    """Test complete history management workflow.
    
    Verifies that loading, marking, and saving work together.
    """
    history_file = temp_dir / "history.json"
    
    manager = HistoryManager(
        history_datei=str(history_file),
        retention_days=30
    )
    
    # Initial load (empty)
    bekannte = manager.lade_history()
    assert len(bekannte) == 0
    
    # First batch of tenders
    tenders1 = [
        {"bekanntmachungsnummer": "123456-2025"},
        {"bekanntmachungsnummer": "123457-2025"}
    ]
    
    marked1, neue1 = manager.markiere_als_neu(tenders1, bekannte)
    manager.speichere_history(bekannte, neue1)
    
    # Load again
    bekannte = manager.lade_history()
    assert len(bekannte) == 2
    
    # Second batch (one new, one known)
    tenders2 = [
        {"bekanntmachungsnummer": "123456-2025"},  # Known
        {"bekanntmachungsnummer": "999999-2025"}   # New
    ]
    
    marked2, neue2 = manager.markiere_als_neu(tenders2, bekannte)
    
    assert len(neue2) == 1
    assert "999999-2025" in neue2
    assert marked2[0]["_ist_neu"] is False
    assert marked2[1]["_ist_neu"] is True
    
    manager.speichere_history(bekannte, neue2)
    
    # Final load
    bekannte = manager.lade_history()
    assert len(bekannte) == 3
    
    # Check statistics
    stats = manager.exportiere_statistik()
    assert stats["total_entries"] == 3


# ==================== Additional Tests for Error Handling ====================

@pytest.mark.unit
def test_speichere_history_file_write_error(temp_dir, mock_logger, monkeypatch):
    """Test saving history when file write fails.
    
    Verifies that write errors are handled gracefully.
    """
    history_file = temp_dir / "readonly" / "history.json"
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    # Try to save to non-existent directory
    bekannte = set()
    neue = {"123456-2025"}
    
    # Should not raise exception
    manager.speichere_history(bekannte, neue)
    
    # File should not exist due to error
    assert not history_file.exists()


@pytest.mark.unit
def test_lade_history_permission_error(temp_dir, mock_logger, monkeypatch):
    """Test loading history when file cannot be read due to permissions.
    
    Verifies that permission errors are handled gracefully.
    """
    history_file = temp_dir / "history.json"
    history_file.write_text('{"test": "2025-01-01"}')
    
    def mock_open_raises(*args, **kwargs):
        raise PermissionError("Access denied")
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    monkeypatch.setattr("builtins.open", mock_open_raises)
    
    bekannte = manager.lade_history()
    assert len(bekannte) == 0


@pytest.mark.unit
def test_bereinige_alte_eintraege_write_error(temp_dir, mock_logger, monkeypatch):
    """Test cleanup when file write fails.
    
    Verifies that write errors during cleanup are handled.
    """
    history_file = temp_dir / "history.json"
    history_data = {
        "old-2024-001": "2024-01-01",
        "new-2025-001": "2025-12-01"
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    # Mock file write to fail
    original_open = open
    def mock_open_conditional(path, mode='r', *args, **kwargs):
        if 'w' in mode and str(path) == str(history_file):
            raise IOError("Disk full")
        return original_open(path, mode, *args, **kwargs)
    
    monkeypatch.setattr("builtins.open", mock_open_conditional)
    
    removed = manager.bereinige_alte_eintraege("2025-01-01")
    assert removed == 0


@pytest.mark.unit
def test_exportiere_statistik_corrupted_dates(temp_dir, mock_logger):
    """Test statistics export with corrupted date values.
    
    Verifies that invalid dates don't crash statistics.
    """
    history_file = temp_dir / "history.json"
    history_data = {
        "entry1": "2025-12-01",
        "entry2": "invalid-date",
        "entry3": "2025-11-15"
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    stats = manager.exportiere_statistik()
    # Should still complete despite invalid date
    assert stats["total_entries"] == 3


@pytest.mark.unit
def test_markiere_als_neu_empty_list(mock_logger):
    """Test marking with empty tender list.
    
    Verifies that empty list is handled correctly.
    """
    manager = HistoryManager()
    
    marked, neue = manager.markiere_als_neu([], set())
    
    assert len(marked) == 0
    assert len(neue) == 0


@pytest.mark.unit
def test_speichere_history_merge_preserves_dates(temp_dir, mock_logger):
    """Test that saving history preserves existing dates when merging.
    
    Verifies that the merge logic maintains original dates.
    """
    history_file = temp_dir / "history.json"
    
    # Create initial history with specific dates (recent enough to not be cleaned)
    old_date = (datetime.now() - timedelta(days=5)).isoformat()[:10]
    initial_data = {
        "123456-2025": old_date,
        "123457-2025": old_date
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(initial_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    # Load and add new entries
    bekannte = manager.lade_history()
    neue = {"999999-2025", "123456-2025"}  # One new, one duplicate
    
    manager.speichere_history(bekannte, neue)
    
    # Verify dates
    with open(history_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Old entry should keep old date
    assert data["123456-2025"] == old_date
    # New entry should have today's date
    assert data["999999-2025"] == datetime.now().isoformat()[:10]


@pytest.mark.unit
def test_lade_history_with_invalid_retention_value(temp_dir, mock_logger):
    """Test loading history with various retention configurations.
    
    Verifies that retention logic handles edge values correctly.
    """
    history_file = temp_dir / "history.json"
    history_data = {
        "entry1": "2025-12-01"
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    # Test with negative retention (should behave like 0)
    manager = HistoryManager(
        history_datei=str(history_file),
        retention_days=-1
    )
    
    bekannte = manager.lade_history()
    assert len(bekannte) == 1


@pytest.mark.unit
def test_bereinige_alte_eintraege_all_removed(temp_dir, mock_logger):
    """Test cleanup that removes all entries.
    
    Verifies that file is properly updated when all entries are old.
    """
    history_file = temp_dir / "history.json"
    history_data = {
        "old1": "2020-01-01",
        "old2": "2021-06-15",
        "old3": "2022-12-31"
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    removed = manager.bereinige_alte_eintraege("2025-01-01")
    
    assert removed == 3
    
    # File should exist but be empty
    with open(history_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    assert len(data) == 0


@pytest.mark.unit
def test_bereinige_alte_eintraege_none_removed(temp_dir, mock_logger):
    """Test cleanup that finds no old entries.
    
    Verifies that cleanup with no matches works correctly.
    """
    history_file = temp_dir / "history.json"
    history_data = {
        "new1": "2025-12-01",
        "new2": "2025-12-15"
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    removed = manager.bereinige_alte_eintraege("2025-11-01")
    
    assert removed == 0
    
    # All entries should still be there
    with open(history_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    assert len(data) == 2


@pytest.mark.unit
def test_exportiere_statistik_complex_distribution(temp_dir, mock_logger):
    """Test statistics with complex month distribution.
    
    Verifies that entries_by_month is calculated correctly.
    """
    history_file = temp_dir / "history.json"
    history_data = {
        "entry1": "2025-01-15",
        "entry2": "2025-01-20",
        "entry3": "2025-02-10",
        "entry4": "2025-12-01",
        "entry5": "2025-12-15",
        "entry6": "2025-12-25"
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    stats = manager.exportiere_statistik()
    
    assert stats["total_entries"] == 6
    assert stats["oldest_date"] == "2025-01-15"
    assert stats["newest_date"] == "2025-12-25"
    assert stats["entries_by_month"]["2025-01"] == 2
    assert stats["entries_by_month"]["2025-02"] == 1
    assert stats["entries_by_month"]["2025-12"] == 3


@pytest.mark.unit
def test_exportiere_statistik_read_error(temp_dir, mock_logger, monkeypatch):
    """Test statistics export when file read fails.
    
    Verifies that read errors are handled gracefully.
    """
    history_file = temp_dir / "history.json"
    history_file.write_text('{}')
    
    manager = HistoryManager(
        history_datei=str(history_file)
    )
    
    def mock_open_raises(*args, **kwargs):
        raise IOError("Read error")
    
    monkeypatch.setattr("builtins.open", mock_open_raises)
    
    stats = manager.exportiere_statistik()
    
    assert stats["total_entries"] == 0
    assert "error" in stats


@pytest.mark.unit
def test_lade_history_auto_cleanup_boundary(temp_dir, mock_logger):
    """Test auto-cleanup at exact retention boundary.
    
    Verifies that entries exactly at cutoff are handled correctly.
    """
    history_file = temp_dir / "history.json"
    
    # Create entry exactly at cutoff (should be kept)
    cutoff = (datetime.now() - timedelta(days=30)).isoformat()[:10]
    history_data = {
        "at-cutoff": cutoff,
        "before-cutoff": (datetime.now() - timedelta(days=31)).isoformat()[:10],
        "after-cutoff": (datetime.now() - timedelta(days=29)).isoformat()[:10]
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    manager = HistoryManager(
        history_datei=str(history_file),
        retention_days=30
    )
    
    bekannte = manager.lade_history()
    
    # Entry at cutoff should be kept, before should be removed
    assert "at-cutoff" in bekannte
    assert "before-cutoff" not in bekannte
    assert "after-cutoff" in bekannte


@pytest.mark.unit
def test_markiere_als_neu_preserves_original_data(mock_logger):
    """Test that marking doesn't modify original tender data except flag.
    
    Verifies that all original fields are preserved.
    """
    manager = HistoryManager()
    
    ausschreibungen = [
        {
            "bekanntmachungsnummer": "123456-2025",
            "titel": "Test Tender",
            "frist": "2025-12-31",
            "auftraggeber": "Test Agency"
        }
    ]
    bekannte = set()
    
    marked, neue = manager.markiere_als_neu(ausschreibungen, bekannte)
    
    # Check all original fields are preserved
    assert marked[0]["titel"] == "Test Tender"
    assert marked[0]["frist"] == "2025-12-31"
    assert marked[0]["auftraggeber"] == "Test Agency"
    assert marked[0]["_ist_neu"] is True

