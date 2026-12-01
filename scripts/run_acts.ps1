# Agent-Musume batch 1: one-shot idle actions (start = end = resting keyframe), --quality, mouth closed.
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
Set-Location (Split-Path $PSScriptRoot -Parent)
$log = "outputs\acts.log"
"$(Get-Date -f s) start short acts" | Add-Content $log -Encoding utf8
python -X utf8 scripts\clip.py act_flower act_peek act_hmph --quality --frames 49 *>> $log
"$(Get-Date -f s) start long acts" | Add-Content $log -Encoding utf8
python -X utf8 scripts\clip.py act_stretch act_doze --quality --frames 65 *>> $log
"$(Get-Date -f s) ALLDONE" | Add-Content $log -Encoding utf8
