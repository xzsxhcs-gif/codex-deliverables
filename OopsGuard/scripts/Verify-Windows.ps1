[CmdletBinding()]
param([switch]$SkipUiSmoke)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Push-Location (Join-Path $PSScriptRoot '..')
try {
    function Invoke-Dotnet {
        & dotnet @args
        if ($LASTEXITCODE -ne 0) { throw "dotnet failed (exit $LASTEXITCODE)" }
    }
    Invoke-Dotnet --version
    Invoke-Dotnet restore OopsGuard.slnx --locked-mode -m:1
    Invoke-Dotnet build OopsGuard.slnx -c Release --no-restore -m:1
    Invoke-Dotnet run --project tests/OopsGuard.Tests -c Release --no-build
    Invoke-Dotnet publish src/OopsGuard.Desktop -c Release -r win-x64 --self-contained true -o artifacts/win-x64
    if (-not $SkipUiSmoke) {
        $app = Start-Process -FilePath (Resolve-Path 'artifacts/win-x64/OopsGuard.exe') -ArgumentList '--ui-smoke' -PassThru
        if (-not $app.WaitForExit(45000)) { $app.Kill(); throw 'WPF smoke timed out' }
        if ($app.ExitCode -ne 0) { throw "WPF smoke failed (exit $($app.ExitCode))" }
        Write-Host 'PASS WPF navigation / three themes / first-run guards off'
    }
}
finally { Pop-Location }
