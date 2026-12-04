[CmdletBinding()]
param([switch]$SkipUiSmoke)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Pass one explicit array. Function parameter binding never parses native
# options such as -m:1, --locked-mode, -r or --self-contained.
function Invoke-Dotnet([string[]]$ArgumentList) {
    & dotnet @ArgumentList
    $code = $LASTEXITCODE
    if ($code -ne 0) { throw "dotnet $($ArgumentList[0]) failed (exit $code)" }
}

Push-Location (Join-Path $PSScriptRoot '..')
try {
    Invoke-Dotnet -ArgumentList @('--version')
    Invoke-Dotnet -ArgumentList @('restore','OopsGuard.slnx','--locked-mode','-m:1')
    Invoke-Dotnet -ArgumentList @('build','OopsGuard.slnx','-c','Release','--no-restore','-m:1')
    Invoke-Dotnet -ArgumentList @('run','--project','tests/OopsGuard.Tests','-c','Release','--no-build')
    Invoke-Dotnet -ArgumentList @('publish','src/OopsGuard.Desktop','-c','Release','-r','win-x64','--self-contained','true','-o','artifacts/win-x64')
    if ($SkipUiSmoke) { Write-Host 'SKIP WPF smoke (explicit -SkipUiSmoke)' }
    else {
        $app = Start-Process -FilePath (Resolve-Path 'artifacts/win-x64/OopsGuard.exe') -ArgumentList '--ui-smoke' -PassThru
        if (-not $app.WaitForExit(45000)) { $app.Kill(); throw 'WPF smoke timed out' }
        if ($app.ExitCode -ne 0) { throw "WPF smoke failed (exit $($app.ExitCode))" }
        Write-Host 'PASS WPF navigation / three themes / first-run guards off'
    }
}
finally { Pop-Location }
