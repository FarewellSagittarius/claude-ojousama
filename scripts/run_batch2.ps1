# Agent-Musume batch 2: writing pose (loop + 4 transitions) and the done / oops one-shot actions. --quality, mouth closed.
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
Set-Location (Split-Path $PSScriptRoot -Parent)
$log = "outputs\batch2.log"
function step($what, [scriptblock]$cmd) { "$(Get-Date -f s) start $what" | Out-File -Append -Encoding utf8 $log; & $cmd 2>&1 | Out-File -Append -Encoding utf8 $log }
step "write loop" { python -X utf8 scripts\clip.py write --quality }
step "write transitions" { python -X utf8 scripts\clip.py --trans think:write write:think idle:write write:idle --quality }
step "acts" { python -X utf8 scripts\clip.py act_done act_oops --quality --frames 49 }
"$(Get-Date -f s) ALLDONE" | Out-File -Append -Encoding utf8 $log
