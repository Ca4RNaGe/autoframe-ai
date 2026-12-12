from __future__ import annotations

from typing import Optional
from .schemas import CrawlResponse, GenerateResponse


class LocalStore:
    """In-memory workspace store for active crawl snapshots and generated frameworks."""

    def __init__(self) -> None:
        self.crawls: dict[str, CrawlResponse] = {}
        self.projects: dict[str, GenerateResponse] = {}

    def save_crawl(self, crawl: CrawlResponse) -> None:
        self.crawls[crawl.crawl_id] = crawl

    def get_crawl(self, crawl_id: str) -> Optional[CrawlResponse]:
        return self.crawls.get(crawl_id)

    def save_project(self, project: GenerateResponse) -> None:
        self.projects[project.project_id] = project

    def get_project(self, project_id: str) -> Optional[GenerateResponse]:
        return self.projects.get(project_id)

    def list_projects(self) -> list[dict]:
        return [
            {
                "project_id": p.project_id,
                "project_name": p.project_name,
                "root_url": p.root_url,
                "framework_style": p.framework_style,
                "provider_used": p.provider_used,
                "files_count": len(p.files),
                "scenarios_count": len(p.scenarios),
            }
            for p in reversed(list(self.projects.values()))
        ]


store = LocalStore()
