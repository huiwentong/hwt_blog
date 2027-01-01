import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QMessageBox

from app.widgets.focus_tab import FocusTab, extract_subtitle


class FocusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.db = Mock()
        self.db.get_focus.return_value = [
            dict(id=i, report_date="2027-01-01", title=str(i)) for i in (12, 23)
        ]
        self.tab = FocusTab(self.db)
        self.addCleanup(self.tab.deleteLater)

    def test_subtitle_sources(self):
        name = "2027-01-01"
        for html, expected in [
            ('<meta name="description" content="A &amp; B"><h1>C</h1>', "A & B"),
            ("<title>2027-01-01.html</title><h1>今日<b>热点</b></h1>", "今日热点"),
            ("<style>css</style><script>js</script><p>新闻  摘要</p>", "新闻 摘要"),
            ("<div>正文</div>", "正文"),
            ("<title>2027-01-01.html</title>", ""),
            ("<p>" + "长" * 100 + "</p>", "长" * 79 + "…"),
        ]:
            with self.subTest(html=html):
                self.assertEqual(extract_subtitle(html, name), expected)

    @patch("app.widgets.focus_tab.choose_h5")
    def test_import_then_publish(self, choose):
        html = "<title>2027-01-01.html</title><p>摘要</p>"
        choose.return_value = ("report", "2027-01-01.html", html)
        self.tab.status.setText("1 个上传失败")
        self.tab._browse()
        self.assertEqual(self.tab.title.text(), "摘要")
        self.assertIn("添加成功，待提交", self.tab.status.text())
        self.assertIn("1 个上传失败", self.tab.status.text())
        self.db.add_focus.assert_not_called()
        self.tab.title.setText("修改")
        self.db.add_focus.return_value = {"id": 42}
        self.tab.submit.click()
        self.db.add_focus.assert_called_once_with("2027-01-01", "修改", html)
        self.assertIn("发布成功", self.tab.status.text())
        self.assertFalse(self.tab.submit.isEnabled())

    @patch("app.widgets.focus_tab.QMessageBox.question")
    @patch("app.widgets.focus_tab.QMenu")
    def test_delete_clicked_row(self, menu, confirm):
        menu.return_value.exec.return_value = menu.return_value.addAction.return_value
        table = self.tab.table
        table.selectRow(0)
        self.tab._show_context_menu(QPoint(-1, -1))
        menu.assert_not_called()
        pos = table.visualItemRect(table.item(1, 0)).center()
        confirm.return_value = QMessageBox.No
        self.tab._show_context_menu(pos)
        self.db.delete_focus.assert_not_called()
        table.selectRow(0)
        confirm.return_value = QMessageBox.Yes
        self.tab._show_context_menu(pos)
        self.db.delete_focus.assert_called_once_with(23)
        self.assertEqual(self.db.get_focus.call_count, 2)
