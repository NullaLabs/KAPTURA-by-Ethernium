[CmdletBinding()]
param(
    [string]$OutputRoot = (Join-Path (Get-Location).Path "PUBLIC_REPO_BACKUPS"),
    [string]$Owner = "NullaLabs"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RecoveryBranch = "backup/pre-consolidation-2027-01-01/main"
$Repositories = @(
    @{ Name = "KAPTURA-by-Ethernium"; ExpectedRecoverySha = "0eb5bbc6ea9006f4bd2109e8383fb887a7502e2b" },
    @{ Name = "FONTS-FORGE-by-Ethernium"; ExpectedRecoverySha = "396fd58d545a5fbc0848bf2973ed33aa0240b48e" },
    @{ Name = "NullaLabs"; ExpectedRecoverySha = "c013c7909111e406259357eb73dd026a8d8aaec6" },
    @{ Name = "RYODAN-ART-CONTEST"; ExpectedRecoverySha = "424f133be3624d94196fa53f166f40a2df048ea6" }
)

function Invoke-GitChecked {
    param([string[]]$Arguments, [string]$WorkingDirectory)
    $output = & git -C $WorkingDirectory @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw ("Git command failed. Directory: " + $WorkingDirectory + " Args: " + ($Arguments -join " ") + [Environment]::NewLine + ($output | Out-String))
    }
    return ($output | Out-String).Trim()
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Git was not found on PATH. Install Git for Windows and retry."
}
if (-not (Get-Command Expand-Archive -ErrorAction SilentlyContinue)) {
    throw "Expand-Archive is unavailable. Use Windows PowerShell 5.1 or PowerShell 7."
}

New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
$RunStamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$TempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("nullalabs-public-backup-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $TempRoot | Out-Null

try {
    foreach ($Repository in $Repositories) {
        $Name = $Repository.Name
        $FullName = "$Owner/$Name"
        $RemoteUrl = "https://github.com/$FullName.git"
        $MirrorPath = Join-Path $TempRoot ($Name + ".git")
        $PackageRoot = Join-Path $TempRoot ($Name + "-package")
        $SnapshotRoot = Join-Path $PackageRoot "source-snapshot"
        $MirrorContainer = Join-Path $PackageRoot "_git-mirror"
        $SnapshotArchive = Join-Path $TempRoot ($Name + "-main-snapshot.zip")
        $ZipPath = Join-Path $OutputRoot ($Name + "_PUBLIC_FULL_BACKUP_" + $RunStamp + ".zip")

        $PartialZip = $ZipPath + ".partial.zip"
        if ((Test-Path -LiteralPath $ZipPath) -or (Test-Path -LiteralPath ($ZipPath + ".sha256")) -or (Test-Path -LiteralPath $PartialZip)) {
            throw "Refusing to overwrite an existing backup or partial export: $ZipPath"
        }

        Write-Host "[$FullName] Cloning all Git refs..."
        & git clone --mirror $RemoteUrl $MirrorPath
        if ($LASTEXITCODE -ne 0) { throw "Mirror clone failed for $FullName" }

        $MainSha = Invoke-GitChecked -WorkingDirectory $MirrorPath -Arguments @("rev-parse", "refs/heads/main")
        $RecoverySha = Invoke-GitChecked -WorkingDirectory $MirrorPath -Arguments @("rev-parse", "refs/heads/$RecoveryBranch")

        if ($RecoverySha -ne $Repository.ExpectedRecoverySha) {
            throw "Recovery ref mismatch for $FullName. Expected $($Repository.ExpectedRecoverySha), got $RecoverySha. No ZIP was produced for this repository."
        }

        New-Item -ItemType Directory -Force -Path $SnapshotRoot, $MirrorContainer | Out-Null
        Write-Host "[$FullName] Exporting exact main tree ($MainSha)..."
        & git --git-dir=$MirrorPath archive --format=zip --output=$SnapshotArchive refs/heads/main
        if ($LASTEXITCODE -ne 0) { throw "Main source archive failed for $FullName" }
        Expand-Archive -LiteralPath $SnapshotArchive -DestinationPath $SnapshotRoot -Force

        foreach ($RequiredFile in @(
            "CONSOLIDATION_AUDIT.md",
            "PUBLIC_REPOSITORIES_CONSOLIDATION_AUDIT.md",
            "PUBLIC_REPO_RECOVERY_MANIFEST.json",
            "BACKUP_EXPORT.md",
            "ASSET_CATALOG.md"
        )) {
            $RequiredPath = Join-Path $SnapshotRoot $RequiredFile
            if (-not (Test-Path -LiteralPath $RequiredPath -PathType Leaf)) {
                throw "Required audit/catalog file is missing in $FullName main snapshot: $RequiredFile"
            }
        }

        $MirrorDestination = Join-Path $MirrorContainer ($Name + ".git")
        Copy-Item -LiteralPath $MirrorPath -Destination $MirrorDestination -Recurse

        $PackageManifest = [ordered]@{
            schema = "nullalabs.full-backup-package/v1"
            repository = $FullName
            captured_at_utc = (Get-Date).ToUniversalTime().ToString("o")
            default_branch = "main"
            main_commit_sha = $MainSha
            recovery_branch = $RecoveryBranch
            recovery_commit_sha = $RecoverySha
            expected_recovery_commit_sha = $Repository.ExpectedRecoverySha
            recovery_ref_verified = $true
            includes_full_git_mirror = $true
            includes_main_source_snapshot = $true
            workflow_dispatch_or_deployment_executed = $false
        }
        $PackageManifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $PackageRoot "BACKUP_PACKAGE_MANIFEST.json") -Encoding UTF8

        @"
FULL PUBLIC REPOSITORY BACKUP
Repository: $FullName
Main commit: $MainSha
Recovery branch: $RecoveryBranch
Recovery commit: $RecoverySha

Contents:
- source-snapshot/: complete source tree exported from main
- _git-mirror/$Name.git/: complete bare Git mirror with branches, tags and history
- BACKUP_PACKAGE_MANIFEST.json: exact SHA and recovery verification record

Restore a working clone from the included mirror:
  git clone .\_git-mirror\$Name.git .\$Name
  git -C .\$Name checkout main

The recovery branch remains available in the mirror:
  git -C .\$Name checkout -b recovery/pre-consolidation-2027-01-01 origin/$RecoveryBranch

No GitHub workflows, runners, releases, or deployments are started by this backup script.
"@ | Set-Content -LiteralPath (Join-Path $PackageRoot "BACKUP_README.txt") -Encoding UTF8

        Write-Host "[$FullName] Creating ZIP..."
        try {
            Compress-Archive -Path (Join-Path $PackageRoot "*") -DestinationPath $PartialZip -CompressionLevel Optimal
            if (-not (Test-Path -LiteralPath $PartialZip -PathType Leaf)) {
                throw "ZIP compression did not produce an output file for $FullName"
            }
            Move-Item -LiteralPath $PartialZip -Destination $ZipPath
        }
        catch {
            if (Test-Path -LiteralPath $PartialZip) {
                Remove-Item -LiteralPath $PartialZip -Force
            }
            throw
        }
        $Hash = (Get-FileHash -LiteralPath $ZipPath -Algorithm SHA256).Hash.ToLowerInvariant()
        "$Hash  $(Split-Path -Leaf $ZipPath)" | Set-Content -LiteralPath ($ZipPath + ".sha256") -Encoding ASCII
        Write-Host "[$FullName] Verified ZIP: $ZipPath"
        Write-Host "SHA256: $Hash"
    }
}
finally {
    if (Test-Path -LiteralPath $TempRoot) {
        Remove-Item -LiteralPath $TempRoot -Recurse -Force
    }
}

Write-Host "All four timestamped full backups were created. Existing ZIPs were never overwritten."
