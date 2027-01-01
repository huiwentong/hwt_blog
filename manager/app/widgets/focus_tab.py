"""Publish standalone dated pages to the Focus archive."""
import re
from html.parser import HTMLParser

from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDateEdit, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.widgets.h5_import import choose_h5

DATE = re.compile(r"(?<!\d)(\d{4})[-_./年]?(\d{1,2})[-_./月]?(\d{1,2})日?(?!\d)")


def detect_date(*texts):
    for text in texts:
        for match in DATE.finditer(text):
            day = QDate(*map(int, match.groups()))
            if day.isValid():
                return day
    return QDate.currentDate()


def clean_subtitle(text):
    text = re.sub(r"\.html?$", "", text.strip(), flags=re.I)
    text = " ".join(DATE.sub(" ", text).split()).strip(" -_｜|·:：/，。—")
    return text[:79] + "…" if len(text) > 80 else text


class SubtitleParser(HTMLParser):
    """Collect short text candidates without loading or executing the page."""
    ignored = {"script", "style", "template", "svg", "noscript", "nav", "footer"}
    blocks = {"title", "h1", "h2", "p"}

    def __init__(self):
        super().__init__()
        self.skip = []
        self.block = None
        self.parts = []
        self.candidates = {}

    def handle_starttag(self, tag, attrs):
        if tag in self.ignored:
            self.skip.append(tag)
        if self.skip:
            return
        if tag == "meta":
            attrs = dict(attrs)
            key = attrs.get("name") or attrs.get("property") or ""
            if key.lower() in ("description", "og:description"):
                self.record("description", attrs.get("content") or "")
        elif tag in self.blocks:
            self.finish_block()
            self.block = tag
        elif tag == "br" and self.block:
            self.parts.append(" ")

    def handle_data(self, data):
        if self.skip:
            return
        if self.block:
            self.parts.append(data)
        elif data.strip() and "body" not in self.candidates:
            self.record("body", data)

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
        elif tag == self.block:
            self.finish_block()

    def finish_block(self):
        if self.block:
            self.record(self.block, "".join(self.parts))
            self.parts.clear()
            self.block = None

    def record(self, key, text):
        value = clean_subtitle(text)
        if value and value not in {"社会关注", "社会热点", "未命名", "Untitled"}:
            self.candidates.setdefault(key, value)


def extract_subtitle(content, name):
    parser = SubtitleParser()
    parser.feed(content)
    parser.close()
    parser.finish_block()
    for key in ("description", "h1", "title", "h2", "p", "body"):
        if key in parser.candidates:
            return parser.candidates[key]
    return clean_subtitle(name)


class FocusTab(QWidget):
    def __init__(self, db_manager):
        super().__init__()
        self.db = db_manager
        self.content = ""
        layout = QVBoxLayout(self)
        browse = QPushButton("选择静态 H5 文件并扫描媒体")
        browse.clicked.connect(self._browse)
        layout.addWidget(browse)
        self.status = QLabel("从文件名或网页标题识别日期，未识别时默认今天。提交前可调整。")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        row.addWidget(QLabel("关注日期"))
        self.date = QDateEdit(QDate.currentDate())
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("yyyy-MM-dd")
        row.addWidget(self.date)
        self.title = QLineEdit()
        self.title.setMaxLength(200)
        self.title.setPlaceholderText("副标题（可选）")
        row.addWidget(self.title, 1)
        self.submit = QPushButton("提交社会关注")
        self.submit.setProperty("cssClass", "primary")
        self.submit.setEnabled(False)
        self.submit.clicked.connect(self._submit)
        row.addWidget(self.submit)
        layout.addLayout(row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["编号", "日期", "副标题"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(1, 160)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.cellDoubleClicked.connect(self._open)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.table)
        actions = QHBoxLayout()
        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        actions.addWidget(self.feedback, 1)
        for text, callback in [("刷新列表", self._refresh), ("打开页面", self._open), ("删除选中页", self._delete)]:
            button = QPushButton(text)
            button.clicked.connect(callback)
            actions.addWidget(button)
        layout.addLayout(actions)
        self._refresh()

    def _browse(self):
        result = choose_h5(self, self.status)
        if not result:
            return
        name, title, self.content = result
        self.date.setDate(detect_date(name, title))
        self.title.setText(extract_subtitle(self.content, name))
        self.status.setText(f"✓ 静态 H5 添加成功，待提交。{self.status.text()}")
        self.feedback.setText(f"待提交文件：{name}")
        self.submit.setEnabled(bool(self.content.strip()))

    def _submit(self):
        day = self.date.date().toString("yyyy-MM-dd")
        try:
            page = self.db.add_focus(day, self.title.text().strip(), self.content)
        except Exception as exc:
            QMessageBox.critical(self, "发布失败", str(exc))
            return
        self.content = ""
        self.title.clear()
        self.submit.setEnabled(False)
        self.status.setText(f"✓ 社会关注发布成功，{day}，编号 {page['id']}")
        self._refresh()

    def _refresh(self):
        try:
            pages = self.db.get_focus()
        except Exception as exc:
            self.feedback.setText(f"获取社会关注列表失败：{exc}")
            return
        self.table.setRowCount(len(pages))
        for row, page in enumerate(pages):
            for col, key in enumerate(("id", "report_date", "title")):
                self.table.setItem(row, col, QTableWidgetItem(str(page[key])))
        self.feedback.setText(f"共 {len(pages)} 篇，双击打开页面，右键删除")

    def _show_context_menu(self, pos):
        item = self.table.itemAt(pos)
        if item is None:
            return
        self.table.selectRow(item.row())
        menu = QMenu(self)
        delete = menu.addAction("删除此页…")
        if menu.exec(self.table.viewport().mapToGlobal(pos)) == delete:
            self._delete()
        menu.deleteLater()

    def _open(self):
        row = self.table.currentRow()
        if row >= 0:
            page_id = self.table.item(row, 0).text()
            QDesktopServices.openUrl(QUrl(f"{self.db.base_url}/focus/{page_id}"))

    def _delete(self):
        row = self.table.currentRow()
        if row < 0:
            return
        page_id, day, title = (self.table.item(row, i).text() for i in range(3))
        if QMessageBox.question(self, "确认删除", f"永久删除 {day} {title}（编号 {page_id}）？",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            self.db.delete_focus(int(page_id))
        except Exception as exc:
            QMessageBox.critical(self, "删除失败", str(exc))
            return
        self._refresh()
