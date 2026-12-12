from __future__ import annotations

import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .crawler import crawl_website
from .generator import build_project_zip, generate_framework
from .healer import heal_locators
from .schemas import (
    CrawlRequest,
    CrawlResponse,
    GenerateRequest,
    GenerateResponse,
    HealRequest,
    HealResponse,
    UpdateFileRequest,
)
from .storage import store

app = FastAPI(
    title="AutoFrame AI API",
    description="AI-powered Selenium 4 mini-framework generator, locator ranker, and self-healer.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "AutoFrame AI",
        "default_provider": os.getenv("AUTOFRAME_AI_PROVIDER", "heuristic"),
        "env_keys_present": {
            "gemini": bool(os.getenv("GEMINI_API_KEY")),
            "openai": bool(os.getenv("OPENAI_API_KEY")),
            "anthropic": bool(os.getenv("ANTHROPIC_API_KEY")),
        },
    }


@app.post("/api/crawl", response_model=CrawlResponse)
def api_crawl(req: CrawlRequest) -> CrawlResponse:
    try:
        crawl = crawl_website(req)
        store.save_crawl(crawl)
        return crawl
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Crawl failed: {exc}") from exc


@app.post("/api/generate", response_model=GenerateResponse)
def api_generate(req: GenerateRequest) -> GenerateResponse:
    crawl = None
    if req.crawl_id:
        crawl = store.get_crawl(req.crawl_id)
    if crawl is None:
        if not req.url:
            raise HTTPException(
                status_code=400,
                detail="Provide either a valid crawl_id or a target url.",
            )
        try:
            crawl = crawl_website(CrawlRequest(url=req.url))
            store.save_crawl(crawl)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Auto-crawl failed: {exc}") from exc

    project = generate_framework(
        crawl=crawl,
        prompt=req.prompt,
        framework_style=req.framework_style,
        package_name=req.package_name,
        browser=req.browser,
        headless=req.headless,
        ai_config=req.ai_config,
    )
    store.save_project(project)
    return project


@app.get("/api/projects")
def api_list_projects() -> list[dict]:
    return store.list_projects()


@app.get("/api/projects/{project_id}", response_model=GenerateResponse)
def api_get_project(project_id: str) -> GenerateResponse:
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


@app.put("/api/projects/{project_id}/file")
def api_update_file(project_id: str, req: UpdateFileRequest) -> dict:
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    for f in project.files:
        if f.path == req.path:
            f.content = req.content
            return {"status": "updated", "path": req.path}
    raise HTTPException(status_code=404, detail=f"File not found: {req.path}")


@app.get("/api/projects/{project_id}/export")
def api_export_zip(project_id: str) -> Response:
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    zip_bytes = build_project_zip(project)
    filename = f"{project.project_name}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/heal", response_model=HealResponse)
def api_heal(req: HealRequest) -> HealResponse:
    crawl = store.get_crawl(req.crawl_id)
    if not crawl:
        raise HTTPException(status_code=404, detail="Crawl snapshot not found.")
    return heal_locators(crawl, req.new_html, req.page_url)
