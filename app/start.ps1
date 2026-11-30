# Start the pet with the shared Electron runtime (kept outside OneDrive so node_modules isn't synced).
# One-time setup elsewhere: cd <dir>; npm install electron   (or run `npm install` in this folder)
$runtime = if ($env:CLAUDE_PET_ELECTRON) { $env:CLAUDE_PET_ELECTRON } else { "D:\AI\electron-runtime\node_modules\.bin\electron.cmd" }
if (-not (Test-Path $runtime)) { $runtime = Join-Path $PSScriptRoot "node_modules\.bin\electron.cmd" }
Start-Process -FilePath $runtime -ArgumentList "`"$PSScriptRoot`"" -WindowStyle Hidden
