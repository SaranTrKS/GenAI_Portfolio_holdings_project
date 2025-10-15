$ErrorActionPreference = "Stop"

# Common Neo4j installation paths
$possiblePaths = @(
    "C:\Program Files\Neo4j",
    "C:\Users\$env:USERNAME\AppData\Local\Neo4j",
    "C:\Neo4j"
)

$neo4jPath = $null

# Find Neo4j installation
foreach ($path in $possiblePaths) {
    if (Test-Path $path) {
        $neo4jPath = $path
        break
    }
}

if ($null -eq $neo4jPath) {
    Write-Host "Neo4j installation not found in common locations."
    $neo4jPath = Read-Host "Please enter the full path to your Neo4j installation"
    
    if (-not (Test-Path $neo4jPath)) {
        Write-Error "Invalid path provided. Please verify your Neo4j installation path."
        exit 1
    }
}

# Find conf directory
$confPath = Join-Path $neo4jPath "conf"
$confFile = Join-Path $confPath "neo4j.conf"

if (-not (Test-Path $confPath)) {
    New-Item -ItemType Directory -Path $confPath
}

# Backup existing config if it exists
if (Test-Path $confFile) {
    $backupFile = "$confFile.backup"
    Copy-Item $confFile $backupFile
    Write-Host "Backed up existing configuration to: $backupFile"
}

# Add or update the configuration
$configContent = Get-Content $confFile -ErrorAction SilentlyContinue
if ($null -eq $configContent) {
    $configContent = @()
}

$settingExists = $false
$newConfig = @()

foreach ($line in $configContent) {
    if ($line -match "^#?\s*dbms\.security\.allow_csv_import_from_file_urls\s*=") {
        $newConfig += "dbms.security.allow_csv_import_from_file_urls=true"
        $settingExists = $true
    } else {
        $newConfig += $line
    }
}

if (-not $settingExists) {
    $newConfig += ""
    $newConfig += "# Allow CSV imports from file URLs"
    $newConfig += "dbms.security.allow_csv_import_from_file_urls=true"
}

$newConfig | Set-Content $confFile

Write-Host "Configuration updated successfully!"
Write-Host "Please restart Neo4j for the changes to take effect."
Write-Host "Configuration file location: $confFile"