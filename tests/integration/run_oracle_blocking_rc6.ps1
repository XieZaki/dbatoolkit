param(
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [switch]$PreflightOnly,
    [ValidateSet('all','tx','tm')][string]$Scene = 'all'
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
if ((Split-Path -Parent $target) -ne $reports -or (Test-Path -LiteralPath $target)) {
    throw 'Choose a new direct child of reports.'
}
$docker = (Get-Command docker.exe -ErrorAction Stop).Source
$state = & $docker inspect --type container --format '{{.State.Status}}' oraclefree
if ($LASTEXITCODE -ne 0 -or $state -ne 'running') { throw 'Authorized Docker container not running.' }
$published = @(& $docker port oraclefree 1521/tcp)
if ($LASTEXITCODE -ne 0 -or -not ($published -match '^0\.0\.0\.0:1521$|^127\.0\.0\.1:1521$')) {
    throw 'Authorized Docker TCP mapping not available.'
}
$env:RC6_ORACLE_HOST_GATE = 'DesktopDockerOraclefree'
try {
    $runner = Join-Path $PSScriptRoot 'verify_oracle_blocking_rc6.py'
    $pyArgs = @('--output', $target, '--scene', $Scene)
    if ($PreflightOnly) { $pyArgs += '--preflight-only' }
    & $python -X utf8 $runner @pyArgs
    if ($LASTEXITCODE -ne 0) { throw 'Oracle acceptance stopped. See the evidence directory.' }
}
finally {
    Remove-Item Env:RC6_ORACLE_HOST_GATE -ErrorAction SilentlyContinue
}
