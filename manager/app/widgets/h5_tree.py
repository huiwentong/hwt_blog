"""Review page dependencies before publishing a tool."""
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from app.h5_selection import H5Selection


def _format_size(size):
    if size >= 1048576:
        return f"{size / 1048576:.1f} MB"
    if size >= 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size} B"


class H5TreeDialog(QDialog):
    def __init__(self, parent, selection: H5Selection):
        super().__init__(parent)
        self.selection = selection
        self.bundle = selection.bundle
        self.setWindowTitle("选择要上传的 H5 和依赖资源")
        self.resize(880, 670)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self.counts = QLabel()
        self.counts.setProperty("cssClass", "heading")
        layout.addWidget(self.counts)
        instructions = QLabel("入口页必选。勾选下级会补齐引用路径，取消页面会移除其独用的依赖。手动取消共享文件对所有页面生效。")
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        controls = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索文件名或相对路径")
        self.search.setClearButtonEnabled(True)
        controls.addWidget(self.search, 1)
        for label, action in (("全选", self._all), ("仅入口及其资源", self._entry),
                              ("展开全部", self._expand), ("收起分支", self._collapse)):
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.clicked.connect(action)
            controls.addWidget(button)
        layout.addLayout(controls)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["H5 依赖树", "类型", "引用情况", "源文件大小"])
        self.tree.setUniformRowHeights(True)
        self.tree.setTextElideMode(Qt.ElideMiddle)
        self.tree.setIndentation(20)
        self.tree.setStyleSheet("""
            QTreeWidget { background: #0f0f1a; border: 1px solid #2d2d50;
                          border-radius: 4px; font-size: 13px; }
            QTreeWidget::item { height: 28px; }
            QTreeWidget::item:selected { background: #273050; color: #ffffff; }
            QTreeWidget::item:hover { background: #202039; }
            QTreeWidget::indicator { width: 15px; height: 15px; }
            QTreeWidget::indicator:unchecked {
                background: #151629; border: 1px solid #777d97; border-radius: 2px;
            }
            QTreeWidget::indicator:unchecked:hover { border-color: #00ff41; }
        """)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col, size in ((1, 100), (2, 130), (3, 112)):
            header.resizeSection(col, size)
        layout.addWidget(self.tree, 1)
        self.items = {}
        self.rows = []
        self._populate()
        self.tree.itemChanged.connect(self._changed)
        self.search.textChanged.connect(self._filter)
        self._collapse()

        self.notice = QLabel()
        self.notice.setTextFormat(Qt.PlainText)
        self.notice.setWordWrap(True)
        self.notice.setStyleSheet("color: #ffb547;")
        layout.addWidget(self.notice)
        footer = QHBoxLayout()
        hint = QLabel("确认后所选内容会公开。COS 已有文件会复用，上传中断后已传资源会保留。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #a3a8b9; font-size: 12px")
        footer.addWidget(hint, 1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.confirm = QPushButton("确认上传")
        self.confirm.setProperty("cssClass", "primary")
        self.confirm.clicked.connect(self.accept)
        for button in (cancel, self.confirm):
            button.setAutoDefault(False)
            footer.addWidget(button)
        layout.addLayout(footer)
        self._refresh()

    def _name(self, node):
        if isinstance(node, str):
            return f"内嵌资源 · {node[:10]}{Path(node).suffix}"
        return node.relative_to(self.bundle.root).as_posix()

    def _populate(self):
        # Expand each file once. Shared resources also have synchronized leaf rows
        # beside their other owners. Back-links never duplicate whole page branches.
        model = self.selection
        self.sizes = {p: p.stat().st_size for p in self.bundle.pages + self.bundle.assets}
        self.sizes.update({key: len(data) for key, data in self.bundle.inline.items()})
        for node, parent in model.parents.items():
            row = self._add(node, parent)
            self.items[node] = row
            source = self.bundle.sources.get(node)
            if source:
                for missing in sorted(source.missing):
                    issue = QTreeWidgetItem(row, [missing.split(" → ", 1)[-1], "缺失"])
                    issue.setForeground(0, QColor("#ffab00"))
                    issue.setToolTip(0, missing)
                    self.rows.append((issue, None))
            for target in model.children.get(node, ()):
                if target not in model.pages and model.parents[target] != node:
                    self._add(target, node)

    def _add(self, node, parent):
        owners = self.selection.owners[node]
        kind = Path(node).suffix[1:].upper()
        state = f"{len(owners)} 处共用" if len(owners) > 1 else ""
        if node in self.selection.pages:
            kind = "H5"
        if node == self.bundle.entry:
            state = "入口 · 必选"
        if node in self.bundle.directories:
            kind = "动态目录"
        name = self._name(node)
        size = _format_size(self.sizes[node]) if node in self.sizes else ""
        row = QTreeWidgetItem(self.items.get(parent, self.tree), [name, kind, state, size])
        row.setData(0, Qt.UserRole, node)
        row.setTextAlignment(3, Qt.AlignRight | Qt.AlignVCenter)
        tip = name
        if owners:
            tip += "\n\n引用自\n" + "\n".join(sorted(map(self._name, owners)))
        row.setToolTip(0, tip)
        row.setToolTip(2, tip)
        if node == self.bundle.entry:
            row.setFlags(row.flags() & ~Qt.ItemIsUserCheckable)
        if kind == "H5":
            row.setForeground(1, QColor("#40e986"))
        self.rows.append((row, node))
        return row

    def _changed(self, item, column):
        node = item.data(0, Qt.UserRole)
        if column == 0 and node is not None:
            self.selection.check(node, item.checkState(0) == Qt.Checked)
            self._refresh()

    def _all(self):
        self.selection.select_all()
        self._refresh()

    def _entry(self):
        self.selection.entry_only()
        self._refresh()

    def _expand(self):
        self.tree.expandAll()

    def _collapse(self):
        self.tree.collapseAll()
        self.items[self.bundle.entry].setExpanded(True)

    def _filter(self, text):
        query = text.strip().casefold()
        for row, _ in self.rows:
            row.setHidden(bool(query))
        if not query:
            return
        for row, _ in self.rows:
            if query in row.text(0).casefold():
                row.setHidden(False)
                ancestor = row.parent()
                while ancestor:
                    ancestor.setHidden(False)
                    ancestor.setExpanded(True)
                    ancestor = ancestor.parent()

    def _refresh(self):
        selected = self.selection.selected
        with QSignalBlocker(self.tree):
            for row, node in self.rows:
                if node is None:
                    continue
                checked = node in self.selection.active
                state = Qt.Checked if checked else Qt.Unchecked
                if node in self.bundle.directories:
                    total = len(self.bundle.directories[node])
                    kept = len(selected.directories.get(node, ()))
                    if 0 < kept < total:
                        state = Qt.PartiallyChecked
                    row.setText(2, f"{kept} / {total} 个文件")
                row.setCheckState(0, state)
        size = sum(self.sizes[node] for node in [*selected.assets, *selected.inline])
        self.counts.setText(
            f"待上传    H5  {len(selected.pages)} / {len(self.bundle.pages)}       "
            f"资源  {selected.resource_count} / {self.bundle.resource_count}   （已去重）     "
            f"资源大小  {_format_size(size)}"
        )
        missing = sorted(selected.missing)
        self.confirm.setEnabled(not missing)
        if missing:
            self.notice.setText(f"所选内容有 {len(missing)} 个依赖缺失或超出入口目录。请取消相关项或修复后重扫。\n{missing[0]}")
        elif self.selection.excluded:
            self.notice.setText("未选中的页面和资源不会上传。手动排除样式、脚本或媒体可能影响页面显示和交互。")
        else:
            self.notice.clear()
        self.notice.setVisible(bool(self.notice.text()))
