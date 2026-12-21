$ErrorActionPreference = 'Continue'
$py = 'C:\Users\hhh\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$exe = 'C:\Qwen4-Basalt\basalt-v0.10.0-windows-x64\bin\basalt.exe'
$wd = 'C:\Qwen4-Basalt\basalt-v0.10.0-windows-x64'
Set-Location 'C:\Qwen4-Basalt\qwen4-bench'
$jobs = @(
  @{cfg='C:\Qwen4-Basalt\basalt_config.heretic-rt7.json'; label='heretic-v3-rt7-effxhigh'},
  @{cfg='C:\Qwen4-Basalt\basalt_config.heretic-nort.json'; label='heretic-v3-nort-effxhigh'},
  @{cfg='C:\Qwen4-Basalt\basalt_config.swift-rt7.json'; label='swift-heretic-rt7-effxhigh'},
  @{cfg='C:\Qwen4-Basalt\basalt_config.swift-nort.json'; label='swift-heretic-nort-effxhigh'}
)
foreach ($j in $jobs) {
  Get-CimInstance Win32_Process -Filter "Name='basalt.exe'" | Where-Object { $_.CommandLine -match ' serve ' } | ForEach-Object { taskkill /PID $_.ProcessId /T /F 2>$null | Out-Null }
  Start-Sleep 2
  $log = "C:\Qwen4-Basalt\logs\basalt-8051-$($j.label).log"
  Start-Process -FilePath $exe -ArgumentList @('serve', '--config', $j.cfg) -WorkingDirectory $wd -RedirectStandardOutput $log -RedirectStandardError "$log.err" -WindowStyle Hidden | Out-Null
  & $py -X utf8 'C:\Qwen4-Basalt\wait_health.py' 240
  if ($LASTEXITCODE -ne 0) { Write-Output "LOAD FAILED $($j.label)"; continue }
  $env:QWEN4_API = 'http://127.0.0.1:8051/v1/chat/completions'
  $env:QWEN4_MODEL = 'Qwen4-35B-A3B'
  $t = Get-Date
  & $py -X utf8 quality89.py --label $j.label --effort xhigh 2>&1 | Select-Object -Last 2
  Write-Output "$($j.label) done in $([math]::Round(((Get-Date) - $t).TotalSeconds, 0))s"
}
Get-CimInstance Win32_Process -Filter "Name='basalt.exe'" | Where-Object { $_.CommandLine -match ' serve ' } | ForEach-Object { taskkill /PID $_.ProcessId /T /F 2>$null | Out-Null }
Start-Sleep 2
Start-Process -FilePath $exe -ArgumentList @('serve', '--config', 'C:\Qwen4-Basalt\basalt_config.json') -WorkingDirectory $wd -RedirectStandardOutput 'C:\Qwen4-Basalt\logs\basalt-8051-restore-after-xhighmatrix.log' -RedirectStandardError 'C:\Qwen4-Basalt\logs\basalt-8051-restore-after-xhighmatrix.err.log' -WindowStyle Hidden | Out-Null
& $py -X utf8 'C:\Qwen4-Basalt\wait_health.py' 240
Write-Output 'MATRIX DONE, production restored'
