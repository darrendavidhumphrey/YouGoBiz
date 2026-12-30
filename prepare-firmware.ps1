param(
    [Parameter(Mandatory)][string]$ImageFile,
    [Parameter(Mandatory)][string]$VerificationKey,
    [string]$EspSecureCommand = 'espsecure',
    [string]$PythonCommand,
    [switch]$Publish
)

$ErrorActionPreference = 'Stop'
$image = (Resolve-Path -LiteralPath $ImageFile).Path
$key = (Resolve-Path -LiteralPath $VerificationKey).Path
$bytes = [System.IO.File]::ReadAllBytes($image)
if ($bytes.Length -lt 4096 -or $bytes.Length -gt 6MB -or $bytes[0] -ne 0xe9 -or
    $bytes[12] -ne 13 -or $bytes[13] -ne 0) {
    throw 'Expected an ESP32-C6 application image no larger than 6 MiB.'
}
$version = [System.Text.Encoding]::ASCII.GetString($bytes, 48, 32).Trim([char]0)
$project = [System.Text.Encoding]::ASCII.GetString($bytes, 80, 32).Trim([char]0)
if ($project -ne 'yougo_waveshare' -or $version -notmatch '^\d+\.\d+\.\d+$' -or $version.Length -gt 15) {
    throw 'Expected a touchscreen YouGo image with a release version of at most 15 characters.'
}
if ($PythonCommand) {
    $verifier = Get-Command $PythonCommand -ErrorAction Stop
    & $verifier.Source -m espsecure verify-signature --version 2 --keyfile $key $image
} else {
    $verifier = Get-Command $EspSecureCommand -ErrorAction Stop
    & $verifier.Source verify-signature --version 2 --keyfile $key $image
}
if ($LASTEXITCODE -ne 0) { throw 'Firmware signature verification failed.' }

$hash = (Get-FileHash -LiteralPath $image -Algorithm SHA256).Hash.ToLowerInvariant()
$root = Join-Path $PSScriptRoot 'html\firmware'
$release = Join-Path $root "releases\$version"
$destination = Join-Path $release 'yougo-waveshare.bin'
if (Test-Path -LiteralPath $destination) {
    $existingHash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($existingHash -ne $hash) { throw "Version $version already has a different image. Bump the version." }
}
New-Item -ItemType Directory -Path $release -Force | Out-Null
Copy-Item -LiteralPath $image -Destination $destination -Force
$manifest = [ordered]@{
    schema = 1
    product = 'yougo-waveshare-480'
    chip = 'esp32c6'
    signed = $true
    version = $version
    url = "https://yougo.biz/firmware/releases/$version/yougo-waveshare.bin"
    size = $bytes.Length
    sha256 = $hash
}
$manifestFile = Join-Path $root 'latest.json'
$manifest | ConvertTo-Json | Set-Content -LiteralPath $manifestFile -Encoding utf8NoBOM
Write-Output "Prepared signed firmware $version ($($bytes.Length) bytes)."

if ($Publish) {
    $objectKey = "firmware/releases/$version/yougo-waveshare.bin"
    $published = & aws s3api head-object --bucket yougo.biz --key $objectKey --output json `
        --no-cli-pager 2>&1
    if ($LASTEXITCODE -eq 0) {
        $existing = ($published -join "`n") | ConvertFrom-Json
        if ($existing.Metadata.sha256 -ne $hash -or $existing.ContentLength -ne $bytes.Length) {
            throw "Published version $version does not match this image. Bump the version."
        }
        Write-Output "Verified existing immutable release $version."
    } elseif (($published -join "`n") -match '\(404\).*HeadObject') {
        & aws s3api put-object --bucket yougo.biz --key $objectKey --body $destination `
            --if-none-match '*' --metadata "sha256=$hash" --content-type 'application/octet-stream' `
            --cache-control 'public,max-age=31536000,immutable' --no-cli-pager
        if ($LASTEXITCODE -ne 0) { throw 'Firmware image upload failed; the manifest was not published.' }
    } else {
        throw "Could not inspect the published release: $($published -join "`n")"
    }
    aws s3 cp $manifestFile 's3://yougo.biz/firmware/latest.json' `
        --content-type 'application/json' --cache-control 'no-cache' --only-show-errors
    if ($LASTEXITCODE -ne 0) { throw 'Firmware manifest upload failed.' }
    aws cloudfront create-invalidation --distribution-id EJZN2VO4RWSYP `
        --paths '/firmware/latest.json' --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw 'Firmware manifest cache invalidation failed.' }
}
