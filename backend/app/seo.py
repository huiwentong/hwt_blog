"""Shared metadata for public pages and standalone reports."""
import json
import os
import re
from html import escape

SITE_URL = os.getenv("HWT_SITE_URL", "https://hwthuiwentong.com").rstrip("/")


def json_script(data: dict, kind: str, element_id: str) -> str:
    # HTML parses the end of a script tag even inside a JSON string.
    value = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="{kind}" id="{element_id}">{value}</script>'


def metadata(path: str, title: str, description: str, article: dict | None = None) -> str:
    url = SITE_URL + path
    description = " ".join(description.split())[:160]
    tags = [
        f"<title>{escape(title)}</title>",
        f'<link rel="canonical" href="{escape(url)}">',
        f'<meta name="description" content="{escape(description)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(description)}">',
        f'<meta property="og:type" content="{"article" if article else "website"}">',
    ]
    if article:
        tags.append(json_script({
            "@context": "https://schema.org", "@type": "BlogPosting",
            "mainEntityOfPage": url, "description": description, **article,
        }, "application/ld+json", "post-schema"))
    return "\n".join(tags)


def report_document(html: str, path: str, title: str, day: str) -> str:
    """Keep published report styles and scripts, including those of legacy uploads."""
    html = html.replace(SITE_URL + "/#focus", SITE_URL + "/focus")
    html = re.sub(
        r'<a class="brand" href="#top">(?=HWT<span>(?:DAILY|WEEKLY)</span></a>)',
        lambda _: f'<a class="brand" href="{escape(SITE_URL)}/focus" aria-label="返回博客社会关注">',
        html, count=1,
    )
    tags = metadata(path, f"{day} · {title}", f"{day} 社会关注 · {title}", {
        "headline": title, "datePublished": day,
        "author": {"@type": "Organization", "name": "HWT BLOG"},
    })
    head = re.search(r"<head\b[^>]*>(.*?)</head\s*>", html, re.I | re.S)
    if head:
        inner = re.sub(
            r"""<title\b[^>]*>.*?</title\s*>|<(?:meta|link)\b[^>]*?\b(?:name|rel|property)\s*=\s*"""
            r"""["']?(?:description|canonical|og:title|og:type|og:description|og:url)(?=["'\s/>])[^>]*>""",
            "", head[1], flags=re.I | re.S,
        )
        return html[:head.start(1)] + inner + tags + html[head.end(1):]
    # The publisher also accepts bare HTML fragments.
    header = f'<head><meta charset="UTF-8">{tags}</head>'
    start = re.search(r"<html\b[^>]*>", html, re.I)
    if start:
        return html[:start.end()] + header + html[start.end():]
    return f'<!doctype html><html lang="zh-CN">{header}<body>{html}</body></html>'
