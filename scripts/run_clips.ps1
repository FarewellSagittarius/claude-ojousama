# Generate looping clips in the background (low priority, quiet laptop is fine).
# Usage: powershell -ExecutionPolicy Bypass -File scripts\run_clips.ps1 idle think ...
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$States = @("idle"))
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
Set-Location (Split-Path $PSScriptRoot -Parent)
$log = "outputs\clip.log"
"$(Get-Date -f s) start $($States -join ',')" | Add-Content $log -Encoding utf8
python -X utf8 scripts\clip.py @States *>> $log
"$(Get-Date -f s) ALLDONE" | Add-Content $log -Encoding utf8


