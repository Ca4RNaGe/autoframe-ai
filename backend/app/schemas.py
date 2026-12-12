from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


AIProvider = Literal["heuristic", "gemini", "openai", "anthropic", "ollama"]


class AIConfig(BaseModel):
    provider: AIProvider = "heuristic"
    api_key: Optional[str] = None
    model: Optional[str] = None
    ollama_url: str = "http://localhost:11434"


class LocatorCandidate(BaseModel):
    strategy: str  # id, data-testid, name, aria-label, css, xpath, link-text
    value: str
    selenium_by: str  # e.g. By.id("username")
    score: int  # 0-100 stability score
    reason: str


class DiscoveredElement(BaseModel):
    element_id: str
    page_name: str
    tag: str
    role: str  # input, button, link, select, textarea, heading, checkbox, form
    name: str  # Java-friendly camelCase identifier
    label: str  # Human-readable label
    input_type: Optional[str] = None
    placeholder: Optional[str] = None
    text: Optional[str] = None
    href: Optional[str] = None
    required: bool = False
    primary_locator: LocatorCandidate
    fallbacks: list[LocatorCandidate] = Field(default_factory=list)
    stability: Literal["high", "medium", "low"] = "medium"


class CrawledPage(BaseModel):
    url: str
    title: str
    page_name: str  # PascalCase class name prefix, e.g. Home, Login, Inventory
    description: str = ""
    elements: list[DiscoveredElement] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)
    forms_count: int = 0
    screenshot_b64: Optional[str] = None
    raw_html: str = ""


class CrawlRequest(BaseModel):
    url: str
    max_pages: int = Field(default=2, ge=1, le=5)
    same_domain_only: bool = True
    capture_screenshot: bool = True
    timeout_seconds: int = Field(default=20, ge=5, le=60)


class CrawlResponse(BaseModel):
    crawl_id: str
    root_url: str
    site_name: str
    pages: list[CrawledPage]
    total_elements: int
    avg_stability_score: int
    warnings: list[str] = Field(default_factory=list)


class GenerateRequest(BaseModel):
    crawl_id: Optional[str] = None
    url: Optional[str] = None
    prompt: str = ""
    framework_style: Literal["cucumber-testng", "testng-pom"] = "cucumber-testng"
    package_name: str = "com.autoframe.generated"
    browser: Literal["chrome", "edge"] = "chrome"
    headless: bool = True
    ai_config: AIConfig = Field(default_factory=AIConfig)


class TestScenario(BaseModel):
    name: str
    kind: Literal["positive", "negative", "smoke", "edge"] = "positive"
    page_name: str
    steps: list[str]
    tags: list[str] = Field(default_factory=list)


class GeneratedFile(BaseModel):
    path: str
    language: str
    content: str
    description: str = ""


class GenerateResponse(BaseModel):
    project_id: str
    project_name: str
    root_url: str
    provider_used: str
    model_used: str
    framework_style: str
    ai_notes: str
    scenarios: list[TestScenario]
    files: list[GeneratedFile]
    stats: dict[str, Any]


class UpdateFileRequest(BaseModel):
    path: str
    content: str


class HealRequest(BaseModel):
    crawl_id: str
    page_url: Optional[str] = None
    new_html: str
    ai_config: AIConfig = Field(default_factory=AIConfig)


class HealedLocatorItem(BaseModel):
    element_name: str
    page_name: str
    label: str
    old_locator: str
    status: Literal["healthy", "healed", "broken"]
    new_locator: Optional[str] = None
    confidence: int = 0
    reason: str


class HealResponse(BaseModel):
    total_checked: int
    healthy_count: int
    healed_count: int
    broken_count: int
    results: list[HealedLocatorItem]
