# Sparse-clone only the Claude-chan materials from lmy414/ai-chan-sheets,
# then extract the 22 individual reference assets into refs/claude/.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\fetch_refs.ps1
param(
    [string]$AiRoot = $(if ($env:CLAUDE_PET_AI_ROOT) { $env:CLAUDE_PET_AI_ROOT } else { "D:\AI" })
)
$ErrorActionPreference = "Stop"
$repo = Join-Path $AiRoot "ai-chan-sheets"
if (-not (Test-Path $repo)) {
    New-Item -ItemType Directory -Force $AiRoot | Out-Null
    git clone --filter=blob:none --no-checkout https://github.com/lmy414/ai-chan-sheets.git $repo
    git -C $repo sparse-checkout set --no-cone "/*.md" "/LICENSE" "/scripts/" "*Claude*"
    git -C $repo checkout main
} else {
    git -C $repo pull --ff-only
}
python -X utf8 (Join-Path $PSScriptRoot "extract_refs.py") $repo
