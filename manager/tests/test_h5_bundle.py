import base64
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from urllib.parse import quote, unquote, urlsplit

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from app.cos.cos_client import CosResult
from app.db_manager import ApiConflict
from app.h5_bundle import H5Bundle
from app.h5_publish import H5Publisher
from app.h5_selection import H5Selection
from app.widgets.h5_tree import H5TreeDialog
from app.widgets.tool_tab import ToolTab


class MemoryCos:
    def __init__(self):
        self.objects = {}

    def get_file_url(self, key):
        return "https://cdn.test/" + key

    def file_exists(self, key):
        return key in self.objects

    def upload_bytes(self, data, key, content_type):
        self.objects[key] = (data, content_type)
        return CosResult()

    def upload_file(self, path, key, content_type):
        return self.upload_bytes(Path(path).read_bytes(), key, content_type)

    def content(self, url):
        return self.objects[unquote(urlsplit(url).path).lstrip("/")]


class BundleTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve() / "report"
        self.cos = MemoryCos()
        self.db = Mock(base_url="https://blog.test/api")
        self.pages = {}

        def save(slug, html):
            self.pages[slug] = html
            return len(self.pages)

        self.db.add_h5_page.side_effect = save

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def publish(self, html):
        bundle = H5Bundle(self.write("entry.html", html))
        self.publisher = H5Publisher(bundle, self.db, self.cos)
        self.entry_url = self.publisher.publish()
        return self.page("entry.html")

    def page(self, name):
        return self.pages[self.publisher.slugs[self.root / name]]

    def test_links_cycles_duplicate_basenames_and_non_media(self):
        self.write("a/子页.htm", """<img src="logo.png"><a href='../entry.html#top'>返回</a>
            <a href="../b/子页.htm?x=1&amp;y=2#demo">同名页</a>""")
        self.write("b/子页.htm", """<video poster='logo.png'><source src=clip.mp4></video>
            <object data='../资料%20A.pdf#page=3'></object>""")
        for name in ("a/logo.png", "b/logo.png", "b/clip.mp4", "资料 A.pdf", "unrelated.jpg"):
            self.write(name, name)
        html = self.publish("""<title>A &amp; B</title><iframe src="a/%E5%AD%90%E9%A1%B5.htm"></iframe>
            <a href="#top">top</a><a href="https://elsewhere.test/a.html">outside</a>
            <img src="//elsewhere.test/img.png"><!-- <img src="absent.png"> -->""")
        self.assertEqual(len(self.pages), 3)
        self.assertEqual(len(self.cos.objects), 4)
        self.assertEqual(self.publisher.bundle.title, "A & B")
        self.assertIn("https://elsewhere.test/a.html", html)
        self.assertIn("//elsewhere.test/img.png", html)
        self.assertIn('href="#top"', html)
        self.assertIn(quote(self.publisher.slugs[self.root / "a/子页.htm"]), html)
        a, b = self.page("a/子页.htm"), self.page("b/子页.htm")
        self.assertIn(urlsplit(self.entry_url).path + "#top", a)
        self.assertIn(quote(self.publisher.slugs[self.root / "b/子页.htm"]) + "?x=1&amp;y=2#demo", a)
        self.assertIn(quote("资料 A.pdf") + "#page=3", b)
        self.assertIn("src=https://cdn.test/", b)
        self.assertEqual(self.cos.content(re.search(r'src="([^"]+)"', a)[1])[0], b"a/logo.png")
        self.assertEqual(self.cos.content(re.search(r"poster='([^']+)'", b)[1])[0], b"b/logo.png")
        self.assertEqual(list(self.pages)[-1], self.publisher.slugs[self.root / "entry.html"])

    def test_css_import_srcset_and_dedup(self):
        self.write("css/layout.css", '@import "more.css"; .x{background:url(../cover.png?v=1)}')
        self.write("css/more.css", '@import url("layout.css"); @font-face{src:url(x.woff2)}')
        self.write("css/x.woff2", b"font")
        self.write("cover.png", b"image")
        html = self.publish("""<link rel=stylesheet href="css/layout.css?v=2">
            <style>a{background:url('cover.png#fragment')}</style>
            <img style="background:url(/cover.png)" srcset="./cover.png 1x, cover.png 2x">""")
        self.assertEqual(len(self.cos.objects), 4)
        self.assertIn("layout.css?v=2", html)
        self.assertIn("cover.png#fragment", html)
        self.assertEqual(html.count("https://cdn.test/"), 5)
        css = [data.decode() for data, mime in self.cos.objects.values() if mime == "text/css"]
        self.assertEqual(len(css), 2)
        self.assertIn("cover.png?v=1", css[0])
        self.assertIn("data:font/woff2;base64,", css[1])
        self.assertTrue(all("https://cdn.test/" in text for text in css))

    def test_script_json_snapshot_and_computed_media(self):
        self.write("assets/main.js", r"""const src="assets/bank.json"; fetch(src);
            let markup="<a href=\"chapter.html\">go</a>";""")
        self.write("assets/bank.json", '["中文"]')
        self.write("reports.json", '{"reports":[{"file":"chapter.html"}]}')
        self.write("chapter.html", "<a href='entry.html'>back</a>")
        for name in ("1.jpg", "2.jpg", "movie.mp4", "notes.txt", "private/token.png"):
            self.write("images/" + name, b"test")
        html = self.publish("""<script src='assets/main.js'></script>
            <script>fetch("api/reports"); const separator = " / ";
            img.src='images/'+i+'.jpg';const video=`images/${name}.mp4`;</script>""")
        prefix = f"https://cdn.test/h5/{self.publisher.group}/images/"
        self.assertEqual(html.count(prefix), 2)
        self.assertIn('" / "', html)
        self.assertEqual(self.cos.content(prefix + "movie.mp4")[1], "video/mp4")
        self.assertEqual(sum("/images/" in k for k in self.cos.objects), 3)
        raw = re.search(r"data:application/json;base64,([^\"']+)", html)[1]
        target = json.loads(base64.b64decode(raw))["reports"][0]["file"]
        self.assertEqual(target, "/api/tools/h5/" + self.publisher.slugs[self.root / "chapter.html"])
        script = next(data.decode() for data, mime in self.cos.objects.values() if mime == "text/javascript")
        self.assertIn(target, script)
        self.assertIn("data:application/json;base64,", script)

    def test_large_data_script_and_inline_media_fit_small_page(self):
        script = 'const data="' + "a" * 1_100_000 + '";'
        html = self.publish('<img src="data:image/png;base64,eA==">' * 2
                            + f"<script>{script}</script><script>use(data)</script>")
        self.assertEqual(len(self.cos.objects), 2)
        self.assertLess(len(html), 1000)
        self.assertIn('</script><script>use(data)</script>', html)
        self.assertEqual(self.cos.content(re.search(r'<script src="([^"]+)"', html)[1]),
                         (script.encode(), "text/javascript"))

    def test_missing_and_outside_block_before_any_upload(self):
        self.write("../outside.pdf", "private")
        self.write("ok.png", b"ok")
        with self.assertRaisesRegex(ValueError, "missing.html"):
            self.publish('<a href="../outside.pdf"><a href="missing.html"><img src="ok.png">')
        self.assertEqual(len(self.publisher.bundle.missing), 2)
        self.assertFalse(self.cos.objects)
        self.db.add_h5_page.assert_not_called()

    def test_local_base_file_url_and_remote_base(self):
        image = self.write("media/截图.png", b"image")
        self.write("media/remote.htm", '<base href="https://other.test/"><img src="other.png">')
        html = self.publish(f'<base href="media/"><img src="截图.png"><img src="{image.as_uri()}">'
                            '<a href="remote.htm#top">remote</a>')
        self.assertEqual(len(self.cos.objects), 1)
        self.assertEqual(html.count("https://cdn.test/"), 2)
        self.assertIn('href=""', html)
        self.assertIn('src="other.png"', self.page("media/remote.htm"))

    def test_cancellation_after_saving_rolls_back_only_created_pages(self):
        self.write("child.html", "child")
        bundle = H5Bundle(self.write("entry.html", '<a href="child.html">child</a>'))

        def cancel_at_end(message, count, total):
            if count == total:
                raise InterruptedError()

        with self.assertRaises(InterruptedError):
            H5Publisher(bundle, self.db, None, cancel_at_end).publish()
        self.assertEqual([call.args[0] for call in self.db.delete_h5_page.call_args_list], [2, 1])

    def test_small_site_without_cos_embeds_dependencies(self):
        self.write("child.html", '<img src="pic.png">')
        self.write("pic.png", b"img")
        bundle = H5Bundle(self.write("entry.html", '<a href="child.html">child</a>'))
        self.publisher = H5Publisher(bundle, self.db, None)
        self.publisher.publish()
        self.assertIn("data:image/png;base64,aW1n", self.page("child.html"))

    def test_failed_upload_and_page_rollback(self):
        self.write("pic.png", b"content")
        with patch.object(self.cos, "upload_file", return_value=CosResult(False, "offline")):
            with self.assertRaisesRegex(RuntimeError, "offline"):
                self.publish('<img src="pic.png">')
        self.db.add_h5_page.assert_not_called()
        self.write("child.html", "child")
        self.db.add_h5_page.side_effect = [12, RuntimeError("DB failure")]
        with self.assertRaisesRegex(RuntimeError, "DB failure"):
            self.publish('<a href="child.html">child</a>')
        self.db.delete_h5_page.assert_called_once_with(12)

    def test_single_page_conflict_reuse_and_gbk(self):
        self.write("photo.png", b"image")
        bundle = H5Bundle(self.write("Demo 01.html", '<title>页面</title><img src="photo.png">'.encode("gbk")))
        self.db.add_h5_page.side_effect = [ApiConflict("409"), 1, 2]
        url = H5Publisher(bundle, self.db, self.cos).publish()
        self.assertEqual(url, "https://blog.test/api/tools/h5/demo-01-2")
        self.assertEqual(bundle.title, "页面")
        publisher = H5Publisher(bundle, self.db, self.cos)
        publisher.publish()
        self.assertEqual((publisher.uploaded, publisher.reused), (0, 1))

    def test_selection_preserves_shared_files_and_prunes_cycles(self):
        shared = self.write("shared.png", b"shared")
        a = self.write("a.html", '<img src="shared.png"><iframe src="child.html"></iframe>')
        b = self.write("b.html", '<img src="shared.png"><a href="entry.html">home</a>')
        child = self.write("child.html", '<a href="a.html">cycle</a><img src="private.png">')
        self.write("private.png", b"private")
        entry = self.write("entry.html", '<a href="a.html">A</a><a href="b.html">B</a>')
        selection = H5Selection(H5Bundle(entry))
        selection.check(a, False)
        self.assertEqual(set(selection.selected.pages), {entry, b})
        self.assertEqual(selection.selected.assets, [shared])
        selection.check(shared, False)
        self.assertEqual(selection.selected.resource_count, 0)
        selection.check(shared, True)
        self.assertNotIn(a, selection.active)
        selection.entry_only()
        self.assertEqual(selection.selected.pages, [entry])
        selection.check(child, True)
        self.assertEqual(set(selection.selected.pages), {entry, a, child})
        self.assertEqual(selection.selected.resource_count, 2)
        selection.select_all()
        self.assertEqual(len(selection.selected.pages), 4)

    def test_exclusions_apply_to_inline_dynamic_and_nested_assets(self):
        self.write("media/1.jpg", b"one")
        two = self.write("media/2.jpg", b"two")
        self.write("layout.css", "a{background:url(private.png)}")
        private = self.write("private.png", b"private")
        self.write("data.json", '{"target":"other.html","picture":"private.png"}')
        other = self.write("other.html", "private page")
        entry = self.write("entry.html", '<link href="layout.css"><img src="data:image/png;base64,eA==">'
                           '<script>fetch("data.json"); img.src="media/"+i+".jpg"</script>'
                           '<script>const secret="' + "z" * 300000 + '"</script>')
        selection = H5Selection(H5Bundle(entry))
        self.assertEqual(len(selection.bundle.inline), 2)
        for item in [other, private, two, *selection.bundle.inline]:
            selection.check(item, False)
        self.assertEqual(selection.selected.resource_count, 3)
        self.publisher = H5Publisher(selection.selected, self.db, self.cos)
        self.publisher.publish()
        self.assertEqual(len(self.pages), 1)
        self.assertEqual(len(self.cos.objects), 3)
        self.assertTrue(any(key.endswith("/media/1.jpg") for key in self.cos.objects))
        self.assertNotIn("eA==", self.page("entry.html"))
        self.assertIn("<script></script>", self.page("entry.html"))
        self.assertNotIn("secret", self.page("entry.html"))
        for data, _ in self.cos.objects.values():
            self.assertNotIn(b"private", data)
            self.assertNotIn(b"other.html", data)
        selection.check(self.root / "media", False)
        self.assertFalse(selection.selected.directories)
        selection.check(self.root / "media", True)
        self.assertEqual(len(selection.selected.directories[self.root / "media"]), 2)

    def test_missing_dependency_only_blocks_selected_branch(self):
        app = QApplication.instance() or QApplication([])
        bad = self.write("bad.html", '<img src="missing.png">')
        entry = self.write("entry.html", '<a href="bad.html">Bad</a>')
        dialog = H5TreeDialog(None, H5Selection(H5Bundle(entry)))
        self.addCleanup(dialog.deleteLater)
        self.assertFalse(dialog.confirm.isEnabled())
        dialog.search.setText("missing.png")
        self.assertFalse(dialog.items[bad].isHidden())
        self.assertTrue(dialog.items[bad].isExpanded())
        dialog.search.clear()
        dialog.items[bad].setCheckState(0, Qt.Unchecked)
        self.assertTrue(dialog.confirm.isEnabled())
        self.assertFalse(dialog.selection.selected.missing)
        H5Publisher(dialog.selection.selected, self.db, None).publish()
        self.assertNotIn("bad.html", self.pages["entry"])
        dialog._all()
        self.assertFalse(dialog.confirm.isEnabled())
        app.processEvents()

    @patch("app.widgets.h5_import.get_cos_client")
    @patch("app.widgets.h5_import.QFileDialog.getOpenFileName")
    def test_real_tree_counts_match_confirmed_upload(self, choose, client):
        app = QApplication.instance() or QApplication([])
        self.db.get_recent_tools.return_value = []
        tab = ToolTab(self.db)
        self.addCleanup(tab.deleteLater)
        shared = self.write("shared.png", b"shared")
        self.write("extra.mp4", b"video")
        child = self.write("child.html", '<img src="shared.png"><video src="extra.mp4">')
        entry = self.write("entry.html", '<a href="child.html">Child</a><img src="shared.png">')
        choose.return_value = str(entry), ""
        client.return_value = self.cos

        def review(dialog):
            self.assertIn("H5  2 / 2", dialog.counts.text())
            self.assertIn("资源  2 / 2", dialog.counts.text())
            dialog.items[child].setCheckState(0, Qt.Unchecked)
            self.assertIn("H5  1 / 2", dialog.counts.text())
            self.assertIn("资源  1 / 2", dialog.counts.text())
            dialog.items[shared].setCheckState(0, Qt.Unchecked)
            self.assertIn("资源  0 / 2", dialog.counts.text())
            copies = [item for item, node in dialog.rows if node == shared]
            self.assertEqual([row.checkState(0) for row in copies], [Qt.Unchecked] * 2)
            dialog.items[shared].setCheckState(0, Qt.Checked)
            client.assert_not_called()
            self.db.add_h5_page.assert_not_called()
            self.assertFalse(self.cos.objects)
            dialog.confirm.click()
            return dialog.result()

        with patch.object(H5TreeDialog, "exec", review), patch(
            "app.widgets.h5_import.QMessageBox.critical", side_effect=AssertionError
        ):
            tab._browse_h5()
        self.assertEqual(len(self.cos.objects), 1)
        self.assertEqual(len(self.pages), 1)
        self.assertNotIn("child.html", self.pages["entry"])
        self.assertIn("shared.png", self.pages["entry"])
        app.processEvents()

    @patch("app.widgets.h5_import.get_cos_client")
    @patch("app.widgets.h5_import._confirm_upload")
    @patch("app.widgets.h5_import.QFileDialog.getOpenFileName")
    def test_tool_form_saves_one_entry_only_after_confirmation(self, choose, confirm, client):
        app = QApplication.instance() or QApplication([])
        self.db.get_recent_tools.return_value = []
        tab = ToolTab(self.db)
        self.addCleanup(tab.deleteLater)
        self.write("child.html", '<img src="icon.png">')
        self.write("icon.png", b"img")
        entry = self.write("entry.html", '<title>示例</title><a href="child.html">Go</a>')
        choose.return_value = str(entry), ""
        client.return_value = self.cos
        confirm.return_value = False
        tab._browse_h5()
        client.assert_not_called()
        self.assertFalse(self.cos.objects)
        self.assertFalse(self.pages)
        confirm.return_value = True
        tab._browse_h5()
        self.assertEqual(tab.name_input.text(), "示例")
        self.assertEqual(len(self.pages), 2)
        self.assertTrue(tab.url_input.text().startswith("https://blog.test/api/tools/h5/"))
        self.db.add_tool.assert_not_called()
        tab.submit_btn.click()
        self.db.add_tool.assert_called_once()
        self.assertTrue(self.db.add_tool.call_args.args[2].endswith("-entry.html"))
        app.processEvents()
