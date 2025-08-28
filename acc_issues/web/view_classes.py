"""View Classes for OAuth flow and report generation."""

import secrets
from django.http import HttpResponse, FileResponse
from datetime import datetime
from ..services.oauth_service import OAuthService
from ..services.acc_api_client import ACCClient
from ..services.issue_aggregation import IssueAggregationService
from ..services.csv_export import CSVExportService
from ..core.exceptions import AuthenticationError, ProjectNotFoundError, TokenExpiredError
from forge_acc.settings import ACC_TARGET_PROJECT_NAME


class my_services:
    oauth_service = OAuthService()
    csv_service = CSVExportService()


class OAuthLoginView:
    """Initiate OAuth login flow."""
    oauth_service = my_services.oauth_service

    @classmethod
    def GetAutodeskAuthURL(cls, request):
        """Start OAuth flow by redirecting to Autodesk authorization."""
        state = secrets.token_urlsafe(32) #Generate state for CSRF protection
        request.session["oauth_state"] = state
        auth_url = cls.oauth_service.get_authorization_url(state)
        print("Redirecting user to Autodesk OAuth")
        return auth_url


class OAuthCallbackView:
    """Handle OAuth callback from Autodesk."""
    oauth_service = my_services.oauth_service

    @staticmethod
    def ValidateRequest(request):
        code = request.GET.get("code")
        state = request.GET.get("state")
        error = request.GET.get("error")
        if error:
            error_description = request.GET.get("error_description", "Unknown error")
            print(f"OAuth error: {error} - {error_description}")
            return error_description, None
        
        stored_state = request.session.get("oauth_state") #Verify state for CSRF protection
        if not stored_state or stored_state != state:
            print("Invalid OAuth state")
            return "Invalid OAuth state", None
        
        del request.session["oauth_state"]
        if not code:
            print("No authorization code received")
            return "No authorization code received", None
        return None, code

    @classmethod
    def GetAndStoreAccessToken(cls, code):
        try:
            token_data = cls.oauth_service.exchange_code_for_token(code)
            print("OAuth authentication successful")
            return None, token_data
        except AuthenticationError as e:
            print(f"Failed to exchange code for token: {e}")
            return "Failed to exchange code for token", None


class CsvReportView:
    """Generate CSV report on demand."""
    oauth_service = my_services.oauth_service
    csv_service = my_services.csv_service

    @classmethod
    def ObtainAccessTokenOrNone(cls):
        try: token = cls.oauth_service.get_valid_token()
        except Exception as e:
            token = None
            print(str(e))
        return token
    
    @classmethod
    def GenerateCSV(cls, access_token, project_name):
        acc_client = ACCClient(access_token)
        issue_service = IssueAggregationService(acc_client)
        try:
            project = issue_service.find_project_by_name(ACC_TARGET_PROJECT_NAME)
            if not project:
                raise ProjectNotFoundError(f"Project '{project_name}' not found")
            
            issues_data = issue_service.get_pdf_issues(project)
            return None, cls.csv_service.generate_csv(project, issues_data), len(issues_data)
        except ProjectNotFoundError as e:
            print(f"Project not found: {e}")
            return "Project not found", None, None
        except Exception as e:
            print(f"Failed to generate report: {e}")
            return "Failed to generate report", None, None
    
    @staticmethod
    def CreateFileResponse(csv_content, NumIssues):
        response = HttpResponse(csv_content, content_type="text/csv")
        filename = f"acc_issues_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        print(f"Generated CSV report with {NumIssues} issues")
        return response
