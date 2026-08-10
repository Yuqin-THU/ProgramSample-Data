param(
    [string]$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
)

$ErrorActionPreference = "Stop"

$required = @(
    "AGENTS.md", "CLAUDE.md", "MEMORY.md", "README.md", ".gitignore",
    "requirements.txt", "program.yml", "schema.yml", "registry_entry.yml",
    "config/paths.example.yml", "code/run_pipeline.py",
    "code/python/program_config.py", "code/python/validation.py",
    "code/python/release.py", "code/python/export_view.py",
    "code/python/registry.py", "code/python/01_download.py",
    "code/python/02_prepare.py", "code/python/90_validate.py",
    "code/stata/03_clean_example.do", "code/r/03_clean_example.R",
    "views/entity_period_core.yml", "docs/source.md", "docs/codebook.md",
    "scripts/validate_template.ps1"
)

$missing = @(
    $required | Where-Object {
        -not (Test-Path -LiteralPath (Join-Path $Root $_))
    }
)
if ($missing.Count -gt 0) {
    throw ("模板缺少必需文件：`n" + ($missing -join "`n"))
}

$uncovered = @(
    Get-ChildItem -LiteralPath $Root -Recurse -Directory |
        Where-Object { $_.FullName -notmatch "\\__pycache__$" } |
        ForEach-Object {
            $hasDoc = Get-ChildItem -LiteralPath $_.FullName -File -Filter "*.md" -ErrorAction SilentlyContinue
            $hasKeep = Test-Path -LiteralPath (Join-Path $_.FullName ".gitkeep")
            if (($hasDoc.Count -eq 0) -and -not $hasKeep) {
                $_.FullName.Substring($Root.Length).TrimStart("\")
            }
        }
)
if ($uncovered.Count -gt 0) {
    throw ("目录缺少中文说明或 .gitkeep：`n" + ($uncovered -join "`n"))
}

$slash = [char]92
$privateWindowsPattern = "[A-Z]:" + [regex]::Escape("$slash" + "Users" + "$slash")
$privateUnixPattern = "/" + "Users" + "/"
$textExtensions = @(".md", ".py", ".do", ".R", ".yml", ".yaml", ".txt", ".ps1")
$privateHits = @(
    Get-ChildItem -LiteralPath $Root -Recurse -File |
        Where-Object { ($textExtensions -contains $_.Extension) -or ($_.Name -eq ".gitignore") } |
        Select-String -Pattern $privateWindowsPattern, $privateUnixPattern
)
if ($privateHits.Count -gt 0) {
    throw ("发现疑似私人绝对路径：`n" + (($privateHits | ForEach-Object { "$($_.Path):$($_.LineNumber)" }) -join "`n"))
}

$gitignore = Get-Content -Raw (Join-Path $Root ".gitignore")
foreach ($pattern in @("data/raw/*", "data/working/*", "data/releases/*", "data/exports/*")) {
    if ($gitignore -notmatch [regex]::Escape($pattern)) {
        throw ".gitignore 缺少数据载荷规则：$pattern"
    }
}

$chineseDocs = @("README.md", "AGENTS.md", "docs/source.md", "docs/codebook.md")
foreach ($relative in $chineseDocs) {
    $text = Get-Content -Raw (Join-Path $Root $relative)
    if ($text.Length -lt 60 -or $text -notmatch "[\u4e00-\u9fff]") {
        throw "中文说明不完整：$relative"
    }
}

Push-Location $Root
try {
    python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) {
        throw "Data 模板测试失败，退出码：$LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

Write-Host "OK 必需文件齐全"
Write-Host "OK 目录有中文说明或 .gitkeep"
Write-Host "OK 未发现私人绝对路径"
Write-Host "OK 数据载荷忽略规则存在"
Write-Host "OK Data 模板测试通过"
