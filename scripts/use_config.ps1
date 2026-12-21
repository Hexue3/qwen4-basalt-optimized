# Switches the 8051 basalt server to a config file.
# Usage:  powershell -NoProfile -ExecutionPolicy Bypass -File C:\Qwen4-Basalt\use_config.ps1 -Config C:\Qwen4-Basalt\basalt_config.512k.json
param([string]$Config = 'C:\Qwen4-Basalt\basalt_config.json')

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Config)) { throw "config not found: $Config" }
$exe = 'C:\Qwen4-Basalt\basalt-v0.10.0-windows-x64\bin\basalt.exe'
$dir = 'C:\Qwen4-Basalt\basalt-v0.10.0-windows-x64'

# stop the old server launcher tree (basalt.exe serve ...); the python server and engine are its descendants
$old = Get-CimInstance Win32_Process -Filter "Name='basalt.exe'" | Where-Object { $_.CommandLine -match ' serve ' }
foreach ($p in $old) { & taskkill /PID $p.ProcessId /T /F 2>$null | Out-Null }
Start-Sleep -Seconds 2

$name = [IO.Path]::GetFileNameWithoutExtension($Config)
$log = "C:\Qwen4-Basalt\logs\basalt-8051-$name.log"
$err = "C:\Qwen4-Basalt\logs\basalt-8051-$name.err.log"
Start-Process -FilePath $exe -ArgumentList @('serve', '--config', $Config) -WorkingDirectory $dir -RedirectStandardOutput $log -RedirectStandardError $err -WindowStyle Hidden | Out-Null

$py = 'C:\Users\hhh\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py -X utf8 'C:\Qwen4-Basalt\wait_health.py' 300
if ($LASTEXITCODE -ne 0) { Write-Output "not loaded; see $log"; exit 1 }
Write-Output "config=$Config log=$log"
