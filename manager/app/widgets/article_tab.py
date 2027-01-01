"""Article management tab."""
import re
from dataclasses import replace
from html import escape
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QTextEdit, QComboBox, QPushButton,
    QGroupBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QSplitter, QMessageBox, QMenu,
)
from PySide6.QtCore import Qt

from app.article_seo import CATEGORIES, DESCRIPTION_LIMIT, ArticleDraft, prepare_article
from app.db_manager import DbManager
from app.validation import ValidationResult, validate_article


class ArticleTab(QWidget):
    def __init__(self, db_manager: DbManager, parent=None):
        super().__init__(parent)
        self.db = db_manager
        self._automatic = {}
        self._setup_ui()
        self._refresh_table()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)

        # ── Form ──
        form_group = QGroupBox("✏️  添加新文章")
        form_layout = QVBoxLayout()

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("文章标题（必填）")

        self.summary_input = QTextEdit()
        self.summary_input.setAcceptRichText(False)
        self.summary_input.setPlaceholderText(f"留空时提取正文首段，主站使用前 {DESCRIPTION_LIMIT} 字作为搜索描述")
        self.summary_input.setMaximumHeight(80)

        self.md_browse_btn = QPushButton("📂 选择 Markdown 文件...")
        self.md_browse_btn.clicked.connect(self._browse_md)
        self.seo_btn = QPushButton("SEO 检查")
        self.seo_btn.setToolTip("整理标题层级、补全空白字段并检查摘要和标签，不发布文章")
        self.seo_btn.clicked.connect(self._check_seo)

        self.content_input = QTextEdit()
        self.content_input.setAcceptRichText(False)
        self.content_input.setPlaceholderText("文章正文 Markdown（处理后自动填入，可手动编辑）")
        self.content_input.setMinimumHeight(200)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("分类:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems(CATEGORIES)
        self._category_selected = False
        self.category_combo.activated.connect(self._select_category)
        row1.addWidget(self.category_combo)
        row1.addSpacing(20)
        row1.addWidget(QLabel("标签:"))
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("逗号分隔，如 Rust,编程,教程")
        row1.addWidget(self.tags_input, 1)
        form_layout.addWidget(self.title_input)
        form_layout.addWidget(QLabel("摘要:"))
        form_layout.addWidget(self.summary_input)
        form_layout.addLayout(row1)
        form_layout.addWidget(QLabel("正文:"))
        md_row = QHBoxLayout()
        md_row.addWidget(self.md_browse_btn, 1)
        md_row.addWidget(self.seo_btn)
        form_layout.addLayout(md_row)
        form_layout.addWidget(self.content_input)

        self.feedback_label = QLabel()
        self.feedback_label.setWordWrap(True)
        self.feedback_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form_layout.addWidget(self.feedback_label)

        btn_row = QHBoxLayout()
        self.submit_btn = QPushButton("$ 提交文章")
        self.submit_btn.setProperty("cssClass", "primary")
        self.submit_btn.clicked.connect(self._submit)
        self.clear_btn = QPushButton("清空表单")
        self.clear_btn.clicked.connect(self._clear_form)
        btn_row.addStretch()
        btn_row.addWidget(self.clear_btn)
        btn_row.addWidget(self.submit_btn)
        form_layout.addLayout(btn_row)
        form_group.setLayout(form_layout)

        # ── Table ──
        table_group = QGroupBox("📋  最近文章（右键删除）")
        table_layout = QVBoxLayout()

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "标题", "分类", "标签", "浏览量", "创建时间"])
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
        splitter.setSizes([450, 250])
        main_layout.addWidget(splitter)

    def _show_context_menu(self, pos):
        item = self.table.itemAt(pos)
        if not item:
            return
        row = item.row()
        id_item = self.table.item(row, 0)
        if not id_item:
            return
        record_id = int(id_item.text())
        title_item = self.table.item(row, 1)
        title = title_item.text() if title_item else ""

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #1a1a2e; color: #d1d5db;
                    border: 1px solid #ff1744; border-radius: 4px; padding: 4px; }
            QMenu::item { padding: 6px 24px; border-radius: 2px; }
            QMenu::item:selected { background-color: #ff1744; color: #ffffff; }
        """)
        delete_action = menu.addAction("❌ 删除文章")
        action = menu.exec(self.table.viewport().mapToGlobal(pos))

        if action == delete_action:
            reply = QMessageBox.question(
                self, "确认删除",
                f"确定要删除文章 \"{title}\" (ID: {record_id}) 吗？\n此操作不可撤销。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                try:
                    self.db.delete_article(record_id)
                    self._refresh_table()
                    QMessageBox.information(self, "完成", "文章已删除。")
                except Exception as e:
                    QMessageBox.critical(self, "错误", f"删除失败: {e}")

    def _browse_md(self):
        """Open file dialog to select a Markdown file, process it, and fill the form."""
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择 Markdown 文件", "",
            "Markdown 文件 (*.md);;所有文件 (*)",
        )
        if not file_path:
            return

        self._process_md_file(file_path)

    def _process_md_file(self, md_path: str):
        """Read a Markdown file, upload local media to COS, and fill form fields."""
        import os
        md_dir = os.path.dirname(os.path.abspath(md_path))

        try:
            with open(md_path, "r", encoding="utf-8-sig") as f:
                md_content = f.read()
        except Exception as e:
            QMessageBox.critical(self, "读取失败", f"无法读取文件:\n{e}")
            return

        draft = self._prepare(md_content, filename=Path(md_path).stem)
        if draft is None:
            return
        self.feedback_label.setText(
            "<span style='color:#ffab00'>⏳ 正在扫描并上传本地媒体文件到 COS…</span>"
        )
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()

        draft = replace(draft, content=self._process_media_refs(draft.content, md_dir))
        self._fill_draft(draft)
        self._show_check(draft, "已导入，尚未发布")

    MEDIA_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp",
                        ".mp4", ".mkv", ".avi", ".mov", ".webm",
                        ".mp3", ".wav", ".flac"}

    def _process_media_refs(self, md_content: str, md_dir: str) -> str:
        """Find local media references in MD content, upload to COS, and replace paths."""
        import os

        replacements = {}

        # Pattern 1: Markdown images and links: [text](path) or ![alt](path)
        md_pattern = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")

        # Pattern 2: HTML tags with src attribute (img, video, audio, source)
        html_src = re.compile(
            r"<(?:img|video|audio|source)\s[^>]*src\s*=\s*[\"']([^\"']+)[\"']",
            re.IGNORECASE
        )

        candidate_paths = set()

        for match in md_pattern.finditer(md_content):
            p = match.group(2).strip()
            if p and not p.startswith(("http://", "https://", "data:", "#", "mailto:")):
                candidate_paths.add(p)

        for match in html_src.finditer(md_content):
            p = match.group(1).strip()
            if p and not p.startswith(("http://", "https://", "data:", "#")):
                candidate_paths.add(p)

        for rel_path in sorted(candidate_paths):
            resolved = self._resolve_media_path(rel_path, md_dir)
            if resolved and os.path.isfile(resolved):
                ext = os.path.splitext(resolved)[1].lower()
                if ext in self.MEDIA_EXTENSIONS:
                    cos_url = self._upload_single_to_cos(resolved)
                    if cos_url:
                        replacements[rel_path] = cos_url

        for old_path, new_url in sorted(replacements.items(), key=lambda x: -len(x[0])):
            md_content = md_content.replace(old_path, new_url)

        return md_content

    def _resolve_media_path(self, path: str, md_dir: str) -> str | None:
        """Resolve a potentially relative media path to an absolute file path."""
        import os

        path = path.replace("\\", "/")

        if os.path.isabs(path):
            return os.path.normpath(path)

        abs_path = os.path.normpath(os.path.join(md_dir, path))
        if os.path.isfile(abs_path):
            return abs_path

        return None

    def _upload_single_to_cos(self, file_path: str) -> str | None:
        """Upload a single media file to COS via the shared media uploader."""
        from app.cos.media_upload import upload_media_file
        return upload_media_file(file_path)

    def _select_category(self):
        self._category_selected = True

    def _prepare(self, content: str, *, filename: str = "") -> ArticleDraft | None:
        category = self.category_combo.currentText()
        if not self._category_selected and self.category_combo.currentIndex() == 0:
            category = ""  # Let the file supply the category before using the default.
        fields = dict(title=self.title_input.text(), summary=self.summary_input.toPlainText(),
                      category=category, tags=self.tags_input.text())
        # Replacing a file should replace its suggestions, but not manual edits.
        if filename:
            for key, previous in self._automatic.items():
                if fields[key] == previous and not (key == "category" and self._category_selected):
                    fields[key] = ""
        try:
            draft = prepare_article(**fields, content=content, filename=filename)
        except ValueError as exc:
            self.feedback_label.setText(f"<span style='color:#ff1744'>✗ {escape(str(exc))}</span>")
            return None
        if filename:
            self._automatic = {key: getattr(draft, key) for key, value in fields.items() if not value.strip()}
        return draft

    def _fill_draft(self, draft: ArticleDraft):
        self.title_input.setText(draft.title)
        self.summary_input.setPlainText(draft.summary)
        self.category_combo.setCurrentText(draft.category)
        self.tags_input.setText(draft.tags)
        if self.content_input.toPlainText() != draft.content:
            self.content_input.selectAll()
            self.content_input.insertPlainText(draft.content)  # Keeps Ctrl+Z available.

    def _show_check(self, draft: ArticleDraft, status: str, result: ValidationResult | None = None):
        if result is None:
            result = validate_article(**vars(draft))
        parts = [f"<span style='color:#ff1744'>✗ {escape(e)}</span>" for e in result.errors]
        parts += [f"<span style='color:#ffab00'>⚠ {escape(w)}</span>" for w in result.warnings]
        if result.is_valid:
            parts.insert(0, f"<span style='color:#00ff41'>✓ {escape(status)} · 标题 {len(draft.title)} 字"
                            f" · 摘要 {len(draft.summary)}/{DESCRIPTION_LIMIT} 字</span>")
        self.feedback_label.setText("<br>".join(parts))

    def _check_seo(self):
        draft = self._prepare(self.content_input.toPlainText())
        if draft is not None:
            self._fill_draft(draft)
            self._show_check(draft, "SEO 检查通过，尚未发布")

    def _submit(self):
        draft = self._prepare(self.content_input.toPlainText())
        if draft is None:
            return
        result = validate_article(**vars(draft))
        if not result.is_valid:
            self._show_check(draft, "", result)
            return

        try:
            article_id = self.db.add_article(draft.title, draft.summary, draft.content, draft.category, draft.tags)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败: {e}")
            return

        self._clear_form()
        self._show_check(draft, f"文章发布成功 · /articles/{article_id}", result)
        try:
            self._refresh_table()
        except Exception as e:
            QMessageBox.warning(self, "刷新失败", f"文章已发布，无需重复提交。列表刷新失败: {e}")

    def _clear_form(self):
        self._automatic.clear()
        self.title_input.clear()
        self.summary_input.clear()
        self.content_input.clear()
        self.category_combo.setCurrentIndex(0)
        self._category_selected = False
        self.tags_input.clear()
        self.feedback_label.clear()

    def _refresh_table(self):
        rows = self.db.get_recent_articles()
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
            self.table.setItem(i, 1, QTableWidgetItem(row["title"]))
            self.table.setItem(i, 2, QTableWidgetItem(row["category"]))
            self.table.setItem(i, 3, QTableWidgetItem(row["tags"]))
            self.table.setItem(i, 4, QTableWidgetItem(str(row["views"])))
            created = row.get("created_at", "")
            if created and "T" in created:
                created = created.split(".")[0].replace("T", " ")
            self.table.setItem(i, 5, QTableWidgetItem(str(created)))
