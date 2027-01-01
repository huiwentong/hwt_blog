"""Public HTML. The same document is served to readers, previews and crawlers."""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from functools import partial
from html import escape, unescape
from pathlib import Path
from xml.etree import ElementTree as ET

import mistune
import nh3
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from sqlalchemy.orm import Session, defer

from app.database import get_db
from app.models import Article, FocusPage
from app.routers.articles import get_adjacent_articles
from app.routers.focus import list_focus, view_focus
from app.seo import SITE_URL, json_script, metadata

router = APIRouter(include_in_schema=False, default_response_class=HTMLResponse)
page = partial(router.api_route, methods=["GET", "HEAD"])
INDEX = Path(os.getenv("HWT_INDEX_HTML", Path(__file__).resolve().parents[3] / "frontend/index.html"))
PAGE_SIZE = 50
NAV = {"/": "首页", "/articles": "文章", "/tools": "工具", "/focus": "社会关注", "/my": "个人空间", "/about": "关于我"}
markdown = mistune.create_markdown(escape=False, plugins=["table", "strikethrough", "task_lists"])


def link(path: str, label: str) -> str:
    return f'<a href="{escape(path)}">{escape(label)}</a>'


def render_home(templates: dict, articles: list[dict]) -> str:
    """Fill the React templates without reinterpreting placeholders in user text."""
    if not articles:
        return templates["empty"]

    def card(item):
        tags = "".join(
            templates["tag"].replace("{{tag}}", escape(tag)) for tag in item["tags"][:3]
        )

        def field(match):
            key = match[1]
            if key == "tags":
                return tags
            if key == "date":
                return item["created_at"].split("T")[0]
            value = item[key]
            return escape(str(value)) if value is not None else ""

        return re.sub(r"\{\{(\w+)\}\}", field, templates["card"])

    return templates["page"].replace("{{articles}}", "".join(map(card, articles)))


def render_focus(templates: dict, reports: list[dict], week: dict, archive: bool) -> str:
    """Render the same initial range, filter options and rows as the React archive."""
    visible = reports if archive else [
        item for item in reports if week["start"] <= item["report_date"] <= week["end"]
    ]
    months = dict.fromkeys(item["report_date"][:7] for item in reports)

    def fill(template, **values):
        # Substitute once, so a title containing e.g. "{{rows}}" stays literal.
        return re.sub(r"\{\{(\w+)\}\}", lambda match: values[match[1]], templates[template])

    def row(item):
        kind = "latest" if item["id"] == reports[0]["id"] else "regular"
        if not item["title"]:
            kind += "Untitled"
        return fill(kind, id=str(item["id"]), date=item["report_date"],
                    title=escape(item["title"] or ""), views=f'{item["views"]:,}')

    page = "archive" if archive else "week"
    if not visible:
        page = "noMatches" if reports else "empty"
    count = str(len(reports)) if archive else f"{len(visible)} / {len(reports)}"
    return fill(page, count=count + " 篇", **week,
                months="".join(fill("month", year=m[:4], month=m[5:]) for m in months),
                rows="".join(map(row, visible)))


def document(path: str, title: str, description: str, body: str, *, data=None, article=None):
    # Read the live Vite shell on every request so a frontend-only rebuild can
    # change hashed asset names without restarting the API.
    template = INDEX.read_text(encoding="utf-8")
    before, marker, rest = template.partition('<script type="application/json" id="home-template">')
    templates = {}
    if marker:
        payload, _, after = rest.partition("</script>")
        template = before + after
        if path in ("/", "/focus", "/focus/archive"):
            templates = json.loads(payload)
    head = metadata(path, title, description, article)
    if path == "/" and templates:
        main = render_home(templates, data["articles"])
        root = f'<div id="root" data-home>{main}</div>'
    elif path in ("/focus", "/focus/archive") and "focus" in templates:
        main = render_focus(templates["focus"], data["reports"], data["week"], path == "/focus/archive")
        root = f'<div id="root" data-focus>{main}</div>'
    else:
        nav = " ".join(link(url, label) for url, label in NAV.items())
        root = f'<div id="root"><div class="reader"><nav>{nav}</nav><main>{body}</main></div></div>'
    initial = json_script({"path": path, **(data or {})}, "application/json", "initial-page")
    before, _, remainder = template.partition("<title>")
    html = before + head + remainder.partition("</title>")[2]
    html = html.replace('<div id="root"></div>', root + initial, 1)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


def list_path(number: int) -> str:
    return "/articles" if number == 1 else f"/articles/page/{number}"


def article_data(row: Article, *, detail=False) -> dict:
    return {
        "id": row.id, "title": row.title, "summary": row.summary,
        "content": row.content if detail else "", "category": row.category,
        "tags": row.tags_list, "author": row.author, "views": row.views,
        "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat(),
    }


@page("/")
@page("/articles")
@page("/articles/page/{number:int}")
def article_list(request: Request, db: Session = Depends(get_db)):
    number = request.path_params.get("number", 1)
    home = request.url.path == "/"
    if not home and request.url.path != list_path(number):
        return RedirectResponse(list_path(number), status_code=301)
    total = db.query(Article).count()
    if number < 1 or number > max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE):
        raise HTTPException(404, "Page not found")
    limit = 100 if home else PAGE_SIZE
    rows = db.query(Article).options(defer(Article.content)).order_by(
        Article.created_at.desc(), Article.id.desc(),
    ).offset((number - 1) * PAGE_SIZE).limit(limit).all()
    name = "惠文通的技术分享" if home else "文章中心" + (f" · 第 {number} 页" if number > 1 else "")
    body = f"<h1>{name}</h1>"
    for row in rows:
        body += (f'<article><h2>{link(f"/articles/{row.id}", row.title)}</h2>'
                 f'<p>{escape(row.summary)}</p></article>')
    if home:
        body += link("/articles", "查看全部文章")
    else:
        if number > 1:
            body += link(list_path(number - 1), "上一页")
        if number * PAGE_SIZE < total:
            body += link(list_path(number + 1), "下一页")
    return document("/" if home else list_path(number), f"{name} · HWT BLOG",
                    "惠文通的技术文章、开发实践和社会关注。" if home else "浏览惠文通的技术文章与开发笔记。",
                    body, data={"articles": [article_data(a) for a in rows], "total": total})


def article_body(content: str, title: str) -> str:
    # Sanitize first so raw HTML and Markdown produce the same normalized tags.
    html = nh3.clean(markdown(content), tags=nh3.ALLOWED_TAGS | {"video", "source"},
                     attributes={**nh3.ALLOWED_ATTRIBUTES, "video": {"src", "controls", "poster"},
                                 "source": {"src", "type"}})

    def section(match):
        attrs, inner = match.groups("")
        # Keep the imported title visible, but reserve the page's h1 for the header.
        tag = "div" if unescape(inner).strip() == title.strip() else "h2"
        return f'<{tag}{attrs} data-body-heading="1">{inner}</{tag}>'

    return re.sub(r"<h1( [^>]*)?>(.*?)</h1>", section, html, flags=re.S)


@page("/articles/{article_id:int}")
def article_detail(article_id: int, request: Request, db: Session = Depends(get_db)):
    row = db.get(Article, article_id) if 0 < article_id < 2**63 else None
    if not row:
        raise HTTPException(404, "Article not found")
    if request.url.path != f"/articles/{article_id}":
        return RedirectResponse(f"/articles/{article_id}", status_code=301)
    content = article_body(row.content, row.title)
    adjacent = get_adjacent_articles(article_id, db)
    links = " ".join(link(f'/articles/{a["id"]}', a["title"]) for a in adjacent.values() if a)
    body = (f'<article><h1>{escape(row.title)}</h1><p>{escape(row.author or "")} · {row.created_at.date()}</p>'
            f'<p>{escape(row.summary)}</p><div class="prose prose-invert max-w-none">{content}</div></article>'
            f'<nav>{links}</nav>')
    return document(f"/articles/{row.id}", f"{row.title} — 惠文通的技术分享-博客空间",
                    row.summary or row.title, body,
                    data={"article": article_data(row, detail=True), "adjacent": adjacent},
                    article={
                        "headline": row.title, "author": {"@type": "Person", "name": row.author or "惠文通"},
                        "datePublished": row.created_at.replace(tzinfo=timezone.utc).isoformat(),
                        "dateModified": row.updated_at.replace(tzinfo=timezone.utc).isoformat(),
                    })


@page("/focus")
@page("/focus/archive")
def focus_archive(request: Request, db: Session = Depends(get_db)):
    all_dates = request.url.path == "/focus/archive"
    rows = list_focus(db)
    today = datetime.now(timezone(timedelta(hours=8))).date()
    week = {"start": (today - timedelta(days=6)).isoformat(), "end": today.isoformat()}
    name = "社会关注" + (" · 日期归档" if all_dates else "")
    body = f'<h1>{name}</h1><p>按日记录，回看社会热点</p>'
    if not all_dates:
        body += link("/focus/archive", "日期归档 · 全部月份")
    for row in rows:
        if all_dates or 0 <= (today - row.report_date).days < 7:
            label = f"{row.report_date} · {row.title or '社会关注'}"
            body += f'<p>{link(f"/focus/{row.id}", label)}</p>'
    items = [{"id": p.id, "title": p.title, "report_date": str(p.report_date), "views": p.views} for p in rows]
    return document(request.url.path, f"{name} · HWT BLOG", "按日记录，回看社会热点。", body,
                    data={"reports": items, "week": week})


page("/focus/{page_id:int}")(view_focus)


@page("/tools")
@page("/my")
@page("/about")
def section(request: Request):
    path = request.url.path
    description = {"/tools": "工具与项目分享", "/my": "音乐、照片与电影", "/about": "惠文通的个人介绍"}[path]
    return document(path, f"{NAV[path]} · HWT BLOG", description, f"<h1>{NAV[path]}</h1><p>{description}</p>")


@page("/robots.txt")
def robots():
    return PlainTextResponse(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")


@page("/sitemap.xml")
def sitemap(db: Session = Depends(get_db)):
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")

    def add(path, updated=None):
        url = ET.SubElement(root, "url")
        ET.SubElement(url, "loc").text = SITE_URL + path
        if updated:
            ET.SubElement(url, "lastmod").text = updated.date().isoformat()

    for path in [*NAV, "/focus/archive"]:
        add(path)
    posts = db.query(Article.id, Article.updated_at).order_by(Article.id).all()
    for number in range(2, (len(posts) + PAGE_SIZE - 1) // PAGE_SIZE + 1):
        add(list_path(number))
    for post_id, modified in posts:
        add(f"/articles/{post_id}", modified)
    for (page_id,) in db.query(FocusPage.id).order_by(FocusPage.id):
        add(f"/focus/{page_id}")
    return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True),
                    media_type="application/xml", headers={"Cache-Control": "no-cache"})
