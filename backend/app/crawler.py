from __future__ import annotations

import base64
import re
import uuid
from collections import deque
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup, Tag
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from .locator_engine import rank_locators, stability_band, to_camel_case, to_pascal_case
from .schemas import CrawledPage, CrawlRequest, CrawlResponse, DiscoveredElement


def _normalize_url(raw: str) -> str:
    url = raw.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Please provide a valid http:// or https:// website URL.")
    return url


def _derive_site_name(url: str) -> str:
    host = urlparse(url).netloc.lower()
    host = re.sub(r"^www\.", "", host)
    parts = host.split(".")
    base = parts[0] if parts else "website"
    return re.sub(r"[^a-z0-9]+", "-", base).strip("-") or "website"


def _derive_page_name(url: str, title: str, index: int) -> str:
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    if not path:
        return "Home"
    slug = path.split("/")[-1]
    slug = re.sub(r"\.(html?|php|aspx?|jsp)$", "", slug, flags=re.IGNORECASE)
    if slug and len(slug) > 1:
        return to_pascal_case(slug, fallback=f"Page{index + 1}")
    if title:
        return to_pascal_case(title.split("|")[0].split("-")[0], fallback=f"Page{index + 1}")
    return f"Page{index + 1}"


def _role_for_tag(tag: Tag) -> str:
    name = tag.name.lower()
    if name == "input":
        t = (tag.get("type") or "text").lower()
        if t in ("submit", "button", "reset"):
            return "button"
        if t in ("checkbox", "radio"):
            return "checkbox"
        return "input"
    if name == "button":
        return "button"
    if name == "a":
        return "link"
    if name == "select":
        return "select"
    if name == "textarea":
        return "textarea"
    if name in ("h1", "h2"):
        return "heading"
    return name


def _extract_label(tag: Tag, soup: BeautifulSoup) -> str:
    el_id = tag.get("id")
    if el_id:
        lbl = soup.find("label", attrs={"for": el_id})
        if lbl and lbl.get_text(strip=True):
            return lbl.get_text(" ", strip=True)[:60]
    for attr in ("aria-label", "placeholder", "title", "data-testid", "name", "id"):
        val = tag.get(attr)
        if val and isinstance(val, str) and val.strip():
            return val.strip()[:60]
    txt = tag.get_text(" ", strip=True)
    if txt:
        return txt[:60]
    return tag.name


def extract_elements_from_html(
    html: str, page_name: str, base_url: str, max_elements: int = 40
) -> tuple[str, list[DiscoveredElement], list[str], int]:
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(" ", strip=True) if soup.title else page_name
    forms_count = len(soup.find_all("form"))

    seen_names: dict[str, int] = {}
    elements: list[DiscoveredElement] = []

    selector = (
        "input:not([type='hidden']), textarea, select, button, "
        "a[href], h1"
    )
    for tag in soup.select(selector):
        if len(elements) >= max_elements:
            break
        role = _role_for_tag(tag)
        text = tag.get_text(" ", strip=True)[:80] if tag.name != "input" else ""
        href = tag.get("href")
        if tag.name == "a":
            if not text and not tag.get("aria-label") and not tag.get("data-testid"):
                continue
            if href and (href.startswith("#") or href.startswith("javascript:")):
                continue

        label = _extract_label(tag, soup)
        primary, fallbacks = rank_locators(tag, text)
        base_ident = to_camel_case(label or tag.get("id") or tag.get("name") or role, fallback=role)
        suffix = ""
        if role == "button" and not base_ident.lower().endswith(("btn", "button")):
            suffix = "Button"
        elif role in ("input", "textarea") and not base_ident.lower().endswith(("input", "field")):
            suffix = "Input"
        elif role == "select" and not base_ident.lower().endswith(("select", "dropdown")):
            suffix = "Select"
        elif role == "link" and not base_ident.lower().endswith("link"):
            suffix = "Link"
        elif role == "heading" and not base_ident.lower().endswith("heading"):
            suffix = "Heading"

        ident = base_ident + suffix
        if ident in seen_names:
            seen_names[ident] += 1
            ident = f"{ident}{seen_names[ident]}"
        else:
            seen_names[ident] = 1

        elements.append(
            DiscoveredElement(
                element_id=f"{page_name}_{ident}",
                page_name=page_name,
                tag=tag.name,
                role=role,
                name=ident,
                label=label,
                input_type=str(tag.get("type")) if tag.get("type") else None,
                placeholder=str(tag.get("placeholder")) if tag.get("placeholder") else None,
                text=text or None,
                href=urljoin(base_url, str(href)) if href else None,
                required=tag.has_attr("required"),
                primary_locator=primary,
                fallbacks=fallbacks,
                stability=stability_band(primary.score),  # type: ignore[arg-type]
            )
        )

    # Collect internal links for multi-page crawling
    links: list[str] = []
    seen_links: set[str] = set()
    root_host = urlparse(base_url).netloc.lower()
    for a in soup.find_all("a", href=True):
        raw_href = str(a["href"]).strip()
        if not raw_href or raw_href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        full = urljoin(base_url, raw_href).split("#")[0]
        parsed = urlparse(full)
        if parsed.scheme in ("http", "https") and parsed.netloc.lower() == root_host:
            if full not in seen_links and not re.search(
                r"\.(png|jpe?g|gif|svg|pdf|zip|css|js|ico|webp)$", parsed.path, re.IGNORECASE
            ):
                seen_links.add(full)
                links.append(full)

    return title, elements, links[:15], forms_count


def _build_headless_chrome(timeout_seconds: int) -> webdriver.Chrome:
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1440,900")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(timeout_seconds)
    return driver


def _crawl_with_httpx(url: str, timeout_seconds: int) -> tuple[str, str]:
    with httpx.Client(follow_redirects=True, timeout=timeout_seconds) as client:
        resp = client.get(url, headers={"User-Agent": "AutoFrameAI/1.0"})
        resp.raise_for_status()
        return str(resp.url), resp.text


def crawl_website(req: CrawlRequest) -> CrawlResponse:
    root_url = _normalize_url(req.url)
    site_name = _derive_site_name(root_url)
    root_host = urlparse(root_url).netloc.lower()

    queue: deque[str] = deque([root_url])
    visited: set[str] = set()
    used_page_names: dict[str, int] = {}
    pages: list[CrawledPage] = []
    warnings: list[str] = []

    driver = None
    use_selenium = True
    try:
        driver = _build_headless_chrome(req.timeout_seconds)
    except Exception as exc:
        use_selenium = False
        warnings.append(
            f"Headless Chrome unavailable ({type(exc).__name__}); used fast HTTP DOM parser instead."
        )

    try:
        while queue and len(pages) < req.max_pages:
            current_url = queue.popleft()
            if current_url in visited:
                continue
            visited.add(current_url)

            html = ""
            final_url = current_url
            screenshot_b64 = None

            if use_selenium and driver is not None:
                try:
                    driver.get(current_url)
                    driver.implicitly_wait(2)
                    final_url = driver.current_url or current_url
                    html = driver.page_source or ""
                    if req.capture_screenshot:
                        raw_png = driver.get_screenshot_as_png()
                        screenshot_b64 = base64.b64encode(raw_png).decode("ascii")
                except Exception as exc:
                    warnings.append(
                        f"Selenium navigation warning on {current_url}: {type(exc).__name__}. Retried via HTTP."
                    )
                    try:
                        final_url, html = _crawl_with_httpx(current_url, req.timeout_seconds)
                    except Exception as inner:
                        warnings.append(f"Skipped {current_url}: {inner}")
                        continue
            else:
                try:
                    final_url, html = _crawl_with_httpx(current_url, req.timeout_seconds)
                except Exception as exc:
                    warnings.append(f"Skipped {current_url}: {exc}")
                    continue

            if not html.strip():
                warnings.append(f"Empty HTML returned for {current_url}")
                continue

            raw_page_name = _derive_page_name(final_url, "", len(pages))
            soup_title = BeautifulSoup(html, "lxml").title
            title_text = soup_title.get_text(" ", strip=True) if soup_title else ""
            if raw_page_name == "Home" and len(pages) > 0:
                raw_page_name = _derive_page_name(final_url, title_text, len(pages))

            if raw_page_name in used_page_names:
                used_page_names[raw_page_name] += 1
                page_name = f"{raw_page_name}{used_page_names[raw_page_name]}"
            else:
                used_page_names[raw_page_name] = 1
                page_name = raw_page_name

            title, elements, links, forms_count = extract_elements_from_html(
                html, page_name, final_url
            )

            pages.append(
                CrawledPage(
                    url=final_url,
                    title=title,
                    page_name=page_name,
                    description=f"Discovered {len(elements)} interactive elements across {forms_count} form(s).",
                    elements=elements,
                    links=links,
                    forms_count=forms_count,
                    screenshot_b64=screenshot_b64,
                    raw_html=html[:200_000],  # cap stored snapshot for memory safety
                )
            )

            if req.same_domain_only:
                for link in links:
                    if (
                        link not in visited
                        and urlparse(link).netloc.lower() == root_host
                        and len(visited) + len(queue) < req.max_pages * 3
                    ):
                        queue.append(link)
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass

    if not pages:
        raise RuntimeError(
            "Unable to crawl any pages from the provided URL. Check that the URL is reachable."
        )

    all_elements = [el for p in pages for el in p.elements]
    avg_score = (
        round(sum(el.primary_locator.score for el in all_elements) / len(all_elements))
        if all_elements
        else 0
    )

    return CrawlResponse(
        crawl_id=uuid.uuid4().hex[:10],
        root_url=root_url,
        site_name=site_name,
        pages=pages,
        total_elements=len(all_elements),
        avg_stability_score=avg_score,
        warnings=warnings,
    )
