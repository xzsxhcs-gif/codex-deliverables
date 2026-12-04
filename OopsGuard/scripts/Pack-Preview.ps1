# Run in a fresh Git checkout. SDK SourceLink supplies the InformationalVersion.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Destination, [switch]$SkipUiSmoke)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Push-Location (Join-Path $PSScriptRoot '..')
try {
    function Read-Git([string[]]$Argv) {
        $result = & git @Argv
        if ($LASTEXITCODE -ne 0) { throw "git command failed: $Argv" }
        $result
    }
    $head = Read-Git @('rev-parse','HEAD')
    if ($head -notmatch '^[0-9a-f]{40}$' -or (Read-Git @('status','--porcelain'))) { throw 'A clean committed checkout is required' }
    if (Test-Path 'artifacts/win-x64') { throw 'Use a fresh checkout for packaging; publish directory already exists' }
    foreach ($project in @(Get-ChildItem src,tests -Directory)) {
        foreach ($name in 'bin','obj') {
            if (Test-Path (Join-Path $project.FullName $name)) { throw 'Use a fresh checkout without prior build intermediates' }
        }
    }
    $dest = [IO.Path]::GetFullPath($Destination)
    if (Test-Path $dest) { throw "Choose a new delivery directory: $dest" }
    $root = Read-Git @('rev-parse','--show-toplevel')
    $prefix = [IO.Path]::GetRelativePath($root,$dest)
    if (-not [IO.Path]::IsPathRooted($prefix) -and $prefix -ne '..' -and
        -not $prefix.StartsWith('..' + [IO.Path]::DirectorySeparatorChar)) { throw 'Place delivery outside Git checkout' }
    $version = ([xml](Get-Content Directory.Build.props -Raw)).Project.PropertyGroup.Version
    $begin = [DateTimeOffset]::UtcNow
    & ./scripts/Verify-Windows.ps1 -SkipUiSmoke:$SkipUiSmoke
    & ./scripts/Test-VerifyArguments.ps1
    $publish = (Resolve-Path 'artifacts/win-x64').Path
    $dll = Join-Path $publish 'OopsGuard.dll'
    & dotnet run --project tests/OopsGuard.Tests -c Release --no-build -- --check-media-api $dll
    if ($LASTEXITCODE -ne 0) { throw 'Compiled GSMTC regression failed' }
    $actual = [Diagnostics.FileVersionInfo]::GetVersionInfo($dll).ProductVersion
    if ($actual -cne "$version+$head") { throw "DLL provenance mismatch: $actual" }
    if ((Read-Git @('rev-parse','HEAD')) -ne $head -or (Read-Git @('status','--porcelain'))) { throw 'Source changed during build' }
    New-Item -ItemType Directory $dest | Out-Null
    $win = Join-Path $dest "OopsGuard-$version-win-x64.zip"
    $source = Join-Path $dest "OopsGuard-$version-source.zip"
    [IO.Compression.ZipFile]::CreateFromDirectory($publish,$win)
    $tree = Read-Git @('rev-parse','--show-prefix')
    if ($tree) { Read-Git @('-C',$root,'archive','--format=zip',"--output=$source",$head,'--',$tree.TrimEnd('/')) }
    else { Read-Git @('archive','--format=zip','--prefix=OopsGuard/',"--output=$source",$head) }
    $hashes = foreach ($f in $win,$source,$dll) {
        '{0}  {1}' -f (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash.ToLowerInvariant(),[IO.Path]::GetFileName($f)
    }
    [IO.File]::WriteAllLines((Join-Path $dest 'SHA256SUMS.txt'),[string[]]$hashes)
    $sdk = & dotnet --version
    if ($LASTEXITCODE -ne 0) { throw 'SDK metadata unavailable' }
    $receipt = [ordered]@{version=$version; commit=$head; informationalVersion=$actual; sdk=$sdk
        powershell=$PSVersionTable.PSVersion.ToString(); os=[Runtime.InteropServices.RuntimeInformation]::OSDescription
        architecture=[Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString()
        beganUtc=$begin.ToString('O'); finishedUtc=[DateTimeOffset]::UtcNow.ToString('O')
        selfContained=$true; rid='win-x64'; cleanBeforeAndAfter=$true; wpfSmoke=$(if ($SkipUiSmoke) {'skipped'} else {'passed'})
        commands=@('dotnet restore OopsGuard.slnx --locked-mode -m:1','dotnet build OopsGuard.slnx -c Release --no-restore -m:1',
        'dotnet run --project tests/OopsGuard.Tests -c Release --no-build',
        'dotnet publish src/OopsGuard.Desktop -c Release -r win-x64 --self-contained true -o artifacts/win-x64',
        'scripts/Test-VerifyArguments.ps1','OopsGuard.Tests --check-media-api OopsGuard.dll')}
    [IO.File]::WriteAllText((Join-Path $dest 'BUILD-RECEIPT.json'),($receipt | ConvertTo-Json))
    Write-Host "Verified $actual"
    $hashes
}
finally { Pop-Location }
