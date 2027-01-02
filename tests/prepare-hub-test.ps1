$ErrorActionPreference = 'Stop'
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) ('yougo-hub-prepare-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $scratch | Out-Null
try {
    $site = Join-Path $scratch 'YouGoBiz'
    $source = Join-Path $scratch 'YouGoHub\build\web'
    New-Item -ItemType Directory -Path $site, $source | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '..\prepare-hub.ps1') -Destination $site
    $files = @{
        'index.html' = '<base href="/hubapp/">'
        'manifest.json' = '{"start_url":"index.html"}'
        'version.json' = '{}'
        'flutter_bootstrap.js' = 'bootstrap'
        'offline.js' = 'offline'
        'offline_service_worker.js' = 'worker'
        'canvaskit/canvaskit.wasm' = 'wasm'
        'canvaskit/chromium/canvaskit.wasm' = 'chromium'
        'main.dart.12345678.js' = 'app'
        'assets/fonts/fallback/Roboto-VariableFont_wdth,wght.0fe599ab.ttf' = 'font'
    }
    $entries = foreach ($url in $files.Keys) {
        $file = Join-Path $source $url.Replace('/', '\')
        New-Item -ItemType Directory -Path (Split-Path -Parent $file) -Force | Out-Null
        [System.IO.File]::WriteAllText($file, $files[$url])
        @{ url = $url; hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.Substring(0, 8).ToLowerInvariant() }
    }
    $manifestPath = Join-Path $source 'precache_manifest.json'
    @{ version = 1; entries = @($entries) } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath
    & (Join-Path $site 'prepare-hub.ps1')
    $copiedFont = Join-Path $site 'html\hubapp\assets\fonts\fallback\Roboto-VariableFont_wdth,wght.0fe599ab.ttf'
    if (-not (Test-Path -LiteralPath $copiedFont -PathType Leaf)) {
        throw 'Variable fallback font was not copied.'
    }

    $invalidEntries = @($entries) + @{ url = '../escape'; hash = '12345678' }
    @{ version = 1; entries = $invalidEntries } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath
    $rejected = $false
    try {
        & (Join-Path $site 'prepare-hub.ps1')
    } catch {
        if ($_.Exception.Message -notlike 'Invalid Hub offline manifest entry: ../escape*') { throw }
        $rejected = $true
    }
    if (-not $rejected) { throw 'Parent-directory traversal was not rejected.' }
    Write-Output 'Hub preparation tests passed.'
} finally {
    Remove-Item -LiteralPath $scratch -Recurse -Force
}
