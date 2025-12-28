#!/usr/bin/env python3
"""Weekly TED Scraper automation script.

This script orchestrates the complete workflow for scraping EU tender data,
exporting to Excel, and sending email notifications. Designed to run automatically
via task scheduler (e.g., Windows Task Scheduler, cron).

Usage:
    python weekly_scraper.py

Returns:
    Exit code 0 on success, 1 on error.

Configuration:
    All settings loaded from config.yml and .env files in the project root.
"""

import sys
import traceback
from pathlib import Path
from datetime import datetime

# Ensure we can import from the package
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from eu_vergabe_scraper.common import load_config, load_env_file, setup_logging, CacheManager
from eu_vergabe_scraper.scraper import TEDApiClient, DataProcessor, HistoryManager, ExcelExporter
from eu_vergabe_scraper.notifications import EmailNotifier


def send_error_email(config: dict, env_vars: dict, error_message: str, log_file: str) -> None:
    """Send an error notification email when scraper fails.
    
    Args:
        config: Configuration dictionary from config.yml.
        env_vars: Environment variables from .env file.
        error_message: Brief error description.
        log_file: Relative path to log file for reference.
    """
    try:
        # Get email credentials
        smtp_user = env_vars.get('SMTP_USER')
        smtp_password = env_vars.get('SMTP_PASSWORD')
        recipients_str = env_vars.get('EMAIL_RECIPIENTS', '')
        recipients = [r.strip() for r in recipients_str.split(',') if r.strip()]
        sender_name = env_vars.get('EMAIL_SENDER_NAME', 'TED Scraper')
        
        if not smtp_user or not smtp_password or not recipients:
            print(f"ERROR: Cannot send error email - missing credentials")
            return
        
        # Get SMTP settings from config
        email_config = config.get('email', {})
        smtp_server = email_config.get('smtp_server', 'smtp.ionos.de')
        smtp_port = email_config.get('smtp_port', 587)
        use_tls = email_config.get('use_tls', True)
        
        # Create error email message
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        msg = MIMEMultipart('alternative')
        msg['From'] = f"{sender_name} <{smtp_user}>"
        msg['To'] = ", ".join(recipients)
        msg['Subject'] = "ERROR: TED Scraper Failed"
        
        # Plain text version
        plain_body = f"""FEHLER: TED Scraper fehlgeschlagen

Der automatische TED Scraper ist mit einem Fehler abgebrochen.

FEHLER:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{error_message}

LOG-DATEI:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Weitere Details finden Sie in: {log_file}

ZEITPUNKT:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{datetime.now().strftime('%d.%m.%Y um %H:%M:%S')}

Bitte prüfen Sie die Log-Datei und beheben Sie das Problem.

──────────────────────────────────────────────
Automatische Fehlermeldung von {sender_name}
"""
        
        # HTML version
        html_body = f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ERROR: TED Scraper Failed</title>
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background-color: #f4f6f8; color: #333;">
    <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f4f6f8; padding: 20px 0;">
        <tr>
            <td align="center">
                <table width="600" cellpadding="0" cellspacing="0" style="background-color: white; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); overflow: hidden; max-width: 100%;">
                    
                    <!-- Header with Error -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #dc3545 0%, #c82333 100%); padding: 30px; text-align: center;">
                            <h1 style="margin: 0; color: white; font-size: 24px; font-weight: 600;">
                                ⚠️ TED Scraper Fehler
                            </h1>
                            <p style="margin: 10px 0 0 0; color: rgba(255,255,255,0.9); font-size: 14px;">
                                Automatischer Scraper fehlgeschlagen
                            </p>
                        </td>
                    </tr>
                    
                    <!-- Content -->
                    <tr>
                        <td style="padding: 30px;">
                            
                            <p style="margin: 0 0 25px 0; line-height: 1.6; color: #555;">
                                Hallo,<br><br>
                                der automatische TED Scraper ist mit einem Fehler abgebrochen.
                            </p>
                            
                            <!-- Error Box -->
                            <div style="background: #fff5f5; border-radius: 8px; padding: 20px; margin-bottom: 25px; border-left: 4px solid #dc3545;">
                                <h2 style="margin: 0 0 15px 0; color: #dc3545; font-size: 16px; font-weight: 600;">
                                    ❌ FEHLER
                                </h2>
                                <div style="background: white; padding: 15px; border-radius: 6px; border: 1px solid #f5c6cb; font-family: 'Courier New', monospace; font-size: 13px; color: #721c24; overflow-x: auto;">
                                    {error_message.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}
                                </div>
                            </div>
                            
                            <!-- Log File Reference -->
                            <div style="background: #e8f4fd; border-radius: 8px; padding: 20px; margin-bottom: 25px; border-left: 4px solid #0066cc;">
                                <h2 style="margin: 0 0 15px 0; color: #0066cc; font-size: 16px; font-weight: 600;">
                                    📄 LOG-DATEI
                                </h2>
                                <p style="margin: 0; font-size: 14px; color: #333;">
                                    Weitere Details finden Sie in:<br>
                                    <strong style="font-family: 'Courier New', monospace; color: #0066cc;">{log_file}</strong>
                                </p>
                            </div>
                            
                            <!-- Timestamp -->
                            <div style="background: #f8f9fa; border-radius: 8px; padding: 15px; text-align: center;">
                                <p style="margin: 0; color: #666; font-size: 13px;">
                                    <strong>Zeitpunkt:</strong> {datetime.now().strftime('%d.%m.%Y um %H:%M:%S')}
                                </p>
                            </div>
                            
                        </td>
                    </tr>
                    
                    <!-- Footer -->
                    <tr>
                        <td style="background: #f8f9fa; padding: 20px; text-align: center; border-top: 1px solid #e9ecef;">
                            <p style="margin: 0; color: #999; font-size: 11px;">
                                Automatische Fehlermeldung von {sender_name}
                            </p>
                        </td>
                    </tr>
                    
                </table>
            </td>
        </tr>
    </table>
</body>
</html>"""
        
        # Attach both versions
        part_plain = MIMEText(plain_body, 'plain', 'utf-8')
        part_html = MIMEText(html_body, 'html', 'utf-8')
        msg.attach(part_plain)
        msg.attach(part_html)
        
        # Send email
        if use_tls:
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
        else:
            server = smtplib.SMTP(smtp_server, smtp_port)
        
        server.login(smtp_user, smtp_password)
        server.sendmail(smtp_user, recipients, msg.as_string())
        server.quit()
        
        print(f"✓ Error notification email sent to {len(recipients)} recipient(s)")
        
        # Save copy of error email
        try:
            from pathlib import Path
            import json
            
            sent_dir = Path("sent_emails")
            sent_dir.mkdir(exist_ok=True)
            
            now = datetime.now()
            year_dir = sent_dir / str(now.year)
            year_dir.mkdir(exist_ok=True)
            
            month_dir = year_dir / f"{now.month:02d}"
            month_dir.mkdir(exist_ok=True)
            
            timestamp = now.strftime("%Y%m%d_%H%M%S")
            filename = f"{timestamp}_error_email.html"
            filepath = month_dir / filename
            
            metadata = {
                "timestamp": now.isoformat(),
                "subject": "ERROR: TED Scraper Failed",
                "recipients": recipients,
                "error_message": error_message,
                "log_file": log_file,
                "type": "error"
            }
            
            complete_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>ERROR: TED Scraper Failed</title>
    <style>
        .email-metadata {{
            background: #fff5f5;
            border: 1px solid #f5c6cb;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 20px;
            font-family: monospace;
            font-size: 12px;
        }}
        .email-metadata h3 {{
            margin-top: 0;
            color: #dc3545;
        }}
        .email-body {{
            border-top: 2px solid #dee2e6;
            padding-top: 20px;
        }}
    </style>
</head>
<body>
    <div class="email-metadata">
        <h3>⚠️ Error Email Metadata</h3>
        <p><strong>Sent:</strong> {now.strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p><strong>Type:</strong> ERROR</p>
        <p><strong>Subject:</strong> ERROR: TED Scraper Failed</p>
        <p><strong>Recipients:</strong> {', '.join(recipients)}</p>
        <p><strong>Log File:</strong> {log_file}</p>
    </div>
    <div class="email-body">
        {html_body}
    </div>
    
    <details style="margin-top: 30px; padding: 15px; background: #f8f9fa; border-radius: 8px;">
        <summary style="cursor: pointer; font-weight: bold; color: #495057;">
            📄 Plain Text Version
        </summary>
        <pre style="white-space: pre-wrap; font-family: monospace; font-size: 12px; margin-top: 10px;">
{plain_body}
        </pre>
    </details>
    
    <script type="application/json" id="email-metadata">
{json.dumps(metadata, indent=2)}
    </script>
</body>
</html>"""
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(complete_html)
            
            print(f"✓ Error email copy saved: {filepath}")
            
        except Exception as save_error:
            print(f"Warning: Failed to save error email copy: {save_error}")
        
    except Exception as e:
        print(f"ERROR: Failed to send error notification email: {e}")


def main() -> int:
    """Main execution function for weekly scraper.
    
    Returns:
        0 on success, 1 on error.
    """
    logger = None
    config = None
    env_vars = None
    
    try:
        # Load configuration
        config_file = project_root / "config.yml"
        config = load_config(str(config_file))
        
        env_file = project_root / ".env"
        env_vars = load_env_file(str(env_file))
        
        # Create required directories if they don't exist
        required_dirs = [
            project_root / "logs",
            project_root / "cache",
            project_root / "output",
            project_root / "sent_emails"
        ]
        for directory in required_dirs:
            directory.mkdir(parents=True, exist_ok=True)
        
        # Setup logging
        logger = setup_logging(config=config)
        
        logger.info("=" * 80)
        logger.info(f"Weekly TED Scraper Run Started: {datetime.now()}")
        logger.info("=" * 80)
        
        # Initialize components
        logger.info("Initializing components...")
        
        cache = CacheManager(
            nuts_cache_file=config['cache']['nuts_file'],
            cpv_cache_file=config['cache']['cpv_file'],
            logger=logger
        )
        
        api_client = TEDApiClient(
            api_url=config['api']['url'],
            timeout=config['api']['timeout'],
            max_pages=config['api']['max_pages'],
            max_results_per_page=config['api']['max_ergebnisse'],
            retry_attempts=config['api']['retry_attempts'],
            retry_delay=config['api']['retry_delay'],
            rate_limit_delay=config['api']['rate_limit_delay']
        )
        
        history_manager = HistoryManager(
            history_datei=config['history']['file'],
            retention_days=config['history']['retention_days']
        )
        
        # Load reference data
        logger.info("Loading reference data...")
        nuts_data = cache.load_nuts_data()
        cpv_lookup = cache.load_cpv_codes()
        
        # Create NUTS lookup dictionary
        nuts_lookup = {
            f['properties']['id']: f['properties']['na']
            for f in nuts_data.get('features', [])
            if 'properties' in f and 'id' in f['properties']
        }
        
        processor = DataProcessor(
            cpv_beschreibungen=cpv_lookup,
            nuts_lookup=nuts_lookup
        )
        
        # Calculate search regions
        logger.info("Calculating search regions...")
        zentrum = config['suche']['zentrum_nuts']
        radius_km = config['suche']['radius_km']
        regionen = cache.get_nuts_within_radius(zentrum, radius_km)
        
        if not regionen:
            logger.warning("No regions found within radius, using fallback regions")
            regionen = config['suche'].get('fallback_regionen', [])
        
        logger.info(f"Searching in {len(regionen)} regions around {zentrum} ({radius_km}km)")
        
        # Query TED API
        logger.info("Querying TED API...")
        notices = api_client.suche_ted_notices(
            cpv_codes=config['suche']['cpv_codes'],
            regionen=regionen,
            tage_zurueck=config['suche']['tage_zurueck']
        )
        
        logger.info(f"Retrieved {len(notices)} tenders from TED API")
        
        # Process data
        logger.info(f"Processing {len(notices)} tenders...")
        processed = [processor.verarbeite_ausschreibung(n) for n in notices]
        
        # Track history and identify new tenders
        bekannte = history_manager.lade_history()
        processed, neue_nummern = history_manager.markiere_als_neu(processed, bekannte)
        
        logger.info(f"Identified {len(neue_nummern)} new tenders, {len(processed) - len(neue_nummern)} known")
        
        # Export to Excel
        excel_path = None
        if processed:
            logger.info("Exporting to Excel...")
            
            # Get calendar week for filename
            iso_cal = datetime.now().isocalendar()
            kw_nummer = iso_cal[1]  # Week number
            jahr = iso_cal[0]  # Year
            
            filename = f"{config['ausgabe']['dateiname_praefix']}_KW{kw_nummer:02d}_{jahr}.xlsx"
            
            exporter = ExcelExporter(
                ausgabe_verzeichnis=config['ausgabe']['verzeichnis']
            )
            
            # Create query for Excel footer
            query_dict = api_client.erstelle_suchanfrage(
                cpv_codes=config['suche']['cpv_codes'],
                regionen=regionen,
                tage_zurueck=config['suche']['tage_zurueck']
            )
            
            excel_path = exporter.erstelle_excel_export(
                processed,
                filename,
                expert_query=query_dict.get('query')
            )
            
            # Update history
            history_manager.speichere_history(bekannte, neue_nummern)
            
            logger.info(f"✓ Excel exported: {excel_path}")
        else:
            logger.warning("No tenders found to export")
        
        # Send email notification
        if config['email']['enabled']:
            logger.info("Sending email notification...")
            
            email_notifier = EmailNotifier(
                config=config,
                smtp_user=env_vars.get('SMTP_USER'),
                smtp_password=env_vars.get('SMTP_PASSWORD'),
                recipients=[r.strip() for r in env_vars.get('EMAIL_RECIPIENTS', '').split(',') if r.strip()],
                sender_name=env_vars.get('EMAIL_SENDER_NAME', 'TED Scraper'),
                logger=logger
            )
            
            success = email_notifier.sende_email(excel_path or "", processed)
            if success:
                logger.info("✓ Email sent successfully")
            else:
                logger.error("✗ Email sending failed")
        else:
            logger.info("Email notifications disabled")
        
        logger.info("=" * 80)
        logger.info("Weekly scraper completed successfully")
        logger.info("=" * 80)
        return 0
        
    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}"
        
        if logger:
            logger.exception(f"FATAL ERROR during scraper run: {error_msg}")
        else:
            print(f"FATAL ERROR during scraper run: {error_msg}")
            traceback.print_exc()
        
        # Try to send error notification email
        if config and env_vars:
            log_file = config.get('logging', {}).get('file', 'ted_scraper.log')
            send_error_email(config, env_vars, error_msg, log_file)
        
        return 1


if __name__ == "__main__":
    sys.exit(main())
