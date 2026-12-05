param(
    [string]$CMake = 'cmake',
    [string]$Generator = 'Visual Studio 18 2026',
    [string]$Perl = 'C:/Program Files/Git/usr/bin/perl.exe'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$source = '.build-deps/aom-source'
$build = '.build-deps/aom-build'
if (-not (Test-Path -LiteralPath "$source/CMakeLists.txt")) {
    New-Item -ItemType Directory -Force $source | Out-Null
    tar.exe -xf decoder_sources/libaom-v3.13.1.tar.gz -C $source
    if ($LASTEXITCODE -ne 0) { throw 'libaom source extraction failed' }
}
Copy-Item -LiteralPath av1/inspect.c -Destination "$source/examples/inspect.c" -Force
$options = @(
    '-DAOM_TARGET_CPU=generic', '-DCONFIG_INSPECTION=1', '-DCONFIG_ACCOUNTING=1',
    '-DCONFIG_AV1_ENCODER=0', '-DCONFIG_MULTITHREAD=0', '-DENABLE_TESTS=0',
    '-DENABLE_DOCS=0', '-DENABLE_TOOLS=0', '-DENABLE_EXAMPLES=1'
)
& $CMake -S $source -B $build -G $Generator -A x64 "-DPERL_EXECUTABLE=$Perl" @options
if ($LASTEXITCODE -ne 0) { throw 'libaom configuration failed' }
& $CMake --build $build --config Release --target inspect --parallel 6
if ($LASTEXITCODE -ne 0) { throw 'libaom compilation failed' }
Copy-Item -LiteralPath "$build/Release/inspect.exe" -Destination tools/CodecLabAv1.exe -Force
