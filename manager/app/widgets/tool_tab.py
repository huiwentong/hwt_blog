"""Tool management tab."""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QTextEdit, QComboBox, QPushButton,
    QGroupBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QSplitter, QMessageBox, QMenu,
)
from PySide6.QtCore import Qt
from app.convert_h5 import convert_h5, upload_and_replace_media
from app.cos.media_upload import get_cos_client, upload_media_file
from app.validation import validate_tool
from app.db_manager import DbManager
import re
import os

TOOL_CATEGORIES = [
    "自动识别", "视觉设计", "外包协作", "视频剪辑", "发布与渲染", "钉钉集成",
    "实用工具", "开发工具", "设计", "数据库", "网络",
]
ICONS = ["🔧", "📝", "📸", "🎨", "📋", "🗄️", "🌐", "⚙️", "🛠️", "🧰"]


class ToolTab(QWidget):
    def __init__(self, db_manager: DbManager, parent=None):
        super().__init__(parent)
        self.db = db_manager
        self._setup_ui()
        self._refresh_table()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)

        form_group = QGroupBox("🔧  添加新工具")
        form_layout = QVBoxLayout()

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("工具名称（必填）")

        self.desc_input = QTextEdit()
        self.desc_input.setPlaceholderText("工具描述（必填）")
        self.desc_input.setMaximumHeight(80)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("工具链接 URL（必填）")

        h5_row = QHBoxLayout()
        self.h5_browse_btn = QPushButton("(H5) 选择静态h5文件...")
        self.h5_browse_btn.clicked.connect(self._browse_h5)
        self.h5_status_label = QLabel("")
        h5_row.addWidget(self.h5_browse_btn)
        h5_row.addWidget(self.h5_status_label, 1)
        form_layout.addLayout(h5_row)

        row = QHBoxLayout()
        row.addWidget(QLabel("图标:"))
        self.icon_combo = QComboBox()
        self.icon_combo.addItems(ICONS)
        row.addWidget(self.icon_combo)
        row.addSpacing(20)
        row.addWidget(QLabel("主题（可输入）:"))
        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        self.category_combo.setInsertPolicy(QComboBox.NoInsert)
        self.category_combo.lineEdit().setMaxLength(50)
        self.category_combo.addItems(TOOL_CATEGORIES)
        row.addWidget(self.category_combo)
        row.addStretch()
        form_layout.addWidget(self.name_input)
        form_layout.addWidget(QLabel("描述:"))
        form_layout.addWidget(self.desc_input)
        form_layout.addWidget(self.url_input)
        form_layout.addLayout(row)

        self.feedback_label = QLabel()
        self.feedback_label.setWordWrap(True)
        form_layout.addWidget(self.feedback_label)

        btn_row = QHBoxLayout()
        self.submit_btn = QPushButton("$ 提交工具")
        self.submit_btn.setProperty("cssClass", "primary")
        self.submit_btn.clicked.connect(self._submit)
        self.clear_btn = QPushButton("清空表单")
        self.clear_btn.clicked.connect(self._clear_form)
        btn_row.addStretch()
        btn_row.addWidget(self.clear_btn)
        btn_row.addWidget(self.submit_btn)
        form_layout.addLayout(btn_row)
        form_group.setLayout(form_layout)

        table_group = QGroupBox("📋  已有工具（右键删除）")
        table_layout = QVBoxLayout()

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "名称", "分类", "图标", "链接"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        table_layout.addWidget(self.table)

        refresh_btn = QPushButton("⟳ 刷新列表")
        refresh_btn.clicked.connect(self._refresh_table)
        table_layout.addWidget(refresh_btn)
        table_group.setLayout(table_layout)

        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(form_group)
        splitter.addWidget(table_group)
        splitter.setSizes([300, 250])
        main_layout.addWidget(splitter)

    def _slugify(self, name: str) -> str:
        s = name.lower()
        s = re.sub(r"[^\w\s-]", "", s)
        s = re.sub(r"[\s_]+", "-", s)
        s = s.strip("-")
        return s if s else "h5-page"

    def _read_h5_text(self, file_path: str):
        """Read the H5 file trying several common encodings."""
        for enc in ("utf-8", "utf-8-sig", "gbk"):
            try:
                with open(file_path, "r", encoding=enc) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
            except Exception as e:
                QMessageBox.critical(self, "读取失败", f"无法读取文件: {e}")
                return None
        QMessageBox.critical(self, "读取失败", "无法识别文件编码（请另存为 UTF-8 后重试）")
        return None

    def _save_h5_page(self, slug: str, html_content: str) -> str:
        """Insert the H5 page, appending a numeric suffix if the slug exists."""
        try:
            self.db.add_h5_page(slug, html_content)
            return slug
        except ValueError:
            idx = 2
            while True:
                new_slug = f"{slug}-{idx}"
                try:
                    self.db.add_h5_page(new_slug, html_content)
                    return new_slug
                except ValueError:
                    idx += 1

    def _browse_h5(self):
        from PySide6.QtWidgets import QFileDialog, QApplication
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择静态H5文件", "",
            "HTML 文件 (*.html *.htm);;所有文件(*.*)",
        )
        if not file_path:
            return

        html_content = self._read_h5_text(file_path)
        if html_content is None:
            return

        base_name = os.path.splitext(os.path.basename(file_path))[0]
        slug = self._slugify(base_name)

        # 1) OSS 必须先可用，否则明确提示，不再静默改用 base64 内嵌
        try:
            cos = get_cos_client()
        except Exception as exc:
            msg = (
                "腾讯云 OSS 未配置，无法上传 H5 中的图片/视频。\n\n"
                f"缺少配置文件或配置无效：manager/app/cos/config.json\n"
                "请创建该文件（内容如下）后重试：\n"
                '{\n  "SecretId": "你的SecretId",\n  "SecretKey": "你的SecretKey"\n}\n\n'
                f"详细错误：{type(exc).__name__}: {exc}"
            )
            reply = QMessageBox.question(
                self, "OSS 未配置",
                msg + "\n\n是否仍要以 base64 内嵌方式保存该 H5（不推荐）？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                self.h5_status_label.setText(
                    "<span style='color:#ff1744'>H5 导入已取消：OSS 未配置</span>"
                )
                return
            try:
                html_content = convert_h5(file_path)
            except Exception as conv_exc:
                QMessageBox.critical(self, "处理失败", f"无法处理 H5 文件: {conv_exc}")
                return
            stats = {"uploaded": 0, "failed": [], "missing": []}
        else:
            # 2) 上传 H5 内全部媒体（与文章 markdown 上传共用同一套 OSS 工具）
            QApplication.setOverrideCursor(Qt.WaitCursor)
            self.h5_status_label.setText("正在上传图片/视频到 OSS，请稍候...")
            QApplication.processEvents()
            try:
                html_content, stats = upload_and_replace_media(
                    html_content,
                    os.path.dirname(file_path),
                    upload_fn=lambda p: upload_media_file(p, cos),
                )
            finally:
                QApplication.restoreOverrideCursor()

        title_match = re.search(r"<title[^>]*>(.*?)</title>", html_content, re.IGNORECASE | re.DOTALL)
        page_title = base_name
        if title_match and title_match.group(1).strip():
            page_title = title_match.group(1).strip()

        try:
            saved_slug = self._save_h5_page(slug, html_content)
        except Exception as e:
            QMessageBox.critical(self, "保存失败", f"H5页面保存失败: {e}")
            return

        self.name_input.setText(page_title)
        self.desc_input.setPlainText(f"静态H5页面: {base_name}")
        self.url_input.setText(f"https://hwthuiwentong.com/api/tools/h5/{saved_slug}")

        uploaded = stats.get("uploaded", 0)
        failed = stats.get("failed", [])
        missing = stats.get("missing", [])
        parts = [f"已上传 {uploaded} 个媒体到 OSS"]
        if failed:
            parts.append(f"{len(failed)} 个上传失败（保留原引用）")
        if missing:
            parts.append(f"{len(missing)} 个本地文件缺失（保留原引用）")
        summary = f"H5页已保存，slug={saved_slug}；" + "，".join(parts)
        if failed:
            summary += "。失败示例：" + "；".join(failed[:3])
        color = "#ffab00" if (failed or missing) else "#00ff41"
        self.h5_status_label.setText(f"<span style='color:{color}'>{summary}</span>")

        if failed:
            QMessageBox.warning(
                self, "部分媒体上传失败",
                "以下引用未能上传到 OSS，页面中保留了原链接：\n\n"
                + "\n".join(failed[:10]),
            )

    def _show_context_menu(self, pos):
        item = self.table.itemAt(pos)
        if not item:
            return
        row = item.row()
        id_item = self.table.item(row, 0)
        if not id_item:
            return
        record_id = int(id_item.text())
        name_item = self.table.item(row, 1)
        name = name_item.text() if name_item else ""

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #1a1a2e; color: #d1d5db;
                    border: 1px solid #ff1744; border-radius: 4px; padding: 4px; }
            QMenu::item { padding: 6px 24px; border-radius: 2px; }
            QMenu::item:selected { background-color: #ff1744; color: #ffffff; }
        """)
        delete_action = menu.addAction("删除工具")
        action = menu.exec(self.table.viewport().mapToGlobal(pos))

        if action == delete_action:
            reply = QMessageBox.question(
                self, "确认删除",
                f"确定要删除工具 \u201c{name}\u201d (ID: {record_id}) 吗？\n此操作不可撤销。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                try:
                    self.db.delete_tool(record_id)
                    self._refresh_table()
                    QMessageBox.information(self, "完成", "工具已删除。")
                except Exception as e:
                    QMessageBox.critical(self, "错误", f"删除失败: {e}")
    def _submit(self):
        name = self.name_input.text().strip()
        desc = self.desc_input.toPlainText().strip()
        url = self.url_input.text().strip()
        category = self.category_combo.currentText().strip()
        icon = self.icon_combo.currentText()

        result = validate_tool(name, desc, url, category)

        parts = []
        if result.errors:
            for e in result.errors:
                parts.append(f"<span style='color:#ff1744'>✗ {e}</span>")
        if result.warnings:
            for w in result.warnings:
                parts.append(f"<span style='color:#ffab00'>⚠ {w}</span>")

        if result.errors:
            self.feedback_label.setText("<br>".join(parts))
            return

        try:
            self.db.add_tool(name, desc, url, category, icon)
            parts.append("<span style='color:#00ff41'>✓ 工具添加成功！</span>")
            self.feedback_label.setText("<br>".join(parts))
            self._clear_form()
            self._refresh_table()
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败: {e}")

    def _clear_form(self):
        self.name_input.clear()
        self.desc_input.clear()
        self.url_input.clear()
        self.icon_combo.setCurrentIndex(0)
        self.category_combo.setCurrentText(TOOL_CATEGORIES[0])
        self.feedback_label.clear()
        self.h5_status_label.clear()

    def _refresh_table(self):
        rows = self.db.get_recent_tools()
        for row in rows:
            topic = row["category"]
            if topic and self.category_combo.findText(topic) == -1:
                self.category_combo.addItem(topic)
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
            self.table.setItem(i, 1, QTableWidgetItem(row["name"]))
            self.table.setItem(i, 2, QTableWidgetItem(row["category"]))
            self.table.setItem(i, 3, QTableWidgetItem(row["icon"]))
            self.table.setItem(i, 4, QTableWidgetItem(row["url"]))
