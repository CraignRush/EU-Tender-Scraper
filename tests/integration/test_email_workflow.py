"""Integration tests for email notification workflow.

Tests cover the complete end-to-end email workflow including
Excel file finding, HTML/plaintext generation, and sending.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from eu_vergabe_scraper.notifications.email_notifier import EmailNotifier
from eu_vergabe_scraper.scraper.excel_exporter import ExcelExporter
from eu_vergabe_scraper.scraper.history import HistoryManager


# ==================== Email Workflow Integration Tests ====================

@pytest.mark.integration
def test_email_workflow_complete(
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test complete email notification workflow.
    
    Verifies end-to-end process from Excel creation to email sending.
    """
    # Configuration
    config = {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test Tenders",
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
    
    # Step 1: Create history with some entries
    history_manager = HistoryManager(
        history_datei=config["history"]["file"]
    )
    
    tenders = [processed_tender.copy() for _ in range(5)]
    for i, tender in enumerate(tenders):
        tender["nr"] = i + 1
        tender["bekanntmachungsnummer"] = f"TEST-2025-{i:03d}"
        tender["_ist_neu"] = (i < 3)  # First 3 are new
    
    bekannte = set()
    marked, neue = history_manager.markiere_als_neu(tenders, bekannte)
    history_manager.speichere_history(bekannte, neue)
    
    # Step 2: Export to Excel
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    start_date = datetime.now().strftime("%Y-%m-%d")
    end_date = datetime.now().strftime("%Y-%m-%d")
    excel_file = exporter.erstelle_excel_export(
        marked,
        f"EU_Ausschreibungen_{start_date}_bis_{end_date}.xlsx"
    )
    
    assert os.path.exists(excel_file)
    
    # Step 3: Create email notifier
    notifier = EmailNotifier(
        config=config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    # Step 4: Find Excel file
    found_file = notifier.finde_neueste_excel_datei()
    assert found_file == excel_file
    
    # Step 5: Generate preview
    preview_file = temp_dir / "email_preview.html"
    preview_path, stats = notifier.generiere_vorschau(
        excel_datei=found_file,
        ausgabe_datei=str(preview_file)
    )
    
    assert os.path.exists(preview_path)
    assert stats["html_size_kb"] > 0
    assert stats["plain_size_kb"] > 0
    
    # Step 6: Send email (mocked)
    with patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP') as mock_smtp:
        mock_server = MagicMock()
        mock_smtp.return_value = mock_server
        
        result = notifier.sende_email(found_file)
        
        assert result is True
        mock_server.login.assert_called_once()
        mock_server.sendmail.assert_called_once()


@pytest.mark.integration
def test_email_workflow_multiple_excel_files(
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test email workflow with multiple Excel files.
    
    Verifies that the most recent file is correctly identified.
    """
    import time
    
    config = {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test",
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
    
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    # Create multiple Excel files with delays
    files = []
    for i in range(3):
        tenders = [processed_tender.copy()]
        tenders[0]["nr"] = i + 1
        
        file_path = exporter.erstelle_excel_export(
            tenders,
            f"EU_Ausschreibungen_2025-12-{20+i:02d}_bis_2025-12-{27+i:02d}.xlsx"
        )
        files.append(file_path)
        time.sleep(0.1)
    
    # Email notifier should find the most recent
    notifier = EmailNotifier(
        config=config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    found_file = notifier.finde_neueste_excel_datei()
    
    assert found_file == files[-1]


@pytest.mark.integration
def test_email_workflow_with_expert_query(
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test email workflow including expert query.
    
    Verifies that expert query is included in both Excel and email.
    """
    config = {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test",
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
    
    expert_query = "classification-cpv IN (71320000) AND place-of-performance IN (DE211)"
    
    # Create Excel with expert query
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    excel_file = exporter.erstelle_excel_export(
        [processed_tender],
        "EU_Ausschreibungen_2025-12-27_bis_2025-12-27.xlsx",
        expert_query=expert_query
    )
    
    # Create last_query.json for email
    query_file = temp_dir.parent / "last_query.json"
    with open(query_file, 'w', encoding='utf-8') as f:
        json.dump({"query": expert_query}, f)
    
    try:
        # Generate email
        notifier = EmailNotifier(
            config=config,
            smtp_user="test@example.com",
            smtp_password="test_password",
            recipients=["recipient@example.com"],
            logger=mock_logger
        )
        
        html_body = notifier.erstelle_html_email(excel_file)
        plain_body = notifier.erstelle_plain_email(excel_file)
        
        # Verify query is in both versions
        assert expert_query in html_body
        assert expert_query in plain_body
    finally:
        if query_file.exists():
            query_file.unlink()


@pytest.mark.integration
def test_email_workflow_no_new_tenders(
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test email workflow when all tenders are known.
    
    Verifies handling of no new results.
    """
    config = {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test",
            "format": "html",
            "send_on_no_results": True,  # Send even with no new results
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
    
    # Create history with all tenders as known
    history_manager = HistoryManager(
        history_datei=config["history"]["file"]
    )
    
    tender = processed_tender.copy()
    tender["_ist_neu"] = False
    
    # Save to history
    bekannte = {tender["bekanntmachungsnummer"]}
    with open(config["history"]["file"], 'w', encoding='utf-8') as f:
        json.dump({
            tender["bekanntmachungsnummer"]: datetime.now().isoformat()[:10]
        }, f)
    
    # Create Excel
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    excel_file = exporter.erstelle_excel_export(
        [tender],
        "EU_Ausschreibungen_2025-12-27_bis_2025-12-27.xlsx"
    )
    
    # Send email
    notifier = EmailNotifier(
        config=config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    html_body = notifier.erstelle_html_email(excel_file)
    
    # Should show 0 new tenders
    assert "0" in html_body


@pytest.mark.integration
@patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP')
def test_email_workflow_multiple_recipients(
    mock_smtp,
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test email workflow with multiple recipients.
    
    Verifies that emails are sent to all recipients.
    """
    mock_server = MagicMock()
    mock_smtp.return_value = mock_server
    
    config = {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test",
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
    
    # Create Excel
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    excel_file = exporter.erstelle_excel_export(
        [processed_tender],
        "EU_Ausschreibungen_2025-12-27_bis_2025-12-27.xlsx"
    )
    
    # Create notifier with multiple recipients
    recipients = [
        "recipient1@example.com",
        "recipient2@example.com",
        "recipient3@example.com"
    ]
    
    notifier = EmailNotifier(
        config=config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=recipients,
        logger=mock_logger
    )
    
    result = notifier.sende_email(excel_file)
    
    assert result is True
    
    # Verify all recipients were included
    call_args = mock_server.sendmail.call_args
    assert call_args[0][1] == recipients


@pytest.mark.integration
@patch('eu_vergabe_scraper.notifications.email_notifier.smtplib.SMTP')
def test_email_workflow_without_attachment(
    mock_smtp,
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test email workflow without Excel attachment.
    
    Verifies that email can be sent without attaching file.
    """
    mock_server = MagicMock()
    mock_smtp.return_value = mock_server
    
    config = {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test",
            "format": "html",
            "send_on_no_results": False,
            "attach_excel": False,  # Don't attach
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
    
    # Create Excel
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    excel_file = exporter.erstelle_excel_export(
        [processed_tender],
        "EU_Ausschreibungen_2025-12-27_bis_2025-12-27.xlsx"
    )
    
    notifier = EmailNotifier(
        config=config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email(excel_file)
    
    assert result is True
    
    # Message should not contain Excel attachment
    call_args = mock_server.sendmail.call_args
    message = call_args[0][2]
    assert "application/vnd.openxmlformats-officedocument" not in message


@pytest.mark.integration
def test_email_workflow_disabled_notifications(
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test email workflow with notifications disabled.
    
    Verifies that no email is sent when disabled.
    """
    config = {
        "email": {
            "enabled": False,  # Disabled
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test",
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
    
    # Create Excel
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    excel_file = exporter.erstelle_excel_export(
        [processed_tender],
        "EU_Ausschreibungen_2025-12-27_bis_2025-12-27.xlsx"
    )
    
    notifier = EmailNotifier(
        config=config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    result = notifier.sende_email(excel_file)
    
    assert result is False


@pytest.mark.integration
def test_email_workflow_preview_without_sending(
    temp_dir,
    processed_tender,
    mock_logger
):
    """Test generating email preview without sending.
    
    Verifies that preview can be created independently.
    """
    config = {
        "email": {
            "enabled": True,
            "smtp_server": "smtp.test.com",
            "smtp_port": 587,
            "use_tls": True,
            "subject": "Test",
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
    
    # Create Excel
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    excel_file = exporter.erstelle_excel_export(
        [processed_tender],
        "EU_Ausschreibungen_2025-12-27_bis_2025-12-27.xlsx"
    )
    
    notifier = EmailNotifier(
        config=config,
        smtp_user="test@example.com",
        smtp_password="test_password",
        recipients=["recipient@example.com"],
        logger=mock_logger
    )
    
    # Generate preview only
    preview_file = temp_dir / "preview.html"
    preview_path, stats = notifier.generiere_vorschau(
        excel_datei=excel_file,
        ausgabe_datei=str(preview_file)
    )
    
    # Verify preview was created
    assert os.path.exists(preview_path)
    
    # Verify statistics
    assert stats["html_size_kb"] > 0
    assert stats["plain_size_kb"] > 0
    
    # Verify preview content
    with open(preview_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    assert "TED Scraper Bericht" in content
    assert os.path.basename(excel_file) in content
