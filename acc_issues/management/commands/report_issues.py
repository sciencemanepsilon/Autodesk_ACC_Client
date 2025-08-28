"""Django management command to generate ACC issues report."""
import os, logging, fcntl
from datetime import datetime
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from acc_issues.services.oauth_service import OAuthService
from acc_issues.services.acc_api_client import ACCClient
from acc_issues.services.issue_aggregation import IssueAggregationService
from acc_issues.services.csv_export import CSVExportService
from acc_issues.core.exceptions import ProjectNotFoundError, TokenExpiredError

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    
    def __init__(self):
        super().__init__()
        self.lock_file = None
        self.lock_file_path = '/tmp/acc_report.lock'
    
    def add_arguments(self, parser):
        """Add command line arguments."""
        parser.add_argument(
            '--output',
            type=str,
            help='Output file path for CSV report',
            default=None
        )
        parser.add_argument(
            '--force-refresh',
            action='store_true',
            help='Force token refresh even if current token is valid'
        )
        parser.add_argument(
            '--project-name',
            type=str,
            default='DEV TASK 1 Project',
            help='Name of the project to search for'
        )
    
    def handle(self, *args, **options):
        """Execute the management command."""
        # Acquire lock to prevent concurrent runs
        if not self._acquire_lock():
            self.stdout.write(self.style.WARNING('Another instance is already running. Exiting.'))
            return
        try:
            self.stdout.write('Starting ACC Issues Report generation...')
            output_path = options['output']
            force_refresh = options['force_refresh']
            project_name = options['project_name']
            
            # Set default output path if not provided
            if not output_path:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                output_dir = settings.REPORT_OUTPUT_DIR
                os.makedirs(output_dir, exist_ok=True)
                output_path = os.path.join(output_dir, f'acc_issues_{timestamp}.csv')
            
            # Get access token
            self.stdout.write('Checking authentication...')
            token_manager = OAuthService()
            access_token = token_manager.get_valid_token()

            if force_refresh:
                self.stdout.write('Forcing token refresh...')
                access_token = token_manager.refresh_token(access_token)['access_token']
                if not access_token:
                    raise CommandError('No refresh token available. Please authenticate via ACC web interface first.')
            if not access_token:
                raise CommandError(
                    'Not authenticated. Please authenticate via web interface first:\n'
                    '1. Run: python manage.py runserver\n'
                    '2. Visit: http://localhost:8000/report/generate\n'
                )
            self.stdout.write('Initializing services...')
            acc_client = ACCClient(access_token)
            issue_service = IssueAggregationService(acc_client)
            csv_service = CSVExportService()
            
            # Find project
            self.stdout.write(f'Searching for project: {project_name}')
            try:
                project = issue_service.find_project_by_name(project_name)
                self.stdout.write(self.style.SUCCESS(f'✓ Found project: {project.name} (ID: {project.id})'))
            except ProjectNotFoundError as e:
                raise CommandError(str(e))
            
            # Get PDF documents
            self.stdout.write('Fetching PDF documents...')
            pdf_documents = issue_service.get_pdf_documents(project)
            self.stdout.write(f'Found {len(pdf_documents)} PDF documents')
            
            if not pdf_documents:
                self.stdout.write(self.style.WARNING('No PDF documents found in project'))
                # Still create empty CSV with headers
                csv_content = csv_service.generate_csv(project, [])
                csv_service.save_to_file(csv_content, output_path)
                self.stdout.write(self.style.SUCCESS(f'✓ Empty report saved to: {output_path}'))
                return
            
            # Get issues for PDFs
            self.stdout.write('Fetching issues for PDF documents...')
            issues_data = issue_service.get_pdf_issues(project)
            self.stdout.write(f'Found {len(issues_data)} total issues')
            
            # Generate CSV
            self.stdout.write('Generating CSV report...')
            csv_content = csv_service.generate_csv(project, issues_data)
            
            # Save to file
            csv_service.save_to_file(csv_content, output_path)
            
            # Print summary
            self.stdout.write(self.style.SUCCESS('=' * 60))
            self.stdout.write(self.style.SUCCESS('Report Generation Complete!'))
            self.stdout.write(self.style.SUCCESS(f'✓ Project: {project.name}'))
            self.stdout.write(self.style.SUCCESS(f'✓ PDF Documents: {len(pdf_documents)}'))
            self.stdout.write(self.style.SUCCESS(f'✓ Issues Found: {len(issues_data)}'))
            self.stdout.write(self.style.SUCCESS(f'✓ Report saved to: {output_path}'))
            self.stdout.write(self.style.SUCCESS('=' * 60))
            
        except TokenExpiredError as e:
            raise CommandError(
                f'Token expired: {e}\n'
                'Please re-authenticate via web interface or use --force-refresh flag'
            )
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('\nOperation cancelled by user'))
            raise CommandError('Operation cancelled')
        except Exception as e:
            logger.exception('Unexpected error in report generation')
            raise CommandError(f'Report generation failed: {e}')
        finally: self._release_lock()
    
    def _acquire_lock(self, timeout=3600):
        """Acquire file lock to prevent concurrent runs."""
        try:
            # Create lock file if it doesn't exist
            Path(self.lock_file_path).touch()
            
            self.lock_file = open(self.lock_file_path, 'w')
            fcntl.lockf(self.lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            
            # Write PID and timestamp
            self.lock_file.write(f'{os.getpid()}\n{datetime.now().isoformat()}')
            self.lock_file.flush()
            return True
        except IOError: return False # Lock is held by another process
        except Exception as e:
            logger.error(f'Failed to acquire lock: {e}')
            return False
    

    def _release_lock(self):
        """Release the file lock."""
        if self.lock_file:
            try:
                fcntl.lockf(self.lock_file, fcntl.LOCK_UN)
                self.lock_file.close()
                os.remove(self.lock_file_path)
            except Exception as e:
                logger.error(f'Failed to release lock: {e}')