param(
    [Parameter(Mandatory = $true)][string]$ModelPath,
    [string]$Config = (Join-Path $PSScriptRoot '..\configs\basalt_config.swift-rt6.json'),
    [string]$Out = ''
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Config)) { throw "config not found: $Config" }
if (-not (Test-Path -LiteralPath $ModelPath)) { Write-Warning "model path not found: $ModelPath (still writing it)" }
if (-not $Out) { $Out = Join-Path (Split-Path -Parent $Config) ('my-' + (Split-Path $Config -Leaf)) }

$j = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
if (Test-Path -LiteralPath $ModelPath) { $ModelPath = (Resolve-Path -LiteralPath $ModelPath).Path }
$j.models[0].model = $ModelPath
$text = $j | ConvertTo-Json -Depth 10
[IO.File]::WriteAllText($Out, $text + "`n", (New-Object System.Text.UTF8Encoding($false)))
Write-Output "wrote $Out  model=$($j.models[0].model)"
