# Weekly TED Scraper - Automation Guide

This guide explains how to set up and run the automated weekly TED scraper.

## Overview

The `weekly_scraper.py` script orchestrates the complete workflow:
1. Queries TED API for EU public procurement tenders
2. Processes and enriches the data
3. Exports to Excel with ISO week naming (e.g., `EU_Ausschreibungen_KW52_2025.xlsx`)
4. Sends email notifications with statistics and Excel attachment
5. Sends error notification emails if the script fails

## Configuration

### 1. Config File (`config.yml`)

The script is configured for weekly runs:
- `suche.tage_zurueck: 7` - Search last 7 days (weekly)
- `history.retention_days: 90` - Keep 3 months of history
- `email.enabled: true` - Email notifications enabled
- `email.send_on_no_results: true` - Send email even if no new tenders

### 2. Environment Variables (`.env`)

Required credentials:
```env
SMTP_USER=your-email@ionos.de
SMTP_PASSWORD=your-app-password
EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com
EMAIL_SENDER_NAME=TED Scraper
```

## Proxmox LXC Container Installation & Setup

### 1. Create LXC Container

In Proxmox web interface:

1. **Create CT** → Select Debian 12 template
2. **Resource Configuration**:
   - **CPU**: 1 core (sufficient for weekly scraping)
   - **Memory**: 512 MB RAM minimum (1 GB recommended)
   - **Disk**: 8 GB (4 GB base + 4 GB for data)
   - **Network**: Bridge (vmbr0) with DHCP or static IP

3. **Start container** and access via console or SSH

### 2. Install Dependencies

#### Option A: Micromamba Installation (Matches Development Environment)

```bash
# Update system
apt update && apt upgrade -y
apt install -y wget git bzip2

# Install Micromamba
wget -qO- https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xvj bin/micromamba
mv bin/micromamba /usr/local/bin/
rmdir bin

# Initialize micromamba
micromamba shell init -s bash -p /opt/micromamba
source ~/.bashrc

# Clone repository
cd /opt
git clone https://github.com/yourusername/EU-Vergabe-Scraper.git
cd EU-Vergabe-Scraper

# Create environment from environment.yml
micromamba create -f environment.yml
micromamba activate EU-Vergabe-Scraper

# Install package
pip install -e .
```

#### Option B: Python venv Installation (Lighter, Container-Native)

```bash
# Update system and install Python
apt update && apt upgrade -y
apt install -y python3 python3-pip python3-venv git

# Clone repository
cd /opt
git clone https://github.com/yourusername/EU-Vergabe-Scraper.git
cd EU-Vergabe-Scraper

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -e .
```

### 3. Configure Secrets

#### Recommended: Environment Variables (Best Practice)

For systemd service (see scheduling section):

```ini
# In /etc/systemd/system/ted-scraper.service
[Service]
Environment="SMTP_USERNAME=your-email@ionos.de"
Environment="SMTP_PASSWORD=your-app-password"
Environment="EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com"
Environment="EMAIL_SENDER_NAME=TED Scraper"
```

Or use systemd environment file:

```bash
# Create /etc/ted-scraper.env
cat > /etc/ted-scraper.env << 'EOF'
SMTP_USERNAME=your-email@ionos.de
SMTP_PASSWORD=your-app-password
EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com
EMAIL_SENDER_NAME=TED Scraper
EOF

# Secure the file
chmod 600 /etc/ted-scraper.env
```

#### Alternative: .env File (Simpler Setup)

**⚠️ Security Warning**: Store `.env` file outside web-accessible directories with restricted permissions.

```bash
# Create .env in project root
cd /opt/EU-Vergabe-Scraper
cat > .env << 'EOF'
SMTP_USERNAME=your-email@ionos.de
SMTP_PASSWORD=your-app-password
EMAIL_RECIPIENTS=recipient1@example.com,recipient2@example.com
EMAIL_SENDER_NAME=TED Scraper
EOF

# Restrict permissions
chmod 600 .env
```

### 4. Configure Persistent Directories

```bash
# Create persistent data directories
cd /opt/EU-Vergabe-Scraper
mkdir -p cache output logs sent_emails

# Set ownership (if running as non-root user)
chown -R scraper:scraper /opt/EU-Vergabe-Scraper
```

### 5. Configure SMTP Network Access

Verify container can reach SMTP server:

```bash
# Test DNS resolution
nslookup smtp.ionos.de

# Test SMTP connectivity
telnet smtp.ionos.de 587
# Press Ctrl+] then 'quit' to exit

# If telnet not available
apt install -y telnet
```

If using Proxmox firewall, ensure outbound port 587 (SMTP) is allowed.

### 6. Manual Test Run

```bash
cd /opt/EU-Vergabe-Scraper

# Activate environment
## For micromamba:
micromamba activate EU-Vergabe-Scraper
## For venv:
source .venv/bin/activate

# Run scraper
python scripts/weekly_scraper.py
```

The script returns:
- Exit code `0` on success
- Exit code `1` on error

### 7. Automated Scheduling

#### Option A: Cron (Simple, Traditional)

```bash
# Edit crontab
crontab -e

# Add weekly run (Monday 8:00 AM)
## For micromamba installation:
0 8 * * 1 cd /opt/EU-Vergabe-Scraper && /opt/micromamba/envs/EU-Vergabe-Scraper/bin/python scripts/weekly_scraper.py >> /opt/EU-Vergabe-Scraper/logs/cron.log 2>&1

## For venv installation:
0 8 * * 1 cd /opt/EU-Vergabe-Scraper && /opt/EU-Vergabe-Scraper/.venv/bin/python scripts/weekly_scraper.py >> /opt/EU-Vergabe-Scraper/logs/cron.log 2>&1
```

**Cron schedule examples:**
- Weekly (Monday 8 AM): `0 8 * * 1`
- Bi-weekly (every 2nd Monday 8 AM): `0 8 * * 1 [ $(($(date +\%W) \% 2)) -eq 0 ]`
- Monthly (1st of month 8 AM): `0 8 1 * *`

#### Option B: Systemd Timer (Advanced, Better Logging & Control)

Create systemd service file:

```bash
# Create service file
cat > /etc/systemd/system/ted-scraper.service << 'EOF'
[Unit]
Description=EU Tender Scraper
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=root
WorkingDirectory=/opt/EU-Vergabe-Scraper
EnvironmentFile=/etc/ted-scraper.env
ExecStart=/opt/micromamba/envs/EU-Vergabe-Scraper/bin/python scripts/weekly_scraper.py
StandardOutput=journal
StandardError=journal
Restart=on-failure
RestartSec=600

[Install]
WantedBy=multi-user.target
EOF

# For venv installation, change ExecStart to:
# ExecStart=/opt/EU-Vergabe-Scraper/.venv/bin/python scripts/weekly_scraper.py
```

Create systemd timer file:

```bash
# Create timer file
cat > /etc/systemd/system/ted-scraper.timer << 'EOF'
[Unit]
Description=EU Tender Scraper Weekly Timer
Requires=ted-scraper.service

[Timer]
OnCalendar=Mon *-*-* 08:00:00
Persistent=true
RandomizedDelaySec=300

[Install]
WantedBy=timers.target
EOF
```

Enable and start timer:

```bash
# Reload systemd
systemctl daemon-reload

# Enable timer to start on boot
systemctl enable ted-scraper.timer

# Start timer
systemctl start ted-scraper.timer

# Check timer status
systemctl status ted-scraper.timer
systemctl list-timers ted-scraper.timer

# Test service manually
systemctl start ted-scraper.service
systemctl status ted-scraper.service

# View logs
journalctl -u ted-scraper.service -f
```

**Systemd timer schedules:**
- Weekly: `OnCalendar=Mon *-*-* 08:00:00`
- Bi-weekly: `OnCalendar=Mon *-*~2/2 08:00:00` (every 2nd Monday)
- Monthly: `OnCalendar=*-*-01 08:00:00`

### 8. Monitor Execution

**For cron:**
```bash
# View cron log
tail -f /opt/EU-Vergabe-Scraper/logs/cron.log

# View application log
tail -f /opt/EU-Vergabe-Scraper/logs/ted_scraper.log
```

**For systemd:**
```bash
# View service logs
journalctl -u ted-scraper.service -n 100 --no-pager

# Follow logs in real-time
journalctl -u ted-scraper.service -f

# Check last run time
systemctl status ted-scraper.timer
```

**Check outputs:**
- Application log: `/opt/EU-Vergabe-Scraper/logs/ted_scraper.log`
- Excel files: `/opt/EU-Vergabe-Scraper/output/EU_Ausschreibungen_KW*.xlsx`
- Email archive: `/opt/EU-Vergabe-Scraper/sent_emails/YYYY/MM/`
- Email inbox: Should receive success or error notification

### 9. Backup Strategy

#### Container Snapshots

In Proxmox web interface:
1. Select container → **Snapshots** tab
2. **Take Snapshot** before major updates
3. Set retention: Keep 3-4 weekly snapshots
4. Schedule: Take snapshot before each system update

#### Data Backups

**Option A: Proxmox Backup Server**
```bash
# In Proxmox: Datacenter → Backup → Add
# Schedule: Weekly, after scraper runs (e.g., Monday 10 PM)
# Include: Container (includes all data)
# Retention: 4 weeks
```

**Option B: Manual Data Backup**
```bash
# Backup important data directories
tar -czf ted-scraper-backup-$(date +%Y%m%d).tar.gz \
  -C /opt/EU-Vergabe-Scraper \
  cache/ output/ logs/ sent_emails/ config.yml .env

# Copy to NAS or backup location
scp ted-scraper-backup-*.tar.gz user@nas:/backups/
```

**Recommended backup schedule:**
- **Container snapshot**: Before system updates
- **Full backup**: Weekly (after scraper runs)
- **Data backup**: Monthly (for long-term retention)
- **Retention**: 4 weekly + 3 monthly backups

**Critical files to backup:**
- `cache/history.json` (deduplication database)
- `config.yml` (configuration)
- `.env` or `/etc/ted-scraper.env` (credentials)
- `output/` (generated Excel files)
- `sent_emails/` (email archive)

## Email Notifications

### Success Email
- **Subject**: "Neue EU-Ausschreibungen gefunden"
- **Content**: 
  - Statistics (new vs. known tenders)
  - Date range searched
  - TED Expert Search query
  - Excel attachment (if enabled)
- **Format**: HTML with plaintext fallback

### Error Email
- **Subject**: "ERROR: TED Scraper Failed"
- **Content**:
  - Error description
  - Log file path reference
  - Timestamp
- **Format**: HTML with plaintext fallback

## File Outputs

### Excel Files
- **Location**: `output/` directory
- **Naming**: `EU_Ausschreibungen_KW{week}_{year}.xlsx`
  - Example: `EU_Ausschreibungen_KW52_2025.xlsx`
  - Uses ISO 8601 week numbering (Monday = week start)
- **Color coding**:
  - 🟢 Green rows: New tenders (added today)
  - ⚪ Gray rows: Known tenders (seen before)

### Log Files
- **Location**: `logs/ted_scraper.log`
- **Rotation**: 5MB max size, 3 backup files
- **Levels**: 
  - Console: INFO
  - File: DEBUG (more detailed)

### Cache Files
All cache files are stored in the `cache/` directory:
- `nuts_cache.json`: NUTS region data (auto-downloaded)
- `cpv_cache.json`: CPV code descriptions (auto-downloaded)
- `history.json`: Tender deduplication database
- `last_query.json`: Last TED API query (for email reference)

## Troubleshooting

### Script fails to run
1. **Check Python path**: Verify Python executable exists (micromamba: `/opt/micromamba/envs/EU-Vergabe-Scraper/bin/python`, venv: `/opt/EU-Vergabe-Scraper/.venv/bin/python`)
2. **Check working directory**: Ensure script runs from `/opt/EU-Vergabe-Scraper`
3. **Check credentials**: Verify `.env` file or environment variables are set correctly
4. **Check log file**: Review `/opt/EU-Vergabe-Scraper/logs/ted_scraper.log` for detailed error messages

### No email received
1. **Check email enabled**: Verify `email.enabled: true` in `config.yml`
2. **Check SMTP credentials**: Verify `SMTP_USER` and `SMTP_PASSWORD` in `.env`
3. **Check recipients**: Verify `EMAIL_RECIPIENTS` is set correctly
4. **Check spam folder**: Error emails might be filtered
5. **Check log file**: Look for "✓ Email sent successfully" message

### Wrong week number in filename
- The script uses ISO 8601 week numbering (Monday as week start)
- Week 1 is the first week with a Thursday in the new year
- This is the European standard for calendar weeks

### Old tenders not cleaned up
- Check `history.retention_days` in `config.yml`
- Default is 90 days (configurable)
- History is cleaned automatically on each run

## Advanced Configuration

### Change Schedule
Modify cron or systemd timer to run daily, bi-weekly, or monthly as needed.

When changing the schedule, also update `suche.tage_zurueck` in `config.yml`:
- Daily: `tage_zurueck: 1`
- Weekly: `tage_zurueck: 7`
- Bi-weekly: `tage_zurueck: 14`
- Monthly: `tage_zurueck: 30`

### Disable Email Attachments
In `config.yml`:
```yaml
email:
  attach_excel: false
```

### Change Output Directory
The output directory is now organized in the `output/` folder by default.
To change it, update `config.yml`:
```yaml
ausgabe:
  verzeichnis: "path/to/custom/folder"
```

### Separate Error Email Recipients
Currently, error emails use the same recipients as success emails. To customize, modify the `send_error_email()` function in `scripts/weekly_scraper.py`.

## Maintenance

### Regular Checks
- **Weekly**: Verify email notifications arrive and review `/opt/EU-Vergabe-Scraper/logs/ted_scraper.log` for errors or warnings
- **Quarterly**: Check disk space for Excel files in `output/` and logs in `logs/`

### Updates
When updating the script or configuration:
1. Test manually first: `python scripts/weekly_scraper.py`
2. For cron: Check logs in `/opt/EU-Vergabe-Scraper/logs/`
3. For systemd: `systemctl start ted-scraper.service && systemctl status ted-scraper.service`
4. Verify email notifications were sent correctly

## Repository Structure

The repository is organized as follows:

```
EU-Vergabe-Scraper/
├── cache/                          # Cache and state files
│   ├── cpv_cache.json             # CPV code descriptions
│   ├── nuts_cache.json            # NUTS region data
│   ├── history.json               # Tender deduplication database
│   └── last_query.json            # Last TED API query
├── docs/                           # Documentation
│   ├── WEEKLY_SCRAPER_GUIDE.md    # This guide
│   └── ...
├── eu_vergabe_scraper/            # Main Python package
│   ├── common/                    # Shared utilities
│   ├── notifications/             # Email notifications
│   └── scraper/                   # Scraping logic
├── logs/                           # Log files
│   └── ted_scraper.log           # Main log file (rotating)
├── notebooks/                      # Jupyter notebooks
│   └── ...
├── output/                         # Excel output files
│   └── EU_Ausschreibungen_KW*.xlsx
├── scripts/                        # Automation scripts
│   ├── weekly_scraper.py          # Main weekly automation script
│   └── test_error_email.py        # Error email testing script
├── tests/                          # Unit tests
│   └── ...
├── .env                           # Environment variables (credentials)
├── config.yml                     # Main configuration file
├── environment.yml                # Conda environment specification
├── pytest.ini                     # Pytest configuration
├── README.md                      # Project README
└── setup.py                       # Package installation script
```

## Support

For issues or questions:
1. Check `ted_scraper.log` for detailed error messages
2. Verify configuration in `config.yml` and `.env`
3. Test manual execution before debugging scheduled task
4. Review Task Scheduler history for execution details
/opt/EU-Vergabe-Scraper/logs/ted_scraper.log` for detailed error messages
2. Verify configuration in `config.yml` and `.env` (or environment variables)
3. Test manual execution before debugging scheduled task
4. For systemd: Review `journalctl -u ted-scraper.service`
5. For cron: Review `/opt/EU-Vergabe-Scraper/logs/cron.log`