# Install coolify-docker-deploy into project agent skill folders.
# Copies runtime skill files only (excludes tests/ and evals/).
param(
    [string]$TargetRoot = "."
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$SkillSrc = Join-Path $Root "skills\coolify-docker-deploy"

if (-not (Test-Path (Join-Path $SkillSrc "SKILL.md"))) {
    Write-Error "skill not found at $SkillSrc"
}

function Copy-SkillRuntime {
    param([string]$Dest)

    $parent = Split-Path $Dest
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    if (Test-Path $Dest) {
        Remove-Item -Recurse -Force $Dest
    }
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null

    # /E copy tree; /XD skip heavy/dev-only folders that belong in the registry repo
    robocopy $SkillSrc $Dest /E /XD tests evals __pycache__ .pytest_cache `
        /XF *.pyc /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
    # robocopy exit codes 0-7 are success
    if ($LASTEXITCODE -ge 8) {
        throw "robocopy failed with exit code $LASTEXITCODE"
    }
    $global:LASTEXITCODE = 0
}

$AgentsDest = Join-Path $TargetRoot ".agents\skills\coolify-docker-deploy"
$ClaudeDest = Join-Path $TargetRoot ".claude\skills\coolify-docker-deploy"

Copy-SkillRuntime -Dest $AgentsDest
Copy-SkillRuntime -Dest $ClaudeDest

Write-Host "Installed coolify-docker-deploy (runtime files only; tests/evals excluded)"
Write-Host "  Cursor / Antigravity / Codex: $AgentsDest"
Write-Host "  Claude Code:                  $ClaudeDest"
Write-Host "Trigger: /coolify-docker-deploy"
Write-Host "Validate: python $AgentsDest\scripts\validate_deploy.py ."
