from __future__ import annotations

from bs4 import BeautifulSoup, Tag

from .locator_engine import rank_locators
from .schemas import CrawlResponse, DiscoveredElement, HealedLocatorItem, HealResponse


def _matches_locator(soup: BeautifulSoup, strategy: str, value: str) -> bool:
    try:
        if strategy == "id":
            return soup.find(id=value) is not None
        if strategy == "name":
            return soup.find(attrs={"name": value}) is not None
        if strategy == "link-text":
            return any(
                (a.get_text(" ", strip=True) == value) for a in soup.find_all("a")
            )
        if strategy in ("css", "data-testid", "data-test", "data-cy", "data-qa", "aria-label"):
            return len(soup.select(value)) > 0
        if strategy == "xpath":
            # Lightweight heuristic check for common attribute XPath patterns
            if "@id='" in value:
                extracted = value.split("@id='", 1)[1].split("'", 1)[0]
                return soup.find(id=extracted) is not None
            if "@name='" in value:
                extracted = value.split("@name='", 1)[1].split("'", 1)[0]
                return soup.find(attrs={"name": extracted}) is not None
            return False
    except Exception:
        return False
    return False


def _similarity_score(el: DiscoveredElement, candidate_tag: Tag) -> int:
    if candidate_tag.name != el.tag:
        return 0
    score = 20
    if el.input_type and (candidate_tag.get("type") or "").lower() == el.input_type.lower():
        score += 18
    el_text = (el.text or "").lower().strip()
    cand_text = candidate_tag.get_text(" ", strip=True).lower()
    if el_text and cand_text:
        if el_text == cand_text:
            score += 40
        elif el_text in cand_text or cand_text in el_text:
            score += 24
    for attr, weight in (("placeholder", 28), ("aria-label", 28), ("name", 26), ("title", 18)):
        old_val = (el.label or "").lower()
        new_val = str(candidate_tag.get(attr) or "").lower()
        if new_val and (new_val == old_val or (el.placeholder and new_val == el.placeholder.lower())):
            score += weight
        elif new_val and old_val and (old_val in new_val or new_val in old_val):
            score += weight // 2
    return min(score, 96)


def heal_locators(crawl: CrawlResponse, new_html: str, page_url: str | None = None) -> HealResponse:
    soup = BeautifulSoup(new_html, "lxml")
    target_pages = (
        [p for p in crawl.pages if p.url == page_url] if page_url else crawl.pages[:1]
    )
    if not target_pages:
        target_pages = crawl.pages[:1]

    elements = [el for p in target_pages for el in p.elements]
    results: list[HealedLocatorItem] = []
    healthy = healed = broken = 0

    for el in elements:
        primary = el.primary_locator
        if _matches_locator(soup, primary.strategy, primary.value):
            healthy += 1
            results.append(
                HealedLocatorItem(
                    element_name=el.name,
                    page_name=el.page_name,
                    label=el.label,
                    old_locator=primary.selenium_by,
                    status="healthy",
                    new_locator=None,
                    confidence=100,
                    reason="Primary locator still resolves uniquely in the updated HTML.",
                )
            )
            continue

        # Try ranked fallback locators first
        fallback_hit = None
        for fb in el.fallbacks:
            if _matches_locator(soup, fb.strategy, fb.value):
                fallback_hit = fb
                break

        if fallback_hit:
            healed += 1
            results.append(
                HealedLocatorItem(
                    element_name=el.name,
                    page_name=el.page_name,
                    label=el.label,
                    old_locator=primary.selenium_by,
                    status="healed",
                    new_locator=fallback_hit.selenium_by,
                    confidence=max(78, fallback_hit.score - 4),
                    reason=f"Primary locator broke; matched fallback strategy ({fallback_hit.strategy}).",
                )
            )
            continue

        # Otherwise perform semantic similarity search across same-tag elements
        best_tag: Tag | None = None
        best_sim = 0
        for candidate in soup.find_all(el.tag):
            sim = _similarity_score(el, candidate)
            if sim > best_sim:
                best_sim = sim
                best_tag = candidate

        if best_tag is not None and best_sim >= 45:
            new_primary, _ = rank_locators(best_tag, best_tag.get_text(" ", strip=True))
            healed += 1
            results.append(
                HealedLocatorItem(
                    element_name=el.name,
                    page_name=el.page_name,
                    label=el.label,
                    old_locator=primary.selenium_by,
                    status="healed",
                    new_locator=new_primary.selenium_by,
                    confidence=best_sim,
                    reason=(
                        f"Primary locator changed; matched replacement <{best_tag.name}> "
                        f"via semantic attributes/text similarity ({best_sim}%)."
                    ),
                )
            )
        else:
            broken += 1
            results.append(
                HealedLocatorItem(
                    element_name=el.name,
                    page_name=el.page_name,
                    label=el.label,
                    old_locator=primary.selenium_by,
                    status="broken",
                    new_locator=None,
                    confidence=0,
                    reason="No matching element found in the updated HTML — manual review needed.",
                )
            )

    return HealResponse(
        total_checked=len(results),
        healthy_count=healthy,
        healed_count=healed,
        broken_count=broken,
        results=results,
    )
