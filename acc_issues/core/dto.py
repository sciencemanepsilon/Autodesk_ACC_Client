"""Data Transfer Objects for ACC entities."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List

@dataclass
class Project:
    id: str
    name: str
    hub_id: str

@dataclass
class Document:
    id: str
    name: str
    path: str
    urn: str
    project_id: str

@dataclass
class Comment:
    id: str
    text: str
    created_at: datetime
    author: str

@dataclass
class Issue:
    id: str
    type: str
    sub_type: Optional[str]
    status: str
    due_date: Optional[datetime]
    start_date: Optional[datetime]
    title: str
    description: Optional[str]
    comments: List[Comment]
    document_id: str
    project_id: str