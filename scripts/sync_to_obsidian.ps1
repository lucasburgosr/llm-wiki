param(
    [string]$Source = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [string]$Destination = "C:\Users\User\iCloudDrive\iCloud~md~obsidian\llm-wiki",
    [switch]$Mirror
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Source)) {
    throw "La ruta de origen no existe: $Source"
}

if (-not (Get-Command robocopy -ErrorAction SilentlyContinue)) {
    throw "No se encontro 'robocopy' en el sistema."
}

if (-not (Test-Path -LiteralPath $Destination)) {
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
}

$sourcePath = (Resolve-Path -LiteralPath $Source).Path
$destinationPath = (Resolve-Path -LiteralPath $Destination).Path

$arguments = @(
    $sourcePath,
    $destinationPath,
    "/E",
    "/R:2",
    "/W:2",
    "/NFL",
    "/NDL",
    "/NP",
    "/XD", ".git", ".obsidian\plugins", "scripts\__pycache__", "__pycache__",
    "/XF", ".obsidian\workspace.json", "*.pyc"
)

if ($Mirror) {
    $arguments += "/MIR"
}

Write-Host "Sincronizando '$sourcePath' -> '$destinationPath'"
if ($Mirror) {
    Write-Host "Modo mirror activo: tambien se eliminaran archivos en destino que ya no existan en origen."
}
else {
    Write-Host "Modo copy activo: copia y actualiza archivos sin borrar extras en destino."
}

& robocopy @arguments
$exitCode = $LASTEXITCODE

if ($exitCode -ge 8) {
    throw "robocopy fallo con codigo $exitCode"
}

Write-Host "Sincronizacion completada. Codigo robocopy: $exitCode"
