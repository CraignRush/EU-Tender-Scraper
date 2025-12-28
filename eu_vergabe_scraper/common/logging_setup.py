"""Logging configuration for EU Vergabe Scraper.

This module provides centralized logging setup with rotating file handlers
and console output.
"""

import logging
from logging.handlers import RotatingFileHandler
from typing import Dict, Any, Optional


def setup_logging(
    name: str = "TED_Scraper",
    config: Optional[Dict[str, Any]] = None,
    log_file: str = "ted_scraper.log",
    file_level: str = "DEBUG",
    console_level: str = "INFO",
    max_size_mb: int = 5,
    backup_count: int = 3
) -> logging.Logger:
    """Initialize logging with rotating file handler and console output.
    
    Creates a logger with two handlers:
    - File handler: Writes DEBUG level logs to rotating log file
    - Console handler: Writes INFO level logs to stdout
    
    Args:
        name: Name of the logger. Defaults to "TED_Scraper".
        config: Optional configuration dictionary containing logging settings.
                If provided, overrides other parameters.
        log_file: Path to the log file. Defaults to "ted_scraper.log".
        file_level: Logging level for file output. Defaults to "DEBUG".
        console_level: Logging level for console output. Defaults to "INFO".
        max_size_mb: Maximum size of log file in MB before rotation. Defaults to 5.
        backup_count: Number of backup log files to keep. Defaults to 3.
    
    Returns:
        Configured logger instance.
    
    Examples:
        >>> logger = setup_logging()
        >>> logger.info("Application started")
        
        >>> # With custom config
        >>> config = {'logging': {'file': 'custom.log', 'max_size_mb': 10}}
        >>> logger = setup_logging(config=config)
    
    Note:
        - Log format: '%(asctime)s | %(levelname)-8s | %(funcName)-30s | %(message)s'
        - File handler uses UTF-8 encoding
        - Existing handlers are cleared before adding new ones
    """
    # Extract settings from config if provided
    if config is not None:
        log_config = config.get("logging", {})
        log_file = log_config.get("file", log_file)
        file_level = log_config.get("file_level", file_level).upper()
        console_level = log_config.get("console_level", console_level).upper()
        max_size_mb = log_config.get("max_size_mb", max_size_mb)
        backup_count = log_config.get("backup_count", backup_count)
    
    logger = logging.getLogger(name)
    
    # Clear existing handlers
    logger.handlers.clear()
    
    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(funcName)-30s | %(message)s'
    )
    
    # File Handler with rotation
    try:
        max_bytes = max_size_mb * 1024 * 1024  # Convert MB to bytes
        
        fh = RotatingFileHandler(
            log_file,
            encoding='utf-8',
            mode='a',
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        fh.setLevel(getattr(logging, file_level))
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    except Exception as e:
        print(f"Warnung: Log-Datei konnte nicht erstellt werden: {e}")
    
    # Console Handler
    ch = logging.StreamHandler()
    ch.setLevel(getattr(logging, console_level))
    ch.setFormatter(formatter)
    logger.addHandler(ch)
    
    return logger
