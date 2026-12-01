# check_mpi.ps1 - builds hpf_seq and hpf_mpi, runs MPI with several -n and k,
# and checks that every MPI output is byte-identical to the sequential one.
#
# Run from anywhere (needs Visual Studio 2022 + MS-MPI SDK):
#   powershell -ExecutionPolicy Bypass -File scripts\check_mpi.ps1
# Fewer runs:
#   powershell -ExecutionPolicy Bypass -File scripts\check_mpi.ps1 -Procs 1,2,4 -Ks 3,5
#
# Output files go to tmp_check\ (ignored by git).

param(
    [string]$Procs = "1,2,3,4,8",
    [string]$Ks = "3,5,7,9"
)
# given as text so "-Procs 1,2,4" also works with powershell -File
$procList = @($Procs -split "," | ForEach-Object { [int]$_ })
$kList = @($Ks -split "," | ForEach-Object { [int]$_ })

Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force tmp_check | Out-Null

# ---- build ---------------------------------------------------------------
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -property installationPath
$vcvars = Join-Path $vs "VC\Auxiliary\Build\vcvars64.bat"
$mpiexec = Join-Path $env:MSMPI_BIN "mpiexec.exe"

$build = "call `"$vcvars`" >nul 2>&1 && " +
         "cl /nologo /EHsc /O2 /openmp /I common /I third_party seq\hpf_seq.cpp /Fo:tmp_check\ /Fe:tmp_check\hpf_seq.exe && " +
         "cl /nologo /EHsc /O2 /I common /I third_party /I `"%MSMPI_INC%.`" mpi\hpf_mpi.cpp /Fo:tmp_check\ /Fe:tmp_check\hpf_mpi.exe /link /LIBPATH:`"%MSMPI_LIB64%.`" msmpi.lib"
cmd /c "($build) > tmp_check\build.log 2>&1"
if ($LASTEXITCODE -ne 0) {
    Write-Host "BUILD FAILED. Errors:" -ForegroundColor Red
    Select-String -Path tmp_check\build.log -Pattern "error" | ForEach-Object { $_.Line }
    exit 1
}
Write-Host "build OK"

# runs mpiexec with a time limit so a deadlock shows up as HANG instead of freezing
function Run-Mpi($n, $argsList) {
    $out = "tmp_check\mpi_stdout.txt"
    $p = Start-Process -FilePath $mpiexec -ArgumentList (@("-n", $n, "tmp_check\hpf_mpi.exe") + $argsList) `
         -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError "tmp_check\mpi_stderr.txt"
    if (-not $p.WaitForExit(60000)) {
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        Get-Process hpf_mpi -ErrorAction SilentlyContinue | Stop-Process -Force
        return @{ Hang = $true; Exit = -1; Text = "" }
    }
    return @{ Hang = $false; Exit = $p.ExitCode; Text = (Get-Content $out -Raw) }
}

$images = @(
    "images\synthetic\edge_cases\tiny_5x5.png",
    "images\synthetic\edge_cases\wide_100x7.png",
    "images\synthetic\edge_cases\tall_7x100.png",
    "images\synthetic\edge_cases\scene_512x512_RGBA.png",
    "images\synthetic\patterns\pattern_stripes_h_8.png",
    "benchmark\lena_1001x777_odd.png"
)

$pass = 0; $fail = 0
foreach ($img in $images) {
    foreach ($k in $kList) {
        Remove-Item tmp_check\seq.png -ErrorAction SilentlyContinue
        $seqLine = & tmp_check\hpf_seq.exe $img tmp_check\seq.png $k | Select-String "RESULT"
        $H = [int](($seqLine.Line -split ",")[3])
        $seqHash = (Get-FileHash tmp_check\seq.png).Hash
        $r = [math]::Floor($k / 2)

        foreach ($n in $procList) {
            Remove-Item tmp_check\mpi.png -ErrorAction SilentlyContinue
            $res = Run-Mpi $n @($img, "tmp_check\mpi.png", $k)
            $rows = [math]::Ceiling($H / $n)
            $name = "{0,-48} k={1} n={2}" -f $img, $k, $n

            if ($res.Hang) {
                $verdict = "FAIL (HANG: probably a deadlock)"
            }
            elseif ($rows -lt $r) {
                # too few rows per rank: the guard must stop the program cleanly
                if ($res.Text -match "Too many processes" -and $res.Exit -ne 0 -and -not (Test-Path tmp_check\mpi.png)) {
                    $verdict = "PASS (guard: rows=$rows < r=$r)"
                } else {
                    $verdict = "FAIL (rows=$rows < r=$r, expected the 'Too many processes' guard)"
                }
            }
            elseif (-not (Test-Path tmp_check\mpi.png)) {
                $verdict = "FAIL (no output image, exit=$($res.Exit))"
            }
            elseif ((Get-FileHash tmp_check\mpi.png).Hash -eq $seqHash) {
                $verdict = "PASS"
            }
            else {
                $verdict = "FAIL (output differs from seq)"
            }

            if ($verdict.StartsWith("PASS")) { $pass++; $c = "Green" } else { $fail++; $c = "Red" }
            Write-Host "$name  $verdict" -ForegroundColor $c
        }
    }
}

# ---- error cases: must exit with an error, not hang -------------------------
$errCases = @(
    @{ Name = "missing file";  Args = @("nofile.png", "tmp_check\x.png", "3") },
    @{ Name = "even k (4)";    Args = @("benchmark\lena_512x512.png", "tmp_check\x.png", "4") },
    @{ Name = "no arguments";  Args = @() }
)
foreach ($e in $errCases) {
    $res = Run-Mpi 4 $e.Args
    if (-not $res.Hang -and $res.Exit -ne 0) { $pass++; Write-Host ("{0,-60} PASS (clean error exit)" -f $e.Name) -ForegroundColor Green }
    else { $fail++; Write-Host ("{0,-60} FAIL (hang={1}, exit={2})" -f $e.Name, $res.Hang, $res.Exit) -ForegroundColor Red }
}

Write-Host ""
Write-Host "PASS: $pass   FAIL: $fail" -ForegroundColor $(if ($fail -eq 0) { "Green" } else { "Red" })
if ($fail -ne 0) { exit 1 }
