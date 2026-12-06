param(
    [Parameter(Mandatory = $true)]
    [string]$LogPath
)

$Host.UI.RawUI.WindowTitle = 'Agent Next Console'
try {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
} catch {
}

Write-Host ''
Write-Host '  Agent Next Console' -ForegroundColor Yellow
Write-Host "  log: $LogPath" -ForegroundColor DarkGray
Write-Host ('  ' + ('-' * 66)) -ForegroundColor DarkGray
Write-Host ''

if (-not (Test-Path -LiteralPath $LogPath)) {
    New-Item -ItemType File -Path $LogPath -Force | Out-Null
}

Get-Content -LiteralPath $LogPath -Encoding UTF8 -Wait -Tail 200
