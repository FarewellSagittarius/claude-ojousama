# Regenerate every clip whose mouth moved on its own, in --quality mode with the mouth-closed prompts.
# Sequential, low priority; log in outputs\mouth_regen.log, "ALLDONE" at the end.
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
Set-Location (Split-Path $PSScriptRoot -Parent)
$log = "outputs\mouth_regen.log"
function step($what, [scriptblock]$cmd) { "$(Get-Date -f s) start $what" | Add-Content $log -Encoding utf8; & $cmd *>> $log }
# resting idle: two seeds, both kept in D:\AI\work\rest_<n> (webm + clips.json entry); the reviewer picks one
foreach ($n in 1, 2) {
  step "rest idle $n" { python -X utf8 scripts\clip.py idle --quality }
  $w = "D:\AI\work\rest_$n"; New-Item -ItemType Directory -Force $w | Out-Null
  Copy-Item assets\clips\idle.webm "$w\idle.webm" -Force
  python -X utf8 -c "import json; m=json.load(open(r'assets\clips\clips.json',encoding='utf-8')); json.dump(m['idle'], open(r'$w\meta.json','w'))"
}
step "loops" { python -X utf8 scripts\clip.py think shy pout sad sleep --quality }
step "transitions" { python -X utf8 scripts\clip.py --trans idle:pout idle:sad idle:shy idle:sleep sleep:idle --quality }
step "world walk loops" { python -X utf8 scripts\world.py loop walk_left walk_right }
step "world idle<->walk" { python -X utf8 scripts\world.py trans idle:walk_left walk_left:idle idle:walk_right walk_right:idle --dist 80 }
"$(Get-Date -f s) ALLDONE" | Add-Content $log -Encoding utf8
