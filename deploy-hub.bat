@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 exit /b 1
if not defined AWS_PROFILE set "AWS_PROFILE=yougo-publisher"

pwsh -NoProfile -File "%~dp0prepare-hub.ps1"
if errorlevel 1 (
    echo ERROR: Hub preparation failed. Nothing was uploaded.
    exit /b 1
)

aws s3 cp html\hubapp\ s3://yougo.biz/hubapp/ --recursive --cache-control "no-cache"
if errorlevel 1 (
    echo ERROR: Hub upload failed. The live Hub may be partially updated.
    exit /b 1
)
aws s3 cp html\hubapp\ s3://yougo.biz/hubapp/ --recursive --exclude "*" --include "*.wasm" --content-type "application/wasm" --cache-control "no-cache"
if errorlevel 1 (
    echo ERROR: WebAssembly upload failed. The live Hub may be partially updated.
    exit /b 1
)
aws cloudfront create-invalidation --distribution-id EJZN2VO4RWSYP --paths "/hubapp/*"
if errorlevel 1 (
    echo ERROR: Cache invalidation failed. The Hub files were uploaded but may remain cached.
    exit /b 1
)
echo Hub uploaded. CloudFront cache invalidation was requested.
endlocal
