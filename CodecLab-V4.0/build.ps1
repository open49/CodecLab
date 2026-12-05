param(
    [string]$Python = 'python',
    [string]$DependencyPath,
    [switch]$UseInstalledDependencies,
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
if ($DependencyPath) {
    $resolvedDependencies = (Resolve-Path -LiteralPath $DependencyPath).Path
    $env:PYTHONPATH = if ($env:PYTHONPATH) { "$resolvedDependencies;$env:PYTHONPATH" } else { $resolvedDependencies }
}

function Invoke-Python {
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "Python exited with code $LASTEXITCODE" }
}

foreach ($toolName in @('ffmpeg', 'ffprobe', 'TAppDecoder', 'CodecLabAv1')) {
    $binary = Join-Path 'tools' "$toolName.exe"
    if (-not (Test-Path -LiteralPath $binary -PathType Leaf)) {
        throw "Missing $binary. See docs/USER_GUIDE.md for decoder build instructions."
    }
}

if (-not $UseInstalledDependencies) {
    $localPackages = Join-Path $PSScriptRoot '.build-deps/python'
    Invoke-Python -m pip install --target $localPackages --upgrade -r requirements.txt pyinstaller==6.22.3
    $env:PYTHONPATH = if ($env:PYTHONPATH) { "$localPackages;$env:PYTHONPATH" } else { $localPackages }
}

if (-not $SkipTests) {
    $env:QT_QPA_PLATFORM = 'offscreen'
    Invoke-Python -m unittest discover -s tests -v
}
Invoke-Python -m PyInstaller --noconfirm --clean --workpath .build-deps/pyinstaller CodecLab.spec
$report = Join-Path $PSScriptRoot 'dist/smoke.json'
if (Test-Path -LiteralPath $report) { Remove-Item -LiteralPath $report }
$exe = Join-Path $PSScriptRoot 'dist/CodecLab.exe'
try {
    $env:QT_QPA_PLATFORM = 'offscreen'
    $escapedReport = '"{0}"' -f $report
    $process = Start-Process -FilePath $exe -ArgumentList @('--smoke', $escapedReport) -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit(120000)) {
        taskkill.exe /PID $process.Id /T /F | Out-Null
        throw 'Packaged CodecLab smoke test timed out.'
    }
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $report)) {
        throw "Packaged CodecLab smoke test failed (exit code $($process.ExitCode))."
    }
    Get-Content -LiteralPath $report
    if (-not $SkipTests) {
        Invoke-Python tests/packaged_checks.py $exe dist/packaged-regression.json
    }
    Get-FileHash -LiteralPath $exe
} finally {
    Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
}
