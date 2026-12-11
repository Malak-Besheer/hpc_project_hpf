#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

raw_csv="${1:-benchmark/m5_wsl_raw.csv}"
summary_csv="${2:-benchmark/m5_wsl_summary.csv}"
for path in "$raw_csv" "$summary_csv"; do
    if [[ -e "$path" ]]; then
        echo "Refusing to overwrite existing file: $path" >&2
        exit 1
    fi
done

read -r -a sizes <<< "${M5_SIZES:-512 1024 2048 4096 8192}"
read -r -a kernels <<< "${M5_KERNELS:-3 5 9}"
read -r -a workers <<< "${M5_WORKERS:-1 2 4 8 16}"
runs="${M5_RUNS:-5}"
output_png="/tmp/hpf_m5_bench_$$.png"
trap 'rm -f "$output_png"' EXIT

mkdir -p "$(dirname "$raw_csv")" "$(dirname "$summary_csv")"
printf 'version,width,height,k,workers,run,compute_ms,total_ms,actual_workers\n' > "$raw_csv"

record_run() {
    local version="$1"
    local width="$2"
    local height="$3"
    local k="$4"
    local requested_workers="$5"
    local run_number="$6"
    shift 6

    rm -f "$output_png"
    local output
    if ! output="$("$@" 2>&1)"; then
        echo "Benchmark command failed: $*" >&2
        echo "$output" >&2
        exit 1
    fi

    local result
    result="$(printf '%s\n' "$output" | grep '^RESULT,' || true)"
    if [[ -z "$result" ]]; then
        echo "Missing RESULT line: $*" >&2
        echo "$output" >&2
        exit 1
    fi

    local tag actual_version actual_width actual_height actual_k actual_workers compute_ms total_ms
    IFS=, read -r tag actual_version actual_width actual_height actual_k actual_workers compute_ms total_ms <<< "$result"
    if [[ "$tag" != RESULT || "$actual_version" != "$version" ||
          "$actual_width" != "$width" || "$actual_height" != "$height" ||
          "$actual_k" != "$k" || "$actual_workers" != "$requested_workers" ||
          ! -s "$output_png" ]]; then
        echo "Unexpected benchmark result or missing output: $result" >&2
        exit 1
    fi

    local actual_threads="$requested_workers"
    if [[ "$version" == omp ]]; then
        local thread_line requested actual
        thread_line="$(printf '%s\n' "$output" | grep '^THREADS,' || true)"
        IFS=, read -r tag requested actual <<< "$thread_line"
        if [[ "$tag" != THREADS || "$requested" != "$requested_workers" ||
              "$actual" != "$requested_workers" ]]; then
            echo "OpenMP team size mismatch: $thread_line" >&2
            exit 1
        fi
        actual_threads="$actual"
    fi

    printf '%s,%s,%s,%s,%s,%s,%s,%s,%s\n' "$version" "$width" "$height" "$k" \
        "$requested_workers" "$run_number" "$compute_ms" "$total_ms" "$actual_threads" >> "$raw_csv"
    printf '%s %sx%s k=%s workers=%s run=%s: %s ms compute, %s ms total\n' \
        "$version" "$width" "$height" "$k" "$requested_workers" "$run_number" \
        "$compute_ms" "$total_ms"
}

for size in "${sizes[@]}"; do
    image="benchmark/lena_${size}x${size}.png"
    if [[ ! -f "$image" ]]; then
        echo "Missing benchmark image: $image" >&2
        exit 1
    fi
    for k in "${kernels[@]}"; do
        for run in $(seq 1 "$runs"); do
            record_run seq "$size" "$size" "$k" 1 "$run" \
                ./build/hpf_seq "$image" "$output_png" "$k"
        done

        for p in "${workers[@]}"; do
            for run in $(seq 1 "$runs"); do
                record_run omp "$size" "$size" "$k" "$p" "$run" \
                    env OMP_DYNAMIC=FALSE ./build/hpf_omp "$image" "$output_png" "$k" "$p" static
            done
            for run in $(seq 1 "$runs"); do
                record_run mpi "$size" "$size" "$k" "$p" "$run" \
                    env OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1 \
                    OMPI_MCA_rmaps_base_oversubscribe=1 timeout 180s mpirun --oversubscribe -n "$p" \
                    ./build/hpf_mpi "$image" "$output_png" "$k"
            done
        done
    done
done

python3 scripts/summarize_m5.py "$raw_csv" "$summary_csv"

echo "Raw measurements: $raw_csv"
echo "Median summary:   $summary_csv"
