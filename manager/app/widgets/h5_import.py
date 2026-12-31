"""Shared H5 scanner for the Tools and Focus forms."""
import os
import re
from html import unescape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox
from app.convert_h5 import convert_h5, upload_and_replace_media
from app.cos.media_upload import get_cos_client, upload_media_file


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
    from PySide6.QtWidgets import QFileDialog, QApplication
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
