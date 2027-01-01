from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi import HTTPException, Request, Response
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.main import get_site_info, run_migration, visit
from app.models import Article, H5Page
from app.routers.focus import list_focus, view_focus
from app.routers.tools import h5_page
from app.traffic import VISITOR_COOKIE


def request(cookie="", *, prefetch=False):
    headers = [(b"host", b"testserver"), (b"cookie", cookie.encode())]
    if prefetch:
        headers.append((b"sec-purpose", b"prefetch"))
    return Request({"type": "http", "scheme": "https", "path": "/api/", "headers": headers})


class TrafficTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = create_engine(f"sqlite:///{Path(tmp.name).as_posix()}/test.db")
        self.addCleanup(self.engine.dispose)
        self.enterContext(patch("app.main.engine", self.engine))
        with self.engine.begin() as conn:
            conn.exec_driver_sql(
                "CREATE TABLE focus_pages (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "report_date DATE NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL)"
            )
            conn.exec_driver_sql(
                "INSERT INTO focus_pages VALUES (1,'2027-01-01','First','<p>A</p>'),"
                "(2,'2027-01-01','Second','<p>B</p>')"
            )
        Base.metadata.create_all(self.engine)
        run_migration()

    def test_first_visit_repeat_and_another_browser(self):
        with Session(self.engine) as db:
            db.add(Article(title="Test", summary="", content="", views=53))
            db.add(H5Page(slug="demo", content="demo"))
            db.commit()
            response = Response()
            visit(request(), response, db)
            cookie = SimpleCookie(response.headers["set-cookie"])[VISITOR_COOKIE]
            self.assertTrue(cookie["httponly"])
            self.assertTrue(cookie["secure"])
            self.assertEqual(cookie["path"], "/api")
            returning = request(f"{VISITOR_COOKIE}={cookie.value}")
            visit(returning, Response(), db)
            h5_page("demo", returning, db)
            info = get_site_info(db)
            self.assertEqual((info.total_visitors, info.total_visits), (1, 3))
            view_focus(1, request(), db)
            info = get_site_info(db)
            self.assertEqual((info.total_visitors, info.total_visits, info.total_views), (2, 4, 53))

    def test_migration_and_archive_reads(self):
        with Session(self.engine) as db:
            self.assertEqual([p.views for p in list_focus(db)], [0, 0])
            with self.assertRaises(HTTPException) as missing:
                view_focus(90, request(), db)
            self.assertEqual(missing.exception.status_code, 404)
            view_focus(1, request(prefetch=True), db)
            self.assertEqual(get_site_info(db).total_visits, 0)
            self.assertEqual([p.views for p in list_focus(db)], [0, 0])
            self.assertEqual(view_focus(1, request(), db).body, b"<p>A</p>")

        run_migration()
        with Session(self.engine) as db:
            self.assertEqual([(p.id, p.views) for p in list_focus(db)], [(2, 0), (1, 1)])
            self.assertEqual(get_site_info(db).total_visits, 1)

    def test_concurrent_report_views_from_one_browser(self):
        def open_report(page_id):
            with Session(self.engine) as db:
                view_focus(page_id, request(f"{VISITOR_COOKIE}={'a' * 32}"), db)

        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(open_report, [1, 2, 2] * 6))
        with Session(self.engine) as db:
            info = get_site_info(db)
            self.assertEqual((info.total_visitors, info.total_visits), (1, 18))
            self.assertEqual([(p.id, p.views) for p in list_focus(db)], [(2, 12), (1, 6)])
