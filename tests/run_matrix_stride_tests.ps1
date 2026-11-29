$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$source = Join-Path $repoRoot 'benchmarks\matrix_stride.c'
$compiler = Get-Command gcc, clang -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $compiler) {
    throw 'A C11 compiler (gcc or clang) is required to run the matrix benchmark tests.'
}

$testBinary = Join-Path $env:TEMP 'matrix_stride_test.exe'
try {
    & $compiler.Source -std=c11 -O2 -Wall -Wextra -Werror -pedantic $source -o $testBinary
    if ($LASTEXITCODE -ne 0) {
        throw "C benchmark compilation failed with exit code $LASTEXITCODE."
    }

    $output = & $testBinary 8 32 4 2
    if ($LASTEXITCODE -ne 0 -or $output -notmatch 'rows=8 columns=32 stride=4 repeats=2 bytes=2048 checksum=') {
        throw 'Matrix stride smoke test failed.'
    }

    $previousErrorActionPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $testBinary 0 32 4 2 *> $null
        $invalidInputExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ($invalidInputExitCode -eq 0) {
        throw 'Invalid dimensions were accepted.'
    }

    Write-Output 'Matrix stride smoke tests passed.'
}
finally {
    if (Test-Path -LiteralPath $testBinary) {
        Remove-Item -LiteralPath $testBinary -Force
    }
}
