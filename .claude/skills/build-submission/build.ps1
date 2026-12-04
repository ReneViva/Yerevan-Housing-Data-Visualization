# Build Submission/ from the root Rmd and data/, then prove it reproduces.
#   1. Recreate Submission/ with the Rmd, README.txt and only the CSVs the Rmd reads.
#   2. Run All test: run every chunk twice in one session (no errors or warnings).
#   3. Knit the PDF inside Submission/ and remove knit by-products.
#   4. Knit again in a temporary copy and compare the PDF text (same output).
#   5. Write Submission.zip next to the folder.
[CmdletBinding()]
param(
    [string] $RscriptPath = 'D:\Softwares\Applications\R\R-4.5.0\bin\Rscript.exe',
    [string] $PandocDirectory = 'D:\Softwares\Applications\RStudio\resources\app\bin\quarto\bin\tools',
    [string] $TinyTexDirectory = "$env:APPDATA\TinyTeX\bin\windows"
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$rmdName = 'Yerevan_Housing_Research.Rmd'
$sub = Join-Path $root 'Submission'
$zip = Join-Path $root 'Submission.zip'
foreach ($p in @($RscriptPath, (Join-Path $PandocDirectory 'pandoc.exe'))) {
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw "Not found: $p" }
}
foreach ($name in @('LANG', 'LANGUAGE', 'LC_ALL', 'LC_CTYPE', 'LC_COLLATE', 'LC_MESSAGES')) {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
$env:RSTUDIO_PANDOC = $PandocDirectory
if (Test-Path -LiteralPath $TinyTexDirectory) { $env:PATH = "$TinyTexDirectory;$env:PATH" }

function Invoke-R([string] $folder, [string[]] $arguments) {
    Push-Location $folder
    try {
        & $RscriptPath --vanilla @arguments
        if ($LASTEXITCODE -ne 0) { throw "R exited with code $LASTEXITCODE in $folder" }
    }
    finally { Pop-Location }
}

function Copy-Inputs([string] $target) {
    New-Item -ItemType Directory -Path (Join-Path $target 'data') -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $root $rmdName) -Destination $target
    foreach ($csv in $script:inputs) {
        Copy-Item -LiteralPath (Join-Path $root "data\$csv") -Destination (Join-Path $target 'data')
    }
}

# ---- 1. Fresh folder with only what the Rmd reads ----
$rmdText = Get-Content -LiteralPath (Join-Path $root $rmdName) -Raw -Encoding UTF8
$script:inputs = @([regex]::Matches($rmdText, 'read\.csv\("data/([^"]+)"\)') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
if ($inputs.Count -eq 0) { throw 'No read.csv("data/...") calls found in the Rmd' }
if (Test-Path -LiteralPath $sub) { Remove-Item -LiteralPath $sub -Recurse -Force }
New-Item -ItemType Directory -Path $sub | Out-Null
Copy-Inputs $sub
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'submission-README.txt') -Destination (Join-Path $sub 'README.txt')
Write-Output ("Inputs copied: " + ($inputs -join ', '))

# ---- 2. Run All, twice ----
Invoke-R $sub @((Join-Path $PSScriptRoot 'run_all_check.R'), $rmdName)

# ---- 3. Knit the PDF inside Submission/ ----
Invoke-R $sub @((Join-Path $PSScriptRoot 'render_pdf.R'), $rmdName)
$pdf = Join-Path $sub 'Yerevan_Housing_Research.pdf'
if (-not (Test-Path -LiteralPath $pdf)) { throw 'PDF was not produced' }
foreach ($junk in @('figures', 'Yerevan_Housing_Research.tex', 'Yerevan_Housing_Research.log', 'Yerevan_Housing_Research_files')) {
    $j = Join-Path $sub $junk
    if (Test-Path -LiteralPath $j) { Remove-Item -LiteralPath $j -Recurse -Force }
}

# ---- 4. Same output from a second, independent knit ----
$copy = Join-Path ([IO.Path]::GetTempPath()) ('yerevan-repro-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $copy | Out-Null
Copy-Inputs $copy
Invoke-R $copy @((Join-Path $PSScriptRoot 'render_pdf.R'), $rmdName)
$compare = @'
import sys, pypdf
def text(p):
    return [page.extract_text() for page in pypdf.PdfReader(p).pages]
a, b = text(sys.argv[1]), text(sys.argv[2])
if a != b:
    sys.exit("FAIL: the two knits give different PDF text")
code = [s for s in ("<-", "ggplot(", "library(", "%>%", "read.csv(") if any(s in t for t in a)]
if code:
    sys.exit("FAIL: code is visible in the PDF: " + ", ".join(code))
print(f"PASS: two knits give identical text on all {len(a)} pages; no code visible")
'@
$compare | python - $pdf (Join-Path $copy 'Yerevan_Housing_Research.pdf')
if ($LASTEXITCODE -ne 0) { throw 'PDF comparison failed' }
Remove-Item -LiteralPath $copy -Recurse -Force

# ---- 5. Zip for upload ----
if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }
Compress-Archive -Path (Join-Path $sub '*') -DestinationPath $zip
Write-Output "PASS: Submission/ built and checked; zip at $zip"
Get-ChildItem -LiteralPath $sub -Recurse -File | ForEach-Object { $_.FullName.Substring($sub.Length + 1) }
