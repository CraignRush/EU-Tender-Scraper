#!/usr/bin/env python3
"""Test script to verify error email functionality."""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from eu_vergabe_scraper.common import load_config, load_env_file

# Import the error email function
from weekly_scraper import send_error_email

def main():
    """Test error email sending."""
    # Load configuration
    config = load_config(str(project_root / "config.yml"))
    env_vars = load_env_file(str(project_root / ".env"))
    
    # Simulate an error
    error_message = "ValueError: Test error - This is a simulated error to test email notifications"
    log_file = config.get('logging', {}).get('file', 'ted_scraper.log')
    
    print("Testing error email functionality...")
    print(f"Error message: {error_message}")
    print(f"Log file: {log_file}")
    print()
    
    send_error_email(config, env_vars, error_message, log_file)
    
    print("\nError email test completed. Check your inbox!")

if __name__ == "__main__":
    main()
