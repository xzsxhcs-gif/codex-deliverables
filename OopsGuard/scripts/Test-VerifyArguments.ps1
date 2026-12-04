# Requires a Release build of OopsGuard.Tests for the *host* OS.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$tmp = Join-Path ([IO.Path]::GetTempPath()) ("OopsGuard-argv-" + [guid]::NewGuid().ToString('N'))
$oldPath = $env:PATH
$oldLog = $env:OOPSGUARD_TEST_ARGV_LOG
$oldFail = $env:OOPSGUARD_TEST_FAIL_STEP
try {
    New-Item -ItemType Directory $tmp | Out-Null
    $bin = Join-Path $root 'tests/OopsGuard.Tests/bin/Release/net10.0'
    Copy-Item "$bin/*" $tmp -Recurse
    $ext = if ($IsWindows) { '.exe' } else { '' }
    Copy-Item (Join-Path $tmp "OopsGuard.Tests$ext") (Join-Path $tmp "dotnet$ext")
    $ps = (Get-Process -Id $PID).Path
    $env:PATH = $tmp + [IO.Path]::PathSeparator + $oldPath
    $env:OOPSGUARD_TEST_ARGV_LOG = Join-Path $tmp 'commands.jsonl'
    $verify = Join-Path $PSScriptRoot 'Verify-Windows.ps1'
    $expected = @('--version', 'restore', 'build', 'run', 'publish')
    foreach ($failure in @('', 'restore', 'build', 'run', 'publish')) {
        [IO.File]::WriteAllText($env:OOPSGUARD_TEST_ARGV_LOG, '')
        $env:OOPSGUARD_TEST_FAIL_STEP = $failure
        $output = & $ps -NoProfile -File $verify -SkipUiSmoke 2>&1
        $code = $LASTEXITCODE
        $lines = @(Get-Content $env:OOPSGUARD_TEST_ARGV_LOG)
        $count = if ($failure) { 1 + [array]::IndexOf($expected,$failure) } else { $expected.Length }
        if ($lines.Length -ne $count -or (($code -eq 0) -ne ($failure -eq ''))) {
            throw "Unexpected exit $code / step count $($lines.Length) for [$failure]: $output"
        }
        for ($i=0;$i -lt $count;$i++) {
            $argv = @(ConvertFrom-Json -InputObject $lines[$i])
            if ($argv[0] -ne $expected[$i]) { throw "Wrong step $i" }
            if ($argv[0] -in 'restore','build' -and
                (@($argv -ceq '-m:1').Count -ne 1 -or $argv -contains '1')) { throw "Corrupt MSBuild argv: $argv" }
        }
        if ($failure) { Write-Host "PASS verification stops on native $failure exit 47" }
        else { Write-Host 'PASS native restore/build argv preserves literal -m:1 and all five dotnet invocations' }
    }
}
finally {
    $env:PATH = $oldPath
    $env:OOPSGUARD_TEST_ARGV_LOG = $oldLog
    $env:OOPSGUARD_TEST_FAIL_STEP = $oldFail
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
}
