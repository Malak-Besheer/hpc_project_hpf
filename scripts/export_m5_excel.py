#!/usr/bin/env python3
import csv
import statistics
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "benchmark"
OUTPUT = BENCHMARK / "m5_benchmarks.xlsx"
OMP_WORKERS = {3: 8, 5: 16, 9: 16}

RAW_FIELDS = {
    "version": "Version",
    "width": "W",
    "height": "H",
    "k": "k",
    "workers": "Workers",
    "run": "Run",
    "compute_ms": "Compute ms",
    "total_ms": "Total ms",
    "actual_workers": "Actual workers",
}
SUMMARY_FIELDS = {
    "version": "Version",
    "width": "W",
    "height": "H",
    "k": "k",
    "workers": "Workers",
    "runs": "Runs",
    "median_compute_ms": "Compute median ms",
    "median_total_ms": "Total median ms",
    "compute_speedup": "Compute speedup",
    "compute_efficiency_pct": "Compute eff %",
    "total_speedup": "Total speedup",
    "total_efficiency_pct": "Total eff %",
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def number(field, value):
    if field in {"version"}:
        return value
    if field in {
        "width", "height", "k", "workers", "run", "runs", "actual_workers",
    }:
        return int(value)
    return float(value)


def format_sheet(ws, widths, table_name, style="TableStyleMedium2"):
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 32
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for column, width in widths.items():
        ws.column_dimensions[column].width = width
    table = Table(
        displayName=table_name,
        ref=f"A1:{get_column_letter(ws.max_column)}{ws.max_row}",
    )
    table.tableStyleInfo = TableStyleInfo(
        name=style,
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws.add_table(table)
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def add_csv_sheet(workbook, name, path, fields, table_name, widths):
    rows = read_csv(path)
    ws = workbook.create_sheet(name)
    headers = list(fields)
    ws.append([fields[field] for field in headers])
    for row in rows:
        ws.append([number(field, row[field]) for field in headers])

    integer_headers = {"width", "height", "k", "workers", "run", "runs", "actual_workers"}
    for column_index, field in enumerate(headers, 1):
        for row_index in range(2, ws.max_row + 1):
            cell = ws.cell(row_index, column_index)
            cell.alignment = Alignment(vertical="center")
            if field in integer_headers:
                cell.number_format = "0"
            elif field.endswith("_ms"):
                cell.number_format = "0.000"
            elif field.endswith("_speedup"):
                cell.number_format = '0.000"x"'
            elif field.endswith("_pct"):
                cell.number_format = '0.0"%"'
    format_sheet(ws, widths, table_name)
    return rows


def five_run_stats(rows, version, k, workers, field):
    values = sorted(
        float(row[field])
        for row in rows
        if row["version"] == version
        and int(row["width"]) == 8192
        and int(row["k"]) == k
        and int(row["workers"]) == workers
    )
    if len(values) != 5:
        raise ValueError(f"Expected five {version} runs for k={k}, workers={workers}")
    return statistics.median(values), values[0], values[-1]


def add_comparison_sheet(workbook, run_data):
    ws = workbook.active
    ws.title = "Compare 8192"
    headers = [
        "Batch", "k", "Seq median ms", "Seq min ms", "Seq max ms",
        "OMP threads", "OMP median ms", "OMP min ms", "OMP max ms",
        "OMP speedup", "OMP eff %",
        "MPI ranks", "MPI total median ms", "MPI total min ms", "MPI total max ms",
        "MPI speedup", "MPI eff %",
    ]
    ws.append(headers)

    for batch, rows in run_data:
        for k in (3, 5, 9):
            omp_workers = OMP_WORKERS[k]
            seq = five_run_stats(rows, "seq", k, 1, "compute_ms")
            omp = five_run_stats(rows, "omp", k, omp_workers, "compute_ms")
            mpi = five_run_stats(rows, "mpi", k, 16, "total_ms")
            omp_speedup = seq[0] / omp[0]
            mpi_speedup = seq[0] / mpi[0]
            ws.append([
                batch, k, *seq, omp_workers, *omp,
                omp_speedup, 100 * omp_speedup / omp_workers,
                16, *mpi, mpi_speedup, 100 * mpi_speedup / 16,
            ])

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="center")
            if cell.column == 1:
                continue
            if cell.column in {2, 6, 12}:
                cell.number_format = "0"
            elif cell.column in {10, 16}:
                cell.number_format = '0.00"x"'
            elif cell.column in {11, 17}:
                cell.number_format = '0.0"%"'
            else:
                cell.number_format = "0.0"

    widths = {
        "A": 10, "B": 6, "C": 14, "D": 12, "E": 12,
        "F": 12, "G": 14, "H": 12, "I": 12, "J": 12,
        "K": 12, "L": 10, "M": 16, "N": 14, "O": 14,
        "P": 12, "Q": 12,
    }
    format_sheet(ws, widths, "Compare8192", "TableStyleMedium4")


def main():
    if OUTPUT.exists():
        raise SystemExit(f"Refusing to overwrite existing workbook: {OUTPUT}")

    run_data = []
    workbook = Workbook()

    specs = [
        ("R1 Raw", "m5_wsl_raw.csv", RAW_FIELDS, "Run1Raw",
         {"A": 10, "B": 7, "C": 7, "D": 6, "E": 10, "F": 7,
          "G": 13, "H": 13, "I": 15}),
        ("R1 Summary", "m5_wsl_summary.csv", SUMMARY_FIELDS, "Run1Summary",
         {"A": 10, "B": 7, "C": 7, "D": 6, "E": 10, "F": 7,
          "G": 17, "H": 16, "I": 14, "J": 14, "K": 14, "L": 13}),
        ("R2 Raw", "m5_wsl_rerun_raw.csv", RAW_FIELDS, "Run2Raw",
         {"A": 10, "B": 7, "C": 7, "D": 6, "E": 10, "F": 7,
          "G": 13, "H": 13, "I": 15}),
        ("R2 Summary", "m5_wsl_rerun_summary.csv", SUMMARY_FIELDS, "Run2Summary",
         {"A": 10, "B": 7, "C": 7, "D": 6, "E": 10, "F": 7,
          "G": 17, "H": 16, "I": 14, "J": 14, "K": 14, "L": 13}),
    ]

    raw_files = {
        "R1": BENCHMARK / "m5_wsl_raw.csv",
        "R2": BENCHMARK / "m5_wsl_rerun_raw.csv",
    }
    for batch, path in raw_files.items():
        run_data.append((batch, read_csv(path)))

    for name, filename, fields, table_name, widths in specs:
        add_csv_sheet(workbook, name, BENCHMARK / filename, fields, table_name, widths)

    add_comparison_sheet(workbook, run_data)
    workbook.active = 0
    workbook.properties.title = "M5 High-Pass Filter Benchmark Results"
    workbook.properties.subject = "Two WSL benchmark batches with five-run ranges"
    workbook.save(OUTPUT)
    print(f"Created formatted workbook: {OUTPUT}")


if __name__ == "__main__":
    main()
