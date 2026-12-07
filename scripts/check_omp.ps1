# Run from the repository root after compiling both programs.
param(
    [string]$Threads = '1,2,4,8',
    [string]$Ks = '3,5,7,9',
    [string]$Schedules = 'static,dynamic,guided',
    [switch]$AllImages,
    [string]$Out = 'tmp_omp_check/correctness.csv'
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$seq = '.\build\hpf_seq.exe'
$omp = '.\build\hpf_omp.exe'
if (!(Test-Path $seq) -or !(Test-Path $omp)) { throw 'Compile both programs first.' }
$dir = 'tmp_omp_check'
New-Item -ItemType Directory -Force $dir | Out-Null
$customOut = $PSBoundParameters.ContainsKey('Out')
if ($customOut -and (Test-Path -LiteralPath $Out)) { throw "Output already exists: $Out" }
$parent = Split-Path -Parent $Out
if ($parent) { New-Item -ItemType Directory -Force $parent | Out-Null }
$seqOut = Join-Path $dir 'seq.png'
$ompOut = Join-Path $dir 'omp.png'
$images = @(
    'images\real\kodak\kodim01.png',
    'images\synthetic\edge_cases\tiny_5x5.png',
    'images\synthetic\edge_cases\wide_100x7.png',
    'images\synthetic\edge_cases\tall_7x100.png',
    'images\synthetic\edge_cases\scene_512x512_RGBA.png',
    'images\synthetic\scene\scene_1001x777_odd.png'
)
if ($AllImages) {
    $images = @(Get-ChildItem images -Recurse -File | Where-Object { $_.Extension -in '.png','.jpg','.jpeg','.bmp' } | ForEach-Object { $_.FullName })
}
$results = @()
foreach ($img in $images) {
    foreach ($k in ($Ks -split ',')) {
        Remove-Item $seqOut -ErrorAction SilentlyContinue
        & $seq $img $seqOut $k | Out-Host
        if ($LASTEXITCODE -ne 0 -or !(Test-Path $seqOut)) { throw "Sequential reference failed: $img k=$k" }
        foreach ($n in ($Threads -split ',')) {
            foreach ($s in ($Schedules -split ',')) {
                Remove-Item $ompOut -ErrorAction SilentlyContinue
                & $omp $img $ompOut $k $n $s | Out-Null
                $ok = $false
                if ($LASTEXITCODE -eq 0 -and (Test-Path $ompOut)) {
                    & fc.exe /b $seqOut $ompOut | Out-Null
                    $ok = ($LASTEXITCODE -eq 0)
                }
                $status = if ($ok) { 'PASS' } else { 'FAIL' }
                $color = if ($ok) { 'Green' } else { 'Red' }
                Write-Host "$status : $img k=$k threads=$n schedule=$s" -ForegroundColor $color
                $results += [pscustomobject]@{Image=$img; Kernel=$k; Threads=$n; Schedule=$s; Status=$status}
            }
        }
    }
}
if ($customOut) {
    $results | Export-Csv -LiteralPath $Out -NoTypeInformation -NoClobber
} else {
    $results | Export-Csv -LiteralPath $Out -NoTypeInformation
}
Write-Host "Saved results: $Out"
$passed = @($results | Where-Object Status -eq 'PASS').Count
$failed = $results.Count - $passed
Write-Host "TOTAL: $($results.Count) | PASS: $passed | FAIL: $failed"
if ($failed -gt 0) { exit 1 }
exit 0
