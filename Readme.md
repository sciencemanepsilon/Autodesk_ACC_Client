# AutoDesk ACC Client

A Django application that integrates with Autodesk Construction Cloud (ACC) to generate CSV reports of issues attached to PDF documents.

## Installation

1. Clone the repository:

2. Create and activate virtual environment:
```bash
python3.12 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Copy environment variables:
```bash
cp .env.example .env
```

5. Configure `.env` file with your credentials:
```
FORGE_CLIENT_ID=your_client_id
FORGE_CLIENT_SECRET=your_client_secret
FORGE_CALLBACK_URL=http://localhost:8000/auth/callback
ACC_ACCOUNT_ID=your_account_id
ACC_TARGET_PROJECT_NAME=your_autodesk_project_name
```

6. Run migrations:
```bash
python manage.py migrate
```

## Getting Access

1. Login in Autodesk Construction Cloud
2. Enable 3-step Authentication


### Start the Development Server

```bash
python manage.py runserver
```

Visit http://localhost:8000/report/generate to download a csv report


### Generate Report via Command Line

```bash
python manage.py report_issues
```

The report will be saved to `REPORT_OUTPUT_DIR` (default: `/tmp/acc_reports/`).
The management command includes a file-based lock to prevent concurrent executions:

```python
# Lock file location: /tmp/acc_report.lock
# Timeout: 3600 seconds (1 hour)
```

### Command Line Options

```bash
# Generate report with custom output path
python manage.py report_issues --output /path/to/report.csv

# Force token refresh
python manage.py report_issues --force-refresh

# Specify different project name
python manage.py report_issues --project-name "Your Project Name"

# Combine options
python manage.py report_issues --output ./reports/report.csv --force-refresh
```

## Scheduled Execution

To run the report every 4 hours, add this crontab entry:

```bash
# Open crontab
crontab -e

# Add this line (adjust paths as needed)
0 */4 * * * cd /home/your_user/Autodesk_ACC_Client && /venv/bin/python manage.py report_issues
```

## Error Handling

The application handles:

- **Rate Limiting (429)**: Automatic retry with exponential backoff
- **Token Expiration**: Automatic refresh using refresh token
- **Network Errors**: Retry with exponential backoff
- **Missing Project**: Clear error messages
- **Invalid Credentials**: Prompts for re-authentication


## Future Improvements

- Redis caching for production
- Celery for async report generation
- Multiple user/project support
- WebSocket notifications for long-running reports
- Report history and storage
- Advanced filtering options