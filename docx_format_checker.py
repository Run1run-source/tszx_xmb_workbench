"""Deterministic DOCX format checks for the volunteer-association project book."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from io import BytesIO
import re
from typing import Iterable

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn


EXPECTED_BODY_FONT = "宋体"
EXPECTED_LINE_SPACING = 1.5
EXPECTED_BODY_SIZE_PT = 12.0
EXPECTED_TITLE_SIZE_PT = 16.0
EXPECTED_SUBTITLE_SIZE_PT = 15.0
EXPECTED_MAJOR_HEADING_SIZE_PT = 14.0

# These are the placeholder phrases used in the association's current template.
PLACEHOLDER_PATTERNS = (
    re.compile(r"X{2,4}"),
    re.compile(r"x{2,4}"),
    re.compile(r"（[^）]{0,80}(?:填写|活动主题|三号|小三|四号|加粗|居中|右对齐|向右|建议|需要|若没有|一般为|活动举办|志愿者工作|以尽量)[^）]{0,80}）"),
    re.compile(r"\([^)]{0,80}(?:填写|活动主题|三号|小三|四号|加粗|居中|右对齐|向右|建议|需要|若没有|一般为|活动举办|志愿者工作|以尽量)[^)]{0,80}\)"),
)

MAJOR_HEADING_RE = re.compile(r"^[一二三四五六七八九十百千万]+、")
SECOND_HEADING_RE = re.compile(r"^\d+、")
THIRD_HEADING_RE = re.compile(r"^（\d+）")
HALF_THIRD_HEADING_RE = re.compile(r"^\(\d+\)")
HALF_WIDTH_PUNCTUATION_RE = re.compile(r"[,.:;!?()\[\]{}]")


@dataclass(frozen=True)
class FormatIssue:
    level: str  # error | warning
    location: str
    rule: str
    message: str
    suggestion: str

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


def _issue(issues: list[FormatIssue], level: str, location: str, rule: str, message: str, suggestion: str) -> None:
    issues.append(FormatIssue(level, location, rule, message, suggestion))


def _iter_paragraphs(document: Document) -> Iterable[tuple[object, str, bool]]:
    """Yield paragraphs in the main story and tables.

    The last value says whether the paragraph is inside a table. The main-story
    order is kept separately because it is needed for the blank-line check.
    """
    for index, paragraph in enumerate(document.paragraphs, start=1):
        yield paragraph, f"正文第{index}段", False

    def walk_table(table, table_label: str):
        for row_index, row in enumerate(table.rows, start=1):
            for cell_index, cell in enumerate(row.cells, start=1):
                cell_label = f"{table_label}第{row_index}行第{cell_index}列"
                for paragraph_index, paragraph in enumerate(cell.paragraphs, start=1):
                    yield paragraph, f"{cell_label}第{paragraph_index}段", True
                for nested_index, nested in enumerate(cell.tables, start=1):
                    yield from walk_table(nested, f"{cell_label}内表{nested_index}")

    for table_index, table in enumerate(document.tables, start=1):
        yield from walk_table(table, f"表格{table_index}")


def _rfonts_values(element) -> set[str]:
    if element is None or element.rPr is None or element.rPr.rFonts is None:
        return set()
    rfonts = element.rPr.rFonts
    return {
        value
        for key in ("ascii", "hAnsi", "eastAsia")
        if (value := rfonts.get(qn(f"w:{key}")))
    }


def _font_names(run, paragraph) -> set[str]:
    """Return explicitly declared font names, including eastAsia font names."""
    names = _rfonts_values(run._element)
    if names:
        return names
    style = getattr(paragraph, "style", None)
    if style is not None:
        names.update(_rfonts_values(style.element))
        if style.font.name:
            names.add(style.font.name)
    return names


def _font_size(run, paragraph) -> float | None:
    if run.font.size is not None:
        return round(run.font.size.pt, 2)
    style = getattr(paragraph, "style", None)
    if style is not None and style.font.size is not None:
        return round(style.font.size.pt, 2)
    return None


def _is_bold(run, paragraph) -> bool | None:
    if run.bold is not None:
        return bool(run.bold)
    style = getattr(paragraph, "style", None)
    if style is not None and style.font.bold is not None:
        return bool(style.font.bold)
    return None


def _line_spacing(paragraph) -> float | None:
    value = paragraph.paragraph_format.line_spacing
    if value is None and paragraph.style is not None:
        value = paragraph.style.paragraph_format.line_spacing
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _nonempty_main_paragraphs(document: Document) -> list[tuple[int, object]]:
    return [
        (index, paragraph)
        for index, paragraph in enumerate(document.paragraphs)
        if paragraph.text.strip()
    ]


def _check_filename(filename: str, issues: list[FormatIssue]) -> None:
    expected = re.compile(
        r"^统数志协\d{4}年\d{1,2}月\d{1,2}日“[^”]+”——.+活动策划书\.docx$"
    )
    if not expected.fullmatch(filename):
        _issue(
            issues,
            "warning",
            "文件名",
            "统一命名",
            f"当前文件名为“{filename}”，没有完全匹配模板规定的命名格式。",
            "建议使用：统数志协xxxx年x月x日“活动主题”——xx活动策划书.docx",
        )


def _check_spaces_and_punctuation(paragraph, location: str, issues: list[FormatIssue]) -> None:
    text = paragraph.text
    if not text:
        return
    if re.search(r"[ \t]{1,}", text) or "\u3000" in text:
        snippet = re.sub(r"\s+", "␠", text.strip())[:60]
        _issue(
            issues,
            "warning",
            location,
            "疑似多余空格",
            f"发现空格或制表符：{snippet}（可能是无意义空格，也可能是为了排版而手动留出的间隔）。",
            "优先使用段落缩进、制表位或表格对齐；确认没有排版用途后再删除空格。",
        )
    half_width = sorted(set(HALF_WIDTH_PUNCTUATION_RE.findall(text)))
    if half_width:
        _issue(
            issues,
            "warning",
            location,
            "全角半角符号",
            f"发现半角标点：{' '.join(half_width)}。",
            "按照项目书规范统一全角、半角符号；中文正文通常使用全角标点。",
        )


def _check_placeholders(paragraph, location: str, issues: list[FormatIssue]) -> None:
    text = paragraph.text
    for pattern in PLACEHOLDER_PATTERNS:
        match = pattern.search(text)
        if match:
            _issue(
                issues,
                "error",
                location,
                "模板内容残留",
                f"发现可能没有删除的模板占位内容：{match.group(0)}",
                "删除括号中的模板说明或将占位内容替换为项目实际内容。",
            )
            return


def _check_font_and_spacing(paragraph, location: str, issues: list[FormatIssue]) -> None:
    text = paragraph.text.strip()
    if not text:
        return
    spacing = _line_spacing(paragraph)
    if spacing is not None and abs(spacing - EXPECTED_LINE_SPACING) > 0.05:
        _issue(
            issues,
            "error",
            location,
            "行距",
            f"当前行距约为 {spacing:g} 倍，不是 1.5 倍行距。",
            "将该段落行距改为 1.5 倍。",
        )
    for run in paragraph.runs:
        if not run.text:
            continue
        names = _font_names(run, paragraph)
        wrong_names = sorted(name for name in names if name != EXPECTED_BODY_FONT)
        if wrong_names:
            _issue(
                issues,
                "error",
                location,
                "字体",
                f"发现非宋体字体：{'、'.join(wrong_names)}。",
                "将正文和标题字体统一为宋体。",
            )
            break


def _check_title(paragraph, location: str, issues: list[FormatIssue], expected_size: float, expected_alignment: int, label: str) -> None:
    text = paragraph.text.strip()
    if paragraph.alignment != expected_alignment:
        alignment_name = "居中" if expected_alignment == WD_ALIGN_PARAGRAPH.CENTER else "右对齐"
        _issue(
            issues,
            "error",
            location,
            f"{label}对齐",
            f"{label}没有设置为{alignment_name}。",
            f"将{label}设置为{alignment_name}。",
        )
    sizes = {_font_size(run, paragraph) for run in paragraph.runs if run.text.strip()}
    sizes.discard(None)
    if sizes and any(abs(size - expected_size) > 0.2 for size in sizes):
        _issue(
            issues,
            "error",
            location,
            f"{label}字号",
            f"{label}当前字号为 {', '.join(f'{size:g}' for size in sorted(sizes))} 磅，不是 {expected_size:g} 磅。",
            f"将{label}字号改为 {expected_size:g} 磅。",
        )
    bold_values = {_is_bold(run, paragraph) for run in paragraph.runs if run.text.strip()}
    if False in bold_values:
        _issue(
            issues,
            "error",
            location,
            f"{label}加粗",
            f"{label}中存在未加粗文字。",
            f"将{label}全部设置为加粗。",
        )
    if label == "主标题":
        parts = [part.strip() for part in text.split("，")]
        if len(parts) != 2 or not all(parts) or len(parts[0]) != len(parts[1]):
            _issue(
                issues,
                "warning",
                location,
                "主标题格式",
                "主标题没有明显符合“xxxx，xxxx”且前后字数一致的形式。",
                "请按模板检查主标题中的逗号和前后字数。",
            )


def _check_heading_formats(document: Document, issues: list[FormatIssue]) -> None:
    main_paragraphs = [(index, paragraph) for index, paragraph in enumerate(document.paragraphs, start=1) if paragraph.text.strip()]
    if not main_paragraphs:
        return

    title_index, title = main_paragraphs[0]
    _check_title(title, f"正文第{title_index}段", issues, EXPECTED_TITLE_SIZE_PT, WD_ALIGN_PARAGRAPH.CENTER, "主标题")

    if len(main_paragraphs) >= 2:
        subtitle_index, subtitle = main_paragraphs[1]
        if subtitle.text.strip().startswith("——"):
            _check_title(subtitle, f"正文第{subtitle_index}段", issues, EXPECTED_SUBTITLE_SIZE_PT, WD_ALIGN_PARAGRAPH.RIGHT, "副标题")

    major_indices = []
    for index, paragraph in enumerate(document.paragraphs, start=1):
        text = paragraph.text.strip()
        if not text:
            continue
        if MAJOR_HEADING_RE.match(text):
            major_indices.append(index)
            sizes = {_font_size(run, paragraph) for run in paragraph.runs if run.text.strip()}
            sizes.discard(None)
            if sizes and any(abs(size - EXPECTED_MAJOR_HEADING_SIZE_PT) > 0.2 for size in sizes):
                _issue(
                    issues,
                    "warning",
                    f"正文第{index}段",
                    "一级标题字号",
                    f"一级标题字号为 {', '.join(f'{size:g}' for size in sorted(sizes))} 磅，模板建议四号（约 14 磅）。",
                    "将一级标题设置为四号、加粗。",
                )
            if False in {_is_bold(run, paragraph) for run in paragraph.runs if run.text.strip()}:
                _issue(
                    issues,
                    "warning",
                    f"正文第{index}段",
                    "一级标题加粗",
                    "一级标题中存在未加粗文字。",
                    "将一级标题设置为加粗。",
                )

    for current, previous in zip(major_indices[1:], major_indices):
        empty_count = sum(
            not paragraph.text.strip()
            for paragraph in document.paragraphs[previous:current - 1]
        )
        if empty_count != 1:
            _issue(
                issues,
                "warning",
                f"正文第{current}段",
                "大标题间空行",
                f"该一级标题前发现 {empty_count} 个空段落，模板要求大标题之间空一行。",
                "在两个一级标题之间保留一个空段落。",
            )


def _check_numbering(document: Document, issues: list[FormatIssue]) -> None:
    for index, paragraph in enumerate(document.paragraphs, start=1):
        text = paragraph.text.strip()
        if HALF_THIRD_HEADING_RE.match(text):
            _issue(
                issues,
                "error",
                f"正文第{index}段",
                "三级标题编号",
                "三级标题使用了半角括号。",
                "将 (1) 改为全角括号格式（1）。",
            )


def check_docx_format(filename: str, raw: bytes) -> dict[str, object]:
    """Check a DOCX against the current project-book template rules."""
    if not filename.lower().endswith(".docx"):
        raise ValueError("格式检查目前只支持 DOCX 文件。")

    document = Document(BytesIO(raw))
    issues: list[FormatIssue] = []
    _check_filename(filename, issues)
    _check_heading_formats(document, issues)
    _check_numbering(document, issues)

    checked = 0
    for paragraph, location, _in_table in _iter_paragraphs(document):
        if paragraph.text.strip():
            checked += 1
        _check_spaces_and_punctuation(paragraph, location, issues)
        _check_placeholders(paragraph, location, issues)
        _check_font_and_spacing(paragraph, location, issues)

    errors = [item.as_dict() for item in issues if item.level == "error"]
    warnings = [item.as_dict() for item in issues if item.level == "warning"]
    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "stats": {"paragraphs": checked, "errors": len(errors), "warnings": len(warnings)},
    }
