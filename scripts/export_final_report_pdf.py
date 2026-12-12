#!/usr/bin/env python3
"""Build the page-indexed PDF and matching Word report using Microsoft Edge."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from build_final_report import (
    DOCX_PATH,
    INITIAL_INDEX_PAGE_COUNT,
    OUTPUT_DIR,
    PDF_PATH,
    build_docx,
    extract_page_map,
    report_html_document,
    shift_page_map,
)


EDGE_CANDIDATES = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)

BODY_START_PAGE = 2 + INITIAL_INDEX_PAGE_COUNT
FIRST_SECTION_KEY = "heading:1. Problem and sequential implementation"
FIRST_SECTION_MARKER = "1. Problem and sequential implementation"


def find_edge() -> Path:
    executable = shutil.which("msedge.exe") or shutil.which("msedge")
    if executable:
        return Path(executable)
    for candidate in EDGE_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Microsoft Edge was not found. Install Edge to export the PDF.")


def render_pdf(edge: Path, html: str, output_path: Path, temp_path: Path, name: str) -> None:
    html_path = temp_path / f"{name}.html"
    profile_path = temp_path / f"{name}-edge-profile"
    html_path.write_text(html, encoding="utf-8")
    if output_path.exists():
        output_path.unlink()
    command = [
        str(edge),
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--allow-file-access-from-files",
        f"--user-data-dir={profile_path}",
        f"--print-to-pdf={output_path}",
        "--no-pdf-header-footer",
        html_path.as_uri(),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    if result.returncode != 0:
        details = "\n".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
        raise RuntimeError(f"Edge PDF export failed with exit code {result.returncode}.\n{details}")
    if not output_path.is_file() or output_path.stat().st_size < 1000:
        raise RuntimeError(f"Edge completed without producing a valid PDF at {output_path}")


def export_report(overwrite: bool = False) -> tuple[Path, Path]:
    existing = [path for path in (PDF_PATH, DOCX_PATH) if path.exists()]
    if existing and not overwrite:
        raise FileExistsError(
            "Refusing to overwrite existing report files; pass --overwrite to replace them: "
            + ", ".join(str(path) for path in existing)
        )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    edge = find_edge()

    with tempfile.TemporaryDirectory(prefix="hpf-final-report-") as temp_dir:
        temp_path = Path(temp_dir)
        base_pdf = temp_path / "report-without-indexes.pdf"
        staged_pdf = temp_path / "HPF_Final_Report.pdf"
        staged_docx = temp_path / "HPF_Final_Report.docx"

        render_pdf(edge, report_html_document(include_indexes=False), base_pdf, temp_path, "base")
        base_map = extract_page_map(base_pdf, start_page=2)
        predicted_map = shift_page_map(base_map, INITIAL_INDEX_PAGE_COUNT)
        render_pdf(
            edge,
            report_html_document(predicted_map, include_indexes=True),
            staged_pdf,
            temp_path,
            "indexed",
        )
        actual_map = extract_page_map(
            staged_pdf,
            start_page=BODY_START_PAGE,
            body_start_marker=FIRST_SECTION_MARKER,
        )
        index_page_count = actual_map[FIRST_SECTION_KEY] - base_map[FIRST_SECTION_KEY]
        if index_page_count < INITIAL_INDEX_PAGE_COUNT:
            raise RuntimeError("The contents and figure/table lists overlap the report body.")

        if actual_map != predicted_map:
            render_pdf(
                edge,
                report_html_document(actual_map, include_indexes=True),
                staged_pdf,
                temp_path,
                "indexed-corrected",
            )
            checked_map = extract_page_map(
                staged_pdf,
                start_page=BODY_START_PAGE,
                body_start_marker=FIRST_SECTION_MARKER,
            )
            if checked_map != actual_map:
                raise RuntimeError("Page numbers changed after the index correction; refusing stale indexes.")

        build_docx(page_map=actual_map, overwrite=True, output_path=staged_docx)
        if staged_docx.stat().st_size < 1000:
            raise RuntimeError("The Word report builder produced an unexpectedly small file.")
        os.replace(staged_docx, DOCX_PATH)
        os.replace(staged_pdf, PDF_PATH)

    return DOCX_PATH, PDF_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="replace existing report files")
    args = parser.parse_args()
    docx_path, pdf_path = export_report(overwrite=args.overwrite)
    print(f"Created editable Word report: {docx_path}")
    print(f"Created PDF report: {pdf_path}")


if __name__ == "__main__":
    main()
