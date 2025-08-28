"""Issue aggregation service for ACC."""

import logging, json
from typing import List, Dict, Any, Optional
from datetime import datetime
from ..core.dto import Project, Document, Issue, Comment
from ..core.exceptions import ProjectNotFoundError

logger = logging.getLogger(__name__)


class IssueAggregationService:
    """Service for aggregating issues from ACC."""
    
    def __init__(self, acc_client):
        self.acc_client = acc_client
    

    def find_project_by_name(self, project_name: str) -> Project:
        """Returns: Project DTO
        Raises: ProjectNotFoundError: If project not found
        """
        logger.info(f"Finding project: {project_name}")
        
        project = self.acc_client.get_project_by_name(project_name)
        if not project:
            raise ProjectNotFoundError(f"Project '{project_name}' not found in any accessible hub")
        return project
    

    def get_pdf_documents(self, project: Project) -> List[Document]:
        """Args: project: Project DTO
        Returns: List of Document DTOs for PDFs
        """
        logger.info(f"Fetching PDF documents for project: {project.name}")
        
        all_documents = self.acc_client.get_project_documents(project.id)
        pdf_documents = []
        
        for doc in all_documents:
            # Check if document is a PDF
            attributes = doc.get("attributes", {})
            extension = attributes.get("extension", {})
            
            if extension.get("type") == "items:autodesk.bim360:File" and \
                attributes.get("displayName", "").lower().endswith(".pdf"):
                
                pdf_doc = Document(
                    id=doc.get("id"),
                    name=attributes.get("displayName"),
                    path=attributes.get("path", "/"),
                    project_id=project.id,
                    version_id=doc.get("relationships", {}).get("tip", {}).get("data", {}).get("id"),
                    urn=doc.get("relationships", {}).get("derivatives", {}).get("data", {}).get("id"),
                    file_type="PDF",
                    created_at=attributes.get("createTime"),
                    updated_at=attributes.get("lastModifiedTime")
                )
                pdf_documents.append(pdf_doc)
                logger.debug(f"Found PDF: {pdf_doc.name}")
        
        logger.info(f"Found {len(pdf_documents)} PDF documents")
        return pdf_documents
    

    def get_pdf_issues(self, project: Project) -> List[Dict[str, Any]]:
        """Get all issues attached to PDF documents in a project.
        project: Project DTO    
        Returns: List of issue data with document information
        """
        logger.info(f"Aggregating issues for PDF documents in project: {project.name}")
        
        pdf_documents = self.get_pdf_documents(project)
        if not pdf_documents:
            logger.warning("No PDF documents found in project")
            return []
        
        all_issues_data = []
        for document in pdf_documents:
            try:
                if not document.urn:
                    logger.warning(f"No URN for document: {document.name}")
                    continue
                
                issues = self.acc_client.get_document_issues(project.id, document.urn)
                for issue in issues:
                    issue_data = self._parse_issue_data(issue, document, project)
                    all_issues_data.append(issue_data)
            
                logger.info(f"Found {len(issues)} issues for document: {document.name}")    
            except Exception as e:
                logger.error(f"Failed to get issues for document {document.name}: {e}")
                continue
        
        logger.info(f"Total issues found: {len(all_issues_data)}")
        return all_issues_data
    

    def _parse_issue_data(self, issue_raw, document:Document, project:Project):
        """issue_raw: Raw issue data from API
        document: Document DTO
        project: Project DTO
        Returns: Structured issue data dictionary
        """
        attributes = issue_raw.get("attributes", {})
        doc_link = self._build_document_link(project, document, issue_raw)
        comments = self._get_issue_comments(project.id, issue_raw.get("id"))
        return {
            "project_id": project.id,
            "project_name": project.name,
            "document_id": document.id,
            "document_name": document.name,
            "document_path": document.path,
            "document_link": doc_link,
            "issue_id": issue_raw.get("id"),
            "issue_type": attributes.get("type"),
            "issue_sub_type": attributes.get("subtype"),
            "issue_status": attributes.get("status"),
            "issue_due_date": attributes.get("due_date"),
            "issue_start_date": attributes.get("start_date"),
            "issue_title": attributes.get("title"),
            "issue_description": attributes.get("description"),
            "issue_comments": comments,
            "created_at": attributes.get("created_at"),
            "updated_at": attributes.get("updated_at")
        }
    

    def _build_document_link(self, project:Project, document:Document, issue):
        """Build a web link to the document at the issue location.
        project:Project DTO; document:Document DTO; issue:Issue data
        Returns: URL to document view with issue location
        """
        doc_url = "https://acc.autodesk.com/docs/files/"
        document_urn = document.urn or ""
        issue_id = issue.get("id", "")
        
        # Build the URL (simplified - actual implementation may vary based on ACC URL structure)
        return f"{doc_url}{project.id}/viewer/{document_urn}?issueId={issue_id}"
    

    def _get_issue_comments(self, project_id, issue_id):
        try:
            json_res = self.acc_client._make_request(
                "GET", f"/issues/v2/containers/{project_id}/issues/{issue_id}/comments"
            )
            return json.dumps(json_res)
        except Exception as e:
            logger.error(f"Failed to get comments for issue {issue_id}: {e}")
            return ""