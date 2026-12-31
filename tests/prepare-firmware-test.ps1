$ErrorActionPreference = 'Stop'
$publisher = Join-Path $PSScriptRoot '..\prepare-firmware.ps1'
$version = (Get-Content (Join-Path $PSScriptRoot '..\..\YouGoFirmware\version.txt') -Raw).Trim()
$scratch = Join-Path $PSScriptRoot ('.publisher-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $scratch | Out-Null
try {
    $key = Join-Path $scratch 'key.pem'
    $image = Join-Path $scratch 'image.bin'
    $verifier = Join-Path $scratch 'verify.cmd'
    $output = Join-Path $scratch 'output'
    Set-Content $key 'test-only'
    Set-Content $verifier '@exit /b 0'

    function Write-Image([int]$chip, [string]$project, [string]$imageVersion = $version, [byte]$extra = 0) {
        $bytes = [byte[]]::new(4096)
        $bytes[0] = 0xe9
        $bytes[1] = 1
        $bytes[12] = $chip
        ([byte[]](0x32, 0x54, 0xcd, 0xab)).CopyTo($bytes, 32)
        [Text.Encoding]::ASCII.GetBytes($imageVersion).CopyTo($bytes, 48)
        [Text.Encoding]::ASCII.GetBytes($project).CopyTo($bytes, 80)
        $bytes[512] = $extra
        [IO.File]::WriteAllBytes($image, $bytes)
    }
    function Prepare([string]$platform) {
        & $publisher -Platform $platform -ImageFile $image -VerificationKey $key `
            -EspSecureCommand $verifier -OutputRoot $output
    }
    function Expect-Failure([scriptblock]$action) {
        $failed = $false
        try { & $action } catch { $failed = $true }
        if (-not $failed) { throw 'Expected publisher rejection.' }
    }
    Write-Image 13 'yougo_ws_c6_216'
    Prepare 'c6-216'
    Write-Image 9 'yougo_ws_s3_216'
    Prepare 's3-216'
    foreach ($case in @(
        @('waveshare-c6-amoled-216', 1, 'esp32c6', 'yougo_ws_c6_216'),
        @('waveshare-s3-amoled-216', 2, 'esp32s3', 'yougo_ws_s3_216')
    )) {
        $m = Get-Content (Join-Path $output "platforms\$($case[0])\latest.json") -Raw | ConvertFrom-Json
        if ($m.schema -ne 2 -or $m.product -ne $case[0] -or $m.platformId -ne $case[1] -or
            $m.chip -ne $case[2] -or $m.project -ne $case[3] -or -not $m.signed -or
            $m.url -ne "https://yougo.biz/firmware/releases/$($case[0])/$version/firmware.bin") {
            throw 'Invalid platform manifest.'
        }
        $release = Join-Path $output "releases\$($case[0])\$version\firmware.bin"
        if ($m.size -ne (Get-Item $release).Length -or $m.sha256 -ne (Get-FileHash $release).Hash.ToLowerInvariant()) {
            throw 'Manifest image metadata does not match.'
        }
    }
    $s3Manifest = Join-Path $output 'platforms\waveshare-s3-amoled-216\latest.json'
    $s3Before = (Get-FileHash $s3Manifest).Hash
    Write-Image 13 'yougo_ws_c6_216'
    Prepare 'c6-216'
    if ((Get-FileHash $s3Manifest).Hash -ne $s3Before) { throw 'Publishing C6 changed the S3 manifest.' }
    Write-Image 9 'yougo_ws_s3_216'
    Expect-Failure { Prepare 'c6-216' }
    Write-Image 13 'wrong_project'
    Expect-Failure { Prepare 'c6-216' }
    Write-Image 13 'yougo_ws_c6_216' '0.0.0'
    Expect-Failure { Prepare 'c6-216' }
    Write-Image 13 'yougo_ws_c6_216' $version 1
    Expect-Failure { Prepare 'c6-216' }
    Set-Content $verifier '@exit /b 1'
    Write-Image 13 'yougo_ws_c6_216'
    Expect-Failure { Prepare 'c6-216' }
    Write-Output 'Publisher platform tests passed.'
} finally {
    Remove-Item -LiteralPath $scratch -Recurse -Force
}
