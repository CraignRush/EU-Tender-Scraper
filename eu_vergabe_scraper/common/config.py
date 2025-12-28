"""Configuration management for EU Vergabe Scraper.

This module handles loading and validation of configuration from YAML files
and environment variables.
"""

import os
import yaml
from typing import Dict, Any, Optional
from pathlib import Path


def load_config(config_file: str = "config.yml") -> Dict[str, Any]:
    """Load configuration from YAML file.
    
    Args:
        config_file: Path to the configuration YAML file. Defaults to "config.yml".
    
    Returns:
        Dictionary containing the configuration.
    
    Raises:
        FileNotFoundError: If the configuration file doesn't exist.
        ValueError: If the YAML file cannot be parsed.
    
    Examples:
        >>> config = load_config("config.yml")
        >>> cpv_codes = config['suche']['cpv_codes']
    """
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except FileNotFoundError:
        raise FileNotFoundError(f"Konfigurationsdatei '{config_file}' nicht gefunden!")
    except yaml.YAMLError as e:
        raise ValueError(f"Fehler beim Parsen der Konfiguration: {e}")


def load_env_file(env_file: str = ".env") -> Dict[str, str]:
    """Load environment variables from .env file.
    
    Parses a .env file and returns key-value pairs as a dictionary.
    Handles quoted values and ignores comments and empty lines.
    
    Args:
        env_file: Path to the .env file. Defaults to ".env".
    
    Returns:
        Dictionary containing environment variables.
    
    Examples:
        >>> env_vars = load_env_file(".env")
        >>> smtp_user = env_vars.get('SMTP_USERNAME')
    
    Note:
        - Lines starting with # are treated as comments
        - Empty lines are ignored
        - Values can be quoted with single or double quotes
        - Quotes are automatically stripped from values
    """
    env_vars = {}
    
    if not os.path.exists(env_file):
        return env_vars
    
    try:
        with open(env_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # Skip comments and empty lines
                if not line or line.startswith('#'):
                    continue
                
                # Parse key=value pairs
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    # Remove quotes if present
                    if value.startswith('"') and value.endswith('"'):
                        value = value[1:-1]
                    elif value.startswith("'") and value.endswith("'"):
                        value = value[1:-1]
                    env_vars[key] = value
        return env_vars
    except Exception as e:
        print(f"Warnung: Fehler beim Laden der .env-Datei: {e}")
        return env_vars


def get_config_value(config: Dict[str, Any], *keys: str, default: Any = None) -> Any:
    """Safely retrieve nested configuration values.
    
    Args:
        config: Configuration dictionary.
        *keys: Sequence of keys to traverse the nested structure.
        default: Default value to return if key path doesn't exist.
    
    Returns:
        The value at the specified key path, or default if not found.
    
    Examples:
        >>> config = {'email': {'smtp_server': 'smtp.example.com'}}
        >>> server = get_config_value(config, 'email', 'smtp_server')
        >>> port = get_config_value(config, 'email', 'smtp_port', default=587)
    """
    try:
        value = config
        for key in keys:
            value = value[key]
        return value
    except (KeyError, TypeError):
        return default
