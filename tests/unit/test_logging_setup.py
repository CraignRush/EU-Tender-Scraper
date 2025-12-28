"""Unit tests for logging setup module.

Tests cover logger configuration, file handler setup, rotation behavior,
and error handling for logging infrastructure.
"""

import logging
import os
from pathlib import Path

import pytest

from eu_vergabe_scraper.common.logging_setup import setup_logging


@pytest.fixture(autouse=True)
def cleanup_loggers():
    """Cleanup logger handlers after each test to prevent resource warnings."""
    yield
    # Close all handlers for all loggers
    loggers_to_clean = [logging.getLogger(name) for name in logging.root.manager.loggerDict]
    loggers_to_clean.append(logging.getLogger())  # root logger
    
    for logger in loggers_to_clean:
        handlers = logger.handlers[:]
        for handler in handlers:
            handler.close()
            logger.removeHandler(handler)


# ==================== Tests for Basic Logger Setup ====================

@pytest.mark.unit
def test_setup_logging_default_config(temp_dir):
    """Test logger setup with default configuration.
    
    Verifies that logger is created with correct name and handlers.
    """
    log_file = temp_dir / "test.log"
    
    logger = setup_logging(
        name="TestLogger",
        log_file=str(log_file)
    )
    
    assert isinstance(logger, logging.Logger)
    assert logger.name == "TestLogger"
    assert logger.level == logging.DEBUG
    assert len(logger.handlers) == 2  # File handler + Console handler


@pytest.mark.unit
def test_setup_logging_creates_file(temp_dir):
    """Test that log file is created.
    
    Verifies that the rotating file handler creates the log file.
    """
    log_file = temp_dir / "test.log"
    
    logger = setup_logging(log_file=str(log_file))
    logger.info("Test message")
    
    assert log_file.exists()


@pytest.mark.unit
def test_setup_logging_file_handler_properties(temp_dir):
    """Test file handler configuration.
    
    Verifies that file handler has correct level and formatter.
    """
    log_file = temp_dir / "test.log"
    
    logger = setup_logging(
        log_file=str(log_file),
        file_level="WARNING"
    )
    
    # Find file handler
    file_handler = None
    for handler in logger.handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            file_handler = handler
            break
    
    assert file_handler is not None
    assert file_handler.level == logging.WARNING


@pytest.mark.unit
def test_setup_logging_console_handler_properties():
    """Test console handler configuration.
    
    Verifies that console handler has correct level.
    """
    logger = setup_logging(
        log_file="nonexistent.log",
        console_level="ERROR"
    )
    
    # Find console handler
    console_handler = None
    for handler in logger.handlers:
        if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.handlers.RotatingFileHandler):
            console_handler = handler
            break
    
    assert console_handler is not None
    assert console_handler.level == logging.ERROR


@pytest.mark.unit
@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")
def test_setup_logging_clears_existing_handlers(temp_dir):
    """Test that existing handlers are cleared.
    
    Verifies that calling setup_logging twice doesn't duplicate handlers.
    """
    log_file = temp_dir / "test.log"
    
    # First setup
    logger1 = setup_logging(name="TestLogger", log_file=str(log_file))
    handler_count1 = len(logger1.handlers)
    
    # Second setup with same name (clears previous handlers)
    logger2 = setup_logging(name="TestLogger", log_file=str(log_file))
    handler_count2 = len(logger2.handlers)
    
    assert handler_count1 == handler_count2 == 2
    assert logger1 is logger2  # Same logger instance


# ==================== Tests for Config-Based Setup ====================

@pytest.mark.unit
def test_setup_logging_with_config_dict(temp_dir):
    """Test logger setup with configuration dictionary.
    
    Verifies that config dict overrides default parameters.
    """
    log_file = temp_dir / "custom.log"
    
    config = {
        "logging": {
            "file": str(log_file),
            "file_level": "WARNING",
            "console_level": "ERROR",
            "max_size_mb": 10,
            "backup_count": 5
        }
    }
    
    logger = setup_logging(config=config)
    logger.info("Test message")
    
    assert log_file.exists()
    
    # Check file handler properties
    file_handler = None
    for handler in logger.handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            file_handler = handler
            break
    
    assert file_handler is not None
    assert file_handler.level == logging.WARNING
    assert file_handler.maxBytes == 10 * 1024 * 1024


@pytest.mark.unit
def test_setup_logging_config_partial_override(temp_dir):
    """Test config with only some parameters specified.
    
    Verifies that unspecified config values use defaults.
    """
    log_file = temp_dir / "partial.log"
    
    config = {
        "logging": {
            "file": str(log_file),
            "max_size_mb": 15
        }
    }
    
    logger = setup_logging(config=config, file_level="INFO")
    
    # File level from config should NOT override parameter since not in config
    # But max_size_mb from config SHOULD be used
    file_handler = None
    for handler in logger.handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            file_handler = handler
            break
    
    assert file_handler is not None
    assert file_handler.maxBytes == 15 * 1024 * 1024


@pytest.mark.unit
def test_setup_logging_empty_config(temp_dir):
    """Test logger setup with empty config dict.
    
    Verifies that empty config uses parameter defaults.
    """
    log_file = temp_dir / "empty_config.log"
    
    config = {}
    
    logger = setup_logging(config=config, log_file=str(log_file))
    
    assert isinstance(logger, logging.Logger)
    assert len(logger.handlers) == 2


# ==================== Tests for Logging Levels ====================

@pytest.mark.unit
def test_setup_logging_different_file_levels(temp_dir):
    """Test file handler with different log levels.
    
    Verifies that file level parameter works correctly.
    """
    log_file = temp_dir / "levels.log"
    
    for level_name in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
        logger = setup_logging(
            name=f"Logger_{level_name}",
            log_file=str(log_file),
            file_level=level_name
        )
        
        file_handler = None
        for handler in logger.handlers:
            if isinstance(handler, logging.handlers.RotatingFileHandler):
                file_handler = handler
                break
        
        expected_level = getattr(logging, level_name)
        assert file_handler.level == expected_level


@pytest.mark.unit
def test_setup_logging_case_insensitive_levels(temp_dir):
    """Test that log levels are case-insensitive.
    
    Verifies that lowercase level names work correctly.
    """
    log_file = temp_dir / "case.log"
    
    config = {
        "logging": {
            "file": str(log_file),
            "file_level": "debug",
            "console_level": "info"
        }
    }
    
    logger = setup_logging(config=config)
    
    # Should not raise exception and levels should be set correctly
    assert logger is not None
    
    # Verify levels are set correctly (uppercase internally)
    file_handler = None
    console_handler = None
    for handler in logger.handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            file_handler = handler
        elif isinstance(handler, logging.StreamHandler):
            console_handler = handler
    
    assert file_handler.level == logging.DEBUG
    assert console_handler.level == logging.INFO


# ==================== Tests for Rotation Configuration ====================

@pytest.mark.unit
def test_setup_logging_rotation_size(temp_dir):
    """Test that rotation size is configured correctly.
    
    Verifies that max_size_mb parameter sets correct maxBytes.
    """
    log_file = temp_dir / "rotation.log"
    
    logger = setup_logging(
        log_file=str(log_file),
        max_size_mb=2
    )
    
    file_handler = None
    for handler in logger.handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            file_handler = handler
            break
    
    assert file_handler.maxBytes == 2 * 1024 * 1024


@pytest.mark.unit
def test_setup_logging_backup_count(temp_dir):
    """Test that backup count is configured correctly.
    
    Verifies that backup_count parameter is set.
    """
    log_file = temp_dir / "backup.log"
    
    logger = setup_logging(
        log_file=str(log_file),
        backup_count=7
    )
    
    file_handler = None
    for handler in logger.handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            file_handler = handler
            break
    
    assert file_handler.backupCount == 7


# ==================== Tests for Error Handling ====================

@pytest.mark.unit
def test_setup_logging_invalid_directory(capsys):
    """Test logger setup when log file directory doesn't exist.
    
    Verifies that error is handled gracefully and warning is printed.
    """
    log_file = "/nonexistent/directory/test.log"
    
    logger = setup_logging(log_file=log_file)
    
    # Logger should still be created (console handler works)
    assert isinstance(logger, logging.Logger)
    
    # Should have only console handler
    assert len(logger.handlers) == 1
    
    # Warning message should be printed
    captured = capsys.readouterr()
    assert "Warnung" in captured.out or "Log-Datei konnte nicht erstellt werden" in captured.out


@pytest.mark.unit
def test_setup_logging_permission_error(temp_dir, monkeypatch, capsys):
    """Test logger setup when file cannot be created due to permissions.
    
    Verifies that permission errors are handled gracefully.
    """
    log_file = temp_dir / "readonly.log"
    
    # Mock RotatingFileHandler to raise PermissionError
    def mock_handler_init(self, *args, **kwargs):
        raise PermissionError("Access denied")
    
    monkeypatch.setattr(
        "logging.handlers.RotatingFileHandler.__init__",
        mock_handler_init
    )
    
    logger = setup_logging(log_file=str(log_file))
    
    # Logger should still be created with console handler
    assert isinstance(logger, logging.Logger)
    assert len(logger.handlers) == 1  # Only console handler
    
    # Warning message should be printed
    captured = capsys.readouterr()
    assert "Warnung" in captured.out or "Access denied" in captured.out


@pytest.mark.unit
def test_setup_logging_unicode_path(temp_dir):
    """Test logger setup with unicode characters in path.
    
    Verifies that unicode paths are handled correctly.
    """
    log_file = temp_dir / "日本語_test.log"
    
    logger = setup_logging(log_file=str(log_file))
    logger.info("Test with unicode")
    
    # Should work without errors
    assert isinstance(logger, logging.Logger)


# ==================== Tests for Log Format ====================

@pytest.mark.unit
def test_setup_logging_format(temp_dir):
    """Test that log format is correctly configured.
    
    Verifies that formatter includes expected fields.
    """
    log_file = temp_dir / "format.log"
    
    logger = setup_logging(log_file=str(log_file))
    
    # Check that handlers have formatters
    for handler in logger.handlers:
        assert handler.formatter is not None
        
        # Check format string contains expected elements
        format_str = handler.formatter._fmt
        assert "%(asctime)s" in format_str
        assert "%(levelname)" in format_str
        assert "%(funcName)" in format_str
        assert "%(message)s" in format_str


@pytest.mark.unit
def test_setup_logging_writes_formatted_message(temp_dir):
    """Test that log messages are written with correct format.
    
    Verifies that actual log output follows expected format.
    """
    log_file = temp_dir / "output.log"
    
    logger = setup_logging(log_file=str(log_file))
    logger.info("Test message")
    
    # Read log file
    with open(log_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check format elements are present
    assert "INFO" in content
    assert "Test message" in content
    assert "|" in content  # Format uses | as separator


# ==================== Tests for Multiple Loggers ====================

@pytest.mark.unit
def test_setup_logging_different_names(temp_dir):
    """Test creating multiple loggers with different names.
    
    Verifies that each logger is independent.
    """
    log_file1 = temp_dir / "logger1.log"
    log_file2 = temp_dir / "logger2.log"
    
    logger1 = setup_logging(name="Logger1", log_file=str(log_file1))
    logger2 = setup_logging(name="Logger2", log_file=str(log_file2))
    
    assert logger1.name != logger2.name
    assert logger1 is not logger2


@pytest.mark.unit
@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")
def test_setup_logging_same_name_returns_same_logger(temp_dir):
    """Test that using same name returns the same logger instance.
    
    Verifies Python's logger name behavior.
    """
    log_file = temp_dir / "same.log"
    
    logger1 = setup_logging(name="SameLogger", log_file=str(log_file))
    logger2 = setup_logging(name="SameLogger", log_file=str(log_file))
    
    # Same name returns same logger instance
    assert logger1 is logger2


# ==================== Tests for UTF-8 Encoding ====================

@pytest.mark.unit
def test_setup_logging_utf8_content(temp_dir):
    """Test logging UTF-8 content.
    
    Verifies that unicode characters are written correctly.
    """
    log_file = temp_dir / "utf8.log"
    
    logger = setup_logging(log_file=str(log_file))
    
    # Log message with various unicode characters
    messages = [
        "Umlauts: äöüß",
        "Emoji: 🚀",
        "Japanese: 日本語",
        "Math: ∑∫√",
    ]
    
    for msg in messages:
        logger.info(msg)
    
    # Read and verify
    with open(log_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    for msg in messages:
        assert msg in content


# ==================== Integration Tests ====================

@pytest.mark.unit
def test_setup_logging_complete_workflow(temp_dir):
    """Test complete logging workflow.
    
    Verifies that logger works end-to-end.
    """
    log_file = temp_dir / "workflow.log"
    
    # Setup logger
    logger = setup_logging(
        name="WorkflowTest",
        log_file=str(log_file),
        file_level="DEBUG",
        console_level="INFO",
        max_size_mb=1,
        backup_count=2
    )
    
    # Log at different levels
    logger.debug("Debug message")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error message")
    logger.critical("Critical message")
    
    # Verify file was created and contains messages
    assert log_file.exists()
    
    with open(log_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # All messages should be in file (file_level=DEBUG)
    assert "Debug message" in content
    assert "Info message" in content
    assert "Warning message" in content
    assert "Error message" in content
    assert "Critical message" in content


@pytest.mark.unit
def test_setup_logging_with_none_config():
    """Test logger setup with None config.
    
    Verifies that None config is handled correctly.
    """
    logger = setup_logging(config=None)
    
    assert isinstance(logger, logging.Logger)
    assert len(logger.handlers) == 2
