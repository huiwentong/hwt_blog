"""Prepare article fields without reserializing the author's Markdown."""
import re
from dataclasses import dataclass
from html.parser import HTMLParser

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token


CATEGORIES = ["Tech", "Architecture", "Life", "Review", "General"]
DESCRIPTION_LIMIT = 160  # Same as backend/app/seo.py and frontend/src/metadata.ts
_md = MarkdownIt("commonmark").enable(["table", "strikethrough"])


@dataclass(frozen=True)
class ArticleDraft:
    title: str
    summary: str
    content: str
    category: str
    tags: str


def _line(text: str) -> str:
    return " ".join(text.split())


def _front_matter(source: str) -> tuple[dict, str]:
    match = re.match(r"\A---[ \t]*\n(.*?)^(?:---|\.\.\.)[ \t]*(?:\n|$)", source, re.M | re.S)
    if not match or not re.search(r"^(?:title|summary|description|category|categories|tags):", match[1], re.M):
        return {}, source
    try:
        fields = yaml.safe_load(match[1])
    except yaml.YAMLError as exc:
        raise ValueError("Markdown 文件头格式有误，请检查 YAML 的引号和缩进。") from exc
    if not isinstance(fields, dict):
        return {}, source
    return fields, source[match.end():].lstrip("\n")


def _tags(value: str | list | None) -> str:
    if isinstance(value, list):
        value = ",".join(str(t) for t in value if isinstance(t, (str, int)))
    seen = {}
    for tag in re.split(r"[,，、;；\n]", str(value or "")):
        tag = tag.strip()
        if tag:
            seen.setdefault(tag.casefold(), tag)
    return ",".join(seen.values())


def _plain(token: Token) -> str:
    return _line("".join(
        " " if part.type in ("softbreak", "hardbreak") else part.content
        for part in token.children or ()
        if part.type in ("text", "code_inline", "softbreak", "hardbreak")
    ))


class _MediaCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.local = 0
        self.no_alt = 0

    def handle_starttag(self, tag, attrs):
        if tag not in ("img", "video", "source", "audio"):
            return
        attrs = dict(attrs)
        if tag == "img" and not (attrs.get("alt") or "").strip():
            self.no_alt += 1
        src = (attrs.get("src") or "").strip()
        if src and not re.match(r"^(?:https?://|/|data:)", src, re.I):
            self.local += 1


def media_warnings(content: str) -> list[str]:
    # Parse the rendered markup so media examples inside code are ignored.
    if "!" not in content and "<" not in content:
        return []
    check = _MediaCheck()
    check.feed(_md.render(content))
    check.close()
    warnings = []
    if check.local:
        warnings.append(f"【媒体】{check.local} 处仍是本地或相对路径，请确认已上传且网址可访问")
    if check.no_alt:
        warnings.append(f"【图片】{check.no_alt} 张缺少替代文字，建议为传达信息的图片补充说明")
    return warnings


class _HTMLBlock(HTMLParser):
    """Locate actual HTML heading tags, leaving comments and example code alone."""

    def __init__(self, source: str):
        super().__init__()
        self.headings = []
        self.first_title = []
        self.in_heading = None
        self.text = []
        self.skip = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("pre", "code", "style", "script"):
            self.skip.append(tag)
        elif not self.skip and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.in_heading = tag
            if tag == "h1":
                line, col = self.getpos()
                self.headings.append((line - 1, col + 2))
        elif tag == "br":
            self.text.append(" ")

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
        elif tag == self.in_heading:
            self.in_heading = None
            if tag == "h1":
                line, col = self.getpos()
                self.headings.append((line - 1, col + 3))
        elif tag in ("p", "div"):
            self.text.append(" ")

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_heading == "h1" and len(self.headings) == 1:
            self.first_title.append(data)
        elif not self.in_heading:
            self.text.append(data)


def _lower_markdown_heading(token: Token, inline: Token, lines: list[str]):
    start, end = token.map
    if token.markup not in ("=", "-"):
        lines[start] = lines[start].replace("#", "##", 1)
    elif end == start + 2 and token.level == 0:
        # ATX headings are also visible to the main site's table of contents.
        lines[start] = "#" * (int(token.tag[1]) + 1) + " " + inline.content
        lines[end - 1] = ""
    elif token.tag == "h1":
        lines[end - 1] = lines[end - 1].replace("=", "-")


def prepare_article(title: str, summary: str, content: str, category: str, tags: str,
                    *, filename: str = "") -> ArticleDraft:
    """Use the same rules for file import, manual edits and the final POST."""
    source = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    fields, source = _front_matter(source)
    title = _line(title) or _line(str(fields.get("title") or ""))
    summary = _line(summary) or _line(str(fields.get("summary") or fields.get("description") or ""))
    tags = _tags(tags) or _tags(fields.get("tags"))
    if not category:
        raw = fields.get("category") or fields.get("categories")
        if isinstance(raw, list):
            raw = next(iter(raw), "")
        category = next((c for c in CATEGORIES if c.casefold() == str(raw).strip().casefold()), CATEGORIES[0])

    # Edit only the original source lines flagged by the Markdown parser. In
    # particular, a # inside fenced or indented code is not a heading.
    tokens = _md.parse(source)
    lines = source.split("\n")
    chapter = False
    for index, token in enumerate(tokens):
        if not token.map:
            continue
        start, end = token.map
        if token.type == "heading_open":
            level = int(token.tag[1])
            inline = tokens[index + 1]
            if index == 0 and level == 1:
                heading = _plain(inline)
                title = title or heading
                # Never discard an embedded link, anchor or image with the title.
                if (heading and heading == title and not any(
                    t.type in ("image", "link_open", "html_inline") for t in inline.children
                )):
                    lines[start:end] = [""] * (end - start)
                    continue
            if level == 1 and token.level == 0:
                chapter = True
            if level == 1 or (chapter and token.level == 0 and level < 6):
                _lower_markdown_heading(token, inline, lines)
        elif token.type == "paragraph_open" and not summary and token.level == 0:
            summary = _plain(tokens[index + 1])[:DESCRIPTION_LIMIT].rstrip()
        elif token.type in ("html_block", "inline"):
            if token.type == "inline":
                # Markdown code spans may contain literal HTML on the same line.
                tags_in_text = sum(1 for part in token.children or ()
                                   if part.type == "html_inline" and re.match(r"</?h1\b", part.content, re.I))
                if not tags_in_text:
                    continue
            block = _HTMLBlock("\n".join(lines[start:end]))
            if token.type == "inline" and len(block.headings) != tags_in_text:
                # Ambiguous source positions: the site renderer handles these tags.
                continue
            if index == 0 and re.match(r"\s*<h1\b", token.content, re.I):
                heading = _line("".join(block.first_title))
                title = title or heading
                if heading and heading == title and re.fullmatch(r"\s*<h1>[^<]*</h1>\s*", lines[start], re.I):
                    lines[start] = ""
                    block.headings = [(row, col) for row, col in block.headings if row != 0]
            if token.type == "html_block" and not summary:
                summary = _line("".join(block.text))[:DESCRIPTION_LIMIT].rstrip()
            for row, col in block.headings:
                line = lines[start + row]
                lines[start + row] = line[:col] + "2" + line[col + 1:]

    return ArticleDraft(title or _line(filename), summary, "\n".join(lines).strip("\n"), category, tags)
