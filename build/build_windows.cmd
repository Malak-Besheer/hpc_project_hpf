@echo off
setlocal
pushd "%~dp0.." || exit /b 1
where cl >nul 2>&1 || (echo ERROR: Open the x64 Native Tools Command Prompt first.& goto fail)
if /i "%~1"=="seq" goto seq
if /i "%~1"=="omp" goto omp
if /i "%~1"=="mpi" goto mpi
if /i "%~1"=="all" goto seq
if "%~1"=="" goto seq
echo Usage: build_windows.cmd [seq^|omp^|mpi^|all]
goto fail
:seq
cl /nologo /EHsc /O2 /openmp /Icommon /Ithird_party seq\hpf_seq.cpp /Fe:build\hpf_seq.exe /Fo:build\hpf_seq.obj
if errorlevel 1 goto fail
if /i "%~1"=="seq" goto success
:omp
cl /nologo /EHsc /O2 /openmp /Icommon /Ithird_party omp\hpf_omp.cpp /Fe:build\hpf_omp.exe /Fo:build\hpf_omp.obj
if errorlevel 1 goto fail
if /i "%~1"=="omp" goto success
:mpi
if not defined MSMPI_INC (echo ERROR: MS-MPI SDK include path is missing.& goto fail)
if not defined MSMPI_LIB64 (echo ERROR: MS-MPI SDK library path is missing.& goto fail)
cl /nologo /EHsc /O2 /Icommon /Ithird_party /I "%MSMPI_INC%." mpi\hpf_mpi.cpp /Fe:build\hpf_mpi.exe /Fo:build\hpf_mpi.obj /link /LIBPATH:"%MSMPI_LIB64%." msmpi.lib
if errorlevel 1 goto fail
:success
echo BUILD SUCCESS
popd
exit /b 0
:fail
echo BUILD FAILED
popd
exit /b 1
