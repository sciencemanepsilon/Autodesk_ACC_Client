"""Django views for OAuth flow and report generation."""
from django.http import HttpResponse, FileResponse
from django.views.decorators.http import require_http_methods
from django.shortcuts import redirect
from acc_issues.web.view_classes import OAuthCallbackView, CsvReportView, OAuthLoginView


@require_http_methods(["GET"])
def auth_callback(request):
    error, acc_auth_code = OAuthCallbackView.ValidateRequest(request)
    if error: return HttpResponse(error, status=400)

    error, token_data = OAuthCallbackView.GetAndStoreAccessToken(acc_auth_code)
    if error: return HttpResponse(error, status=500)

    error, CsvContent, NumIssues = CsvReportView.GenerateCSV(
        token_data.get("access_token"),
        "DEV TASK 1 Project"
    )
    if error: return HttpResponse(error, status=400)
    return CsvReportView.CreateFileResponse(CsvContent, NumIssues)



@require_http_methods(["GET"])
def generate_report(request):
    """Generate and download CSV report."""
    token = CsvReportView.ObtainAccessTokenOrNone()
    if not token:
        AutoDeskAuthURL = OAuthLoginView.GetAutodeskAuthURL(request)
        return redirect(AutoDeskAuthURL)
    try:
        error, CsvContent, NumIssues = CsvReportView.GenerateCSV(token, "DEV TASK 1 Project")
        if error: return HttpResponse(error, status=400)
        return CsvReportView.CreateFileResponse(CsvContent, NumIssues)
    except Exception as e:
        print(f"Report generation failed: {e}")
        return HttpResponse(f"Report generation failed: {str(e)}", status=500)