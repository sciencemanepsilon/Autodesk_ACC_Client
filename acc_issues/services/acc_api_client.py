"""Autodesk Construction Cloud API client."""

from typing import Optional, List, Dict, Any
from urllib.parse import urljoin, quote
import requests
from ..core.dto import Project, Document, Issue, Comment
from ..core.exceptions import APIError, RateLimitError, TokenExpiredError
from acc_issues.services.retry_pagination import ExponentialBackoffRetry, OffsetPaginationStrategy
from forge_acc.settings import ACC_ACCOUNT_ID, FORGE_BASE_URL


class ACCClient:
    """Client for interacting with Autodesk Construction Cloud APIs."""
    base_url = FORGE_BASE_URL
    session = requests.Session()
    pagination_strategy = OffsetPaginationStrategy(page_size=100)
    retry_strategy = ExponentialBackoffRetry(max_retries=3, base_delay=2.0, max_delay=20)
    
    def __init__(self, access_token):
        self.access_token = access_token
        self.session.headers.update({
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        })
    
    def _make_request(self, method, endpoint, **kwargs):
        """endpoint: API endpoint path
        **kwargs: Additional request parameters like headers or data, timeout
        Returns: JSON response data
        APIError:If request fails; RateLimitError:If rate limited; TokenExpiredError:If token expired
        """
        url = urljoin(self.base_url, endpoint)
        def _execute_request():
            try:
                response = self.session.request(method, url, **kwargs)
                if response.status_code == 401: raise TokenExpiredError("Access token expired")
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After", 60)
                    raise RateLimitError(f"Rate limit exceeded",status_code=429,retry_after=int(retry_after))
                if response.status_code >= 400:
                    error_msg = f"API error {response.status_code}: {response.text}"
                    raise APIError(error_msg, status_code=response.status_code, response_body=response.text)
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed: {e}")
                raise APIError(f"Request failed: {str(e)}")
            return response.json()
        return self.retry_strategy.execute(_execute_request) # Execute with retry strategy
    

    def get_user_hubs(self) -> List[Dict[str, Any]]:
        """Get user's accessible hubs/accounts.
        Returns: List of hub objects
        To convert an ACC account ID into a hub ID you need to add a 'b.' prefix
        """
        logger.info("Fetching user hubs")
        response = self._make_request("GET", "/project/v1/hubs")
        return response.get("data", [])
        # return response['data'][0]['id']
        # return 'b.'+ ACC_ACCOUNT_ID
    
    def get_projects(self, hub_id: str) -> List[Dict[str, Any]]:
        """Get projects in a hub.
        Args: hub_id
        Returns: List of project objects
        """
        logger.info(f"Fetching projects for hub: {hub_id}")
        
        def fetch_page(offset: int, limit: int) -> List[Dict[str, Any]]:
            params = {"offset": offset, "limit": limit}
            response = self._make_request(
                "GET", 
                f"/project/v1/hubs/{hub_id}/projects",
                params=params
            )
            return response.get("data", [])
            #return response['data'][0]['id'], response['data'][0]['attributes']['name']
        
        return self.pagination_strategy.paginate(fetch_page)
    

    def get_project_by_name(self, project_name: str):
        """Find a project by its exact name across all accessible hubs.
        Args: project_name: Exact project name to search for
        Returns: Project DTO if found, None otherwise
        """
        logger.info(f"Searching for project: {project_name}")
        hubs = self.get_user_hubs()
        
        if not hubs:
            logger.warning("No hubs found for user")
            return None
        
        # Search each hub for the project
        for hub in hubs:
            hub_id = hub.get("id")
            hub_name = hub.get("attributes", {}).get("name", "Unknown")
            logger.debug(f"Searching hub: {hub_name} ({hub_id})")
            
            try:
                projects = self.get_projects(hub_id)
                #/construction/issues/v1/projects/project-id/issues
                
                for project in projects:
                    proj_name = project.get("attributes", {}).get("name")
                    if proj_name == project_name:
                        logger.info(f"Found project '{project_name}' in hub '{hub_name}'")
                        
                        # Convert to DTO
                        return Project(
                            id=project.get("id"),
                            name=proj_name,
                            hub_id=hub_id,
                            created_at=project.get("attributes", {}).get("created_at"),
                            updated_at=project.get("attributes", {}).get("updated_at")
                        )
                        
            except APIError as e:
                logger.error(f"Error searching hub {hub_id}: {e}")
                continue
        
        logger.warning(f"Project '{project_name}' not found in any accessible hub")
        return None
    

    def get_project_documents(self, project_id: str, folder_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get documents in a project or folder.
        Args: project_id: Project ID
        folder_id: Optional folder ID (None for root)
        Returns: List of document objects
        """
        if not folder_id:
            # Get root folder first
            folder_id = self._get_root_folder_id(project_id)
        
        logger.info(f"Fetching documents for project: {project_id}, folder: {folder_id}")
        
        def fetch_page(offset: int, limit: int) -> List[Dict[str, Any]]:
            params = {"offset": offset, "limit": limit}
            response = self._make_request(
                "GET",
                f"/data/v1/projects/{project_id}/folders/{folder_id}/contents",
                params=params
            )
            return response.get("data", [])
        
        return self.pagination_strategy.paginate(fetch_page)
    

    def _get_root_folder_id(self, project_id: str) -> str:
        """Get the root folder ID for a project.
        Args: project_id: Project ID
        Returns: Root folder ID
        """
        response = self._make_request(
            "GET",
            f"/project/v1/hubs/{project_id[:2]}/projects/{project_id}/topFolders"
        )
        folders = response.get("data", [])
        for folder in folders:
            # Look for project files folder
            if folder.get("attributes", {}).get("name") == "Project Files":
                return folder.get("id")
        
        # Return first folder if Project Files not found
        if folders:
            return folders[0].get("id")
        
        raise APIError(f"No root folder found for project {project_id}")
    

    def get_document_issues(self, project_id, document_urn) -> List[Dict[str, Any]]:
        """Get issues associated with a document.
        Args:project_id: Project ID
        document_urn: Document URN    
        Returns: List of issue objects
        """
        logger.info(f"Fetching issues for document: {document_urn}")
        
        def fetch_page(offset, limit):
            response = self._make_request(
                "GET",
                f"/issues/v2/containers/{project_id}/issues",
                #/construction/issues/v1/projects/project_id/issues
                params={"offset":offset,"limit":limit,"filter[target_urn]":document_urn}
            )
            return response.get("data", [])
        return self.pagination_strategy.paginate(fetch_page)