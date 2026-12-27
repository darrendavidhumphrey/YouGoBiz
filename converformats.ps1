param (
    [Parameter(Mandatory=$true, Position=0)]
    [string]$InputFile
)

if (-not (Test-Path $InputFile)) {
    Write-Error "File not found: $InputFile"
    exit 1
}

$File = Get-Item $InputFile
$BaseName = $File.BaseName
$OutputDir = Join-Path $File.DirectoryName "${BaseName}_variants"

# Create a subfolder to keep your workspace clean
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

# Lossy quality levels to test (higher = better quality, larger file)
$Qualities = @(50, 70, 80, 90)

Write-Host "Converting '$($File.Name)' into $OutputDir..." -ForegroundColor Cyan
Write-Host ("Original size: {0:N1} KB`n" -f ($File.Length / 1KB))

# --- Lossy Variants ---
foreach ($q in $Qualities) {
    # 1. Lossy WebP
    $WebpTemp = Join-Path $OutputDir "${BaseName}_q${q}.webp"
    ffmpeg -y -v error -i $File.FullName -c:v libwebp -q:v $q -compression_level 6 $WebpTemp
    
    if (Test-Path $WebpTemp) {
        $SizeKB = [math]::Round((Get-Item $WebpTemp).Length / 1KB, 1)
        $WebpFinal = Join-Path $OutputDir "${BaseName}_webp_q${q}_${SizeKB}KB.webp"
        Move-Item -Force $WebpTemp $WebpFinal
        Write-Host "Created: $(Split-Path $WebpFinal -Leaf)" -ForegroundColor Green
    }

    # 2. Lossy AVIF
    $Crf = [math]::Round(63 - ($q * 0.63))
    $AvifTemp = Join-Path $OutputDir "${BaseName}_q${q}.avif"
    ffmpeg -y -v error -i $File.FullName -c:v libaom-av1 -crf $Crf -cpu-used 4 -still-picture 1 $AvifTemp
    
    if (Test-Path $AvifTemp) {
        $SizeKB = [math]::Round((Get-Item $AvifTemp).Length / 1KB, 1)
        $AvifFinal = Join-Path $OutputDir "${BaseName}_avif_q${q}_crf${Crf}_${SizeKB}KB.avif"
        Move-Item -Force $AvifTemp $AvifFinal
        Write-Host "Created: $(Split-Path $AvifFinal -Leaf)" -ForegroundColor Yellow
    }
}

# --- Lossless Variants ---
# 3. Lossless WebP (-lossless 1)
$WebpLosslessTemp = Join-Path $OutputDir "${BaseName}_lossless.webp"
ffmpeg -y -v error -i $File.FullName -c:v libwebp -lossless 1 -compression_level 6 $WebpLosslessTemp

if (Test-Path $WebpLosslessTemp) {
    $SizeKB = [math]::Round((Get-Item $WebpLosslessTemp).Length / 1KB, 1)
    $WebpLosslessFinal = Join-Path $OutputDir "${BaseName}_webp_lossless_${SizeKB}KB.webp"
    Move-Item -Force $WebpLosslessTemp $WebpLosslessFinal
    Write-Host "Created: $(Split-Path $WebpLosslessFinal -Leaf)" -ForegroundColor Green
}

# 4. Lossless AVIF (-crf 0 + -aom-params lossless=1)
$AvifLosslessTemp = Join-Path $OutputDir "${BaseName}_lossless.avif"
ffmpeg -y -v error -i $File.FullName -c:v libaom-av1 -crf 0 -aom-params lossless=1 -cpu-used 4 -still-picture 1 $AvifLosslessTemp

if (Test-Path $AvifLosslessTemp) {
    $SizeKB = [math]::Round((Get-Item $AvifLosslessTemp).Length / 1KB, 1)
    $AvifLosslessFinal = Join-Path $OutputDir "${BaseName}_avif_lossless_${SizeKB}KB.avif"
    Move-Item -Force $AvifLosslessTemp $AvifLosslessFinal
    Write-Host "Created: $(Split-Path $AvifLosslessFinal -Leaf)" -ForegroundColor Yellow
}

Write-Host "`nDone! Open '$OutputDir' to compare quality vs. file size." -ForegroundColor Cyan
