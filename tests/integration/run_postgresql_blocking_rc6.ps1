param(
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._:-]{0,199}$')][string]$LoadCredentialAlias
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$desktop = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop' -or
    (Get-Process -Id $PID).Path -ne $desktop -or (Get-Location).Path -ne $root) {
    throw 'Run on the authorized Windows PowerShell Desktop from the project root.'
}
$python = (Resolve-Path -LiteralPath '.venv/Scripts/python.exe').Path
$reports = (Resolve-Path -LiteralPath 'reports').Path
$target = [IO.Path]::GetFullPath((Join-Path $root $OutputDirectory))
if (-not $target.StartsWith($reports + [IO.Path]::DirectorySeparatorChar,
    [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $target)) {
    throw 'Choose a new output directory under reports.'
}
$docker = Get-Command docker.exe -ErrorAction Stop
$containers = @(& $docker.Source ps --filter publish=5432 --format '{{.Image}}|{{.Ports}}' |
    Where-Object { $_ -match '^(?:[^|]*/)?postgres(?::[^|]+)?\|.*:5432->5432/tcp' })
if ($LASTEXITCODE -ne 0 -or $containers.Count -ne 1) {
    throw 'Unable to confirm one authorized PostgreSQL Docker listener on host port 5432.'
}
$env:RC6_PG_HOST_GATE = 'VerifiedDesktopDocker'
try {
    $arguments = @('--output', $target)
    if ($LoadCredentialAlias) {
        $arguments += @('--load-credential-alias', $LoadCredentialAlias)
    } else {
        $arguments += '--confirmed-lab-load-profile'
    }
    & $python -X utf8 (Join-Path $PSScriptRoot 'verify_postgresql_blocking_rc6.py') @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Verification stopped. See the evidence directory.' }
}
finally {
    Remove-Item Env:RC6_PG_HOST_GATE -ErrorAction SilentlyContinue
}
