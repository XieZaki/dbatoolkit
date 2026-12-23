[CmdletBinding()]
param(
    [ValidateSet('plan','run','restore','cleanup','discard')][string]$Action='plan',
    [ValidateSet('tls','plain','mismatch','async','healthy','single','none','quorum','switch','apply','chain','two','race','flush','write')][string]$Case='chain',
    [Parameter(Mandatory)][ValidatePattern('^postgres:16\.11-bookworm@sha256:[0-9a-f]{64}$')][string]$Image,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{16}$')][string]$Batch,
    [string]$Approve='',
    [string]$Receipt=''
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if ((Get-Location).Path -ne $root) { throw 'Run from the project root.' }
$py=(Resolve-Path -LiteralPath '.venv/Scripts/python.exe').Path
$entry=Join-Path $PSScriptRoot 'verify_pg1611.py'
$arguments=@('-B','-X','utf8',$entry,$Action,'--case',$Case,'--token',$Batch,'--image',$Image)
if ($Action -eq 'plan') {
    & $py @arguments
    if ($LASTEXITCODE) { throw 'Plan invalid.' }
    return
}
$desktop=Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop' -or
    (Get-Process -Id $PID).Path -ne $desktop -or $Approve -cne "$Action-$Case-$Batch") {
    throw 'Live operations require explicit approval on the authorized Windows PowerShell Desktop host.'
}
if ($Action -in @('cleanup','discard')) {
    if ($Receipt -cnotmatch '^[a-f0-9]{64}$') { throw 'Reviewed receipt required.' }
    $arguments+=@('--receipt',$Receipt)
}
if (Test-Path Env:DBA_PG1611_GATE) { throw 'Nested lab invocation refused.' }
[Environment]::OSVersion
$desktop
$root
$py
$env:DBA_PG1611_GATE='Desktop-Approved'
try {
    & $py @arguments
    if ($LASTEXITCODE) { throw 'Lab stopped. Preserve evidence and check recovery.' }
} finally {
    [Environment]::SetEnvironmentVariable('DBA_PG1611_GATE',$null,'Process')
}
