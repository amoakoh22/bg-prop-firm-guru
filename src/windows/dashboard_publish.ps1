$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$dashSrc = Join-Path $root "dashboard"
$pubDir = Join-Path $env:LOCALAPPDATA "bg-terminal-pages"
$remote = "https://github.com/Catalpa-Automations/bg-terminal.git"

if (-not (Test-Path (Join-Path $pubDir ".git"))) {
    New-Item -ItemType Directory -Force -Path $pubDir | Out-Null
    Set-Location $pubDir
    git init -b main | Out-Null
    git config user.name "Samuel Amoakoh"
    git config user.email "samuel@catalpa-automations.local"
    git remote add origin $remote
} else {
    Set-Location $pubDir
}

Get-ChildItem -Force -Path $pubDir | Where-Object { $_.Name -ne ".git" } | Remove-Item -Recurse -Force
Copy-Item -Path "$dashSrc\*" -Destination $pubDir -Recurse -Force
New-Item -ItemType File -Force -Path (Join-Path $pubDir ".nojekyll") | Out-Null

git add -A
$changes = git status --porcelain
if ($changes) {
    $ts = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    git commit -q -m "Sync BG terminal ($ts)"
    $ErrorActionPreference = "Continue"
    git fetch origin main 2>&1 | Out-Null
    git push -u origin main --force 2>&1 | Out-Null
    $rc = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($rc -ne 0) { throw "git push to bg-terminal failed with exit code $rc" }
    Write-Output "PUBLISHED: $ts"
} else {
    Write-Output "PUBLISHED: no changes"
}
