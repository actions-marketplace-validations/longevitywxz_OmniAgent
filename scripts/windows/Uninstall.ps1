[CmdletBinding()]
param([switch]$Quiet)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath($PSScriptRoot)
$index = Join-Path $root 'OmniAgent-contents.json'
$info = Get-Content -LiteralPath $index -Encoding UTF8 -Raw | ConvertFrom-Json
if ($info.name -ne 'OmniAgent' -or $info.version -notmatch '^\d+\.\d+\.\d+$') { throw 'Unexpected installer metadata.' }
if ((Get-Item -LiteralPath $root).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Cannot uninstall through a link.' }
if (-not $Quiet -and (Read-Host "Close Studio first. Remove OmniAgent $($info.version) from $root ? [y/N]") -ne 'y') { exit 0 }
$dirs = @{}
$files = New-Object 'Collections.Generic.List[string]'
$sha = [Security.Cryptography.SHA256]::Create()
foreach ($record in $info.files) {
    if ($record.path -match '(^/|\\|:|(^|/)\.{1,2}(/|$))') { throw 'Invalid installer path.' }
    $full = [IO.Path]::GetFullPath((Join-Path $root $record.path))
    if (-not $full.StartsWith($root + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid installer path.' }
    if (-not [IO.File]::Exists($full)) { continue }
    $dir = [IO.Path]::GetDirectoryName($full)
    while ($dir -ne $root) {
        if (-not $dirs.ContainsKey($dir)) {
            if ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked directory, stopping.' }
            $dirs[$dir] = $true
        }
        $dir = [IO.Path]::GetDirectoryName($dir)
    }
    if ((Get-Item -LiteralPath $full).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked file, stopping.' }
    $inputFile = [IO.File]::OpenRead($full)
    try { $actual = [BitConverter]::ToString($sha.ComputeHash($inputFile)).Replace('-', '') }
    finally { $inputFile.Dispose() }
    if ($actual -eq $record.sha256) { $files.Add($full) }
}
$sha.Dispose()
$marker = Join-Path $root 'menu.txt'
if ([IO.File]::Exists($marker) -and [IO.File]::ReadAllText($marker) -eq $info.version) {
    $shortcut = Join-Path ([Environment]::GetFolderPath('Programs')) ("OmniAgent " + $info.version + ".lnk")
    if (Test-Path -LiteralPath $shortcut) {
        $shell = New-Object -ComObject WScript.Shell
        if ($shell.CreateShortcut($shortcut).TargetPath -eq (Join-Path $root 'OmniAgent.cmd')) {
            Remove-Item -LiteralPath $shortcut
        }
    }
    Remove-Item -LiteralPath $marker
}
foreach ($file in $files) { Remove-Item -LiteralPath $file -Force }
Remove-Item -LiteralPath $index
Set-Location -LiteralPath ([IO.Path]::GetDirectoryName($root))
foreach ($dir in ($dirs.Keys | Sort-Object Length -Descending)) {
    if (-not [IO.Directory]::GetFileSystemEntries($dir).Length) { [IO.Directory]::Delete($dir) }
}
if (-not [IO.Directory]::GetFileSystemEntries($root).Length) { [IO.Directory]::Delete($root) }
else { Write-Output 'Unlisted or modified files have been left in place.' }
