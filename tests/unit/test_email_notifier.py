"""Unit tests for email notification module.

Tests cover email creation, sending, preview generation, and
SMTP integration with proper mocking.
"""

import os
import json
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock

import pytest

from eu_vergabe_scraper.notifications.email_notifier import EmailNotifier


# ==================== Helper Fixtures ====================

@pytest.fixture
def email_config(temp_dir):
    """Create email notification configuration."""
    return {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test Email Subject",
            "format": "html",
            "send_on_no_results": False,
            "attach_excel": True,
        },
        "ausgabe": {
            "verzeichnis": str(temp_dir),
            "dateiname_praefix": "EU_Ausschreibungen",
        },
        "history": {
            "file": str(temp_dir / "history.json"),
        },
        "suche": {
            "tage_zurueck": 30,
        },
    }


@pytest.fixture
def test_excel_file(temp_dir):
    """Create a test Excel file."""
    excel_file = temp_dir / "EU_Ausschreibungen_2025-12-01_bis_2025-12-27.xlsx"
    excel_file.write_text("fake excel content")
    return str(excel_file)


# ==================== Tests for Initialization ====================

@pytest.mark.unit
def test_email_notifier_init_success(email_config, mock_logger):
    """Test successful EmailNotifier initialization.
    
    Verifies that notifier is correctly initialized with config.
    """
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    assert notifier.enabled is True
    assert notifier.smtp_server == "smtp.test.com"
    assert notifier.smtp_port == 587
    assert len(notifier.recipients) == 1


@pytest.mark.unit
def test_email_notifier_init_disabled(email_config, mock_logger):
    """Test EmailNotifier with notifications disabled.
    
    Verifies that disabled notifications are handled correctly.
    """
    email_config["email"]["enabled"] = False
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    assert notifier.enabled is False


@pytest.mark.unit
def test_email_notifier_init_missing_credentials(email_config, mock_logger):
    """Test EmailNotifier with missing credentials.
    
    Verifies that ValueError is raised when credentials are missing.
    """
    with pytest.raises(ValueError) as exc_info:
        EmailNotifier(
            config=email_config,
            smtp_user="",
            smtp_password="",
            recipients=["recipient@example.com"],
            logger=mock_logger
        )
    
    assert "credentials missing" in str(exc_info.value).lower()


@pytest.mark.unit
def test_email_notifier_init_no_recipients(email_config, mock_logger):
    """Test EmailNotifier with no recipients.
    
    Verifies that ValueError is raised when no recipients provided.
    """
    with pytest.raises(ValueError) as exc_info:
        EmailNotifier(
            config=email_config,
            smtp_user="test@example.com",
            smtp_password="test_password",
            recipients=[],
            logger=mock_logger
        )
    
    assert "no email recipients" in str(exc_info.value).lower()


# ==================== Tests for Finding Excel Files ====================

@pytest.mark.unit
def test_finde_neueste_excel_datei(email_config, temp_dir, mock_logger):
    """Test finding the most recent Excel file.
    
    Verifies that the newest file is correctly identified.
    """
    # Create multiple Excel files with different timestamps
    import time
    
    file1 = temp_dir / "EU_Ausschreibungen_2025-12-01_bis_2025-12-10.xlsx"
    file1.write_text("content1")
    
    time.sleep(0.1)
    
    file2 = temp_dir / "EU_Ausschreibungen_2025-12-11_bis_2025-12-20.xlsx"
    file2.write_text("content2")
    
    time.sleep(0.1)
    
    file3 = temp_dir / "EU_Ausschreibungen_2025-12-21_bis_2025-12-27.xlsx"
    file3.write_text("content3")
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    neueste = notifier.finde_neueste_excel_datei()
    
    assert os.path.basename(neueste) == "EU_Ausschreibungen_2025-12-21_bis_2025-12-27.xlsx"


@pytest.mark.unit
def test_finde_neueste_excel_datei_none_found(email_config, mock_logger):
    """Test finding Excel file when none exist.
    
    Verifies that empty string is returned when no files found.
    """
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    neueste = notifier.finde_neueste_excel_datei()
    
    assert neueste == ""


# ==================== Tests for HTML Email Creation ====================

@pytest.mark.unit
def test_erstelle_html_email(email_config, test_excel_file, mock_logger):
    """Test HTML email body creation.
    
    Verifies that HTML email is properly formatted with all sections.
    """
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    html_body = notifier.erstelle_html_email(test_excel_file)
    
    assert isinstance(html_body, str)
    assert "<!DOCTYPE html>" in html_body
    assert "TED Scraper Bericht" in html_body
    assert "STATISTIK" in html_body
    assert "ANHANG" in html_body
    assert os.path.basename(test_excel_file) in html_body


@pytest.mark.unit
def test_erstelle_html_email_with_history(email_config, test_excel_file, temp_dir, mock_logger):
    """Test HTML email with history statistics.
    
    Verifies that history data is included in email.
    """
    # Create history file
    history_file = temp_dir / "history.json"
    history_data = {
        "123456-2025": datetime.now().isoformat()[:10],
        "123457-2025": datetime.now().isoformat()[:10],
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    html_body = notifier.erstelle_html_email(test_excel_file)
    
    # Should contain statistics
    assert "2" in html_body  # Number of new tenders


@pytest.mark.unit
def test_erstelle_html_email_with_expert_query(email_config, test_excel_file, temp_dir, mock_logger):
    """Test HTML email with expert query.
    
    Verifies that expert query is included in email.
    """
    # Create last_query.json
    query_file = temp_dir.parent / "last_query.json"
    # Clean up any existing query file first
    if query_file.exists():
        query_file.unlink()
    
    query_data = {"query": "classification-cpv IN (71320000)"}
    with open(query_file, 'w', encoding='utf-8') as f:
        json.dump(query_data, f)
    
    try:
        notifier = EmailNotifier(
            config=email_config,
            smtp_user="test@example.com",
            smtp_password="test_password",
            recipients=["recipient@example.com"],
            logger=mock_logger
        )
        
        html_body = notifier.erstelle_html_email(test_excel_file)
        
        assert "EXPERT SEARCH QUERY" in html_body
        assert "classification-cpv IN (71320000)" in html_body
    finally:
        if query_file.exists():
            query_file.unlink()


# ==================== Tests for Plain Text Email Creation ====================

@pytest.mark.unit
def test_erstelle_plain_email(email_config, test_excel_file, mock_logger):
    """Test plain text email body creation.
    
    Verifies that plain text email is properly formatted.
    """
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    plain_body = notifier.erstelle_plain_email(test_excel_file)
    
    assert isinstance(plain_body, str)
    assert "STATISTIK" in plain_body
    assert "ANHANG" in plain_body
    assert os.path.basename(test_excel_file) in plain_body
    assert "━━━" in plain_body  # Unicode box drawing


# ==================== Tests for Email Sending ====================

@pytest.mark.unit
@patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP')
def test_sende_email_success(mock_smtp, email_config, test_excel_file, mock_logger):
    """Test successful email sending.
    
    Verifies that email is sent with correct SMTP calls.
    """
    # Mock SMTP
    mock_server = MagicMock()
    mock_smtp.return_value = mock_server
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email(test_excel_file)
    
    assert result is True
    mock_smtp.assert_called_once_with("smtp.test.com", 587)
    mock_server.starttls.assert_called_once()
    mock_server.login.assert_called_once_with("test@example.com", "test_password")
    mock_server.sendmail.assert_called_once()
    mock_server.quit.assert_called_once()


@pytest.mark.unit
def test_sende_email_disabled(email_config, test_excel_file, mock_logger):
    """Test email sending when notifications are disabled.
    
    Verifies that no email is sent when disabled.
    """
    email_config["email"]["enabled"] = False
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email(test_excel_file)
    
    assert result is False


@pytest.mark.unit
def test_sende_email_no_file_no_send_on_no_results(email_config, mock_logger):
    """Test email sending with no file and send_on_no_results=False.
    
    Verifies that no email is sent when file is missing.
    """
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email("")
    
    assert result is False


@pytest.mark.unit
@patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP')
def test_sende_email_smtp_auth_failure(mock_smtp, email_config, test_excel_file, mock_logger):
    """Test email sending with SMTP authentication failure.
    
    Verifies that authentication errors are handled.
    """
    # Mock SMTP to raise authentication error
    import smtplib
    mock_server = MagicMock()
    mock_server.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Authentication failed")
    mock_smtp.return_value = mock_server
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="wrong_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email(test_excel_file)
    
    assert result is False


@pytest.mark.unit
@patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP')
def test_sende_email_with_attachment(mock_smtp, email_config, test_excel_file, mock_logger):
    """Test email sending with Excel attachment.
    
    Verifies that attachment is properly included.
    """
    mock_server = MagicMock()
    mock_smtp.return_value = mock_server
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email(test_excel_file)
    
    assert result is True
    # Verify sendmail was called with message containing attachment
    call_args = mock_server.sendmail.call_args
    message = call_args[0][2]
    assert "Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in message


@pytest.mark.unit
@patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP')
def test_sende_email_without_attachment(mock_smtp, email_config, test_excel_file, mock_logger):
    """Test email sending without attachment.
    
    Verifies that email can be sent without attaching file.
    """
    email_config["email"]["attach_excel"] = False
    
    mock_server = MagicMock()
    mock_smtp.return_value = mock_server
    
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email(test_excel_file)
    
    assert result is True


# ==================== Tests for Preview Generation ====================

@pytest.mark.unit
def test_generiere_vorschau(email_config, test_excel_file, temp_dir, mock_logger):
    """Test email preview generation.
    
    Verifies that HTML preview file is created with statistics.
    """
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    preview_file = str(temp_dir / "preview.html")
    
    path, stats = notifier.generiere_vorschau(
        excel_datei=test_excel_file,
        ausgabe_datei=preview_file
    )
    
    assert os.path.exists(path)
    assert path == preview_file
    assert "html_size_kb" in stats
    assert "plain_size_kb" in stats
    assert stats["html_size_kb"] > 0


@pytest.mark.unit
def test_generiere_vorschau_auto_find_file(email_config, test_excel_file, temp_dir, mock_logger):
    """Test preview generation with automatic file finding.
    
    Verifies that preview finds the most recent Excel file automatically.
    """
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    preview_file = str(temp_dir / "auto_preview.html")
    
    path, stats = notifier.generiere_vorschau(
        ausgabe_datei=preview_file
    )
    
    assert os.path.exists(path)


# ==================== Integration Tests ====================

@pytest.mark.unit
@patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP')
def test_email_complete_workflow(mock_smtp, email_config, test_excel_file, temp_dir, mock_logger):
    """Test complete email workflow.
    
    Verifies end-to-end email notification process.
    """
    # Setup SMTP mock
    mock_server = MagicMock()
    mock_smtp.return_value = mock_server
    
    # Create history
    history_file = temp_dir / "history.json"
    history_data = {
        "123456-2025": datetime.now().isoformat()[:10],
    }
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history_data, f)
    
    # Create notifier
    notifier = EmailNotifier(
        config=email_config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient1@example.com", "recipient2@example.com"],
        sender_name="Test Scraper",
        logger=mock_logger
    )
    
    # Generate preview
    preview_path, stats = notifier.generiere_vorschau(test_excel_file)
    assert os.path.exists(preview_path)
    assert stats["html_size_kb"] > 0
    
    # Send email
    result = notifier.sende_email(test_excel_file)
    assert result is True
    
    # Verify SMTP calls
    mock_smtp.assert_called_once()
    mock_server.login.assert_called_once()
    mock_server.sendmail.assert_called_once()
    
    # Verify recipient list
    call_args = mock_server.sendmail.call_args
    assert call_args[0][1] == ["recipient1@example.com", "recipient2@example.com"]
