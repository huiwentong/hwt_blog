"""Publish standalone dated pages to the Focus archive."""
import re

from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDateEdit, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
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
        self.title.setText(DATE.sub("", title).strip(" -_｜|·:：/"))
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
        self.status.setText(f"已发布 {day}，编号 {page['id']}")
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
        self.feedback.setText(f"共 {len(pages)} 篇，双击打开页面")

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
