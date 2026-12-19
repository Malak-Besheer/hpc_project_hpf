#!/usr/bin/env python3
"""Build the editable, consistently styled final HPF report."""

from __future__ import annotations

import argparse
from html import escape
import re
import shutil
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

import markdown
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.image.image import Image
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "report"
OUTPUT_DIR = REPORT_DIR / "Final Report"
LOGO_PATH = REPORT_DIR / "figs" / "cover_logo.png"
DOCX_PATH = OUTPUT_DIR / "HPF_Final_Report.docx"
PDF_PATH = OUTPUT_DIR / "HPF_Final_Report.pdf"
REPORT_PARTS = (
    REPORT_DIR / "1_problem.md",
    REPORT_DIR / "2_openmp.md",
    REPORT_DIR / "4_4_openmp_timings.md",
    REPORT_DIR / "3a_mpi_distribution.md",
    REPORT_DIR / "3b_halo.md",
    REPORT_DIR / "4_bonus.md",
    REPORT_DIR / "5_testing_benchmarks.md",
)

NAVY = "1F4E79"
PALE_BLUE = "EAF1F8"
LIGHT_GRAY = "F2F4F7"
GRID = "AAB7C4"
TEXT = "202124"
BODY_SIZE = 12
TITLE_SIZE = 16
SUBTITLE_SIZE = 14
PAGE_WIDTH_IN = 8.27
PAGE_HEIGHT_IN = 11.69
PAGE_MARGIN_IN = 1.0
MAX_IMAGE_WIDTH_IN = PAGE_WIDTH_IN - (2 * PAGE_MARGIN_IN)
MAX_IMAGE_HEIGHT_IN = 5.8
MAX_DIAGRAM_WIDTH_IN = 6.0
MAX_DIAGRAM_HEIGHT_IN = 6.2
MAX_FIGURE_7_HEIGHT_IN = 8.0
MAX_FIGURE_8_HEIGHT_IN = 7.1
INITIAL_INDEX_PAGE_COUNT = 3
COVER_TITLE_SIZE = 24
COVER_SUBTITLE_SIZE = 20
COVER_BODY_SIZE = 16
COVER_LOGO_WIDTH_MM = 54

FIGURE_INDEX_TITLES = {
    "1": "5x5 filter test output",
    "2": "Aschaffenburg castle filter result",
    "3": "Kodim23 parrots filter result",
    "4": "Synthetic step-edge filter result",
    "5": "Lena filter result",
    "6": "Sequential program flowchart",
    "7": "OpenMP program flowchart",
    "8": "MPI distribution and halo-exchange flowchart",
    "9": "Output comparison for 3x3, 5x5 and 9x9 kernels",
    "10": "Real inputs filtered with k = 3, 5 and 9",
    "11": "Synthetic inputs filtered with k = 3, 5 and 9",
    "12": "Edge-case inputs and their k = 3 outputs",
}

COVER_NAMES = (
    "Islam El Said El Sheikh  23P0434",
    "Youssef Mounir Shawky  23P0194",
    "Malak Ahmad Besheer  23P0336",
    "Lina Tamer Yousri  23P0234",
    "Rawan Hany Shaker  23P0393",
)
GITHUB_URL = "https://github.com/Malak-Besheer/hpc_project_hpf"
DRIVE_URL = "https://drive.google.com/drive/folders/1fnwtyhsafZgq7AgalDmDigo5tF5ycTUP?usp=sharing"
COVER_LINK_SIZE = 9
COVER_INSTRUCTORS = (
    "Dr. Mahmoud Moustafa",
    "Dr. Tamer Mostafa",
    "Eng. Malak Madkour",
    "Eng. Siveen",
)


class Node:
    def __init__(self, tag: str, attrs: dict[str, str] | None = None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children: list[Node | str] = []


class MarkdownTreeParser(HTMLParser):
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, {key: value or "" for key, value in attrs})
        self.stack[-1].children.append(node)
        if tag not in self.VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.stack[-1].children.append(Node(tag, {key: value or "" for key, value in attrs}))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        self.stack[-1].children.append(data)


def parse_html_fragment(fragment: str) -> Node:
    parser = MarkdownTreeParser()
    parser.feed(fragment)
    parser.close()
    return parser.root


def walk(node: Node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from walk(child)


def plain_text(node: Node | str) -> str:
    if isinstance(node, str):
        return node
    if node.tag == "br":
        return "\n"
    return "".join(plain_text(child) for child in node.children)


def resolve_image_src(src: str, source_path: Path) -> Path:
    parsed = urlparse(src)
    if parsed.scheme == "file":
        path = Path(unquote(parsed.path.lstrip("/")))
        if parsed.netloc:
            path = Path(f"\\\\{parsed.netloc}") / path
    else:
        path = (source_path.parent / unquote(src)).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Report image referenced by {source_path} was not found: {path}")
    return path


def markdown_html(source_path: Path) -> str:
    text = source_path.read_text(encoding="utf-8")
    fragment = markdown.markdown(
        text,
        extensions=("fenced_code", "tables", "sane_lists"),
        output_format="html5",
    )
    image_pattern = re.compile(r'(?P<before>\bsrc=["\'])(?P<src>[^"\']+)(?P<after>["\'])')

    def resolve(match: re.Match[str]) -> str:
        image_path = resolve_image_src(match.group("src"), source_path)
        return f'{match.group("before")}{image_path.as_uri()}{match.group("after")}'

    return image_pattern.sub(resolve, fragment)


def report_html_parts() -> list[str]:
    return [markdown_html(source) for source in REPORT_PARTS]


def collect_report_index_items() -> dict[str, list[dict[str, str | int]]]:
    result: dict[str, list[dict[str, str | int]]] = {"toc": [], "figures": [], "tables": []}
    for source_path in REPORT_PARTS:
        root = parse_html_fragment(markdown_html(source_path))
        for node in root.children:
            if not isinstance(node, Node):
                continue
            text = plain_text(node).strip()
            if node.tag in ("h1", "h2", "h3", "h4"):
                result["toc"].append({
                    "key": f"heading:{text}",
                    "marker": text,
                    "label": text,
                    "level": int(node.tag[1]) - 1,
                })
            elif node.tag == "p":
                match = re.match(r"^(Figure|Table)\s+(\d+)\.", text)
                if match is None:
                    continue
                category = "figures" if match.group(1) == "Figure" else "tables"
                label = text
                if category == "figures":
                    short_title = FIGURE_INDEX_TITLES.get(match.group(2))
                    if short_title is not None:
                        label = f"Figure {match.group(2)}. {short_title}"
                result[category].append({
                    "key": f"{category}:{match.group(2)}",
                    "marker": f"{match.group(1)} {match.group(2)}.",
                    "label": label,
                    "level": 0,
                })
    return result


def normalize_pdf_text(text: str) -> str:
    return " ".join(text.split())


def extract_page_map(
    pdf_path: Path,
    start_page: int = 1,
    body_start_marker: str | None = None,
) -> dict[str, int]:
    executable = shutil.which("pdftotext.exe") or shutil.which("pdftotext")
    if not executable:
        raise FileNotFoundError("pdftotext was not found; it is required to number report indexes.")
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Cannot build page-number indexes without a rendered PDF: {pdf_path}")

    with tempfile.TemporaryDirectory(prefix="hpf-page-index-") as temp_dir:
        text_path = Path(temp_dir) / "report.txt"
        result = subprocess.run(
            [executable, "-layout", str(pdf_path), str(text_path)],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if result.returncode != 0 or not text_path.is_file():
            details = "\n".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
            raise RuntimeError(f"Could not extract PDF page text.\n{details}")
        pages = text_path.read_text(encoding="utf-8", errors="replace").split("\f")

    if body_start_marker is not None:
        normalized_body_marker = normalize_pdf_text(body_start_marker)
        body_start_page = next(
            (page_number for page_number, text in enumerate(pages, start=1)
             if page_number >= start_page and normalized_body_marker in normalize_pdf_text(text)),
            None,
        )
        if body_start_page is None:
            raise RuntimeError(f"Could not locate the report body in {pdf_path.name}.")
        start_page = body_start_page

    items = collect_report_index_items()
    page_map: dict[str, int] = {}
    for category in ("toc", "figures", "tables"):
        for item in items[category]:
            marker = normalize_pdf_text(str(item["marker"]))
            found = next(
                (page_number for page_number, text in enumerate(pages, start=1)
                 if page_number >= start_page and marker in normalize_pdf_text(text)),
                None,
            )
            if found is None:
                raise RuntimeError(f"Could not locate '{item['marker']}' in {pdf_path.name}.")
            page_map[str(item["key"])] = found
    return page_map


def shift_page_map(page_map: dict[str, int], offset: int) -> dict[str, int]:
    return {key: page + offset for key, page in page_map.items()}


def html_index_entries(items: list[dict[str, str | int]], page_map: dict[str, int]) -> str:
    rows = []
    for item in items:
        key = str(item["key"])
        if key not in page_map:
            raise KeyError(f"No page number was resolved for '{item['label']}'.")
        level = int(item["level"])
        rows.append(
            f'<p class="index-entry level-{level}"><span class="entry-label">'
            f'{escape(str(item["label"]))}</span><span class="entry-leader"></span>'
            f'<span class="entry-page">{page_map[key]}</span></p>'
        )
    return "\n".join(rows)


def html_index_pages(page_map: dict[str, int]) -> str:
    items = collect_report_index_items()
    pages = (
        ("Table of Contents", "toc"),
        ("List of Figures", "figures"),
        ("List of Tables", "tables"),
    )
    return "\n".join(
        f'<section class="index-page"><h1>{title}</h1>{html_index_entries(items[kind], page_map)}</section>'
        for title, kind in pages
    )


def cover_logo_uri() -> str:
    if not LOGO_PATH.is_file():
        raise FileNotFoundError(f"Editable cover requires the extracted logo asset: {LOGO_PATH}")
    return LOGO_PATH.as_uri()


def report_html_document(page_map: dict[str, int] | None = None, include_indexes: bool = True) -> str:
    if include_indexes and page_map is None:
        raise ValueError("Page-number indexes require a page map from the rendered report.")
    sections = "\n".join(
        f'<section class="part part-{index}">{fragment}</section>'
        for index, fragment in enumerate(report_html_parts(), start=1)
    )
    indexes = html_index_pages(page_map) if page_map is not None and include_indexes else ""
    names = "\n".join(f"<p>{name}</p>" for name in COVER_NAMES)
    instructors = "\n".join(f"<p>{name}</p>" for name in COVER_INSTRUCTORS)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>CSE421 High-Performance High-Pass Filter</title>
<style>
@page {{ size: A4; margin: 25.4mm; }}
@page:first {{ margin: 12.7mm; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; color: #{TEXT}; font-family: Arial, sans-serif; font-size: 12pt; line-height: 1.15; }}
.cover {{ height: 271.6mm; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; padding: 12.7mm; border: 1.5pt solid #{NAVY}; page-break-after: always; }}
.cover h1 {{ color: #{NAVY}; font-size: 24pt; margin: 0 0 12pt; }}
.cover .course {{ font-size: {COVER_SUBTITLE_SIZE}pt; margin: 0 0 4pt; }}
.cover .project {{ color: #{NAVY}; font-size: {COVER_SUBTITLE_SIZE}pt; margin: 0 0 4pt; }}
.cover img {{ width: {COVER_LOGO_WIDTH_MM}mm; height: auto; margin: 0 auto 24pt; }}
.cover .names {{ margin: 0 0 26pt; }}
.cover .team {{ font-size: 16pt; font-weight: bold; margin: 18pt 0 4pt; }}
.cover p {{ font-size: 16pt; margin: 2pt 0; }}
.cover .submitted {{ font-weight: bold; margin-bottom: 5pt; }}
.cover p.link {{ font-size: {COVER_LINK_SIZE}pt; margin: 2pt 0; }}
main {{ margin: 0; padding: 0; }}
.part {{ margin: 0; padding: 0; }}
.part:not(:first-child) h1 {{ break-before: page; page-break-before: always; }}
.index-page {{ break-after: page; page-break-after: always; }}
.index-entry {{ display: flex; align-items: baseline; gap: 5pt; margin: 0 0 4pt; break-inside: avoid-page; }}
.index-entry.level-1 {{ margin-left: 18pt; }}
.index-entry.level-2 {{ margin-left: 36pt; }}
.index-entry.level-3 {{ margin-left: 54pt; }}
.entry-leader {{ flex: 1 1 auto; border-bottom: 1px dotted #{GRID}; }}
.entry-page {{ min-width: 22pt; text-align: right; }}
h1 {{ color: #{NAVY}; font-size: 16pt; line-height: 1.15; margin: 0 0 10pt; }}
h2, h3, h4 {{ color: #{NAVY}; font-size: 14pt; line-height: 1.15; margin: 15pt 0 7pt; break-after: avoid-page; }}
p, li {{ font-size: 12pt; margin: 0 0 6pt; orphans: 3; widows: 3; break-inside: avoid-page; }}
p:has(> strong:only-child) {{ break-after: avoid-page; page-break-after: avoid; }}
ul, ol {{ margin: 0 0 8pt; padding-left: 24pt; }}
li {{ margin: 2pt 0; break-inside: avoid-page; }}
strong, b {{ font-weight: 700; }}
code {{ font-family: Consolas, monospace; font-size: 10pt; }}
pre {{ background: #{LIGHT_GRAY}; padding: 8pt; white-space: pre-wrap; overflow-wrap: anywhere; font: 10pt/1.15 Consolas, monospace; break-inside: avoid; }}
blockquote {{ border-left: 3pt solid #{NAVY}; background: #{PALE_BLUE}; margin: 8pt 0; padding: 7pt 10pt; }}
table {{ width: 100%; margin: 10pt auto 12pt; border-collapse: collapse; table-layout: fixed; font-size: 12pt; break-inside: avoid-page; page-break-inside: avoid; }}
thead {{ display: table-header-group; }}
th, td {{ border: 0.5pt solid #{GRID}; padding: 5pt 4pt; text-align: center; vertical-align: middle; font-size: 12pt; overflow-wrap: break-word; word-break: normal; }}
th {{ background: #{NAVY}; color: #fff; font-weight: bold; }}
tbody tr:nth-child(odd) td {{ background: #{PALE_BLUE}; }}
tr {{ break-inside: avoid; page-break-inside: avoid; }}
img {{ display: block; max-width: 100%; max-height: 5.8in; height: auto; margin: 8pt auto; }}
p:has(> img) {{ text-align: center; break-inside: avoid-page; break-after: avoid-page; page-break-inside: avoid; page-break-after: avoid; }}
p:has(> img[alt*="flow"]), p:has(> img[alt*="Flow"]) {{ max-width: {MAX_DIAGRAM_WIDTH_IN}in; margin-left: auto; margin-right: auto; }}
p:has(> img[alt*="flow"]) > img, p:has(> img[alt*="Flow"]) > img {{ max-width: {MAX_DIAGRAM_WIDTH_IN}in; max-height: {MAX_DIAGRAM_HEIGHT_IN}in; }}
p:has(> img[alt*="Figure 7"]), p:has(> img[alt*="Figure 8"]) {{ max-width: {MAX_DIAGRAM_WIDTH_IN}in; margin-left: auto; margin-right: auto; }}
p:has(> img[alt*="Figure 7"]) > img {{ max-width: {MAX_DIAGRAM_WIDTH_IN}in; max-height: {MAX_FIGURE_7_HEIGHT_IN}in; }}
p:has(> img[alt*="Figure 8"]) > img {{ max-width: {MAX_DIAGRAM_WIDTH_IN}in; max-height: {MAX_FIGURE_8_HEIGHT_IN}in; }}
p:has(> em) {{ text-align: center; break-inside: avoid-page; break-before: avoid-page; page-break-inside: avoid; page-break-before: avoid; }}
p:has(> em) + table {{ break-before: avoid-page; page-break-before: avoid; }}
a {{ color: #{NAVY}; }}
</style>
</head>
<body>
<section class="cover">
  <p class="course"><strong>CSE421</strong> - High Performance Computing</p>
  <p class="project">High Pass Filter</p>
  <h1>Project Report</h1>
  <img src="{cover_logo_uri()}" alt="Faculty logo">
  <p class="team">Team 14</p>
  <div class="names">{names}</div>
  <p class="submitted">Submitted to:</p>
  {instructors}
  <p class="submitted" style="margin-top:20pt">Project code:</p>
  <p class="link">GitHub: <a href="{GITHUB_URL}">{GITHUB_URL}</a></p>
  <p class="link">Google Drive: <a href="{DRIVE_URL}">{DRIVE_URL}</a></p>
</section>
{indexes}
<main>{sections}</main>
</body>
</html>"""


def set_run_font(run, size: float = BODY_SIZE, bold: bool = False, italic: bool = False, color: str = TEXT, name: str = "Arial") -> None:
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor.from_string(color)


def set_paragraph_format(paragraph, before: float = 0, after: float = 6, line_spacing: float = 1.15) -> None:
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = line_spacing


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = tc_pr.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        tc_pr.append(shading)
    shading.set(qn("w:fill"), fill)


def set_cell_margins(cell, top: int = 100, start: int = 90, bottom: int = 100, end: int = 90) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), GRID)


def repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def set_section_vertical_alignment(section, value: str) -> None:
    sect_pr = section._sectPr
    element = sect_pr.find(qn("w:vAlign"))
    if element is None:
        element = OxmlElement("w:vAlign")
        title_page = sect_pr.find(qn("w:titlePg"))
        if title_page is None:
            sect_pr.append(element)
        else:
            title_page.addprevious(element)
    element.set(qn("w:val"), value)


def set_section_page_border(section, color: str | None) -> None:
    sect_pr = section._sectPr
    existing = sect_pr.find(qn("w:pgBorders"))
    if existing is not None:
        sect_pr.remove(existing)
    if color is None:
        return

    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    borders.set(qn("w:display"), "allPages")
    for edge_name in ("top", "left", "bottom", "right"):
        edge = OxmlElement(f"w:{edge_name}")
        edge.set(qn("w:val"), "single")
        edge.set(qn("w:sz"), "12")
        edge.set(qn("w:space"), "36")
        edge.set(qn("w:color"), color)
        borders.append(edge)

    page_margins = sect_pr.find(qn("w:pgMar"))
    if page_margins is None:
        sect_pr.append(borders)
    else:
        page_margins.addnext(borders)


def add_inline(paragraph, node: Node | str, bold: bool = False, italic: bool = False, code: bool = False, link: bool = False) -> None:
    if isinstance(node, str):
        if node:
            run = paragraph.add_run(node)
            set_run_font(
                run,
                size=10 if code else BODY_SIZE,
                bold=bold,
                italic=italic,
                color=NAVY if link else TEXT,
                name="Consolas" if code else "Arial",
            )
            if link:
                run.font.underline = True
        return
    if node.tag == "br":
        paragraph.add_run().add_break()
        return
    if node.tag == "img":
        return
    next_bold = bold or node.tag in ("strong", "b")
    next_italic = italic or node.tag in ("em", "i")
    next_code = code or node.tag == "code"
    next_link = link or node.tag == "a"
    for child in node.children:
        add_inline(paragraph, child, next_bold, next_italic, next_code, next_link)


def add_image(paragraph, image_node: Node, source_path: Path) -> None:
    image_path = resolve_image_src(image_node.attrs.get("src", ""), source_path)
    image = Image.from_file(str(image_path))
    alt = image_node.attrs.get("alt", "").lower()
    flowchart = "flow" in alt
    figure_7 = "figure 7" in alt
    figure_8 = "figure 8" in alt
    width_limit = MAX_DIAGRAM_WIDTH_IN if flowchart else MAX_IMAGE_WIDTH_IN
    if figure_7:
        height_limit = MAX_FIGURE_7_HEIGHT_IN
    elif figure_8:
        height_limit = MAX_FIGURE_8_HEIGHT_IN
    else:
        height_limit = MAX_DIAGRAM_HEIGHT_IN if flowchart else MAX_IMAGE_HEIGHT_IN
    aspect = image.px_width / image.px_height
    width = min(width_limit, height_limit * aspect)
    height = width / aspect
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.keep_together = True
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run()
    run.add_picture(str(image_path), width=Inches(width), height=Inches(height))


def add_paragraph_content(document, node: Node, source_path: Path, paragraph=None, centered: bool = False):
    if paragraph is None:
        paragraph = document.add_paragraph()
    if centered:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for child in node.children:
        if isinstance(child, Node) and child.tag == "img":
            add_image(paragraph, child, source_path)
        else:
            add_inline(paragraph, child)
    set_paragraph_format(paragraph)
    paragraph.paragraph_format.keep_together = True
    return paragraph


def table_rows(table_node: Node) -> list[list[Node]]:
    rows = []
    for child in table_node.children:
        if isinstance(child, Node) and child.tag == "tr":
            rows.append([cell for cell in child.children if isinstance(cell, Node) and cell.tag in ("th", "td")])
        elif isinstance(child, Node) and child.tag in ("thead", "tbody", "tfoot"):
            rows.extend(
                [[cell for cell in row.children if isinstance(cell, Node) and cell.tag in ("th", "td")]
                 for row in child.children if isinstance(row, Node) and row.tag == "tr"]
            )
    return rows


def add_table(document, node: Node, source_path: Path) -> None:
    rows = table_rows(node)
    if not rows:
        return
    columns = max(len(row) for row in rows)
    table = document.add_table(rows=len(rows), cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    column_width = Inches(MAX_IMAGE_WIDTH_IN / columns)
    for column in table.columns:
        column.width = column_width
    set_table_borders(table)
    for row_index, cells in enumerate(rows):
        row = table.rows[row_index]
        prevent_row_split(row)
        if row_index == 0:
            repeat_table_header(row)
        for col_index in range(columns):
            cell = row.cells[col_index]
            cell.width = column_width
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            if row_index == 0:
                set_cell_shading(cell, NAVY)
            elif row_index % 2 == 1:
                set_cell_shading(cell, PALE_BLUE)
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_paragraph_format(paragraph, after=0, line_spacing=1.05)
            paragraph.paragraph_format.keep_together = True
            paragraph.paragraph_format.keep_with_next = row_index < len(rows) - 1
            if col_index < len(cells):
                for child in cells[col_index].children:
                    add_inline(paragraph, child, bold=row_index == 0)
                for run in paragraph.runs:
                    set_run_font(
                        run,
                        size=BODY_SIZE,
                        bold=row_index == 0,
                        color="FFFFFF" if row_index == 0 else TEXT,
                    )
    spacer = document.add_paragraph()
    set_paragraph_format(spacer, after=4, line_spacing=1.0)


def add_list(document, node: Node, source_path: Path, level: int = 0) -> None:
    style = "List Number" if node.tag == "ol" else "List Bullet"
    for item in (child for child in node.children if isinstance(child, Node) and child.tag == "li"):
        paragraph = document.add_paragraph(style=style)
        paragraph.paragraph_format.left_indent = Inches(0.25 * level)
        set_paragraph_format(paragraph, after=3)
        paragraph.paragraph_format.keep_together = True
        for child in item.children:
            if isinstance(child, Node) and child.tag in ("ul", "ol"):
                add_list(document, child, source_path, level + 1)
            else:
                add_inline(paragraph, child)


def add_preformatted(document, node: Node) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Inches(0.08)
    paragraph.paragraph_format.right_indent = Inches(0.08)
    set_paragraph_format(paragraph, before=3, after=8, line_spacing=1.05)
    paragraph.paragraph_format.keep_together = True
    text = plain_text(node).rstrip()
    run = paragraph.add_run(text)
    set_run_font(run, size=10, name="Consolas", color=TEXT)
    p_pr = paragraph._p.get_or_add_pPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), LIGHT_GRAY)
    p_pr.append(shading)


def add_blocks(document, root: Node, source_path: Path, heading_state: dict[str, int]) -> None:
    for node in root.children:
        if isinstance(node, str):
            continue
        if node.tag in ("h1", "h2", "h3", "h4"):
            level = int(node.tag[1])
            paragraph = document.add_paragraph(style=f"Heading {min(level, 3)}")
            if level == 1:
                if heading_state["major"]:
                    paragraph.paragraph_format.page_break_before = True
                heading_state["major"] += 1
            set_paragraph_format(paragraph, before=10 if level == 1 else 12, after=6)
            for child in node.children:
                add_inline(paragraph, child, bold=True)
            for run in paragraph.runs:
                set_run_font(run, size=TITLE_SIZE if level == 1 else SUBTITLE_SIZE, bold=True, color=NAVY)
        elif node.tag == "p":
            text = plain_text(node).strip()
            image_nodes = [child for child in node.children if isinstance(child, Node) and child.tag == "img"]
            figure_caption = text.startswith("Figure ")
            table_caption = text.startswith("Table ")
            caption = figure_caption or table_caption
            paragraph = add_paragraph_content(document, node, source_path, centered=bool(image_nodes) or caption)
            standalone_label = (
                len(node.children) == 1
                and isinstance(node.children[0], Node)
                and node.children[0].tag in ("strong", "b")
            )
            if standalone_label:
                paragraph.paragraph_format.keep_with_next = True
            if table_caption:
                paragraph.paragraph_format.keep_with_next = True
            if caption:
                for run in paragraph.runs:
                    run.font.italic = True
        elif node.tag in ("ul", "ol"):
            add_list(document, node, source_path)
        elif node.tag == "table":
            add_table(document, node, source_path)
        elif node.tag == "pre":
            add_preformatted(document, node)
        elif node.tag == "blockquote":
            for child in node.children:
                if isinstance(child, Node) and child.tag == "p":
                    paragraph = add_paragraph_content(document, child, source_path)
                    paragraph.paragraph_format.left_indent = Inches(0.2)
                    for run in paragraph.runs:
                        run.font.color.rgb = RGBColor.from_string(NAVY)
        elif node.tag == "hr":
            paragraph = document.add_paragraph()
            set_paragraph_format(paragraph, before=4, after=4)
        else:
            add_blocks(document, node, source_path, heading_state)


def configure_styles(document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(BODY_SIZE)
    normal.font.color.rgb = RGBColor.from_string(TEXT)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for style_name, size in (("Heading 1", TITLE_SIZE), ("Heading 2", SUBTITLE_SIZE), ("Heading 3", SUBTITLE_SIZE)):
        style = document.styles[style_name]
        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(NAVY)
        style.paragraph_format.keep_with_next = True
    for style_name in ("List Bullet", "List Number"):
        style = document.styles[style_name]
        style.font.name = "Arial"
        style.font.size = Pt(BODY_SIZE)


def add_hyperlink(paragraph, url: str, size: float) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    r_id = paragraph.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    for tag, attrs in (("w:rFonts", {"w:ascii": "Arial", "w:hAnsi": "Arial"}), ("w:color", {"w:val": NAVY}), ("w:sz", {"w:val": str(int(size * 2))}), ("w:u", {"w:val": "single"})):
        el = OxmlElement(tag)
        for k, v in attrs.items():
            el.set(qn(k), v)
        props.append(el)
    run.append(props)
    text = OxmlElement("w:t")
    text.text = url
    run.append(text)
    link.append(run)
    paragraph._p.append(link)


def add_cover(document) -> None:
    section = document.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Inches(PAGE_MARGIN_IN)
    section.bottom_margin = Inches(PAGE_MARGIN_IN)
    section.left_margin = Inches(PAGE_MARGIN_IN)
    section.right_margin = Inches(PAGE_MARGIN_IN)
    set_section_vertical_alignment(section, "center")
    set_section_page_border(section, NAVY)

    course = document.add_paragraph()
    course.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(course, after=4)
    set_run_font(course.add_run("CSE421"), size=COVER_SUBTITLE_SIZE, bold=True)
    set_run_font(course.add_run(" - High Performance Computing"), size=COVER_SUBTITLE_SIZE)

    project = document.add_paragraph()
    project.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(project, after=4)
    set_run_font(project.add_run("High Pass Filter"), size=COVER_SUBTITLE_SIZE, color=NAVY)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(title, after=8)
    set_run_font(title.add_run("Project Report"), size=COVER_TITLE_SIZE, bold=True, color=NAVY)

    image = Image.from_file(str(LOGO_PATH))
    requested_logo_width = COVER_LOGO_WIDTH_MM / 25.4
    logo_width = min(requested_logo_width, image.px_width / image.px_height * requested_logo_width)
    logo = document.add_paragraph()
    logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(logo, after=18)
    logo.add_run().add_picture(str(LOGO_PATH), width=Inches(logo_width))

    team = document.add_paragraph()
    team.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(team, before=18, after=4)
    set_run_font(team.add_run("Team 14"), size=COVER_BODY_SIZE, bold=True, color=NAVY)

    for name in COVER_NAMES:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_format(paragraph, after=2, line_spacing=1.1)
        set_run_font(paragraph.add_run(name), size=COVER_BODY_SIZE)

    submitted = document.add_paragraph()
    submitted.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(submitted, before=20, after=4)
    set_run_font(submitted.add_run("Submitted to:"), size=COVER_BODY_SIZE, bold=True)

    for instructor in COVER_INSTRUCTORS:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_format(paragraph, after=2, line_spacing=1.1)
        set_run_font(paragraph.add_run(instructor), size=COVER_BODY_SIZE)

    code = document.add_paragraph()
    code.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_format(code, before=14, after=4)
    set_run_font(code.add_run("Project code:"), size=COVER_BODY_SIZE, bold=True)

    for label, url in (("GitHub: ", GITHUB_URL), ("Google Drive: ", DRIVE_URL)):
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_format(paragraph, after=2, line_spacing=1.1)
        set_run_font(paragraph.add_run(label), size=COVER_LINK_SIZE)
        add_hyperlink(paragraph, url, COVER_LINK_SIZE)

    body_section = document.add_section(WD_SECTION.NEW_PAGE)
    body_section.page_width = Cm(21.0)
    body_section.page_height = Cm(29.7)
    body_section.top_margin = Inches(PAGE_MARGIN_IN)
    body_section.bottom_margin = Inches(PAGE_MARGIN_IN)
    body_section.left_margin = Inches(PAGE_MARGIN_IN)
    body_section.right_margin = Inches(PAGE_MARGIN_IN)
    set_section_vertical_alignment(body_section, "top")
    set_section_page_border(body_section, None)


def add_index_entry(document, item: dict[str, str | int], page_map: dict[str, int]) -> None:
    key = str(item["key"])
    if key not in page_map:
        raise KeyError(f"No page number was resolved for '{item['label']}'.")
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.left_indent = Inches(0.25 * int(item["level"]))
    paragraph.paragraph_format.keep_together = True
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Inches(MAX_IMAGE_WIDTH_IN),
        WD_TAB_ALIGNMENT.RIGHT,
        WD_TAB_LEADER.DOTS,
    )
    set_paragraph_format(paragraph, after=4, line_spacing=1.05)
    set_run_font(paragraph.add_run(str(item["label"])), size=BODY_SIZE)
    set_run_font(paragraph.add_run(f"\t{page_map[key]}"), size=BODY_SIZE)


def add_index_pages(document, page_map: dict[str, int]) -> None:
    items = collect_report_index_items()
    pages = (
        ("Table of Contents", "toc"),
        ("List of Figures", "figures"),
        ("List of Tables", "tables"),
    )
    for title, category in pages:
        heading = document.add_paragraph(style="Heading 1")
        heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_paragraph_format(heading, after=12)
        set_run_font(heading.add_run(title), size=TITLE_SIZE, bold=True, color=NAVY)
        for item in items[category]:
            add_index_entry(document, item, page_map)
        document.add_page_break()


def build_docx(
    page_map: dict[str, int] | None = None,
    overwrite: bool = False,
    output_path: Path | None = None,
) -> Path:
    if not LOGO_PATH.is_file():
        raise FileNotFoundError(f"Missing cover logo asset: {LOGO_PATH}")
    if page_map is None:
        page_map = extract_page_map(PDF_PATH, start_page=5)
    target_path = output_path or DOCX_PATH
    if target_path.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite {target_path}; pass --overwrite to replace it.")
    target_path.parent.mkdir(parents=True, exist_ok=True)

    document = Document()
    configure_styles(document)
    add_cover(document)
    add_index_pages(document, page_map)
    document.core_properties.title = "CSE421 High-Performance High-Pass Filter"
    document.core_properties.subject = "Sequential, OpenMP and MPI implementations"
    document.core_properties.author = "Team 14"
    document.core_properties.comments = ""
    heading_state = {"major": 0}
    for source_path in REPORT_PARTS:
        fragment = markdown_html(source_path)
        root = parse_html_fragment(fragment)
        add_blocks(document, root, source_path, heading_state)
    document.save(target_path)
    return target_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="replace an existing Word report")
    args = parser.parse_args()
    output = build_docx(overwrite=args.overwrite)
    print(f"Created editable Word report: {output}")


if __name__ == "__main__":
    main()
