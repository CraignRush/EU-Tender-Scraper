"""Email notification module for TED Scraper.

This module provides functionality to send email notifications about EU tender
results via SMTP, with support for both HTML and plaintext email formats, 
attachment handling, and preview generation.

Classes:
    EmailNotifier: Main class for handling email notifications.
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import os
import json
import logging
import glob
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, List, Tuple


class EmailNotifier:
    """Handles email notifications for TED Scraper results.
    
    This class manages the creation and sending of email notifications containing
    EU tender information, with support for HTML and plaintext formats, Excel
    attachments, and preview generation.
    
    Attributes:
        config (dict): Configuration dictionary containing email, output, history,
            and search settings.
        logger (logging.Logger): Logger instance for tracking operations.
        smtp_user (str): SMTP username for authentication.
        smtp_password (str): SMTP password for authentication.
        recipients (List[str]): List of email recipient addresses.
        sender_name (str): Display name for email sender.
    """
    
    def __init__(
        self,
        config: Dict,
        smtp_user: str,
        smtp_password: str,
        recipients: List[str],
        sender_name: str = "TED Scraper",
        logger: Optional[logging.Logger] = None
    ):
        """Initialize the EmailNotifier.
        
        Args:
            config: Configuration dictionary containing email, output, history,
                and search settings. Expected structure:
                {
                    "email": {
                        "enabled": bool,
                        "smtp_server": str,
                        "smtp_port": int,
                        "use_tls": bool,
                        "subject": str,
                        "format": str,  # "html" or "plain"
                        "send_on_no_results": bool,
                        "attach_excel": bool
                    },
                    "ausgabe": {
                        "verzeichnis": str,
                        "dateiname_praefix": str
                    },
                    "history": {
                        "file": str
                    },
                    "suche": {
                        "tage_zurueck": int
                    }
                }
            smtp_user: SMTP username for authentication.
            smtp_password: SMTP password for authentication.
            recipients: List of email recipient addresses.
            sender_name: Display name for email sender. Defaults to "TED Scraper".
            logger: Optional logger instance. If None, creates a default logger.
        
        Raises:
            ValueError: If required configuration keys are missing or invalid.
        """
        self.config = config
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password
        self.recipients = recipients
        self.sender_name = sender_name
        self.logger = logger or logging.getLogger(__name__)
        
        # Extract configuration
        self._extract_config()
        
        # Validate configuration
        self._validate_config()
    
    def _extract_config(self) -> None:
        """Extract configuration values from config dictionary.
        
        Raises:
            KeyError: If required configuration sections are missing.
        """
        try:
            email_config = self.config.get("email", {})
            ausgabe_config = self.config.get("ausgabe", {})
            history_config = self.config.get("history", {})
            suche_config = self.config.get("suche", {})
            
            # Email settings
            self.enabled = email_config.get("enabled", False)
            self.smtp_server = email_config.get("smtp_server", "smtp.ionos.de")
            self.smtp_port = email_config.get("smtp_port", 587)
            self.use_tls = email_config.get("use_tls", True)
            self.subject = email_config.get("subject", "Neue EU-Ausschreibungen gefunden")
            self.email_format = email_config.get("format", "html")
            self.send_on_no_results = email_config.get("send_on_no_results", False)
            self.attach_excel = email_config.get("attach_excel", True)
            
            # Output settings
            self.ausgabe_verzeichnis = ausgabe_config.get("verzeichnis", "")
            self.dateiname_praefix = ausgabe_config.get("dateiname_praefix", "EU_Ausschreibungen")
            
            # History settings
            self.history_datei = history_config.get("file", "history.json")
            
            # Search settings
            self.tage_zurueck = suche_config.get("tage_zurueck", 26)
            
        except Exception as e:
            raise ValueError(f"Error extracting configuration: {e}")
    
    def _validate_config(self) -> None:
        """Validate configuration and credentials.
        
        Raises:
            ValueError: If required credentials are missing when email is enabled.
        """
        if self.enabled:
            if not self.smtp_user or not self.smtp_password:
                raise ValueError(
                    "SMTP credentials missing. Set SMTP_USER and SMTP_PASSWORD "
                    "when email notifications are enabled."
                )
            if not self.recipients:
                raise ValueError(
                    "No email recipients specified. Set EMAIL_RECIPIENTS "
                    "when email notifications are enabled."
                )
            
            self.logger.info(f"Email notifications enabled: {self.smtp_user}")
            self.logger.info(
                f"Recipients: {len(self.recipients)} "
                f"({', '.join(self.recipients[:2])}"
                f"{'...' if len(self.recipients) > 2 else ''})"
            )
        else:
            self.logger.info("Email notifications disabled")
    
    def finde_neueste_excel_datei(self) -> str:
        """Find the most recent Excel file in the output directory.
        
        Searches for Excel files matching the configured filename prefix pattern
        and returns the path to the most recently modified file.
        
        Returns:
            Path to the most recent Excel file, or empty string if none found.
        
        Examples:
            >>> notifier = EmailNotifier(config, "user", "pass", ["a@b.com"])
            >>> path = notifier.finde_neueste_excel_datei()
            >>> print(path)
            'EU_Ausschreibungen_2025-12-01_bis_2025-12-27.xlsx'
        """
        # Construct search path
        if self.ausgabe_verzeichnis:
            suchpfad = os.path.join(
                self.ausgabe_verzeichnis,
                f"{self.dateiname_praefix}_*.xlsx"
            )
        else:
            suchpfad = f"{self.dateiname_praefix}_*.xlsx"
        
        self.logger.debug(f"Searching for Excel files: {suchpfad}")
        
        # Find all matching files
        dateien = glob.glob(suchpfad)
        
        if not dateien:
            self.logger.warning(f"No Excel files found: {suchpfad}")
            return ""
        
        # Sort by modification time (newest first)
        dateien.sort(key=os.path.getmtime, reverse=True)
        neueste = dateien[0]
        
        # Log file info
        dateigroesse_kb = os.path.getsize(neueste) / 1024
        aenderungszeit = datetime.fromtimestamp(os.path.getmtime(neueste))
        
        self.logger.info(f"✓ Found most recent Excel file: {neueste}")
        self.logger.info(
            f"  Size: {dateigroesse_kb:.1f} KB, "
            f"Created: {aenderungszeit.strftime('%d.%m.%Y %H:%M:%S')}"
        )
        
        return neueste
    
    def _lade_history_statistik(self) -> Tuple[int, int]:
        """Load statistics from history file.
        
        Returns:
            Tuple of (neue_count, gesamt_count) where:
                - neue_count: Number of tenders added today
                - gesamt_count: Total number of tenders in history
        """
        neue_count = 0
        gesamt_count = 0
        
        try:
            if os.path.exists(self.history_datei):
                with open(self.history_datei, 'r', encoding='utf-8') as f:
                    history_data = json.load(f)
                    gesamt_count = len(history_data)
                    
                    # Count new tenders (added today)
                    heute = datetime.now().isoformat()[:10]
                    neue_count = sum(
                        1 for datum in history_data.values()
                        if datum == heute
                    )
        except Exception as e:
            self.logger.debug(f"Could not load history statistics: {e}")
        
        return neue_count, gesamt_count
    
    def _lade_expert_query(self) -> Tuple[str, str]:
        """Load expert query from last_query.json.
        
        Returns:
            Tuple of (html_query, plain_query) containing formatted query text
            for HTML and plaintext emails.
        """
        query_text_html = ""
        query_text_plain = ""
        
        try:
            query_file = "last_query.json"
            if os.path.exists(query_file):
                with open(query_file, "r", encoding="utf-8") as f:
                    query_data = json.load(f)
                    expert_query = query_data.get("query", "")
                    
                    if expert_query:
                        # HTML version with styling
                        escaped_query = (
                            expert_query
                            .replace('&', '&amp;')
                            .replace('<', '&lt;')
                            .replace('>', '&gt;')
                        )
                        query_text_html = f"""
                    <div style="background: #f8f9fa; padding: 15px; border-radius: 8px; margin-top: 15px; border-left: 4px solid #0066cc;">
                        <h3 style="margin: 0 0 10px 0; color: #0066cc; font-size: 14px; font-weight: 600;">
                            🔍 EXPERT SEARCH QUERY
                        </h3>
                        <div style="background: white; padding: 12px; border-radius: 4px; font-family: 'Courier New', monospace; font-size: 12px; color: #333; overflow-x: auto;">
                            {escaped_query}
                        </div>
                        <p style="margin: 10px 0 0 0; font-size: 12px; color: #666;">
                            → Direkt verwendbar auf: <a href="https://ted.europa.eu/de/expert-search" style="color: #0066cc; text-decoration: none;">ted.europa.eu/de/expert-search</a>
                        </p>
                    </div>
                    """
                        
                        # Plain text version
                        query_text_plain = f"""
EXPERT SEARCH QUERY:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{expert_query}

→ Direkt verwendbar auf: https://ted.europa.eu/de/expert-search
"""
        except Exception as e:
            self.logger.debug(f"Could not load expert query: {e}")
        
        return query_text_html, query_text_plain
    
    def _create_tender_table_html(self, tenders: list) -> str:
        """Create HTML table of tenders with color-coded rows.
        
        Args:
            tenders: List of tender dictionaries.
        
        Returns:
            HTML string with formatted tender table.
        """
        if not tenders:
            return ""
        
        # Define core columns to display in email
        core_columns = [
            ("bekanntmachungsnummer", "Bekanntmachung"),
            ("titel", "Titel"),
            ("auftraggeber", "Auftraggeber"),
            ("veroeffentlicht", "Veröffentlicht"),
            ("abgabefrist", "Abgabefrist"),
            ("erfuellungsort", "Ort")
        ]
        
        # Start table HTML
        table_html = """
<div style="background: #f8f9fa; padding: 20px; border-radius: 8px; margin-top: 25px; border-left: 4px solid #28a745;">
    <h2 style="margin: 0 0 15px 0; color: #28a745; font-size: 16px; font-weight: 600;">
        📋 AUSSCHREIBUNGEN
    </h2>
    <div style="overflow-x: auto;">
        <table style="width: 100%; border-collapse: collapse; font-size: 11px; background: white;">
            <thead>
                <tr style="background: #2E75B6; color: white;">
"""
        
        # Add header columns
        for key, header in core_columns:
            table_html += f'                    <th style="padding: 8px; text-align: left; border: 1px solid #dee2e6; font-weight: 600;">{header}</th>\n'
        
        table_html += """                </tr>
            </thead>
            <tbody>
"""
        
        # Add data rows
        for tender in tenders:
            is_new = tender.get('_ist_neu', False)
            row_color = "#e7f5e7" if is_new else "#f0f0f0"
            website = tender.get('website', '')
            
            table_html += f'                <tr style="background: {row_color};">\n'
            
            for key, header in core_columns:
                value = tender.get(key, "")
                # Truncate long titles
                if key == "titel" and value and len(str(value)) > 60:
                    value = str(value)[:57] + "..."
                
                # Make notice number a clickable link
                if key == "bekanntmachungsnummer" and website:
                    cell_content = f'<a href="{website}" style="color: #0066cc; text-decoration: none; font-weight: 600;">{value}</a>'
                else:
                    cell_content = value
                
                table_html += f'                    <td style="padding: 6px 8px; border: 1px solid #dee2e6; color: #333;">{cell_content}</td>\n'
            
            table_html += '                </tr>\n'
        
        table_html += """            </tbody>
        </table>
    </div>
    <p style="margin: 15px 0 0 0; font-size: 11px; color: #666;">
        <span style="background: #e7f5e7; padding: 2px 8px; border-radius: 3px; margin-right: 10px;">■ Grün</span> = Neue Ausschreibungen
        <span style="background: #f0f0f0; padding: 2px 8px; border-radius: 3px; margin-left: 10px;">■ Grau</span> = Bekannte Ausschreibungen
    </p>
</div>
"""
        
        return table_html
    
    def _create_tender_table_plain(self, tenders: list) -> str:
        """Create plain text table of tenders.
        
        Args:
            tenders: List of tender dictionaries.
        
        Returns:
            Plain text string with formatted tender table.
        """
        if not tenders:
            return ""
        
        # Define core columns to display
        core_columns = [
            ("bekanntmachungsnummer", "Bekanntmachung", 20),
            ("titel", "Titel", 40),
            ("auftraggeber", "Auftraggeber", 25),
            ("veroeffentlicht", "Veröffentlicht", 12),
            ("abgabefrist", "Abgabefrist", 12)
        ]
        
        table_text = "\n\nAUSSCHREIBUNGEN:\n"
        table_text += "━" * 120 + "\n"
        
        # Add each tender
        for i, tender in enumerate(tenders, 1):
            is_new = tender.get('_ist_neu', False)
            status = "[NEU]" if is_new else "[BEKANNT]"
            website = tender.get('website', '')
            
            table_text += f"\n{i}. {status}\n"
            table_text += "─" * 120 + "\n"
            
            for key, label, width in core_columns:
                value = str(tender.get(key, "")).strip()
                if not value:
                    value = "-"
                # Truncate if too long
                if len(value) > width:
                    value = value[:width-3] + "..."
                    
                table_text += f"  {label:<20}: {value}\n"
            
            # Add website URL for reference
            if website:
                table_text += f"  {'Link':<20}: {website}\n"
            
            table_text += "\n"
        
        table_text += "━" * 120 + "\n"
        table_text += "Legende: [NEU] = Neue Ausschreibung | [BEKANNT] = Bereits gesehen\n"
        
        return table_text
    
    def erstelle_html_email(self, excel_datei: str, tenders: list = None) -> str:
        """Create HTML email body with statistics, styling, and tender table.
        
        Args:
            excel_datei: Path to the Excel file to reference in the email.
            tenders: Optional list of tender dictionaries to display in table.
        
        Returns:
            HTML string containing the formatted email body.
        """
        # Load statistics
        neue_count, gesamt_count = self._lade_history_statistik()
        
        # Load expert query
        query_text_html, _ = self._lade_expert_query()
        
        # Calculate date range
        start_datum = (
            datetime.now() - timedelta(days=self.tage_zurueck)
        ).strftime("%d.%m.%Y")
        end_datum = datetime.now().strftime("%d.%m.%Y")
        
        # Extract file information
        dateiname = os.path.basename(excel_datei) if excel_datei else "Keine Datei"
        dateigroesse_kb = (
            os.path.getsize(excel_datei) / 1024
            if excel_datei and os.path.exists(excel_datei)
            else 0
        )
        
        # Generate HTML email
        html_body = f"""
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{self.subject}</title>
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background-color: #f4f6f8; color: #333;">
    <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f4f6f8; padding: 20px 0;">
        <tr>
            <td align="center">
                <!-- Main Container -->
                <table width="600" cellpadding="0" cellspacing="0" style="background-color: white; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); overflow: hidden; max-width: 100%;">
                    
                    <!-- Header -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #0066cc 0%, #0052a3 100%); padding: 30px; text-align: center;">
                            <h1 style="margin: 0; color: white; font-size: 24px; font-weight: 600;">
                                📋 TED Scraper Bericht
                            </h1>
                            <p style="margin: 10px 0 0 0; color: rgba(255,255,255,0.9); font-size: 14px;">
                                EU-Ausschreibungen Übersicht
                            </p>
                        </td>
                    </tr>
                    
                    <!-- Content -->
                    <tr>
                        <td style="padding: 30px;">
                            
                            <p style="margin: 0 0 25px 0; line-height: 1.6; color: #555;">
                                Hallo,<br><br>
                                der TED Scraper hat eine neue Übersicht über EU-Ausschreibungen erstellt.
                            </p>
                            
                            <!-- Statistik Box -->
                            <div style="background: #f8f9fa; border-radius: 8px; padding: 20px; margin-bottom: 25px; border-left: 4px solid #28a745;">
                                <h2 style="margin: 0 0 15px 0; color: #28a745; font-size: 16px; font-weight: 600;">
                                    📊 STATISTIK
                                </h2>
                                <table width="100%" cellpadding="8" cellspacing="0">
                                    <tr>
                                        <td style="padding: 8px 0; color: #666; font-size: 14px; border-bottom: 1px solid #e9ecef;">
                                            <strong style="color: #333;">Neue Ausschreibungen (heute):</strong>
                                        </td>
                                        <td align="right" style="padding: 8px 0; border-bottom: 1px solid #e9ecef;">
                                            <span style="background: #28a745; color: white; padding: 4px 12px; border-radius: 12px; font-weight: 600; font-size: 14px;">
                                                {neue_count}
                                            </span>
                                        </td>
                                    </tr>
                                    <tr>
                                        <td style="padding: 8px 0; color: #666; font-size: 14px; border-bottom: 1px solid #e9ecef;">
                                            <strong style="color: #333;">Gesamt in Historie:</strong>
                                        </td>
                                        <td align="right" style="padding: 8px 0; border-bottom: 1px solid #e9ecef;">
                                            <span style="background: #6c757d; color: white; padding: 4px 12px; border-radius: 12px; font-weight: 600; font-size: 14px;">
                                                {gesamt_count}
                                            </span>
                                        </td>
                                    </tr>
                                    <tr>
                                        <td style="padding: 8px 0; color: #666; font-size: 14px;">
                                            <strong style="color: #333;">Zeitraum:</strong>
                                        </td>
                                        <td align="right" style="padding: 8px 0; color: #333; font-size: 14px; font-weight: 500;">
                                            {start_datum} – {end_datum}
                                            <span style="color: #999; font-size: 12px;">({self.tage_zurueck} Tage)</span>
                                        </td>
                                    </tr>
                                </table>
                            </div>
                            
                            {self._create_tender_table_html(tenders) if tenders else ''}
                            
                            {query_text_html}
                            
                            <!-- Anhang Box -->
                            <div style="background: #fff8e1; border-radius: 8px; padding: 20px; margin: 25px 0; border-left: 4px solid #ffc107;">
                                <h2 style="margin: 0 0 15px 0; color: #f57c00; font-size: 16px; font-weight: 600;">
                                    📎 ANHANG
                                </h2>
                                <div style="background: white; padding: 15px; border-radius: 6px; border: 1px solid #ffe082;">
                                    <p style="margin: 0; font-size: 14px; color: #333;">
                                        <strong>{dateiname}</strong>
                                        <span style="color: #999; margin-left: 10px;">({dateigroesse_kb:.1f} KB)</span>
                                    </p>
                                </div>
                            </div>
                            
                            <!-- Hinweise Box -->
                            <div style="background: #e8f4fd; border-radius: 8px; padding: 20px; border-left: 4px solid #0066cc;">
                                <h2 style="margin: 0 0 15px 0; color: #0066cc; font-size: 16px; font-weight: 600;">
                                    💡 HINWEISE
                                </h2>
                                <ul style="margin: 0; padding-left: 20px; color: #555; font-size: 14px; line-height: 1.8;">
                                    <li><strong style="color: #28a745;">Grün markierte</strong> Bekanntmachungsnummern = NEUE Ausschreibungen</li>
                                    <li><strong style="color: #6c757d;">Grau markierte</strong> = bereits bekannte Ausschreibungen</li>
                                    <li>Weitere Details finden Sie in der angehängten Excel-Datei</li>
                                </ul>
                            </div>
                            
                        </td>
                    </tr>
                    
                    <!-- Footer -->
                    <tr>
                        <td style="background: #f8f9fa; padding: 20px; text-align: center; border-top: 1px solid #e9ecef;">
                            <p style="margin: 0 0 5px 0; color: #666; font-size: 13px;">
                                Mit freundlichen Grüßen,<br>
                                <strong style="color: #333;">{self.sender_name}</strong>
                            </p>
                            <p style="margin: 10px 0 0 0; color: #999; font-size: 11px;">
                                Automatisch generiert am {datetime.now().strftime('%d.%m.%Y um %H:%M:%S')}
                            </p>
                        </td>
                    </tr>
                    
                </table>
            </td>
        </tr>
    </table>
</body>
</html>
        """
        
        return html_body
    
    def erstelle_plain_email(self, excel_datei: str, tenders: list = None) -> str:
        """Create plain text email body with statistics and tender table.
        
        Args:
            excel_datei: Path to the Excel file to reference in the email.
            tenders: Optional list of tender dictionaries to display in table.
        
        Returns:
            Plain text string containing the formatted email body.
        """
        # Load statistics
        neue_count, gesamt_count = self._lade_history_statistik()
        
        # Load expert query
        _, query_text_plain = self._lade_expert_query()
        
        # Calculate date range
        start_datum = (
            datetime.now() - timedelta(days=self.tage_zurueck)
        ).strftime("%d.%m.%Y")
        end_datum = datetime.now().strftime("%d.%m.%Y")
        
        # Extract file information
        dateiname = os.path.basename(excel_datei) if excel_datei else "Keine Datei"
        dateigroesse_kb = (
            os.path.getsize(excel_datei) / 1024
            if excel_datei and os.path.exists(excel_datei)
            else 0
        )
        
        # Generate plain text email
        plaintext_body = f"""Hallo,

der TED Scraper hat eine neue Übersicht über EU-Ausschreibungen erstellt.

STATISTIK:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✓ Neue Ausschreibungen (heute): {neue_count}
✓ Gesamt in Historie: {gesamt_count}
✓ Zeitraum: {start_datum} - {end_datum} ({self.tage_zurueck} Tage)
{self._create_tender_table_plain(tenders) if tenders else ''}
{query_text_plain}
ANHANG:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📎 {dateiname} ({dateigroesse_kb:.1f} KB)

HINWEISE:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Grün markierte Bekanntmachungsnummern = NEUE Ausschreibungen
• Grau markierte = bereits bekannte Ausschreibungen
• Weitere Details finden Sie in der angehängten Excel-Datei

Mit freundlichen Grüßen,
{self.sender_name}

──────────────────────────────────────────────
Automatisch generiert am {datetime.now().strftime('%d.%m.%Y um %H:%M:%S')}
"""
        
        return plaintext_body
    
    def _attach_excel_file(
        self,
        msg: MIMEMultipart,
        excel_datei: str
    ) -> None:
        """Attach Excel file to email message.
        
        Args:
            msg: MIME multipart message to attach file to.
            excel_datei: Path to the Excel file to attach.
        
        Raises:
            IOError: If the Excel file cannot be read.
        """
        if not self.attach_excel or not excel_datei or not os.path.exists(excel_datei):
            return
        
        try:
            dateiname = os.path.basename(excel_datei)
            dateigroesse_kb = os.path.getsize(excel_datei) / 1024
            
            with open(excel_datei, 'rb') as f:
                part = MIMEBase(
                    'application',
                    'vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                )
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename="{dateiname}"'
                )
                msg.attach(part)
            
            self.logger.info(
                f"✓ Excel attachment added: {dateiname} ({dateigroesse_kb:.1f} KB)"
            )
        except Exception as e:
            self.logger.error(f"Failed to attach Excel file: {e}")
            raise IOError(f"Could not attach Excel file: {e}")
    
    def _save_email_copy(
        self,
        subject: str,
        html_body: str,
        plaintext_body: str,
        recipients: List[str],
        attachment_path: Optional[str] = None,
        email_type: str = "success"
    ) -> str:
        """Save a copy of sent email to sent_emails directory.
        
        Args:
            subject: Email subject line.
            html_body: HTML version of email body.
            plaintext_body: Plain text version of email body.
            recipients: List of recipient email addresses.
            attachment_path: Optional path to attachment file.
            email_type: Type of email ("success" or "error").
        
        Returns:
            Path to saved email file.
        """
        # Create sent_emails directory structure
        sent_dir = Path("sent_emails")
        sent_dir.mkdir(exist_ok=True)
        
        # Organize by year and month
        now = datetime.now()
        year_dir = sent_dir / str(now.year)
        year_dir.mkdir(exist_ok=True)
        
        month_dir = year_dir / f"{now.month:02d}"
        month_dir.mkdir(exist_ok=True)
        
        # Generate filename with timestamp and type
        timestamp = now.strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{email_type}_email.html"
        filepath = month_dir / filename
        
        # Create metadata
        metadata = {
            "timestamp": now.isoformat(),
            "subject": subject,
            "recipients": recipients,
            "attachment": attachment_path,
            "type": email_type
        }
        
        # Create complete HTML with metadata
        complete_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{subject}</title>
    <style>
        .email-metadata {{
            background: #f8f9fa;
            border: 1px solid #dee2e6;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 20px;
            font-family: monospace;
            font-size: 12px;
        }}
        .email-metadata h3 {{
            margin-top: 0;
            color: #495057;
        }}
        .email-body {{
            border-top: 2px solid #dee2e6;
            padding-top: 20px;
        }}
    </style>
</head>
<body>
    <div class="email-metadata">
        <h3>📧 Email Metadata</h3>
        <p><strong>Sent:</strong> {now.strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p><strong>Type:</strong> {email_type.upper()}</p>
        <p><strong>Subject:</strong> {subject}</p>
        <p><strong>Recipients:</strong> {', '.join(recipients)}</p>
        {f'<p><strong>Attachment:</strong> {attachment_path}</p>' if attachment_path else ''}
    </div>
    <div class="email-body">
        {html_body}
    </div>
    
    <!-- Plain text version for reference -->
    <details style="margin-top: 30px; padding: 15px; background: #f8f9fa; border-radius: 8px;">
        <summary style="cursor: pointer; font-weight: bold; color: #495057;">
            📄 Plain Text Version
        </summary>
        <pre style="white-space: pre-wrap; font-family: monospace; font-size: 12px; margin-top: 10px;">
{plaintext_body}
        </pre>
    </details>
    
    <!-- Metadata JSON for programmatic access -->
    <script type="application/json" id="email-metadata">
{json.dumps(metadata, indent=2)}
    </script>
</body>
</html>"""
        
        # Save to file
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(complete_html)
        
        self.logger.info(f"✓ Email copy saved: {filepath}")
        
        return str(filepath)
    
    def sende_email(self, excel_datei: str = "", tenders: list = None) -> bool:
        """Send email notification with optional Excel attachment and tender table.
        
        Creates and sends an email with both HTML and plaintext versions
        (multipart/alternative), tender data table, and optionally attaches an Excel file.
        
        Args:
            excel_datei: Optional path to Excel file to attach. If empty and
                send_on_no_results is False, no email will be sent.
            tenders: Optional list of tender dictionaries to display in email table.
        
        Returns:
            True if email was sent successfully, False otherwise.
        
        Raises:
            RuntimeError: If email sending fails due to connection or
                authentication errors.
        
        Examples:
            >>> notifier = EmailNotifier(config, "user", "pass", ["a@b.com"])
            >>> success = notifier.sende_email("results.xlsx")
            >>> print(f"Email sent: {success}")
            Email sent: True
        """
        if not self.enabled:
            self.logger.info("Email notifications disabled, skipping send")
            return False
        
        # Check if we should send without results
        if not excel_datei and not self.send_on_no_results:
            self.logger.info(
                "No Excel file found and send_on_no_results is False, "
                "skipping email"
            )
            return False
        
        try:
            self.logger.info("Starting email send process...")
            
            # Create email message
            msg = MIMEMultipart('mixed')
            msg['From'] = f"{self.sender_name} <{self.smtp_user}>"
            msg['To'] = ", ".join(self.recipients)
            msg['Subject'] = self.subject
            
            # Create email body
            html_body = self.erstelle_html_email(excel_datei, tenders)
            plaintext_body = self.erstelle_plain_email(excel_datei, tenders)
            
            # Create alternative container for HTML and plaintext
            msg_alternative = MIMEMultipart('alternative')
            
            # Attach plaintext version first (fallback)
            part_plain = MIMEText(plaintext_body, 'plain', 'utf-8')
            msg_alternative.attach(part_plain)
            
            # Attach HTML version (preferred)
            part_html = MIMEText(html_body, 'html', 'utf-8')
            msg_alternative.attach(part_html)
            
            # Add alternative container to main message
            msg.attach(msg_alternative)
            
            self.logger.debug(f"  From: {self.smtp_user}")
            self.logger.debug(f"  To: {', '.join(self.recipients)}")
            self.logger.debug(f"  Subject: {self.subject}")
            self.logger.debug("  Format: HTML with plaintext fallback")
            
            # Attach Excel file if configured
            self._attach_excel_file(msg, excel_datei)
            
            # Establish SMTP connection
            self.logger.debug(
                f"  Connecting to {self.smtp_server}:{self.smtp_port}..."
            )
            
            if self.use_tls:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port)
                server.starttls()
                self.logger.debug("  TLS enabled")
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            
            # Login
            self.logger.debug(f"  Logging in as {self.smtp_user}...")
            server.login(self.smtp_user, self.smtp_password)
            self.logger.info("✓ SMTP login successful")
            
            # Send email
            text = msg.as_string()
            server.sendmail(self.smtp_user, self.recipients, text)
            server.quit()
            
            self.logger.info(
                f"✓ Email successfully sent to {len(self.recipients)} recipient(s)"
            )
            
            # Save copy of sent email
            try:
                self._save_email_copy(
                    subject=self.subject,
                    html_body=html_body,
                    plaintext_body=plaintext_body,
                    recipients=self.recipients,
                    attachment_path=excel_datei if self.attach_excel and excel_datei else None,
                    email_type="success"
                )
            except Exception as e:
                self.logger.warning(f"Failed to save email copy: {e}")
            
            return True
            
        except smtplib.SMTPAuthenticationError as e:
            self.logger.error(f"✗ SMTP authentication failed: {e}")
            self.logger.error("  Check SMTP_USER and SMTP_PASSWORD credentials")
            return False
        except smtplib.SMTPException as e:
            self.logger.error(f"✗ SMTP error: {e}")
            return False
        except Exception as e:
            self.logger.exception(f"✗ Email send failed: {e}")
            return False
    
    def generiere_vorschau(
        self,
        excel_datei: str = "",
        ausgabe_datei: str = "email_preview.html"
    ) -> Tuple[str, Dict[str, float]]:
        """Generate HTML preview of email without sending.
        
        Creates an HTML file showing how the email will appear in recipients'
        email clients. Also returns statistics about email sizes.
        
        Args:
            excel_datei: Optional path to Excel file to use in preview.
                If empty, uses the most recent Excel file found.
            ausgabe_datei: Path where HTML preview should be saved.
                Defaults to "email_preview.html".
        
        Returns:
            Tuple of (preview_file_path, statistics) where:
                - preview_file_path: Path to the generated HTML preview file
                - statistics: Dictionary containing:
                    - "html_size_kb": Size of HTML version in KB
                    - "plain_size_kb": Size of plaintext version in KB
        
        Examples:
            >>> notifier = EmailNotifier(config, "user", "pass", ["a@b.com"])
            >>> path, stats = notifier.generiere_vorschau()
            >>> print(f"Preview saved to: {path}")
            Preview saved to: email_preview.html
            >>> print(f"HTML size: {stats['html_size_kb']:.2f} KB")
            HTML size: 5.23 KB
        """
        # Use provided file or find most recent
        if not excel_datei:
            excel_datei = self.finde_neueste_excel_datei()
        
        # Generate email bodies
        html_body = self.erstelle_html_email(excel_datei)
        plaintext_body = self.erstelle_plain_email(excel_datei)
        
        # Save HTML preview to file
        try:
            with open(ausgabe_datei, 'w', encoding='utf-8') as f:
                f.write(html_body)
            self.logger.info(f"✓ HTML preview saved: {ausgabe_datei}")
        except Exception as e:
            self.logger.error(f"Failed to save HTML preview: {e}")
            raise IOError(f"Could not save preview file: {e}")
        
        # Calculate statistics
        html_size_kb = len(html_body.encode('utf-8')) / 1024
        plain_size_kb = len(plaintext_body.encode('utf-8')) / 1024
        
        statistics = {
            "html_size_kb": html_size_kb,
            "plain_size_kb": plain_size_kb
        }
        
        self.logger.info(f"Email size - HTML: {html_size_kb:.2f} KB, "
                        f"Plaintext: {plain_size_kb:.2f} KB")
        
        return ausgabe_datei, statistics
