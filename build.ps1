param(
  [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$DistRoot = Join-Path $ProjectRoot "dist"
$BuildRoot = Join-Path $ProjectRoot "build"
$IconPath = Join-Path $ProjectRoot "assets\white-coat-heart.ico"
$CharactersPath = Join-Path $ProjectRoot "characters"
$AppPath = Join-Path $ProjectRoot "app.py"

Push-Location $ProjectRoot
try {
  & $Python -c "import PIL, PyInstaller"
  if ($LASTEXITCODE -ne 0) {
    throw "Missing build dependencies. Run: $Python -m pip install -r requirements-dev.txt"
  }
  & $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "WhiteCoatHeartPet" `
    --icon $IconPath `
    --add-data "$CharactersPath;characters" `
    --distpath $DistRoot `
    --workpath $BuildRoot `
    --specpath $BuildRoot `
    $AppPath
  if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed with exit code $LASTEXITCODE"
  }
} finally {
  Pop-Location
}
