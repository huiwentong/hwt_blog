"""Multi-page tool import and standalone Focus page import."""
import os
import re
from html import unescape

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QLabel, QMessageBox, QProgressBar,
    QPushButton, QVBoxLayout,
)
from app.convert_h5 import convert_h5, upload_and_replace_media
from app.cos.media_upload import get_cos_client, upload_media_file
from app.h5_bundle import H5Bundle
from app.h5_publish import H5Publisher


class _Worker(QThread):
    progress = Signal(str, int, int)

    def __init__(self, task):
        super().__init__()
        self.task = task
        self.result = None
        self.error = None

    def report(self, text, done, total):
        if self.isInterruptionRequested():
            raise InterruptedError("已取消导入")
        self.progress.emit(text, done, total)

    def run(self):
        try:
            self.result = self.task(self.report)
        except Exception as exc:
            self.error = exc


class _Progress(QDialog):
    """Keep the modal dialog alive until an in-flight request and any rollback finish."""
    def __init__(self, parent, title, task):
        super().__init__(parent)
        self.setWindowTitle("导入静态 H5")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        self.label = QLabel(title)
        self.label.setTextFormat(Qt.PlainText)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.cancel = QPushButton("取消")
        self.cancel.clicked.connect(self.reject)
        for widget in (self.label, self.bar, self.cancel):
            layout.addWidget(widget)
        self.worker = _Worker(task)
        self.worker.progress.connect(self._report)
        self.worker.finished.connect(self.accept)

    def _report(self, text, done, total):
        if self.cancel.isEnabled():
            self.label.setText(text)
            self.bar.setRange(0, total)
            self.bar.setValue(done)
            self.bar.setFormat("%v / %m")

    def reject(self):
        self.worker.requestInterruption()
        self.cancel.setEnabled(False)
        self.label.setText("正在取消，等待当前操作结束…")

    def run(self):
        self.worker.start()
        self.exec()
        self.worker.wait()
        self.deleteLater()
        if self.worker.error:
            raise self.worker.error
        if not self.cancel.isEnabled() and isinstance(self.worker.result, H5Bundle):
            raise InterruptedError("已取消导入")
        return self.worker.result


def _confirm_upload(parent, bundle, cos):
    message = QMessageBox(parent)
    message.setWindowTitle("确认 H5 发布范围")
    message.setTextFormat(Qt.PlainText)
    message.setText(f"入口：{bundle.entry.name}\n{bundle.summary}")
    destination = ""
    if cos:
        destination = "\n资源会上传到腾讯云 COS。取消或失败时，已上传的资源仍会保留。"
    elif bundle.assets or bundle.inline:
        destination = "\nCOS 未配置，资源将以 Base64 内嵌。较大的页面可能超过服务器限制。"
    if bundle.directories:
        destination += "\n动态引用的文件夹会包含该层全部媒体文件。"
    message.setInformativeText(
        "所有关联页面将在网站公开，可能包括往期内容和附件。"
        "请在详细信息中核对文件清单。" + destination + "\n\n确认上传并保存这些页面？"
    )
    message.setDetailedText("\n".join(
        str(p.relative_to(bundle.root)) for p in [*bundle.pages, *sorted(bundle.assets)]
    ))
    message.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    message.setDefaultButton(QMessageBox.No)
    return message.exec() == QMessageBox.Yes


def choose_tool_h5(parent, status, db):
    path, _ = QFileDialog.getOpenFileName(parent, "选择 H5 入口文件", "", "HTML 文件 (*.html *.htm)")
    if not path:
        return
    try:
        bundle = _Progress(parent, "正在扫描关联页面和资源…", lambda _: H5Bundle(path)).run()
        if bundle.missing:
            status.setText("未上传，请检查本地依赖")
            QMessageBox.warning(parent, "H5 依赖不完整",
                                "请将以下文件放在入口文件所在目录或其子目录中，修正引用后重试。\n\n"
                                + "\n".join(sorted(bundle.missing)[:20]))
            return
        cos = None
        if bundle.assets or bundle.inline:
            try:
                cos = get_cos_client()
            except Exception:
                if bundle.directories:
                    raise RuntimeError("H5 包含动态媒体目录，请先配置 manager/app/cos/config.json。")
        if not _confirm_upload(parent, bundle, cos):
            status.setText("已取消，未上传")
            return

        def publish(report):
            publisher = H5Publisher(bundle, db, cos, report)
            return publisher.publish(), publisher.uploaded, publisher.reused

        url, uploaded, reused = _Progress(parent, "正在准备上传…", publish).run()
    except InterruptedError as exc:
        status.setText("已取消导入")
        if getattr(exc, "__notes__", []):
            QMessageBox.warning(parent, "部分页面未能撤回", "\n".join(exc.__notes__))
        return
    except Exception as exc:
        status.setText("导入失败，未生成工具链接")
        QMessageBox.critical(parent, "H5 导入失败", "\n".join([str(exc), *getattr(exc, "__notes__", [])]))
        return

    summary = f"已保存 {len(bundle.pages)} 个页面"
    if cos:
        summary += f"，COS 新上传 {uploaded} 个资源，复用 {reused} 个"
    status.setText(summary + "。请提交工具以加入网站列表。")
    return bundle.entry.stem, bundle.title, url


def _read_h5_text(parent, file_path: str):
    """Read the H5 file trying several common encodings."""
    for enc in ("utf-8-sig", "gbk"):
        try:
            with open(file_path, "r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except Exception as e:
            QMessageBox.critical(parent, "读取失败", f"无法读取文件: {e}")
            return None
    QMessageBox.critical(parent, "读取失败", "无法识别文件编码（请另存为 UTF-8 后重试）")
    return None


def choose_h5(parent, status):
    file_path, _ = QFileDialog.getOpenFileName(
        parent, "选择静态H5文件", "",
        "HTML 文件 (*.html *.htm);;所有文件(*.*)",
    )
    if not file_path:
        return

    html_content = _read_h5_text(parent, file_path)
    if html_content is None:
        return
    if not html_content.strip():
        QMessageBox.warning(parent, "文件为空", "请选择有内容的 HTML 文件")
        return

    base_name = os.path.splitext(os.path.basename(file_path))[0]

    # 1) COS 必须先可用，否则明确提示，不再静默改用 base64 内嵌
    try:
        cos = get_cos_client()
    except Exception as exc:
        msg = (
            "腾讯云 COS 未配置，无法上传 H5 中的图片/视频。\n\n"
            f"缺少配置文件或配置无效：manager/app/cos/config.json\n"
            "请创建该文件（内容如下）后重试：\n"
            '{\n  "SecretId": "你的SecretId",\n  "SecretKey": "你的SecretKey"\n}\n\n'
            f"详细错误：{type(exc).__name__}: {exc}"
        )
        reply = QMessageBox.question(
            parent, "COS 未配置",
            msg + "\n\n是否仍要以 base64 内嵌方式保存该 H5（不推荐）？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            status.setText(
                "<span style='color:#ff1744'>H5 导入已取消：COS 未配置</span>"
            )
            return
        try:
            html_content = convert_h5(file_path)
        except Exception as conv_exc:
            QMessageBox.critical(parent, "处理失败", f"无法处理 H5 文件: {conv_exc}")
            return
        stats = {"uploaded": 0, "failed": [], "missing": []}
    else:
        # 2) 上传 H5 内全部媒体（与文章 markdown 上传共用同一套 COS 工具）
        QApplication.setOverrideCursor(Qt.WaitCursor)
        status.setText("正在上传图片/视频到 COS，请稍候...")
        QApplication.processEvents()
        try:
            html_content, stats = upload_and_replace_media(
                html_content,
                os.path.dirname(file_path),
                upload_fn=lambda p: upload_media_file(p, cos),
            )
        except Exception as exc:
            status.setText("扫描失败")
            QMessageBox.critical(parent, "处理失败", str(exc))
            return
        finally:
            QApplication.restoreOverrideCursor()

    title_match = re.search(r"<title[^>]*>(.*?)</title>", html_content, re.IGNORECASE | re.DOTALL)
    page_title = base_name
    if title_match and title_match.group(1).strip():
        page_title = title_match.group(1).strip()

    uploaded = stats.get("uploaded", 0)
    failed = stats.get("failed", [])
    missing = stats.get("missing", [])
    parts = [f"已上传 {uploaded} 个媒体到 COS"]
    if failed:
        parts.append(f"{len(failed)} 个上传失败（保留原引用）")
    if missing:
        parts.append(f"{len(missing)} 个本地文件缺失（保留原引用）")
    summary = "，".join(parts)
    if failed:
        summary += "。失败示例：" + "；".join(failed[:3])
    color = "#ffab00" if (failed or missing) else "#00ff41"
    status.setText(f"<span style='color:{color}'>{summary}</span>")

    if failed:
        QMessageBox.warning(
            parent, "部分媒体上传失败",
            "以下引用未能上传到 COS，页面中保留了原链接：\n\n"
            + "\n".join(failed[:10]),
        )

    return base_name, unescape(page_title), html_content
