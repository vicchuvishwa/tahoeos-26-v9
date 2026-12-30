# Build TahoeOS 26 bootable ISO on Windows using Docker Desktop (requires Linux containers + WSL2 backend).
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker Desktop is not installed. Either install Docker Desktop (WSL2 backend) or run .github/workflows/build-iso.yml on GitHub Actions to build the ISO in the cloud."
}

$OutDir = Join-Path $Root "out"
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir | Out-Null }

Write-Host "==> Starting archlinux:latest container to build TahoeOS 26 ISO..." -ForegroundColor Cyan
docker run --rm --privileged `
    -v "${Root}:/src:rw" `
    -w /src `
    archlinux:latest `
    bash -c "chmod +x /src/build.sh /src/overlay/usr/local/bin/tahoe-* && ./build.sh"

Write-Host "==> Done. Check $OutDir for your bootable .iso file." -ForegroundColor Green
