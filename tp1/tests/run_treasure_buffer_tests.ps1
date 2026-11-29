$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$compiler = Get-Command g++, clang++ -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $compiler) {
    throw 'A C++17 compiler (g++ or clang++) is required to run the Treasure Buffer tests.'
}

$testBinary = Join-Path $env:TEMP 'treasure_buffer_test.exe'
$testSource = Join-Path $PSScriptRoot 'treasure_buffer_test.cc'
try {
    & $compiler.Source -std=c++17 -Wall -Wextra -Werror -pedantic `
        -I $repoRoot $testSource -o $testBinary
    if ($LASTEXITCODE -ne 0) {
        throw "C++ test compilation failed for $testSource."
    }

    & $testBinary
    if ($LASTEXITCODE -ne 0) {
        throw "Treasure Buffer tests failed for $testSource."
    }
}
finally {
    if (Test-Path -LiteralPath $testBinary) {
        Remove-Item -LiteralPath $testBinary -Force
    }
}
