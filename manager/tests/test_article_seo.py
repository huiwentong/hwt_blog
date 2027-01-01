import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox

from app.article_seo import prepare_article
from app.db_manager import DbManager
from app.widgets.article_tab import ArticleTab


class ArticlePreparationTests(unittest.TestCase):
    def test_import_metadata_and_body(self):
        source = (
            '\ufeff---\ntitle: "德里镇结局解析"\ncategory: Review\n'
            'tags: [小丑回魂, 电视剧, 小丑回魂]\n---\n\n'
            '# **德里镇结局解析**\n\n![图片](cover.jpg)\n\n'
            '这是 **结局** 的[分析](https://example.org)。\n\n'
            '# 第一章\n\n## 时间循环\n\n### 细节\n\n# 第二章'
        )
        draft = prepare_article("", "", source, "", "", filename="draft")
        self.assertEqual(draft.title, "德里镇结局解析")
        self.assertEqual(draft.category, "Review")
        self.assertEqual(draft.tags, "小丑回魂,电视剧")
        self.assertEqual(draft.summary, "这是 结局 的分析。")
        self.assertTrue(draft.content.startswith("![图片](cover.jpg)"))
        self.assertIn("## 第一章\n\n### 时间循环\n\n#### 细节\n\n## 第二章", draft.content)
        self.assertEqual(prepare_article(**vars(draft)), draft)

    def test_existing_sections_and_code_survive(self):
        body = (
            "## 已有章节\n\n### 小节\n\n```python\n# 注释\nprint('ok')\n```\n\n"
            "~~~html\n<h1>示例</h1>\n~~~\n\n    # 缩进代码\n\n"
            "正文中的 `<h1>示例</h1>` 和 C#。\n\n<!-- <h1>隐藏</h1> -->"
        )
        draft = prepare_article("", "", "文章标题\n=====\n\n" + body, "", "")
        self.assertEqual(draft.title, "文章标题")
        self.assertEqual(draft.content, body)
        self.assertNotIn("注释", draft.summary)

    def test_other_heading_forms_and_user_fields(self):
        source = (
            "---\ntitle: 忽略\ndescription: 备用\ncategories: Life\ntags: 备用\n---\n"
            "章节\n===\n\n> # 引用\n\n<H1 id='ref'>HTML 标题</H1>\n\n"
            "<pre><code>&lt;h1&gt;</code></pre>"
        )
        draft = prepare_article(" 手填标题 ", "摘要\n 换行", source, "General", "C#，技术、c#")
        self.assertEqual((draft.title, draft.summary, draft.category, draft.tags),
                         ("手填标题", "摘要 换行", "General", "C#,技术"))
        self.assertIn("## 章节", draft.content)
        self.assertIn("> ## 引用", draft.content)
        self.assertIn("<H2 id='ref'>HTML 标题</H2>", draft.content)
        self.assertIn("<pre><code>&lt;h1&gt;</code></pre>", draft.content)

    def test_only_generated_descriptions_are_shortened(self):
        text = "文字" * 100
        self.assertEqual(prepare_article("", "", text, "", "", filename="文档").title, "文档")
        self.assertEqual(prepare_article("", "", text, "", "").summary, text[:160])
        self.assertEqual(prepare_article("", text, "段落", "", "").summary, text)

    def test_mixed_html_headings_preserve_attributes_and_examples(self):
        source = (
            "<h1>甲 &amp; 乙</h1>\n<p>这是<b>第一段</b>。</p>\n"
            "<h1 id='a'>章节</h1>\n\n文字 <h1>小节</h1>\n\n"
            "`<h1>示例</h1>`\n\n<script>const s = '<h1>';</script>"
        )
        draft = prepare_article("", "", source, "", "")
        self.assertEqual(draft.title, "甲 & 乙")
        self.assertEqual(draft.summary, "这是第一段。")
        self.assertTrue(draft.content.startswith("<p>"))
        self.assertIn("<h2 id='a'>章节</h2>", draft.content)
        self.assertIn("文字 <h2>小节</h2>", draft.content)
        self.assertIn("`<h1>示例</h1>`", draft.content)
        self.assertIn("const s = '<h1>'", draft.content)


class ArticleFormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.db = Mock()
        self.db.get_recent_articles.return_value = []
        self.tab = ArticleTab(self.db)
        self.addCleanup(self.tab.deleteLater)

    def test_import_check_edit_submit(self):
        md = "---\ncategories: Life\ntags: 设计,音乐\n---\n# 作品集\n\n首段。\n\n![图](photo.jpg)"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "稿件.md"
            path.write_text(md, encoding="utf-8-sig")
            (path.parent / "photo.jpg").touch()
            with patch.object(self.tab, "_upload_single_to_cos", return_value="https://example.org/pic"):
                self.tab._process_md_file(str(path))
            self.assertEqual(path.read_text(encoding="utf-8-sig"), md)
        self.assertEqual(self.tab.title_input.text(), "作品集")
        self.assertEqual(self.tab.summary_input.toPlainText(), "首段。")
        self.assertEqual(self.tab.category_combo.currentText(), "Life")
        self.tab.seo_btn.click()
        self.db.add_article.assert_not_called()
        self.tab.content_input.append("# 新章节")
        self.db.add_article.return_value = 42
        self.tab.submit_btn.click()
        self.db.add_article.assert_called_once_with(
            "作品集", "首段。", "首段。\n\n![图](https://example.org/pic)\n## 新章节", "Life", "设计,音乐"
        )
        self.assertIn("/articles/42", self.tab.feedback_label.text())
        self.assertFalse(self.tab.content_input.toPlainText())

    def test_paste_goes_through_real_payload_builder_without_network(self):
        with patch.object(DbManager, "_request", return_value={"id": 17}) as request:
            self.db.add_article.side_effect = DbManager().add_article
            self.tab.content_input.setPlainText("# 标题\n\n正文摘要。\n\n# 分析\n\n## 细节")
            self.tab.tags_input.setText("SEO，seo, 电影")
            self.tab.submit_btn.click()
            request.assert_called_with("POST", "/articles", {
                "title": "标题", "summary": "正文摘要。", "content": "正文摘要。\n\n## 分析\n\n### 细节",
                "category": "Tech", "tags": ["SEO", "电影"], "author": "HWT",
            })

    def test_replacing_file_preserves_only_manual_fields(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "文章.md"
            for name in ("旧", "新"):
                path.write_text(f"---\ncategory: Life\ntags: {name}\n---\n# {name}标题\n\n{name}摘要", encoding="utf8")
                self.tab._process_md_file(str(path))
                if name == "旧":
                    self.tab.title_input.setText("手填标题")
                    self.tab.category_combo.setCurrentText("Review")
        self.assertEqual(self.tab.title_input.text(), "手填标题")
        self.assertEqual(self.tab.category_combo.currentText(), "Review")
        self.assertEqual(self.tab.summary_input.toPlainText(), "新摘要")
        self.assertEqual(self.tab.tags_input.text(), "新")
        self.assertIn("## 新标题", self.tab.content_input.toPlainText())
        self.db.add_article.assert_not_called()

    def test_search_description_warning_and_title_limit(self):
        self.tab.title_input.setText("题" * 201)
        self.tab.summary_input.setPlainText("摘" * 180)
        self.tab.content_input.setPlainText("正文")
        self.tab.submit_btn.click()
        self.db.add_article.assert_not_called()
        self.assertIn("200", self.tab.feedback_label.text())
        self.tab.title_input.setText("新标题")
        self.tab.seo_btn.click()
        self.assertIn("160", self.tab.feedback_label.text())
        self.assertEqual(self.tab.summary_input.toPlainText(), "摘" * 180)

    def test_local_media_and_missing_alt_warn_without_publishing(self):
        self.tab.content_input.setPlainText(
            '# 相册\n\n说明\n\n![](D:/photo.jpg)\n\n<video src="./movie.mp4"></video>\n\n'
            '```md\n![](C:/sample.jpg)\n```'
        )
        self.tab.seo_btn.click()
        status = self.tab.feedback_label.text()
        self.assertIn("2 处", status)
        self.assertIn("1 张", status)
        self.db.add_article.assert_not_called()

    def test_invalid_draft_never_posts(self):
        for text in ["# 只有标题", "---\ntitle: [未闭合\n---\n正文", "正文没有标题"]:
            self.tab.content_input.setPlainText(text)
            self.tab.submit_btn.click()
            self.assertIn("✗", self.tab.feedback_label.text())
            self.assertEqual(self.tab.content_input.toPlainText(), text)
        self.db.add_article.assert_not_called()

    @patch.object(QMessageBox, "critical")
    def test_failed_post_preserves_input(self, error):
        self.db.add_article.side_effect = ValueError("offline")
        original = "# 标题\n\n第一段"
        self.tab.content_input.setPlainText(original)
        self.tab.submit_btn.click()
        error.assert_called_once()
        self.assertEqual(self.tab.content_input.toPlainText(), original)
