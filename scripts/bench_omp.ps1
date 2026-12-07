# M2: schedule and scaling experiments, five independent runs per setting.
param([int]$ScheduleThreads = 4)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$seq = '.\build\hpf_seq.exe'
$omp = '.\build\hpf_omp.exe'
$img = 'images\synthetic\scene\scene_4096x4096.png'
foreach ($path in @($seq,$omp,$img)) { if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing: $path" } }
if ($ScheduleThreads -lt 1) { throw 'ScheduleThreads must be positive.' }
$dir = 'tmp_omp_bench'
New-Item -ItemType Directory -Force $dir | Out-Null
$out = Join-Path $dir 'output.png'
$raw = New-Object 'System.Collections.Generic.List[object]'
$summary = New-Object 'System.Collections.Generic.List[object]'
$cpu = Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
$cpu | Export-Csv (Join-Path $dir 'cpu.csv') -NoTypeInformation
function Measure-Setting($version, [int]$k, [int]$threads, $schedule, $experiment) {
    $times = @()
    for ($i=1; $i -le 5; $i++) {
        Remove-Item -LiteralPath $out -ErrorAction SilentlyContinue
        if ($version -eq 'seq') { $lines = @(& $seq $img $out $k) }
        else { $lines = @(& $omp $img $out $k $threads $schedule) }
        $rc = $LASTEXITCODE
        if ($rc -ne 0 -or !(Test-Path -LiteralPath $out)) { throw "Execution failed: $version k=$k threads=$threads schedule=$schedule : $lines" }
        $result = @($lines | Where-Object { $_ -match '^RESULT,' })
        if ($result.Count -ne 1) { throw "Expected one RESULT line: $lines" }
        $p = $result[0].Split(',')
        if ($p.Count -ne 8 -or $p[1] -ne $version -or [int]$p[2] -ne 4096 -or [int]$p[3] -ne 4096 -or [int]$p[4] -ne $k -or [int]$p[5] -ne $threads) { throw "Unexpected RESULT: $result" }
        $actual = 1
        if ($version -eq 'omp') {
            $team = @($lines | Where-Object { $_ -match '^THREADS,' })
            if ($team.Count -ne 1 -or $team[0] -notmatch '^THREADS,([0-9]+),([0-9]+)$') { throw "Missing or invalid THREADS line: $lines" }
            $requested = [int]$Matches[1]
            $actual = [int]$Matches[2]
            if ($requested -ne $threads -or $actual -ne $threads) { throw "Requested $threads threads, but actual team size was $actual. Benchmark stopped." }
        }
        $ms = [double]::Parse($p[6], [Globalization.CultureInfo]::InvariantCulture)
        if ($ms -le 0 -or [double]::IsNaN($ms) -or [double]::IsInfinity($ms)) { throw "Invalid timing: $result" }
        $times += $ms
        $raw.Add([pscustomobject]@{Experiment=$experiment;Version=$version;Width=4096;Height=4096;Kernel=$k;Threads=$threads;ActualThreads=$actual;Schedule=$schedule;Run=$i;Compute_ms=$ms})
        Write-Host "$experiment $version k=$k threads=$threads schedule=$schedule run=$i : $ms ms"
    }
    return ($times | Sort-Object)[2]
}
foreach ($k in @(3,9)) {
    $base = Measure-Setting 'seq' $k 1 'none' 'baseline'
    $summary.Add([pscustomobject]@{Experiment='baseline';Version='seq';Kernel=$k;Threads=1;Schedule='none';Median_ms=$base;Speedup=1;Efficiency_pct=100})
    foreach ($s in @('static','dynamic','guided')) {
        $m = Measure-Setting 'omp' $k $ScheduleThreads $s 'schedule'
        $summary.Add([pscustomobject]@{Experiment='schedule';Version='omp';Kernel=$k;Threads=$ScheduleThreads;Schedule=$s;Median_ms=$m;Speedup=$base/$m;Efficiency_pct=100*$base/$m/$ScheduleThreads})
    }
    foreach ($n in @(1,2,4,8,16)) {
        $m = Measure-Setting 'omp' $k $n 'static' 'scaling'
        $summary.Add([pscustomobject]@{Experiment='scaling';Version='omp';Kernel=$k;Threads=$n;Schedule='static';Median_ms=$m;Speedup=$base/$m;Efficiency_pct=100*$base/$m/$n})
    }
}
$raw | Export-Csv (Join-Path $dir 'runs.csv') -NoTypeInformation
$summary | Export-Csv (Join-Path $dir 'summary.csv') -NoTypeInformation
$summary | Format-Table -AutoSize
Write-Host "Completed $($raw.Count) runs. Results: $dir\runs.csv and $dir\summary.csv"
