# Stage 2: derive every state from chibi_base, then cut each result out to RGBA.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\run_batch.ps1 [-N 4]
param([int]$N = 4, [string[]]$States = @("idle","blink","talk","think","happy","shy","pout","sad","sleep","drag"))
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)
$log = "outputs\batch.log"
New-Item -ItemType Directory -Force outputs | Out-Null
"$(Get-Date -f s) start states=$($States -join ',') n=$N" | Add-Content $log
python -X utf8 scripts\derive.py @States -n $N 2>&1 | Add-Content $log
$todo = foreach ($s in $States) { Get-ChildItem "outputs\derive\$($s)_*.png" }
$todo = $todo | Where-Object { -not (Test-Path "outputs\cutout\$($_.Name)") }
if ($todo) { python -X utf8 scripts\derive.py --cutout ($todo.FullName) 2>&1 | Add-Content $log }
"$(Get-Date -f s) ALLDONE" | Add-Content $log
