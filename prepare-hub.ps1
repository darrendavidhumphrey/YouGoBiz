$ErrorActionPreference = 'Stop'

$source = Join-Path (Split-Path $PSScriptRoot -Parent) 'YouGoHub\build\web'
$destination = Join-Path $PSScriptRoot 'html\hubapp'
$index = Join-Path $source 'index.html'
$manifestFile = Join-Path $source 'manifest.json'
$precacheFile = Join-Path $source 'precache_manifest.json'

foreach ($file in @($index, $manifestFile, $precacheFile)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Hub release file missing: $file. Build the web release first."
    }
}
if ((Get-Content -LiteralPath $index -Raw) -notmatch '<base\s+href="/hubapp/"\s*>') {
    throw 'Hub release must be built with --base-href /hubapp/.'
}
$manifest = Get-Content -LiteralPath $manifestFile -Raw | ConvertFrom-Json
if ($manifest.start_url -ne 'index.html') {
    throw 'Hub release has an unexpected start URL. Rebuild the current Hub source.'
}
$precache = Get-Content -LiteralPath $precacheFile -Raw | ConvertFrom-Json
if ($precache.version -ne 1 -or -not $precache.entries) {
    throw 'Hub release has an invalid offline manifest.'
}
$entries = @{}
foreach ($entry in $precache.entries) {
    $url = [string]$entry.url
    if ($url -notmatch '^[A-Za-z0-9._,/-]+$' -or
        $url.StartsWith('/') -or ($url -split '/') -contains '..' -or
        $entry.hash -notmatch '^[a-f0-9]{8}$' -or $entries.ContainsKey($url)) {
        throw "Invalid Hub offline manifest entry: $url"
    }
    $path = Join-Path $source ($url.Replace('/', '\'))
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Hub release file missing: $url"
    }
    $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.Substring(0, 8).ToLowerInvariant()
    if ($hash -ne $entry.hash) {
        throw "Hub release file does not match the offline manifest: $url"
    }
    $entries[$url] = $true
}
foreach ($required in @('index.html', 'manifest.json', 'version.json',
        'flutter_bootstrap.js', 'offline.js', 'offline_service_worker.js',
        'canvaskit/canvaskit.wasm', 'canvaskit/chromium/canvaskit.wasm')) {
    if (-not $entries.ContainsKey($required)) {
        throw "Hub offline manifest is missing: $required"
    }
}
if (-not @($entries.Keys | Where-Object { $_ -match '^main\.dart\.[a-f0-9]{8}\.js$' }).Count) {
    throw 'Hub offline manifest is missing the compiled app.'
}

New-Item -ItemType Directory -Path $destination -Force | Out-Null
Copy-Item -Path (Join-Path $source '*') -Destination $destination -Recurse -Force
Write-Output "Prepared YouGo Hub release in $destination"
