[CmdletBinding()]
param([string]$Destination = (Get-Location).Path)
$ErrorActionPreference = 'Stop'
$base = 'https://raw.githubusercontent.com/xzsxhcs-gif/codex-deliverables/refs/heads/oopsguard/delivery/dev.2/OopsGuard/releases/0.1.0-dev.2'
$name = 'OopsGuard-0.1.0-dev.2-win-x64.zip'
$sha = '80561ef9fc3866de1bdbf39e327637dedbc5d52accd439ba058c0f7a43b81795'
[IO.Directory]::CreateDirectory($Destination) | Out-Null
$out = Join-Path $Destination $name
if (Test-Path -LiteralPath $out) {
    if ((Get-FileHash -LiteralPath $out).Hash -eq $sha) { Write-Output $out; return }
    throw "Another file exists: $out"
}
$tmp = "$out.$([guid]::NewGuid()).tmp"
$client = [Net.Http.HttpClient]::new()
try {
    $stream = [IO.File]::Open($tmp, 'CreateNew', 'Write', 'None')
    try {
        foreach ($i in 0..112) {
            $url = "$base/parts/part-{0:D3}" -f $i
            $bytes = $client.GetByteArrayAsync($url).GetAwaiter().GetResult()
            $stream.Write($bytes, 0, $bytes.Length)
        }
    } finally { $stream.Dispose() }
    if ((Get-FileHash -LiteralPath $tmp).Hash -ne $sha) { throw 'ZIP SHA-256 mismatch' }
    [IO.File]::Move($tmp, $out)
    Write-Output $out
} finally {
    $client.Dispose()
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp }
}
