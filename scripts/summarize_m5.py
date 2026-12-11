#!/usr/bin/env python3
import csv
import statistics
import sys
from collections import defaultdict


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: summarize_m5.py <raw.csv> <summary.csv>")

    raw_path, summary_path = sys.argv[1:3]
    groups = defaultdict(list)
    with open(raw_path, newline="") as stream:
        for row in csv.DictReader(stream):
            key = (
                row["version"],
                int(row["width"]),
                int(row["height"]),
                int(row["k"]),
                int(row["workers"]),
            )
            groups[key].append(row)

    if not groups:
        raise SystemExit(f"No benchmark measurements in {raw_path}")

    medians = {}
    for key, rows in groups.items():
        medians[key] = (
            statistics.median(float(row["compute_ms"]) for row in rows),
            statistics.median(float(row["total_ms"]) for row in rows),
            len(rows),
        )

    with open(summary_path, "w", newline="") as stream:
        fields = [
            "version",
            "width",
            "height",
            "k",
            "workers",
            "runs",
            "median_compute_ms",
            "median_total_ms",
            "compute_speedup",
            "compute_efficiency_pct",
            "total_speedup",
            "total_efficiency_pct",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        ordered_keys = sorted(
            medians, key=lambda key: (key[1], key[3], key[0], key[4])
        )
        for key in ordered_keys:
            version, width, height, k, workers = key
            compute, total, run_count = medians[key]
            baseline = medians.get(("seq", width, height, k, 1))
            if baseline is None:
                raise SystemExit(
                    f"Missing sequential baseline for {width}x{height}, k={k}"
                )
            compute_speedup = baseline[0] / compute
            total_speedup = baseline[1] / total
            writer.writerow(
                {
                    "version": version,
                    "width": width,
                    "height": height,
                    "k": k,
                    "workers": workers,
                    "runs": run_count,
                    "median_compute_ms": f"{compute:.3f}",
                    "median_total_ms": f"{total:.3f}",
                    "compute_speedup": f"{compute_speedup:.3f}",
                    "compute_efficiency_pct": f"{100 * compute_speedup / workers:.1f}",
                    "total_speedup": f"{total_speedup:.3f}",
                    "total_efficiency_pct": f"{100 * total_speedup / workers:.1f}",
                }
            )

    print(f"Median summary: {summary_path} ({len(medians)} configurations)")


if __name__ == "__main__":
    main()
