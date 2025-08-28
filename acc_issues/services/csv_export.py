"""CSV export service for ACC issues."""
import csv, io, logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from ..core.dto import Project
logger = logging.getLogger(__name__)


class CSVExportService:
    """Service for exporting issues data to CSV format."""

    CSV_COLUMNS = [
        "project id",
        "project name",
        "document id",
        "document name",
        "document path",
        "link to the document page the issue located in",
        "issue id",
        "issue type",
        "issue sub type",
        "issue status",
        "issue due date",
        "issue start date",
        "issue title",
        "issue description",
        "issue comments"
    ]
    
    def generate_csv(self, project:Project, issues_data):
        """Generate CSV content from issues data.
        Returns: CSV content as string
        """
        logger.info(f"Generating CSV for project: {project.name} with {len(issues_data)} issues")
        
        # Create CSV in memory
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=self.CSV_COLUMNS)
        writer.writeheader()
        
        # Write rows
        for issue_data in issues_data:
            row = self._create_csv_row(issue_data)
            writer.writerow(row)
        
        csv_content = output.getvalue()
        output.close()
        logger.info(f"CSV generated successfully with {len(issues_data)} rows")
        return csv_content
    

    def _create_csv_row(self, issue_data):
        """issue_data: Issue data dictionary
        Returns: Dictionary with CSV column names as keys
        """
        due_date = self._format_date(issue_data.get("issue_due_date"))
        start_date = self._format_date(issue_data.get("issue_start_date"))
        return {
            "project id": str(issue_data.get("project_id", "")),
            "project name": str(issue_data.get("project_name", "")),
            "document id": str(issue_data.get("document_id", "")),
            "document name": str(issue_data.get("document_name", "")),
            "document path": str(issue_data.get("document_path", "")),
            "link to the document page the issue located in": str(issue_data.get("document_link", "")),
            "issue id": str(issue_data.get("issue_id", "")),
            "issue type": str(issue_data.get("issue_type", "")),
            "issue sub type": str(issue_data.get("issue_sub_type", "")),
            "issue status": str(issue_data.get("issue_status", "")),
            "issue due date": due_date,
            "issue start date": start_date,
            "issue title": str(issue_data.get("issue_title", "")),
            "issue description": str(issue_data.get("issue_description", "")),
            "issue comments": str(issue_data.get("issue_comments", ""))
        }
    
    def _format_date(self, date_value) -> str:
        """Format date value to yyyy-mm-dd format.
        date_value: Date value (string, datetime, or None)    
        Returns: Formatted date string or empty string
        """
        if not date_value: return ""
        try:
            if isinstance(date_value, datetime): return date_value.strftime("%Y-%m-%d")
            if isinstance(date_value, str):
                if "T" in date_value:  # ISO format
                    dt = datetime.fromisoformat(date_value.replace("Z", "+00:00"))
                    return dt.strftime("%Y-%m-%d")
                return date_value  # Already formatted
        except Exception as e:
            logger.warning(f"Failed to format date {date_value}: {e}")
        return str(date_value)
    

    def save_to_file(self, csv_content, filepath):
        try:
            with open(filepath, 'w', newline='', encoding='utf-8') as f:
                f.write(csv_content)
            
            logger.info(f"CSV saved to: {filepath}")
        except Exception as e:
            logger.error(f"Failed to save CSV to {filepath}: {e}")
            raise