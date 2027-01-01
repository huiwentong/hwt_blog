import json
import re
from datetime import date, datetime
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET

from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Article, FocusPage
from app.routers.pages import render_home
from app.seo import SITE_URL


class PublicPageTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)

        def db_override():
            with Session(engine) as db:
                yield db

        app.dependency_overrides[get_db] = db_override
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.http = await self.enterAsyncContext(AsyncClient(
            transport=ASGITransport(app=app), base_url="https://testserver",
        ))
        with Session(engine) as db:
            db.add(Article(
                id=1, title='中文 <测试> "翻页"', summary="第一篇", author="作者",
                content="## 数据表\n\n|甲|乙|\n|---|---|\n|1|2|\n\n**正文**\n\n"
                        "<script>bad()</script>\n\n<img src='/cover.png' onerror='bad()'>",
                updated_at=datetime(2024, 5, 12),
            ))
            db.add_all([Article(id=i, title=f"文章{i}", summary="摘要", content="内容") for i in range(2, 52)])
            db.add(FocusPage(
                id=7, report_date=date(2023, 1, 1), title="旧日报 & 观察",
                content='<html><head><title>旧标题</title><link rel="canonical" href="old">'
                        '<meta name="description" content="old"><style>body{color:white}</style></head>'
                        '<body><a class="brand" href="#top">HWT<span>DAILY</span></a><p>报告正文</p></body></html>',
            ))
            db.commit()
        self.engine = engine

    def test_home_fields_are_escaped_once(self):
        templates = {
            "page": "<main>{{articles}}</main>",
            "card": "<article>{{title}} {{date}} {{tags}} {{views}}</article>",
            "tag": "<span>{{tag}}</span>",
            "empty": "<main></main>",
        }
        item = {
            "title": "<a> {{tags}}", "created_at": "2026-10-02T00:00:00",
            "tags": ["<script>", "A&B", "{{title}}", "extra"], "views": 0,
        }
        self.assertEqual(render_home(templates, [item]),
                         "<main><article>&lt;a&gt; {{tags}} 2026-10-02 <span>&lt;script&gt;</span>"
                         "<span>A&amp;B</span><span>{{title}}</span> 0</article></main>")
        self.assertEqual(render_home(templates, []), templates["empty"])

    async def test_built_home_without_javascript(self):
        index = Path(__file__).resolve().parents[2] / "frontend/dist/index.html"
        if not index.exists():
            self.skipTest("Build frontend first to exercise the production React template")
        with patch("app.routers.pages.INDEX", index):
            home = (await self.http.get("/")).text
            other = (await self.http.get("/articles")).text
        self.assertNotIn('id="home-template"', home + other)
        self.assertNotIn('class="reader"', home)
        self.assertNotIn("data-home", other)
        self.assertIn(f'rel="canonical" href="{SITE_URL}/"', home)
        self.assertIn('name="msvalidate.01"', home)
        self.assertIn('name="baidu-site-verification"', home)
        self.assertIn('name="description"', home)
        initial = json.loads(re.search(r'id="initial-page">(.*?)</script>', home, re.S)[1])
        body = home.partition('<div id="root" data-home>')[2].partition('id="initial-page"')[0]
        self.assertEqual(body.count("<h1"), 1)
        self.assertLess(body.index("SYSTEM_INITIALIZED"), body.index("<article>"))
        self.assertIn("惠文通的技术分享", body)
        self.assertIn('href="/focus"', body)
        self.assertIn("中文 &lt;测试&gt; &quot;翻页&quot;", body)
        self.assertIn("第一篇", body)
        self.assertEqual(len(initial["articles"]), 51)
        self.assertEqual(re.findall(r'href="/articles/(\d+)"', body),
                         [str(post["id"]) for post in initial["articles"]])
        self.assertEqual((await self.http.get("/api/site-info")).json()["total_visits"], 0)

    async def test_article_without_javascript(self):
        response = await self.http.get("/articles/1")
        self.assertEqual(response.status_code, 200)
        html = response.text
        self.assertIn(f'rel="canonical" href="{SITE_URL}/articles/1"', html)
        self.assertIn('<meta name="description" content="第一篇">', html)
        self.assertIn('name="baidu-site-verification"', html)
        self.assertIn('<h1>中文 &lt;测试&gt; &quot;翻页&quot;</h1>', html)
        self.assertIn("<strong>正文</strong>", html)
        self.assertIn("<table>", html)
        self.assertIn('href="/articles/2"', html)
        self.assertNotIn("<script>bad()", html)
        self.assertNotIn("onerror=", html.partition('id="initial-page"')[0])
        schema = json.loads(re.search(r'id="post-schema">(.*?)</script>', html)[1])
        self.assertEqual(schema["headline"], '中文 <测试> "翻页"')
        self.assertEqual(schema["dateModified"], "2024-05-12T00:00:00+00:00")
        # Only the existing client detail call should count the read.
        data = (await self.http.get("/api/articles/1")).json()
        self.assertEqual(data["views"], 1)
        self.assertEqual(data["updated_at"], "2024-05-12T00:00:00")

    async def test_imported_headings_keep_a_single_page_title(self):
        with Session(self.engine) as db:
            article = db.get(Article, 1)
            article.content = (
                '# 中文 <测试> "翻页"\n\n# 一、**结局**\n\n## 分析\n\n'
                '<H1 title="提示" onclick="bad()">二、彩蛋</H1>\n\n'
                '```html\n<h1>示例</h1>\n```'
            )
            db.commit()
        body = (await self.http.get("/articles/1")).text.partition('id="initial-page"')[0]
        self.assertEqual(body.count("<h1"), 1)
        self.assertIn('<div data-body-heading="1">中文 &lt;测试&gt; "翻页"</div>', body)
        self.assertIn('<h2 data-body-heading="1">一、<strong>结局</strong></h2>', body)
        self.assertIn("<h2>分析</h2>", body)
        self.assertIn('<h2 title="提示" data-body-heading="1">二、彩蛋</h2>', body)
        self.assertNotIn("bad()", body)
        self.assertIn("&lt;h1&gt;示例&lt;/h1&gt;", body)

    async def test_real_links_and_pagination(self):
        home = (await self.http.get("/")).text
        self.assertIn('href="/articles/51"', home)
        self.assertIn('href="/focus"', home)
        self.assertIn('href="/articles/page/2"', (await self.http.get("/articles")).text)
        last = (await self.http.get("/articles/page/2")).text
        self.assertIn('href="/articles/1"', last)
        self.assertNotIn('href="/articles/51"', last)
        self.assertNotIn('href="/articles/page/3"', last)
        for path in ("/articles/0001", "/articles/page/1"):
            self.assertEqual((await self.http.get(path)).status_code, 301)

    async def test_report_and_legacy_url_count_once(self):
        self.assertIn('href="/focus/archive"', (await self.http.get("/focus")).text)
        self.assertIn('href="/focus/7"', (await self.http.get("/focus/archive")).text)
        await self.http.post("/api/visits")
        self.assertEqual((await self.http.head("/focus/7")).status_code, 200)
        legacy = await self.http.get("/api/focus/7")
        self.assertEqual(legacy.status_code, 301)
        self.assertEqual(legacy.headers["location"], "/focus/7")
        page = await self.http.get("/focus/7")
        self.assertIn("sandbox", page.headers["content-security-policy"])
        self.assertIn("报告正文", page.text)
        self.assertIn("<style>body{color:white}</style>", page.text)
        self.assertIn(f'href="{SITE_URL}/focus"', page.text)
        self.assertIn(f'href="{SITE_URL}/focus/7"', page.text)
        self.assertEqual(page.text.count('rel="canonical"'), 1)
        self.assertEqual(page.text.count('name="description"'), 1)
        self.assertIn("<title>2023-01-01 · 旧日报 &amp; 观察</title>", page.text)
        info = (await self.http.get("/api/site-info")).json()
        self.assertEqual((info["total_visitors"], info["total_visits"]), (1, 2))
        self.assertEqual((await self.http.get("/api/focus")).json()[0]["views"], 1)

    async def test_built_focus_return_and_archive_without_javascript(self):
        index = Path(__file__).resolve().parents[2] / "frontend/dist/index.html"
        if not index.exists():
            self.skipTest("Build frontend first to exercise the production React template")
        with patch("app.routers.pages.INDEX", index), patch("app.routers.pages.datetime") as clock:
            clock.now.return_value = datetime(2027, 1, 1)
            old = (await self.http.get("/focus")).text
            self.assertIn("所选日期范围内没有记录", old)
            self.assertNotIn('href="/focus/7"', old)
            self.assertIn('href="/focus/archive"', old)
            with Session(self.engine) as db:
                db.add_all([
                    FocusPage(id=8, report_date=date(2026, 12, 25), title="上周", content="a"),
                    FocusPage(id=9, report_date=date(2026, 12, 26), title="", content="b"),
                    FocusPage(id=10, report_date=date(2027, 1, 1), title="周报", content="c"),
                    FocusPage(id=11, report_date=date(2027, 1, 1), title="<日报> & {{rows}}", views=12345, content="d"),
                ])
                db.commit()
            for path, ids in [("/focus", ["11", "10", "9"]), ("/focus/archive", ["11", "10", "9", "8", "7"])]:
                html = (await self.http.get(path)).text
                self.assertIn(f'rel="canonical" href="{SITE_URL}{path}"', html)
                self.assertNotIn('id="home-template"', html)
                self.assertNotIn('class="reader"', html)
                initial = json.loads(re.search(r'id="initial-page">(.*?)</script>', html, re.S)[1])
                self.assertEqual(initial["week"], {"start": "2026-12-26", "end": "2027-01-01"})
                body = html.partition('<div id="root" data-focus>')[2].partition('id="initial-page"')[0]
                self.assertEqual(body.count("<h1"), 1)
                self.assertIn('aria-label="主导航"', body)
                self.assertIn("<img ", body)
                self.assertNotIn("/src/assets/", body)
                self.assertIn("&lt;日报&gt; &amp; {{rows}}", body)
                self.assertIn("12,345", body)
                self.assertEqual(body.count("最新"), 1)
                self.assertEqual(body.count('<option value="2027-01"'), 1)
                self.assertEqual(re.findall(r'href="/focus/(\d+)"', body), ids)
                if path == "/focus":
                    self.assertIn(">3 / 5 篇<", body)
                    self.assertIn('value="2026-12-26"', body)
                    self.assertIn('value="2027-01-01"', body)
                else:
                    self.assertIn(">5 篇<", body)
                    self.assertIn("旧日报 &amp; 观察", body)
            self.assertEqual((await self.http.get("/api/focus")).json()[0]["views"], 12345)
            self.assertEqual((await self.http.get("/api/site-info")).json()["total_visits"], 0)
            with Session(self.engine) as db:
                db.query(FocusPage).delete()
                db.commit()
            for path in ("/focus", "/focus/archive"):
                empty = (await self.http.get(path)).text
                self.assertIn("暂时没有发布社会关注页面", empty)
                self.assertNotIn("<select", empty)

    async def test_current_sitemap_and_missing_pages(self):
        robots = await self.http.get("/robots.txt")
        self.assertIn("text/plain", robots.headers["content-type"])
        self.assertIn(f"Sitemap: {SITE_URL}/sitemap.xml", robots.text)
        sitemap = await self.http.get("/sitemap.xml")
        self.assertIn("application/xml", sitemap.headers["content-type"])
        urls = [node.text for node in ET.fromstring(sitemap.content).iterfind("{*}url/{*}loc")]
        self.assertEqual(len(urls), len(set(urls)))
        for path in ["/", "/articles", "/articles/1", "/articles/page/2", "/focus", "/focus/7"]:
            self.assertIn(SITE_URL + path, urls)
        self.assertNotIn("/api/", sitemap.text)
        with Session(self.engine) as db:
            db.delete(db.get(FocusPage, 7))
            db.delete(db.get(Article, 51))
            db.commit()
        updated = (await self.http.get("/sitemap.xml")).text
        for path in ["/focus/7", "/articles/51", "/articles/page/2", "/articles/0", "/missing",
                     "/focus/invalid", "/articles/123456789012345678901234"]:
            self.assertNotIn(SITE_URL + path + "</loc>", updated)
            self.assertEqual((await self.http.get(path)).status_code, 404)
