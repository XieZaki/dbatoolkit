param([Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$nativeShell = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop' -or
    (Get-Process -Id $PID).Path -ne $nativeShell) { throw 'Use the authorized native Windows PowerShell host.' }
if ((Get-Location).Path -ne $root) { throw 'Invoke from the project root.' }
$pythonPath = (Resolve-Path -LiteralPath '.venv/Scripts/python.exe').Path
$reportsPath = (Resolve-Path -LiteralPath 'reports').Path
$target = [IO.Path]::GetFullPath((Join-Path $root $OutputDirectory))
if (-not $target.StartsWith($reportsPath + [IO.Path]::DirectorySeparatorChar,
    [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $target)) {
    throw 'Choose a new output directory inside workspace reports.'
}
$docker = Get-Command docker.exe -ErrorAction Stop
$targets = @(& $docker.Source ps --filter publish=3306 --format '{{.Image}}|{{.Ports}}' |
    Where-Object { $_ -match '^(?:[^|]*/)?mysql(?::[^|]+)?\|.*:3306->3306/tcp' })
if ($LASTEXITCODE -ne 0 -or $targets.Count -ne 1) {
    throw 'Unable to verify one running MySQL Docker container published on local port 3306.'
}
$env:RC6_MYSQL_HOST_GATE = 'VerifiedDesktopDocker'
try {
    & $pythonPath -X utf8 (Join-Path $PSScriptRoot 'verify_mysql_blocking_rc6.py') --output $target
    if ($LASTEXITCODE -ne 0) { throw 'Verification stopped. See stage evidence in the output directory.' }
}
finally {
    Remove-Item Env:RC6_MYSQL_HOST_GATE -ErrorAction SilentlyContinue
}
