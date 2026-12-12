from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from .schemas import AIConfig, CrawlResponse, TestScenario


def _heuristic_scenarios(crawl: CrawlResponse, prompt: str) -> tuple[list[TestScenario], str]:
    scenarios: list[TestScenario] = []
    primary_page = crawl.pages[0]

    # 1. Smoke scenario: page loads and key heading/elements are visible
    scenarios.append(
        TestScenario(
            name=f"Verify {primary_page.page_name} page loads cleanly",
            kind="smoke",
            page_name=primary_page.page_name,
            tags=["@smoke", "@ui"],
            steps=[
                f'Given I open the "{crawl.site_name}" application',
                f"Then the {primary_page.page_name} page should be displayed",
                "And the page title should not be empty",
            ],
        )
    )

    # 2. Per-page interactive scenarios based on discovered inputs & buttons
    for page in crawl.pages:
        inputs = [e for e in page.elements if e.role in ("input", "textarea")]
        buttons = [e for e in page.elements if e.role == "button"]
        links = [e for e in page.elements if e.role == "link"]

        password_inputs = [e for e in inputs if (e.input_type or "").lower() == "password"]
        text_inputs = [e for e in inputs if (e.input_type or "").lower() not in ("password", "checkbox", "radio")]

        if password_inputs and text_inputs and buttons:
            scenarios.append(
                TestScenario(
                    name=f"Negative login validation on {page.page_name} page",
                    kind="negative",
                    page_name=page.page_name,
                    tags=["@regression", "@negative", "@ui"],
                    steps=[
                        f'Given I open the "{page.page_name}" page',
                        f'When I enter invalid credentials into {page.page_name} form fields',
                        f"And I click the {buttons[0].label or 'submit'} button",
                        "Then the application should handle the invalid submission gracefully",
                    ],
                )
            )
        elif text_inputs and buttons:
            scenarios.append(
                TestScenario(
                    name=f"Interact with form inputs on {page.page_name} page",
                    kind="positive",
                    page_name=page.page_name,
                    tags=["@regression", "@ui"],
                    steps=[
                        f'Given I open the "{page.page_name}" page',
                        f"When I fill the discovered {page.page_name} input fields with sample data",
                        f"And I click the {buttons[0].label or 'submit'} button",
                        f"Then the {page.page_name} page should remain responsive",
                    ],
                )
            )
        elif links:
            scenarios.append(
                TestScenario(
                    name=f"Verify primary navigation links on {page.page_name} page",
                    kind="positive",
                    page_name=page.page_name,
                    tags=["@regression", "@ui"],
                    steps=[
                        f'Given I open the "{page.page_name}" page',
                        f"Then key interactive elements on {page.page_name} should be visible",
                    ],
                )
            )

    # 3. Include user's natural-language prompt as a custom scenario if supplied
    clean_prompt = (prompt or "").strip()
    if clean_prompt:
        scenarios.append(
            TestScenario(
                name=f"Custom flow: {clean_prompt[:64]}",
                kind="positive",
                page_name=primary_page.page_name,
                tags=["@custom", "@ui"],
                steps=[
                    f'Given I open the "{crawl.site_name}" application',
                    f'When I execute the requested flow "{clean_prompt[:120]}"',
                    "Then the expected page state should be verified",
                ],
            )
        )

    notes = (
        f"Generated {len(scenarios)} scenario(s) across {len(crawl.pages)} crawled page(s) "
        f"using the built-in Heuristic Engine ({crawl.total_elements} elements analyzed, "
        f"avg locator stability {crawl.avg_stability_score}/100). "
        "Connect Gemini, OpenAI, Anthropic, or Ollama in AI Settings for deeper LLM-authored test plans."
    )
    return scenarios, notes


def _build_llm_prompt(crawl: CrawlResponse, user_prompt: str) -> str:
    page_summaries = []
    for p in crawl.pages:
        els = [
            f"- {e.name} ({e.role}, label='{e.label}', locator={e.primary_locator.selenium_by})"
            for e in p.elements[:20]
        ]
        page_summaries.append(f"Page: {p.page_name} ({p.url})\nTitle: {p.title}\n" + "\n".join(els))

    joined = "\n\n".join(page_summaries)
    return (
        "You are a senior SDET designing a concise Cucumber BDD test plan for a Java Selenium 4 framework.\n"
        f"Target URL: {crawl.root_url}\n"
        f"User instructions: {user_prompt or 'Generate comprehensive smoke, positive, and negative scenarios.'}\n\n"
        f"Discovered pages & elements:\n{joined}\n\n"
        "Respond ONLY with valid JSON matching this schema:\n"
        '{"notes":"short summary","scenarios":[{"name":"...","kind":"smoke|positive|negative|edge",'
        '"page_name":"exact page name from above","tags":["@smoke","@ui"],"steps":["Given ...","When ...","Then ..."]}]}\n'
        "Return 4 to 7 sharp, practical scenarios."
    )


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    return json.loads(cleaned)


def _call_gemini(prompt: str, api_key: str, model: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    with httpx.Client(timeout=45) as client:
        resp = client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]


def _call_openai(prompt: str, api_key: str, model: str) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Return valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }
    with httpx.Client(timeout=45) as client:
        resp = client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


def _call_anthropic(prompt: str, api_key: str, model: str) -> str:
    payload = {
        "model": model,
        "max_tokens": 1200,
        "messages": [{"role": "user", "content": prompt}],
    }
    with httpx.Client(timeout=45) as client:
        resp = client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]


def _call_ollama(prompt: str, base_url: str, model: str) -> str:
    payload = {"model": model, "prompt": prompt, "stream": False, "format": "json"}
    with httpx.Client(timeout=60) as client:
        resp = client.post(f"{base_url.rstrip('/')}/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json()["response"]


def plan_scenarios(
    crawl: CrawlResponse, user_prompt: str, ai_config: AIConfig
) -> tuple[list[TestScenario], str, str, str]:
    """
    Returns (scenarios, ai_notes, provider_used, model_used).
    Falls back gracefully to the Heuristic Engine if no key is provided or an LLM call fails.
    """
    provider = (ai_config.provider or os.getenv("AUTOFRAME_AI_PROVIDER") or "heuristic").lower()
    api_key = (ai_config.api_key or "").strip()

    if provider == "gemini":
        api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        model = ai_config.model or "gemini-2.5-flash"
    elif provider == "openai":
        api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        model = ai_config.model or "gpt-4o-mini"
    elif provider == "anthropic":
        api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        model = ai_config.model or "claude-3-5-haiku-latest"
    elif provider == "ollama":
        model = ai_config.model or os.getenv("OLLAMA_MODEL", "llama3.2")
    else:
        scenarios, notes = _heuristic_scenarios(crawl, user_prompt)
        return scenarios, notes, "heuristic", "built-in-dom-analyzer"

    if provider != "ollama" and not api_key:
        scenarios, notes = _heuristic_scenarios(crawl, user_prompt)
        return (
            scenarios,
            f"No API key configured for {provider} — fell back to Heuristic Engine. {notes}",
            "heuristic",
            "built-in-dom-analyzer",
        )

    prompt = _build_llm_prompt(crawl, user_prompt)
    try:
        if provider == "gemini":
            raw = _call_gemini(prompt, api_key, model)
        elif provider == "openai":
            raw = _call_openai(prompt, api_key, model)
        elif provider == "anthropic":
            raw = _call_anthropic(prompt, api_key, model)
        else:
            raw = _call_ollama(prompt, ai_config.ollama_url, model)

        parsed = _extract_json(raw)
        valid_pages = {p.page_name for p in crawl.pages}
        scenarios: list[TestScenario] = []
        for item in parsed.get("scenarios", []):
            p_name = item.get("page_name", crawl.pages[0].page_name)
            if p_name not in valid_pages:
                p_name = crawl.pages[0].page_name
            kind = item.get("kind", "positive")
            if kind not in ("positive", "negative", "smoke", "edge"):
                kind = "positive"
            steps = [str(s) for s in item.get("steps", []) if str(s).strip()]
            if not steps:
                continue
            scenarios.append(
                TestScenario(
                    name=str(item.get("name", "Generated scenario")),
                    kind=kind,  # type: ignore[arg-type]
                    page_name=p_name,
                    tags=[str(t) for t in item.get("tags", ["@ui"])],
                    steps=steps,
                )
            )
        if not scenarios:
            raise ValueError("LLM returned empty scenario list.")
        return scenarios, str(parsed.get("notes", f"Generated via {provider} ({model}).")), provider, model
    except Exception as exc:
        scenarios, notes = _heuristic_scenarios(crawl, user_prompt)
        return (
            scenarios,
            f"{provider} call failed ({type(exc).__name__}: {exc}) — safely fell back to Heuristic Engine. {notes}",
            "heuristic",
            "built-in-dom-analyzer",
        )
