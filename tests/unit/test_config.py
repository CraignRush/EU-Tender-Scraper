"""Unit tests for configuration management module.

Tests cover loading configuration from YAML files, environment variables,
and safe access to nested configuration values.
"""

import os
from pathlib import Path

import pytest
import yaml

from eu_vergabe_scraper.common.config import (
    get_config_value,
    load_config,
    load_env_file,
)


# ==================== Tests for load_config ====================

@pytest.mark.unit
def test_load_config_success(mock_config_file, mock_config):
    """Test successful configuration loading from YAML file.
    
    Verifies that a valid YAML configuration file is loaded correctly
    and returns all expected sections and values.
    """
    config = load_config(str(mock_config_file))
    
    assert isinstance(config, dict)
    assert "suche" in config
    assert "api" in config
    assert "ausgabe" in config
    assert config["suche"]["tage_zurueck"] == mock_config["suche"]["tage_zurueck"]
    assert config["api"]["url"] == mock_config["api"]["url"]


@pytest.mark.unit
def test_load_config_missing_file():
    """Test configuration loading with non-existent file.
    
    Verifies that FileNotFoundError is raised when trying to load
    a configuration file that doesn't exist.
    """
    with pytest.raises(FileNotFoundError) as exc_info:
        load_config("nonexistent_config.yml")
    
    assert "nicht gefunden" in str(exc_info.value).lower()


@pytest.mark.unit
def test_load_config_invalid_yaml(temp_dir):
    """Test configuration loading with invalid YAML syntax.
    
    Verifies that ValueError is raised when the YAML file
    contains syntax errors.
    """
    invalid_config = temp_dir / "invalid.yml"
    invalid_config.write_text("invalid: yaml: content: ::::")
    
    with pytest.raises(ValueError) as exc_info:
        load_config(str(invalid_config))
    
    assert "fehler beim parsen" in str(exc_info.value).lower()


@pytest.mark.unit
def test_load_config_empty_file(temp_dir):
    """Test configuration loading with empty file.
    
    Verifies that an empty YAML file returns None or empty dict.
    """
    empty_config = temp_dir / "empty.yml"
    empty_config.write_text("")
    
    config = load_config(str(empty_config))
    
    # YAML empty file returns None
    assert config is None


@pytest.mark.unit
def test_load_config_utf8_encoding(temp_dir):
    """Test configuration loading with UTF-8 characters.
    
    Verifies that German umlauts and special characters are
    correctly loaded from the YAML file.
    """
    config_with_umlauts = temp_dir / "umlauts.yml"
    content = {
        "ausgabe": {
            "verzeichnis": "Ausgabe-Verzeichnis",
            "dateiname_praefix": "EU_Ausschreibungen_München"
        }
    }
    with open(config_with_umlauts, 'w', encoding='utf-8') as f:
        yaml.dump(content, f, allow_unicode=True)
    
    config = load_config(str(config_with_umlauts))
    
    assert config["ausgabe"]["dateiname_praefix"] == "EU_Ausschreibungen_München"


# ==================== Tests for load_env_file ====================

@pytest.mark.unit
def test_load_env_file_success(mock_env_file):
    """Test successful loading of environment variables from .env file.
    
    Verifies that all key-value pairs are correctly parsed
    from a valid .env file.
    """
    env_vars = load_env_file(str(mock_env_file))
    
    assert isinstance(env_vars, dict)
    assert "SMTP_USER" in env_vars
    assert "SMTP_PASSWORD" in env_vars
    assert env_vars["SMTP_USER"] == "test@example.com"
    assert env_vars["SMTP_PASSWORD"] == "test_password"


@pytest.mark.unit
def test_load_env_file_missing_file():
    """Test loading .env file when file doesn't exist.
    
    Verifies that an empty dictionary is returned when the
    .env file is not found (fail silently).
    """
    env_vars = load_env_file("nonexistent.env")
    
    assert isinstance(env_vars, dict)
    assert len(env_vars) == 0


@pytest.mark.unit
def test_load_env_file_with_quotes(temp_dir):
    """Test loading .env file with quoted values.
    
    Verifies that single and double quoted values are
    correctly parsed and quotes are stripped.
    """
    env_file = temp_dir / ".env"
    env_content = '''SINGLE_QUOTED='value with spaces'
DOUBLE_QUOTED="another value"
UNQUOTED=simple_value
'''
    env_file.write_text(env_content)
    
    env_vars = load_env_file(str(env_file))
    
    assert env_vars["SINGLE_QUOTED"] == "value with spaces"
    assert env_vars["DOUBLE_QUOTED"] == "another value"
    assert env_vars["UNQUOTED"] == "simple_value"


@pytest.mark.unit
def test_load_env_file_with_comments(temp_dir):
    """Test loading .env file with comments and empty lines.
    
    Verifies that comments (lines starting with #) and empty
    lines are correctly ignored.
    """
    env_file = temp_dir / ".env"
    env_content = '''# This is a comment
KEY1=value1

# Another comment
KEY2=value2

'''
    env_file.write_text(env_content)
    
    env_vars = load_env_file(str(env_file))
    
    assert len(env_vars) == 2
    assert env_vars["KEY1"] == "value1"
    assert env_vars["KEY2"] == "value2"


@pytest.mark.unit
def test_load_env_file_with_equals_in_value(temp_dir):
    """Test loading .env file with equals sign in value.
    
    Verifies that values containing = are correctly parsed
    (only split on first =).
    """
    env_file = temp_dir / ".env"
    env_content = 'CONNECTION_STRING=Server=localhost;Database=test;User=admin'
    env_file.write_text(env_content)
    
    env_vars = load_env_file(str(env_file))
    
    assert env_vars["CONNECTION_STRING"] == "Server=localhost;Database=test;User=admin"


@pytest.mark.unit
def test_load_env_file_empty(temp_dir):
    """Test loading empty .env file.
    
    Verifies that an empty .env file returns an empty dictionary.
    """
    env_file = temp_dir / ".env"
    env_file.write_text("")
    
    env_vars = load_env_file(str(env_file))
    
    assert isinstance(env_vars, dict)
    assert len(env_vars) == 0


# ==================== Tests for get_config_value ====================

@pytest.mark.unit
def test_get_config_value_simple(mock_config):
    """Test retrieving a simple top-level config value.
    
    Verifies that top-level keys can be accessed successfully.
    """
    value = get_config_value(mock_config, "suche")
    
    assert isinstance(value, dict)
    assert "tage_zurueck" in value


@pytest.mark.unit
def test_get_config_value_nested(mock_config):
    """Test retrieving nested config values.
    
    Verifies that values can be accessed through multiple
    levels of nesting.
    """
    value = get_config_value(mock_config, "suche", "tage_zurueck")
    
    assert value == 30


@pytest.mark.unit
def test_get_config_value_deeply_nested(mock_config):
    """Test retrieving deeply nested config values.
    
    Verifies that values can be accessed through three or more
    levels of nesting.
    """
    # Add a deeply nested structure
    mock_config["level1"] = {
        "level2": {
            "level3": {
                "value": "deep_value"
            }
        }
    }
    
    value = get_config_value(mock_config, "level1", "level2", "level3", "value")
    
    assert value == "deep_value"


@pytest.mark.unit
def test_get_config_value_missing_key(mock_config):
    """Test retrieving non-existent key with default value.
    
    Verifies that the default value is returned when a key
    doesn't exist.
    """
    value = get_config_value(mock_config, "nonexistent", default="default_value")
    
    assert value == "default_value"


@pytest.mark.unit
def test_get_config_value_missing_nested_key(mock_config):
    """Test retrieving non-existent nested key with default value.
    
    Verifies that the default value is returned when a nested
    key doesn't exist.
    """
    value = get_config_value(
        mock_config, "suche", "nonexistent", default=100
    )
    
    assert value == 100


@pytest.mark.unit
def test_get_config_value_no_default(mock_config):
    """Test retrieving non-existent key without default.
    
    Verifies that None is returned when a key doesn't exist
    and no default is provided.
    """
    value = get_config_value(mock_config, "nonexistent")
    
    assert value is None


@pytest.mark.unit
def test_get_config_value_with_list(mock_config):
    """Test retrieving a list value from config.
    
    Verifies that list values are returned correctly.
    """
    value = get_config_value(mock_config, "suche", "cpv_codes")
    
    assert isinstance(value, list)
    assert len(value) > 0


@pytest.mark.unit
def test_get_config_value_type_error(mock_config):
    """Test retrieving value that causes TypeError.
    
    Verifies that TypeError (trying to index non-dict) returns default.
    """
    # Try to access a key on a non-dict value
    value = get_config_value(
        mock_config, "suche", "tage_zurueck", "invalid_nested",
        default="default"
    )
    
    assert value == "default"


# ==================== Integration Tests ====================

@pytest.mark.unit
def test_config_workflow_complete(temp_dir):
    """Test complete configuration workflow.
    
    Verifies that a complete workflow of creating, saving,
    and loading configuration works correctly.
    """
    # Create config
    config = {
        "api": {
            "url": "https://example.com",
            "timeout": 60
        },
        "suche": {
            "cpv_codes": ["12345678"]
        }
    }
    
    # Save to file
    config_file = temp_dir / "workflow_config.yml"
    with open(config_file, 'w', encoding='utf-8') as f:
        yaml.dump(config, f)
    
    # Load from file
    loaded_config = load_config(str(config_file))
    
    # Verify loaded values
    assert get_config_value(loaded_config, "api", "url") == "https://example.com"
    assert get_config_value(loaded_config, "api", "timeout") == 60
    assert get_config_value(loaded_config, "suche", "cpv_codes") == ["12345678"]


@pytest.mark.unit
def test_env_and_config_integration(temp_dir):
    """Test integration of config file and env file loading.
    
    Verifies that both configuration sources can be used together.
    """
    # Create config file
    config_file = temp_dir / "config.yml"
    config = {"api": {"url": "https://example.com"}}
    with open(config_file, 'w', encoding='utf-8') as f:
        yaml.dump(config, f)
    
    # Create env file
    env_file = temp_dir / ".env"
    env_file.write_text("API_KEY=secret_key\nAPI_URL=https://env-example.com")
    
    # Load both
    loaded_config = load_config(str(config_file))
    env_vars = load_env_file(str(env_file))
    
    # Verify both are loaded correctly
    assert loaded_config["api"]["url"] == "https://example.com"
    assert env_vars["API_KEY"] == "secret_key"
    assert env_vars["API_URL"] == "https://env-example.com"
