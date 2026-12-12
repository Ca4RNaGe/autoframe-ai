from __future__ import annotations

import re
from typing import Optional
from bs4 import Tag

from .schemas import LocatorCandidate


def _java_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()


def _css_escape_attr(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def _clean_text(text: Optional[str], max_len: int = 48) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned[:max_len]


def to_camel_case(raw: str, fallback: str = "element") -> str:
    words = re.findall(r"[A-Za-z0-9]+", raw or "")
    if not words:
        return fallback
    first = words[0].lower()
    rest = [w.capitalize() for w in words[1:5]]
    ident = first + "".join(rest)
    if ident[0].isdigit():
        ident = "el" + ident
    java_reserved = {
        "abstract", "assert", "boolean", "break", "byte", "case", "catch", "char",
        "class", "const", "continue", "default", "do", "double", "else", "enum",
        "extends", "final", "finally", "float", "for", "goto", "if", "implements",
        "import", "instanceof", "int", "interface", "long", "native", "new", "package",
        "private", "protected", "public", "return", "short", "static", "strictfp",
        "super", "switch", "synchronized", "this", "throw", "throws", "transient",
        "try", "void", "volatile", "while", "true", "false", "null", "var",
    }
    if ident in java_reserved:
        ident += "El"
    return ident


def to_pascal_case(raw: str, fallback: str = "Home") -> str:
    words = re.findall(r"[A-Za-z0-9]+", raw or "")
    if not words:
        return fallback
    name = "".join(w.capitalize() for w in words[:4])
    if name[0].isdigit():
        name = "Page" + name
    return name


def _build_xpath(tag: Tag, text: str) -> str:
    tag_name = tag.name
    if tag.get("id"):
        return f"//{tag_name}[@id='{tag.get('id')}']"
    for attr in ("data-testid", "data-test", "data-cy", "name", "aria-label", "placeholder"):
        val = tag.get(attr)
        if val and isinstance(val, str):
            return f"//{tag_name}[@{attr}='{_css_escape_attr(val)}']"
    if text and tag_name in ("button", "a", "h1", "h2", "h3", "label", "span"):
        safe = text.replace("'", "")
        if safe:
            return f"//{tag_name}[normalize-space()='{safe}']"
    classes = tag.get("class") or []
    if classes:
        cls = classes[0]
        return f"//{tag_name}[contains(@class,'{_css_escape_attr(cls)}')]"
    return f"//{tag_name}"


def rank_locators(tag: Tag, text_content: str = "") -> tuple[LocatorCandidate, list[LocatorCandidate]]:
    """Score and rank multiple Selenium locator strategies for an HTML element."""
    candidates: list[LocatorCandidate] = []
    tag_name = tag.name

    # 1. Explicit test attributes (highest resilience)
    for attr in ("data-testid", "data-test", "data-cy", "data-qa"):
        val = tag.get(attr)
        if val and isinstance(val, str) and val.strip():
            css = f"[{attr}='{_css_escape_attr(val.strip())}']"
            candidates.append(
                LocatorCandidate(
                    strategy=attr,
                    value=css,
                    selenium_by=f'By.cssSelector("{_java_escape(css)}")',
                    score=98,
                    reason=f"Dedicated test hook ({attr}) — immune to layout and copy changes.",
                )
            )

    # 2. ID attribute (skip obviously auto-generated UUID/hash IDs)
    el_id = tag.get("id")
    if el_id and isinstance(el_id, str) and el_id.strip():
        clean_id = el_id.strip()
        looks_dynamic = bool(re.search(r"[0-9a-f]{8,}|_\d{5,}|:\w+:", clean_id))
        score = 62 if looks_dynamic else 94
        reason = (
            "ID looks partially dynamic — verify stability across reloads."
            if looks_dynamic
            else "Unique static ID — fast, standard, and highly reliable."
        )
        candidates.append(
            LocatorCandidate(
                strategy="id",
                value=clean_id,
                selenium_by=f'By.id("{_java_escape(clean_id)}")',
                score=score,
                reason=reason,
            )
        )

    # 3. name attribute (great for form inputs)
    name_attr = tag.get("name")
    if name_attr and isinstance(name_attr, str) and name_attr.strip():
        clean_name = name_attr.strip()
        candidates.append(
            LocatorCandidate(
                strategy="name",
                value=clean_name,
                selenium_by=f'By.name("{_java_escape(clean_name)}")',
                score=86,
                reason="Semantic form field name attribute.",
            )
        )

    # 4. aria-label (accessible & resilient)
    aria = tag.get("aria-label")
    if aria and isinstance(aria, str) and aria.strip():
        css = f"{tag_name}[aria-label='{_css_escape_attr(aria.strip())}']"
        candidates.append(
            LocatorCandidate(
                strategy="aria-label",
                value=css,
                selenium_by=f'By.cssSelector("{_java_escape(css)}")',
                score=84,
                reason="Accessibility label — survives visual refactoring.",
            )
        )

    # 5. placeholder (useful fallback for inputs/textareas)
    placeholder = tag.get("placeholder")
    if placeholder and isinstance(placeholder, str) and placeholder.strip():
        css = f"{tag_name}[placeholder='{_css_escape_attr(placeholder.strip())}']"
        candidates.append(
            LocatorCandidate(
                strategy="css",
                value=css,
                selenium_by=f'By.cssSelector("{_java_escape(css)}")',
                score=74,
                reason="Input placeholder attribute — good fallback if copy is stable.",
            )
        )

    # 6. href / link text for anchors
    clean_text = _clean_text(text_content)
    if tag_name == "a":
        href = tag.get("href")
        if clean_text and len(clean_text) <= 40:
            candidates.append(
                LocatorCandidate(
                    strategy="link-text",
                    value=clean_text,
                    selenium_by=f'By.linkText("{_java_escape(clean_text)}")',
                    score=76,
                    reason="Visible anchor link text.",
                )
            )
        if href and isinstance(href, str) and not href.startswith("javascript:") and href != "#":
            css = f"a[href='{_css_escape_attr(href)}']"
            candidates.append(
                LocatorCandidate(
                    strategy="css",
                    value=css,
                    selenium_by=f'By.cssSelector("{_java_escape(css)}")',
                    score=70,
                    reason="Exact href target selector.",
                )
            )

    # 7. type + role / class CSS selector
    el_type = tag.get("type")
    if el_type and tag_name in ("input", "button"):
        css = f"{tag_name}[type='{_css_escape_attr(str(el_type))}']"
        candidates.append(
            LocatorCandidate(
                strategy="css",
                value=css,
                selenium_by=f'By.cssSelector("{_java_escape(css)}")',
                score=52,
                reason="Tag + type CSS selector — may match multiple elements.",
            )
        )

    # 8. XPath fallback
    xpath = _build_xpath(tag, clean_text)
    xpath_score = 72 if ("@data-" in xpath or "@id=" in xpath or "normalize-space()" in xpath) else 44
    candidates.append(
        LocatorCandidate(
            strategy="xpath",
            value=xpath,
            selenium_by=f'By.xpath("{_java_escape(xpath)}")',
            score=xpath_score,
            reason="XPath fallback locator.",
        )
    )

    # Deduplicate by selenium_by keeping highest score
    deduped: dict[str, LocatorCandidate] = {}
    for cand in sorted(candidates, key=lambda c: c.score, reverse=True):
        if cand.selenium_by not in deduped:
            deduped[cand.selenium_by] = cand

    ordered = list(deduped.values())
    return ordered[0], ordered[1:4]


def stability_band(score: int) -> str:
    if score >= 80:
        return "high"
    if score >= 60:
        return "medium"
    return "low"
