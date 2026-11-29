$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$compiler = Get-Command g++, clang++ -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $compiler) {
    throw 'A C++17 compiler (g++ or clang++) is required to run the Treasure Buffer tests.'
}

$testBinaries = @(
    (Join-Path $env:TEMP 'treasure_buffer_test.exe'),
    (Join-Path $env:TEMP 'gem5_treasure_buffer_test.exe')
)
$testSources = @(
    (Join-Path $PSScriptRoot 'treasure_buffer_test.cc'),
    (Join-Path $PSScriptRoot 'gem5_treasure_buffer_test.cc')
)
try {
    for ($index = 0; $index -lt $testSources.Count; $index++) {
        & $compiler.Source -std=c++17 -Wall -Wextra -Werror -pedantic `
            -I $repoRoot $testSources[$index] -o $testBinaries[$index]
        if ($LASTEXITCODE -ne 0) {
            throw "C++ test compilation failed for $($testSources[$index])."
        }

        & $testBinaries[$index]
        if ($LASTEXITCODE -ne 0) {
            throw "Treasure Buffer tests failed for $($testSources[$index])."
        }
    }
}
finally {
    foreach ($testBinary in $testBinaries) {
        if (Test-Path -LiteralPath $testBinary) {
            Remove-Item -LiteralPath $testBinary -Force
        }
    }
}
